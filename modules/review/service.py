"""M5 Duyệt: hai cửa duyệt (kịch bản, video), góp ý theo mốc thời gian, kiểm tra tự động.

Bật `review.auto`: kịch bản có nguồn thì tự duyệt; video qua các phép kiểm tra chặn (AUTO_BLOCKING) thì tự duyệt.
Tập trượt kiểm tra nằm lại ở cửa duyệt cho bạn xem. Bước lỗi (viết, đọc, dựng) được tự chạy lại vài lần.
"""
import json
import logging
import threading
import time
from datetime import timedelta

from sqlmodel import select

from core import config, events, jobs, registry
from core.db import session
from core.models import Episode, Feedback, Idea, Job, now
from modules.render import service as render_service


def episodes() -> list[dict]:
    with session() as s:
        eps = list(s.exec(select(Episode).order_by(Episode.id.desc())))
    return [{"ep": e, "job": jobs.latest_for(e.id)} for e in eps]


def get(episode_id: int) -> Episode:
    with session() as s:
        return s.get(Episode, episode_id)


def _set_status(episode_id: int, status: str) -> None:
    with session() as s:
        ep = s.get(Episode, episode_id)
        ep.status, ep.error, ep.updated_at = status, "", now()
        s.add(ep)
        s.commit()


def approve_script(episode_id: int) -> bool:
    if get(episode_id).status != "duyet_kich_ban":
        return False
    _set_status(episode_id, "doc_giong")
    events.emit("script.approved", episode_id)
    return True


def rewrite_script(episode_id: int) -> None:
    jobs.enqueue("script", episode_id)


def approve_video(episode_id: int) -> bool:
    if get(episode_id).status != "duyet_video" or not render_service.latest(episode_id, "video"):
        return False
    _set_status(episode_id, "soan_bai")
    events.emit("video.approved", episode_id)
    return True


def rerender(episode_id: int, renderer_id: str = "", revoice: bool = False) -> None:
    """Dựng lại, có thể bằng công cụ khác. Lựa chọn được lưu vào tập để lần sau dùng tiếp."""
    with session() as s:
        ep = s.get(Episode, episode_id)
        choices = ep.choices
        if renderer_id:
            choices["render"] = renderer_id
        ep.choices_json = json.dumps(choices, ensure_ascii=False)
        s.add(ep)
        s.commit()
    jobs.enqueue("voice" if revoice else "render", episode_id)


def retry(episode_id: int) -> None:
    """Chạy lại bước bị lỗi."""
    job = jobs.latest_for(episode_id)
    if job:
        jobs.enqueue(job.kind, episode_id)


def cancel(episode_id: int) -> None:
    with session() as s:
        ep = s.get(Episode, episode_id)
        idea = s.get(Idea, ep.idea_id)
        others = s.exec(select(Episode).where(Episode.idea_id == idea.id, Episode.id != ep.id)).first()
        if not others and idea.status == "dang_lam":
            idea.status = "chua_lam"
            s.add(idea)
        for fb in s.exec(select(Feedback).where(Feedback.episode_id == ep.id)):
            s.delete(fb)
        ep.status, ep.error = "loi", "Đã hủy"
        s.add(ep)
        s.commit()


def add_feedback(episode_id: int, text: str, at_sec: float | None) -> None:
    with session() as s:
        s.add(Feedback(episode_id=episode_id, text=text, at_sec=at_sec))
        s.commit()


def feedback(episode_id: int) -> list[Feedback]:
    with session() as s:
        return list(s.exec(select(Feedback).where(Feedback.episode_id == episode_id).order_by(Feedback.at_sec)))


def resolve_feedback(fid: int) -> None:
    with session() as s:
        fb = s.get(Feedback, fid)
        if fb:
            fb.resolved = not fb.resolved
            s.add(fb)
            s.commit()


def run_checks(episode_id: int) -> list[dict]:
    ep = get(episode_id)
    ctx = {"episode": ep, "script": ep.script, "video": render_service.latest(episode_id, "video")}
    results = []
    for provider in registry.providers("review").values():
        for check in provider.checks:
            try:
                ok, label = check(ctx)
            except Exception as e:  # noqa: BLE001
                ok, label = False, f"{check.__name__}: không kiểm tra được ({e})"
            results.append({"ok": ok, "label": label})
    return results


