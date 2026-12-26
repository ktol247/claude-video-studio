"""Hàng đợi việc chạy nền (đợt 1: một luồng trong cùng tiến trình, lưu trạng thái trong SQLite).

Module đăng ký việc bằng @handler('ten_viec'). Hàm nhận (job_id, episode_id, progress) và trả về khi xong;
ném lỗi thì việc và tập chuyển sang trạng thái lỗi, xem được trong app.
"""
import logging
import threading
import time
import traceback
from typing import Callable

from sqlmodel import select

from core.db import session
from core.models import Episode, Job, now

log = logging.getLogger("jobs")
HANDLERS: dict[str, Callable] = {}
_wake = threading.Event()


def handler(kind: str):
    def deco(fn):
        HANDLERS[kind] = fn
        return fn

    return deco


def enqueue(kind: str, episode_id: int | None = None) -> int:
    with session() as s:
        job = Job(kind=kind, episode_id=episode_id)
        s.add(job)
        ep = s.get(Episode, episode_id) if episode_id else None
        if ep and ep.status == "loi" and ep.error != "Đã hủy":   # chạy lại tập lỗi: hiện "Đang chờ", không còn "Lỗi"
            ep.status, ep.error, ep.updated_at = "cho", "", now()
            s.add(ep)
        s.commit()
        s.refresh(job)
    _wake.set()
    log.info("xếp việc %s cho tập %s", kind, episode_id)
    return job.id


def set_progress(job_id: int, pct: int, message: str = "") -> None:
    with session() as s:
        job = s.get(Job, job_id)
        if job:
            job.progress = max(0, min(100, int(pct)))
            if message:
                job.message = message
            s.add(job)
            s.commit()


def latest_for(episode_id: int) -> Job | None:
    with session() as s:
        return s.exec(select(Job).where(Job.episode_id == episode_id).order_by(Job.id.desc())).first()


def _next(uploads: bool = False) -> Job | None:
    """Việc kế tiếp. Tải lên có luồng riêng (uploads=True) để không phải chờ một tập đang vẽ, dựng hàng chục phút."""
    with session() as s:
        # Soạn bài chạy trước: nhanh, có hạn giờ lên sóng, không nên chờ sau hàng chục việc dựng video.
        job = s.exec(select(Job).where(Job.status == "queued",
                                          (Job.kind == "post_upload") if uploads else (Job.kind != "post_upload"))
                     # 'redo' (làm lại tập) chạy sau cùng: xong hẳn một tập rồi mới mở tập kế tiếp.
                     .order_by((Job.kind != "post_draft"), (Job.kind == "redo"), Job.id)).first()
        if job:
            job.status = "running"
            s.add(job)
            s.commit()
        return job


def _run(job: Job) -> None:
    fn = HANDLERS.get(job.kind)
    try:
        if fn is None:
            raise RuntimeError(f"Chưa có module nào xử lý việc '{job.kind}'")
        fn(job.id, job.episode_id, lambda pct, msg="": set_progress(job.id, pct, msg))
        status, message = "done", ""
    except Exception as e:  # noqa: BLE001  (lỗi nào cũng phải hiện lên app)
        log.error("việc %s lỗi: %s", job.kind, traceback.format_exc())
        status, message = "error", str(e)[:2000]
        if job.episode_id:
            with session() as s:
                ep = s.get(Episode, job.episode_id)
                if ep:
                    ep.status, ep.error, ep.updated_at = "loi", f"[{job.kind}] {message}", now()
                    s.add(ep)
                    s.commit()
    with session() as s:
        row = s.get(Job, job.id)
        row.status, row.finished_at = status, now()
        if status == "done":
            row.progress = 100
        if message:
            row.message = message
        s.add(row)
        s.commit()


def _loop(uploads: bool = False) -> None:
    while True:
        job = _next(uploads)
        if job is None:
            _wake.wait(timeout=2)
            _wake.clear()
            continue
        _run(job)
        time.sleep(0.05)


def start_worker() -> None:
    # Việc đang chạy dở khi tắt app thì xếp lại từ đầu.
    with session() as s:
        for job in s.exec(select(Job).where(Job.status == "running")):
            job.status = "queued"
            s.add(job)
        s.commit()
    threading.Thread(target=_loop, name="worker", daemon=True).start()
    threading.Thread(target=_loop, args=(True,), name="uploader", daemon=True).start()
