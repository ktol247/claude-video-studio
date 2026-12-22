"""M3 Giọng đọc: nghe 'script.approved' (qua pipeline) → đọc từng cảnh → ghép → phát 'voice.ready'.

Đầu ra cho các module sau (không phụ thuộc dịch vụ giọng nào):
  voice.wav     cả bài đọc, 48 kHz mono
  timings.json  [{"id": "s1", "start": 0.0, "end": 3.2, "text": "…"}]

Nhịp đọc: mỗi cảnh được tách thành từng câu (. ! ? …), đọc riêng từng câu, cắt khoảng lặng thừa ở hai đầu
rồi chèn khoảng nghỉ đúng độ dài (voice.pauses): chấm, chấm hỏi dài hơn, "…" dừng lâu nhất,
dùng trước điểm quan trọng ("Câu trả lời là… chín phần mười"). Dấu phẩy để giọng tự đọc, tốc độ giữ nguyên.
"""
import hashlib
import json
import logging
import re
import wave
from pathlib import Path

import numpy as np

from core import config, events, jobs, registry
from core.db import session
from core.models import Asset, Episode, now
from core.util import duration, run

SR = 48000
PAUSES = {"stop": 0.55, "question": 0.65, "ellipsis": 0.8}   # giây, ghi đè bằng voice.pauses
_KIND = {".": "stop", "!": "stop", "?": "question", "…": "ellipsis"}   # chỉ ngắt ở chỗ hết câu; phẩy để giọng tự đọc


def phrases(text: str) -> list[tuple[str, str]]:
    """Tách lời một cảnh thành từng câu [(câu, loại nghỉ sau câu)] theo dấu kết câu (. ! ? …) cuối mỗi chữ."""
    text = re.sub(r"\.{3,}", "…", text.strip())
    out, cur = [], []
    for w in text.split():
        cur.append(w)
        end = w.rstrip("\"'”’)»]")
        if end and end[-1] in _KIND:
            out.append((" ".join(cur), _KIND[end[-1]]))
            cur = []
    if cur:
        out.append((" ".join(cur), "stop"))
    return out


