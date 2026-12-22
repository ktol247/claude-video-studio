"""Trang Mẫu video: cùng một tập ngắn dựng bằng mọi công cụ dựng (lemo_*, explainer_*), cùng giọng đọc,
xem cạnh nhau để so sánh rồi chọn công cụ mặc định.

Mỗi mẫu chỉ SECONDS giây đầu, nằm trong samples/<id công cụ>/ của tập mẫu (không đụng renders/ đang dùng).
Công cụ đã có bản dựng đầy đủ của tập thì chỉ cắt; chưa có thì dựng riêng các cảnh trong SECONDS giây đầu.
"Dựng mẫu" chạy ngầm trong app (một luồng mỗi lần, lần lượt từng công cụ), không đi qua hàng việc của xưởng,
nên không đẩy tập mẫu sang bước duyệt hay đăng bài.
"""
import logging
import threading
from dataclasses import replace
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from sqlmodel import select

from core import config, registry
from core.db import session, write_setting
from core.models import Episode
from core.util import run
from modules.render.base import RenderInput
from web.ui import page

router = APIRouter()
log = logging.getLogger(__name__)
SECONDS = 10
SKIP = {"slides"}                    # bản nháp chữ, không đăng: không so sánh
_queue: list[str] = []
_state: dict[str, str] = {}          # id công cụ → "chờ" | "đang dựng: …" | "lỗi: …"
_lock = threading.Lock()


def _sample() -> Episode | None:
    with session() as s:
        return s.get(Episode, int(config.get("render.sample_episode", 1)))


def _dir(ep: Episode, pid: str) -> Path:
    return config.EPISODES / ep.dir / "samples" / pid


def _sample_input(ep: Episode, pid: str) -> RenderInput:
    """Đầu vào dựng của tập, cắt còn SECONDS giây đầu: các cảnh bắt đầu trong khoảng đó, giọng đọc cắt từ voice.wav."""
    from modules.render.service import build_input

    inp = build_input(ep, pid)
    try:
        inp.out_dir.rmdir()              # build_input tạo sẵn renders/<id>/; mẫu không dùng thư mục đó
    except OSError:
        pass
    out = _dir(ep, pid)
    out.mkdir(parents=True, exist_ok=True)
    dur = min(SECONDS, inp.duration)
    scenes = [replace(sc, end=min(sc.end, dur)) for sc in inp.scenes if sc.start < dur]
    voice = None
    if inp.voice_wav:
        voice = out / "voice.wav"
        run(["ffmpeg", "-y", "-v", "error", "-i", inp.voice_wav, "-t", f"{dur:.3f}",
             "-af", f"afade=t=out:st={max(0, dur - .4):.3f}:d=0.4", voice])
    return replace(inp, scenes=scenes, duration=dur, voice_wav=voice, out_dir=out,
                   words=[w for w in inp.words if w.get("t0", 0) < dur])


def _cut(src: Path, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-t", str(SECONDS), "-af", f"afade=t=out:st={SECONDS - .4}:d=0.4",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-movflags", "+faststart", out])


def _worker(ep_id: int) -> None:
    while True:
        with _lock:
            if not _queue:
                return
            pid = _queue[0]
        r = registry.providers("render")[pid]
        try:
            with session() as s:
                ep = s.get(Episode, ep_id)
            out = _dir(ep, pid) / "video.mp4"
            out.unlink(missing_ok=True)
            full = config.EPISODES / ep.dir / "renders" / pid / "video.mp4"
            if full.exists():
                _state[pid] = f"cắt {SECONDS} giây từ bản dựng có sẵn"
                _cut(full, out)
            else:
                r.render(_sample_input(ep, pid), lambda pct, msg="": _state.__setitem__(pid, f"đang dựng {pct}%: {msg}"))
            _state.pop(pid, None)
        except Exception as e:  # noqa: BLE001
            log.exception("dựng mẫu %s lỗi", pid)
            _state[pid] = f"lỗi: {str(e)[:300]}"
        with _lock:
            _queue.pop(0)


@router.get("/samples")
def index(request: Request, msg: str = ""):
    ep = _sample()
    with session() as s:
        eps = [e for e in s.exec(select(Episode).order_by(Episode.id))
               if (config.EPISODES / e.dir / "voice.wav").exists()]
    current = config.get("providers.render")
    cards = []
    for o in registry.options("render"):
        if o["id"] in SKIP:
            continue
        video = _dir(ep, o["id"]) / "video.mp4" if ep else None
        has = bool(video and video.exists())
        o.update(family=o["id"].split("_")[0], current=o["id"] == current, state=_state.get(o["id"], ""),
                 queued=o["id"] in _queue,
                 url=f"/files/{ep.dir}/samples/{o['id']}/video.mp4?v={int(video.stat().st_mtime)}" if has else "")
        cards.append(o)
    busy = bool(_queue)
    return page(request, "samples.html", nav="samples", msg=msg, ep=ep, eps=eps, cards=cards, busy=busy)


@router.post("/samples/episode")
async def set_episode(request: Request):
    form = await request.form()
    if _queue:
        return RedirectResponse("/samples?msg=Đang dựng mẫu, đổi tập mẫu sau khi dựng xong", status_code=303)
    write_setting("render.sample_episode", int(form.get("episode", 1)))
    return RedirectResponse("/samples", status_code=303)


@router.post("/samples/use/{pid}")
def use(pid: str):
    if pid not in registry.providers("render"):
        return RedirectResponse("/samples?msg=Không có công cụ này", status_code=303)
    write_setting("providers.render", pid)
    return RedirectResponse(f"/samples?msg=Đã đặt {pid} làm công cụ dựng mặc định", status_code=303)


@router.post("/samples/render/{pid}")
def render(pid: str):
    ep = _sample()
    if not ep or pid not in registry.providers("render") or pid in SKIP:
        return RedirectResponse("/samples?msg=Không dựng được mẫu này", status_code=303)
    with _lock:
        if pid in _queue:
            return RedirectResponse("/samples", status_code=303)
        _queue.append(pid)
        _state[pid] = "chờ"
        start = len(_queue) == 1
    if start:
        threading.Thread(target=_worker, args=(ep.id,), daemon=True).start()
    return RedirectResponse("/samples?msg=Đã xếp lượt dựng mẫu " + pid, status_code=303)