# ---- tự duyệt ----
log = logging.getLogger("review")
AUTO_BLOCKING = ("has_video", "short_length", "resolution", "has_sources")   # trượt một phép này thì không tự duyệt


def _hold(episode_id: int, why: str) -> None:
    with session() as s:
        ep = s.get(Episode, episode_id)
        ep.error, ep.updated_at = f"Không tự duyệt: {why}", now()
        s.add(ep)
        s.commit()
    log.info("tập %s không tự duyệt: %s", episode_id, why)


@events.on("script.ready")
def _auto_script(episode_id, **_):
    if not config.get("review.auto", False):
        return
    if not any(x.get("url") for x in get(episode_id).script.get("sources", [])):
        _hold(episode_id, "kịch bản chưa có nguồn tham khảo")
        return
    approve_script(episode_id)


@events.on("video.ready")
def _auto_video(episode_id, **_):
    if not config.get("review.auto", False):
        return
    ep = get(episode_id)
    ctx = {"episode": ep, "script": ep.script, "video": render_service.latest(episode_id, "video")}
    failed = []
    for provider in registry.providers("review").values():
        for check in provider.checks:
            if check.__name__ not in AUTO_BLOCKING:
                continue
            try:
                ok, label = check(ctx)
            except Exception as e:  # noqa: BLE001
                ok, label = False, f"{check.__name__}: {e}"
            if not ok:
                failed.append(label)
    if failed:
        _hold(episode_id, "; ".join(failed))
        return
    approve_video(episode_id)


RETRY_KINDS = ("script", "voice", "draw", "render")
RETRY_MAX = {"script": 3, "voice": 6, "draw": 6, "render": 3}   # số lần lỗi tối đa của mỗi bước trước khi bỏ cuộc (edge-tts hay bị chặn tạm)
RETRY_AFTER = timedelta(minutes=10)


def retry_failed() -> None:
    """Tự duyệt đang bật: tập lỗi ở bước viết/đọc/dựng (edge-tts bị chặn tạm, Claude quá tải…) được xếp chạy lại."""
    if not config.get("review.auto", False):
        return
    with session() as s:
        eps = list(s.exec(select(Episode).where(Episode.status == "loi", Episode.error != "Đã hủy")))
        for ep in eps:
            last = s.exec(select(Job).where(Job.episode_id == ep.id).order_by(Job.id.desc())).first()
            if not last or last.status != "error" or last.kind not in RETRY_KINDS or not last.finished_at:
                continue
            if last.finished_at.astimezone() > now() - RETRY_AFTER:
                continue
            fails = len(list(s.exec(select(Job).where(Job.episode_id == ep.id, Job.kind == last.kind,
                                                      Job.status == "error"))))
            if fails < RETRY_MAX[last.kind]:
                log.info("chạy lại %s cho tập %s (lần lỗi %s)", last.kind, ep.id, fails)
                jobs.enqueue(last.kind, ep.id)


def approve_waiting() -> None:
    """Tập đang chờ duyệt (vd. viết xong khi tự duyệt còn tắt hoặc app cũ) được đưa qua cửa tự duyệt.
    Tập đã bị giữ lại vì trượt kiểm tra (có ghi lỗi) thì để bạn duyệt tay."""
    if not config.get("review.auto", False):
        return
    with session() as s:
        waiting = [(e.id, e.status) for e in s.exec(select(Episode).where(
            Episode.status.in_(["duyet_kich_ban", "duyet_video"]), Episode.error == ""))]
    for eid, status in waiting:
        if jobs.latest_for(eid) and jobs.latest_for(eid).status in ("queued", "running"):
            continue
        (_auto_script if status == "duyet_kich_ban" else _auto_video)(eid)


def start_auto_retry(every: int = 300) -> None:
    def loop():
        while True:
            try:
                approve_waiting()
                retry_failed()
            except Exception as e:  # noqa: BLE001
                log.warning("Tự duyệt / chạy lại lỗi: %s", e)
            time.sleep(every)
    threading.Thread(target=loop, name="review-retry", daemon=True).start()
