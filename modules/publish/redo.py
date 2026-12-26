"""Làm lại một tập đã đăng hoặc đã hẹn giờ: viết lại kịch bản, đọc, dựng.

- Việc 'redo' sao lưu thư mục tập (kịch bản, giọng, video cũ) vào episodes/<tập>/_cu/<thời điểm>/ rồi xếp việc viết kịch bản.
- Việc 'redo_look' cũng vậy nhưng chỉ dựng lại hình (đổi kiểu hình), không viết lại kịch bản.
- Bài cũ được ghi trong Episode.choices["redo"]["old"]. Bài mới lấy lại giờ hẹn cũ nếu còn kịp, không thì khung trống kế tiếp.
- Bản cũ đang hẹn giờ: gỡ lịch (về Riêng tư) ngay trước khi tải bản mới, để không lên sóng cả hai.
- Bản cũ đang công khai: app KHÔNG gỡ và KHÔNG tự đăng bản mới (người dùng yêu cầu 26/12/2026). Bản mới và bài viết sẵn
  nằm trong dang-tay/ và ở trang /posts/dang-tay để bạn chỉnh rồi tự đăng. Không bao giờ xóa video trên kênh.
"""
import json
import logging
import shutil
from datetime import datetime, timedelta

from sqlmodel import select

from core import config, jobs
from core.db import session
from core.models import Asset, Episode, Idea, Post, now

log = logging.getLogger("redo")
NOTE_OLD = "Tạm hoãn: đã có bản làm lại thay thế"
KEEP = ("script.json", "script.raw.txt", "timings.json", "words.json", "voice.wav")


def info(ep: Episode | None) -> dict:
    return (ep.choices.get("redo") or {}) if ep else {}


def is_old(post: Post) -> bool:
    """Bài này là bản cũ đang (hoặc đã) được thay bằng bản làm lại."""
    with session() as s:
        return post.id in info(s.get(Episode, post.episode_id)).get("old", [])


def redoing() -> set[int]:
    """Các tập đang có bản làm lại: được phép tải bản mới dù bản cũ còn trên kênh."""
    with session() as s:
        return {e.id for e in s.exec(select(Episode).where(Episode.choices_json.contains('"redo"')))}


def manual(episode_id: int) -> bool:
    """Tập làm lại có bản cũ đang công khai: bạn tự đăng bản mới, app không tải lên và không gỡ bản cũ."""
    with session() as s:
        old = info(s.get(Episode, episode_id)).get("old", [])
        return bool(old) and s.exec(select(Post.id).where(Post.id.in_(old), Post.status == "da_dang")).first() is not None


def _save_info(episode_id: int, data: dict) -> None:
    with session() as s:
        ep = s.get(Episode, episode_id)
        ch = ep.choices
        ch["redo"] = data
        ep.choices_json = json.dumps(ch, ensure_ascii=False)
        s.add(ep)
        s.commit()


def _backup(ep: Episode) -> str:
    folder = config.EPISODES / ep.dir
    dest = folder / "_cu" / datetime.now().strftime("%Y%m%d-%H%M%S")
    dest.mkdir(parents=True)
    for name in KEEP:
        if (folder / name).exists():
            shutil.copy2(folder / name, dest / name)
    if (folder / "renders").exists():
        shutil.copytree(folder / "renders", dest / "renders", ignore=shutil.ignore_patterns("page", "page-ve", "picture.mp4", "mix.wav"))
    moved = dest.relative_to(config.EPISODES).as_posix()
    with session() as s:      # bản dựng cũ trỏ vào bản sao lưu: bản mới ghi đè renders/ không làm mất nó
        for a in s.exec(select(Asset).where(Asset.episode_id == ep.id)):
            tail = a.path.removeprefix(f"{ep.dir}/")
            if not tail.startswith("_cu/") and (dest / tail).exists():
                a.path = f"{moved}/{tail}"
                s.add(a)
        s.commit()
    return moved


@jobs.handler("redo_look")
def start_look(job_id, episode_id, progress):
    """Chỉ đổi kiểu hình: giữ kịch bản, giọng đọc, hình đã vẽ; dựng lại rồi thay bản trên kênh."""
    start(job_id, episode_id, progress, step="render")


@jobs.handler("redo")
def start(job_id, episode_id, progress, step="script"):
    with session() as s:
        ep = s.get(Episode, episode_id)
        posts = list(s.exec(select(Post).where(Post.episode_id == episode_id, Post.video_id != "",
                                               Post.status.in_(["da_dang", "da_hen_gio", "tam_hoan"]))))
    if not posts:
        raise RuntimeError("Tập chưa có video trên kênh: dùng Viết lại / Dựng lại, không cần làm lại")
    slot = next((p.publish_at for p in posts if p.status == "da_hen_gio" and p.publish_at), None)
    progress(20, "Sao lưu bản cũ")
    backup = _backup(ep)
    _save_info(episode_id, {"old": [p.id for p in posts], "slot": slot.astimezone().isoformat() if slot else None,
                            "backup": backup, "at": now().isoformat()})
    jobs.enqueue(step, episode_id)
    progress(100, "Đã sao lưu, đang " + ("viết lại kịch bản" if step == "script" else "dựng lại hình"))


def slot_for(ep: Episode) -> datetime | None:
    """Giờ hẹn cũ của tập, nếu còn đủ thời gian để tải lên."""
    raw = info(ep).get("slot")
    at = datetime.fromisoformat(raw).astimezone() if raw else None
    lead = timedelta(minutes=int(config.get("publish.lead_minutes", 60)))
    return at if at and at > now() + lead else None


def following_idea(ep: Episode) -> str:
    """Tập liền sau trong cùng nhóm, nếu chưa lên sóng: chủ đề được phép hẹn ở cảnh cuối (khi nối tiếp trực tiếp)."""
    with session() as s:
        idea = s.get(Idea, ep.idea_id)
        row = s.exec(select(Episode, Idea).where(Episode.idea_id == Idea.id, Idea.group == idea.group, Episode.id > ep.id)
                     .order_by(Episode.id)).first()
        if not row:
            return ""
        nxt, nidea = row
        waiting = s.exec(select(Post).where(Post.episode_id == nxt.id, Post.status == "da_hen_gio")).first()
        return nidea.title if waiting else ""


def _hide(yt, post_id: int) -> None:
    with session() as s:
        p = s.get(Post, post_id)
    yt.update_schedule(p.video_id, None, "private")
    with session() as s:
        row = s.get(Post, post_id)
        row.status, row.publish_at = "tam_hoan", None
        row.notes = "\n".join([n for n in (row.notes or "").splitlines() if n and n != NOTE_OLD] + [NOTE_OLD])
        s.add(row)
        s.commit()
    if p.playlist_id:
        try:
            item = yt.playlist_videos(p.playlist_id).get(p.video_id)
            if item:
                yt.remove_from_playlist(item)
        except Exception as e:  # noqa: BLE001  (đã ẩn rồi; còn trong playlist thì người xem cũng không thấy)
            log.warning("Chưa gỡ được video cũ %s khỏi playlist: %s", p.video_id, e)


def before_upload(yt, ep: Episode) -> None:
    """Gỡ lịch bản cũ đang hẹn giờ, ngay trước khi tải bản mới."""
    for pid in info(ep).get("old", []):
        with session() as s:
            p = s.get(Post, pid)
        if p and p.status == "da_hen_gio" and p.video_id:
            _hide(yt, pid)