def _read(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as f:
        return np.frombuffer(f.readframes(f.getnframes()), dtype=np.int16)


def _write(path: Path, a: np.ndarray) -> None:
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(a.astype(np.int16).tobytes())


def _trim(a: np.ndarray, pad: float = 0.04) -> np.ndarray:
    """Cắt khoảng lặng hai đầu một vế (giữ đệm ngắn để không mất phụ âm đầu, hơi thở cuối)."""
    if not len(a):
        return a
    win = int(SR * 0.01)
    env = np.convolve(np.abs(a.astype(np.float32)), np.ones(win) / win, mode="same")
    loud = np.nonzero(env > max(300.0, env.max() * 0.03))[0]
    if not len(loud):
        return a
    p = int(SR * pad)
    return a[max(0, loud[0] - p): min(len(a), loud[-1] + p)]


def _to_48k(src: Path, dst: Path) -> None:
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", dst])


def synth_scene(provider, voice: str, rate: str, text: str, out_wav: Path, cache: Path) -> None:
    """Đọc một cảnh theo từng vế, ghép lại với khoảng nghỉ theo dấu câu. Vế đã đọc (cùng giọng, tốc độ) dùng lại."""
    pauses = {**PAUSES, **(config.get("voice.pauses") or {})}
    cache.mkdir(exist_ok=True)
    parts = phrases(text) or [(text, "stop")]
    audio = []
    for i, (ph, kind) in enumerate(parts):
        key = hashlib.sha1(json.dumps([provider.id, voice, rate, ph], ensure_ascii=False).encode()).hexdigest()[:16]
        wav = cache / f"{key}.wav"
        if not wav.exists():
            raw = cache / f"{key}.raw.wav"
            provider.synth(ph, voice, rate, raw)
            _to_48k(raw, wav)
            raw.unlink(missing_ok=True)
        audio.append(_trim(_read(wav)))
        if i + 1 < len(parts):
            audio.append(np.zeros(int(SR * float(pauses.get(kind, PAUSES["stop"]))), dtype=np.int16))
    _write(out_wav, np.concatenate(audio))


def pick_voice(provider) -> str:
    wanted = config.get("voice.voice")
    ids = [v for v, _ in provider.voices()]
    return wanted if wanted in ids else provider.default_voice()


def synth_preview(provider_id: str, voice: str, text: str) -> Path:
    p = registry.chosen("voice", provider_id)
    out = config.TMP / f"preview-{provider_id}.wav"
    synth_scene(p, voice or p.default_voice(), config.get("voice.rate", "+0%"), text, out, config.TMP / "preview-phrases")
    return out


@jobs.handler("voice")
def make_voice(job_id, episode_id, progress):
    with session() as s:
        ep = s.get(Episode, episode_id)
        ep.status, ep.error, ep.updated_at = "doc_giong", "", now()
        s.add(ep)
        s.commit()
    provider = registry.for_episode("voice", ep)
    voice, rate = pick_voice(provider), config.get("voice.rate", "+0%")
    gap = float(config.get("voice.gap", 0.55))
    folder = config.EPISODES / ep.dir
    vdir = folder / "voices"
    vdir.mkdir(exist_ok=True)

    scenes = ep.script["scenes"]
    timings, t = [], 0.0
    for n, sc in enumerate(scenes, 1):
        progress(5 + 80 * n // len(scenes), f"{provider.name}: cảnh {n}/{len(scenes)}")
        wav = vdir / f"{sc['id']}.wav"
        synth_scene(provider, voice, rate, sc["voice"], wav, vdir / "phrases")   # vế không đổi thì dùng lại
        (vdir / f"{sc['id']}.key").unlink(missing_ok=True)                     # khóa kiểu cũ (đọc cả cảnh một lần)
        d = duration(wav)
        timings.append({"id": sc["id"], "start": round(t, 3), "end": round(t + d, 3), "text": sc["voice"]})
        t += d + gap

    silence = vdir / "_gap.wav"
    run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", str(gap),
         "-c:a", "pcm_s16le", silence])
    lst = vdir / "_list.txt"
    parts = []
    for sc in scenes:
        parts += [f"file '{(vdir / (sc['id'] + '.wav')).as_posix()}'", f"file '{silence.as_posix()}'"]
    lst.write_text("\n".join(parts), encoding="utf-8")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", folder / "voice.wav"])
    (folder / "timings.json").write_text(json.dumps(timings, ensure_ascii=False, indent=2), encoding="utf-8")
    progress(88, "Khớp thời điểm từng chữ cho phụ đề")
    note = align_words(folder)

    with session() as s:
        s.add(Asset(episode_id=ep.id, kind="voice", path=f"{ep.dir}/voice.wav", meta_json=json.dumps(
            {"provider": provider.id, "voice": voice, "rate": rate, "trial_only": provider.trial_only})))
        s.commit()
    progress(100, f"Xong: {t:.1f} giây. {note}")
    events.emit("voice.ready", ep.id)


def align_words(folder: Path) -> str:
    """Ghi words.json (thời điểm từng chữ) bằng stable-ts trong môi trường riêng .venv-align.
    Lỗi thì bỏ qua: phụ đề quay về kiểu chia theo ký tự, video vẫn dựng được."""
    out = folder / "words.json"
    out.unlink(missing_ok=True)                      # giọng mới: bỏ mốc chữ của giọng cũ
    py = Path(config.get("subtitles.align_python") or config.ROOT / ".venv-align" / "Scripts" / "python.exe")
    if not py.exists():
        return "Chưa có .venv-align: phụ đề chia theo ký tự"
    try:
        run([py, config.ROOT / "tools" / "align_words.py", folder, config.get("subtitles.align_model", "small")], timeout=900)
        return "Đã khớp từng chữ"
    except Exception as e:  # noqa: BLE001
        logging.getLogger("voice").warning("Khớp chữ lỗi: %s", e)
        out.unlink(missing_ok=True)
        return "Khớp chữ lỗi: phụ đề chia theo ký tự"
