"""Hàng đợi việc chạy nền (các luồng trong cùng tiến trình, lưu trạng thái trong SQLite).

Ba làn chạy độc lập:
  main    một luồng: viết kịch bản, đọc giọng, dựng video, soạn bài (dựng một tập đã dùng gần hết CPU)
  draw    render.draw_parallel luồng: Claude vẽ hình minh họa (20–25 phút mỗi tập, gần như chỉ chờ Claude)
  upload  một luồng: tải lên YouTube

Module đăng ký việc bằng @handler('ten_viec'). Hàm nhận (job_id, episode_id, progress) và trả về khi xong;
ném lỗi thì việc và tập chuyển sang trạng thái lỗi, xem được trong app.
"""
import logging
import threading
import time
import traceback
from typing import Callable

from sqlmodel import select

from core import config
from core.db import session
from core.models import Episode, Job, now

log = logging.getLogger("jobs")
HANDLERS: dict[str, Callable] = {}
_wake = threading.Event()
_pick = threading.Lock()          # nhiều luồng cùng lấy việc: không để hai luồng nhận một việc
LANES = {"post_upload": "upload", "draw": "draw"}      # việc không có ở đây thuộc làn main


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


def draw_workers() -> int:
    return max(1, int(config.get("render.draw_parallel", 3)))


def _next(lane: str = "main") -> Job | None:
    """Việc kế tiếp của một làn."""
    with _pick, session() as s:
        active = list(s.exec(select(Job).where(Job.status.in_(["queued", "running"]))))
        # một tập không bị hai làn cùng đụng vào (vd. sao lưu để làm lại trong lúc đang vẽ); tải lên thì độc lập
        busy = {j.episode_id for j in active if j.status == "running" and j.episode_id and j.kind != "post_upload"}
        mine = [j for j in active if j.status == "queued" and LANES.get(j.kind, "main") == lane
                and (lane == "upload" or j.episode_id not in busy)]
        if sum(j.kind == "draw" for j in active) >= draw_workers():
            mine = [j for j in mine if j.kind != "redo"]       # đã đủ tập đang vẽ: chưa mở thêm tập làm lại
        # Soạn bài chạy trước (nhanh, có hạn giờ lên sóng); 'redo' chạy sau cùng: làm nốt tập đang dở rồi mới mở tập mới.
        job = min(mine, key=lambda j: (j.kind != "post_draft", j.kind == "redo", j.id), default=None)
        if job:
            job.status = "running"
            s.add(job)
            s.commit()
            s.refresh(job)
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


def _loop(lane: str = "main") -> None:
    while True:
        job = _next(lane)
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
    lanes = ["main", "upload"] + ["draw"] * draw_workers()
    for i, lane in enumerate(lanes):
        threading.Thread(target=_loop, args=(lane,), name=f"{lane}-{i}", daemon=True).start()
