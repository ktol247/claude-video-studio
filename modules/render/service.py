"""M4 Dựng video: nghe 'voice.ready' (qua pipeline) → gọi công cụ dựng đang chọn → phát 'video.ready'.

Phần việc chung cho MỌI công cụ dựng nằm ở đây, không nằm trong công cụ:
  dựng RenderInput từ kịch bản + timings, tạo phụ đề .srt, ảnh bìa dự phòng, lưu Asset.
"""
import json

from sqlmodel import select

from core import config, events, jobs, registry
from core.db import session
from core.models import Asset, Episode, now
from core.util import run
from modules.render.base import RenderInput, Scene, subtitle_cues

TAIL = 0.8   # giây giữ hình cuối sau lời đọc cuối


def build_input(ep: Episode, renderer_id: str) -> RenderInput:
    folder = config.EPISODES / ep.dir
    script = ep.script
    timings = {t["id"]: t for t in json.loads((folder / "timings.json").read_text(encoding="utf-8"))}
    scenes = [Scene(id=s["id"], voice=s["voice"], screen=s["screen"], visual=s["visual"],
                    start=timings[s["id"]]["start"], end=timings[s["id"]]["end"]) for s in script["scenes"]]
    with session() as s:
        voice = s.exec(select(Asset).where(Asset.episode_id == ep.id, Asset.kind == "voice")
                       .order_by(Asset.id.desc())).first()
    trial = bool(voice and json.loads(voice.meta_json).get("trial_only"))
    out_dir = folder / "renders" / renderer_id
    out_dir.mkdir(parents=True, exist_ok=True)
    return RenderInput(
        episode_id=ep.id, title=script.get("title") or ep.title, scenes=scenes,
        voice_wav=folder / "voice.wav", duration=scenes[-1].end + TAIL,
        width=int(config.get("render.width", 1080)), height=int(config.get("render.height", 1920)),
        fps=int(config.get("render.fps", 30)), out_dir=out_dir, safety=script.get("safety", ""),
        trial=trial, channel=config.get("channel.name", ""),
        words=json.loads((folder / "words.json").read_text(encoding="utf-8")) if (folder / "words.json").exists() else [],
    )


def _ts(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(inp: RenderInput, path) -> None:
    cues = subtitle_cues(inp.scenes, words=inp.words)
    path.write_text("\n".join(f"{i}\n{_ts(c['t0'])} --> {_ts(c['t1'])}\n{c['text']}\n" for i, c in enumerate(cues, 1)),
                    encoding="utf-8")


@jobs.handler("render")
def render(job_id, episode_id, progress):
    with session() as s:
        ep = s.get(Episode, episode_id)
        ep.status, ep.error, ep.updated_at = "dung_video", "", now()
        s.add(ep)
        s.commit()
    renderer = registry.for_episode("render", ep)
    ok, why = renderer.available()
    if not ok:
        raise RuntimeError(f"{renderer.name} chưa dùng được: {why}")
    inp = build_input(ep, renderer.id)
    if getattr(renderer, "needs_drawing", None) and renderer.needs_drawing(inp):
        jobs.enqueue("draw", ep.id)          # vẽ ở làn riêng, nhiều tập cùng lúc; vẽ xong tự quay lại đây để dựng
        progress(100, "Đã chuyển sang khâu vẽ hình")
        return
    progress(2, f"{renderer.name} bắt đầu dựng")
    out = renderer.render(inp, progress)
    if not out.video.exists():
        raise RuntimeError(f"{renderer.name} không tạo ra file video")

    srt = inp.out_dir / "subtitles_vi.srt"
    write_srt(inp, srt)
    thumb = out.thumb
    if not thumb or not thumb.exists():
        thumb = inp.out_dir / "thumb.jpg"
        run(["ffmpeg", "-y", "-v", "error", "-ss", "1", "-i", out.video, "-frames:v", "1", thumb])

    rel = lambda p: p.relative_to(config.EPISODES).as_posix()  # noqa: E731
    meta = json.dumps({"renderer": renderer.id, "renderer_name": renderer.name, "notes": out.notes,
                       "duration": inp.duration, "trial": inp.trial}, ensure_ascii=False)
    with session() as s:
        s.add_all([
            Asset(episode_id=ep.id, kind="video", path=rel(out.video), meta_json=meta),
            Asset(episode_id=ep.id, kind="thumb", path=rel(thumb), meta_json=meta),
            Asset(episode_id=ep.id, kind="srt", path=rel(srt), meta_json=meta),
        ])
        row = s.get(Episode, ep.id)
        row.status, row.updated_at = "duyet_video", now()
        s.add(row)
        s.commit()
    progress(100, f"Xong: {inp.duration:.1f} giây")
    events.emit("video.ready", ep.id, renderer=renderer.id)


@jobs.handler("draw")
def draw(job_id, episode_id, progress):
    """Khâu vẽ hình độc lập: Claude vẽ và tự soát, xong thì xếp việc dựng video."""
    with session() as s:
        ep = s.get(Episode, episode_id)
    renderer = registry.for_episode("render", ep)
    if getattr(renderer, "draw", None):      # vừa đổi sang công cụ không có khâu vẽ: dựng luôn
        progress(100, renderer.draw(build_input(ep, renderer.id), progress))
    jobs.enqueue("render", episode_id)


def latest(episode_id: int, kind: str) -> Asset | None:
    with session() as s:
        return s.exec(select(Asset).where(Asset.episode_id == episode_id, Asset.kind == kind)
                      .order_by(Asset.id.desc())).first()


def all_videos(episode_id: int) -> list[Asset]:
    with session() as s:
        return list(s.exec(select(Asset).where(Asset.episode_id == episode_id, Asset.kind == "video")
                           .order_by(Asset.id.desc())))
