"""Sổ việc dở: VIEC-DO.md ở gốc dự án. App đọc file này mỗi lần khởi động, làm nốt mục chưa đánh dấu, xong thì tự đánh dấu [x].

App hiểu hai loại mục (phần sau dấu ":" chỉ để người đọc):
    - [ ] làm lại tập 39: …      chưa có bản mới → xếp việc, hoặc chạy tiếp từ bước đang dở
    - [ ] đăng tập 39: …         bản mới đã dựng → tải lên thay bản cũ; CHỈ khi "Tự đăng" đang bật
[-] = bỏ qua, app không đụng tới. Mọi dòng khác là ghi chú cho người và cho Claude, app giữ nguyên.
"""
import logging
import re
import threading
import time

from sqlmodel import select

from core import config, jobs
from core.db import session
from core.models import Asset, Episode, Job, Post
from modules.publish import redo

log = logging.getLogger("todo")
FILE = config.ROOT / "VIEC-DO.md"
ITEM = re.compile(r"^- \[([ xX-])\] (làm lại|đăng) tập (\d+)\b(.*)$")
NEXT = {"redo_look": "render", "redo": "script", "script": "voice", "voice": "render", "draw": "render", "render": "post_draft"}
HEAD = """# Việc dở

App đọc file này mỗi lần khởi động và làm nốt mục `[ ]` ở phần đầu; xong tự đánh `[x]`. Muốn bỏ một mục: đổi thành `[-]`.
Mục "đăng" chỉ chạy khi "Tự đăng" trong Cài đặt đang bật.

## App tự làm

## Người hoặc Claude làm
"""
_lock = threading.Lock()


def _title(eid: int) -> str:
    with session() as s:
        ep = s.get(Episode, eid)
        return ep.title if ep else "?"


def _active(eid: int) -> bool:
    with session() as s:
        return s.exec(select(Job).where(Job.episode_id == eid, Job.status.in_(["queued", "running"]))).first() is not None


def _remade(eid: int) -> bool:
    """Bản làm lại đã dựng xong và qua duyệt (video cũ nằm trong _cu/ nên không tính)."""
    with session() as s:
        ep = s.get(Episode, eid)
        videos = s.exec(select(Asset.path).where(Asset.episode_id == eid, Asset.kind == "video")).all()
    return bool(redo.info(ep) and any("/_cu/" not in p for p in videos)
                and ep.status in ("soan_bai", "san_sang_dang", "da_hen_gio", "da_dang"))


def _new_post(eid: int) -> Post | None:
    with session() as s:
        old = redo.info(s.get(Episode, eid)).get("old", [])
        rows = s.exec(select(Post).where(Post.episode_id == eid).order_by(Post.id.desc())).all()
    return next((p for p in rows if p.id not in old and p.status != "da_xoa"), None)


def _resume_redo(eid: int) -> str:
    """Tập làm lại không còn việc nào trong hàng đợi (app tắt giữa chừng, lỗi quá số lần…): chạy tiếp từ bước dở."""
    with session() as s:
        ep = s.get(Episode, eid)
        last = s.exec(select(Job).where(Job.episode_id == eid).order_by(Job.id.desc())).first()
    if ep is None:
        return ""
    if not redo.info(ep) or last is None:
        kind = "redo"
    elif last.status == "done":
        if ep.status in ("duyet_kich_ban", "duyet_video"):
            return ""                       # đang chờ duyệt: cửa duyệt tự lo hoặc chờ bạn
        kind = NEXT.get(last.kind, "script")
    else:
        kind = last.kind if last.kind in ("redo", "redo_look", "draw", *NEXT.values()) else "script"
    jobs.enqueue(kind, eid)
    return kind


def _drop_queued(eid: int) -> None:
    """Mục [-]: gỡ việc làm lại còn đang chờ (việc đã bắt đầu thì để chạy nốt)."""
    with session() as s:
        for j in s.exec(select(Job).where(Job.episode_id == eid, Job.kind == "redo", Job.status == "queued")):
            j.status, j.message = "tam_dung", "Bỏ qua trong VIEC-DO.md"
            s.add(j)
        s.commit()


def _post(eid: int, fresh_start: bool) -> None:
    from modules.publish import service as svc

    p = _new_post(eid)
    if p is None:
        if not _active(eid):
            jobs.enqueue("post_draft", eid)
        return
    if p.status == "nhap" or (p.status == "loi" and fresh_start):
        log.info("Việc dở: đăng tập %s. %s", eid, svc.auto_upload(p.id))


def sync(resume: bool = False) -> int:
    """Cập nhật sổ theo tình trạng thật; resume=True (lúc app khởi động): xếp lại việc đang dở. Trả về số mục app còn phải làm."""
    with _lock:
        before = FILE.read_text(encoding="utf-8") if FILE.exists() else ""
        lines = (before or HEAD).splitlines()
        have = {(m[2], int(m[3])) for m in map(ITEM.match, lines) if m}
        # tập đang (hoặc sắp) làm lại mà sổ chưa có thì ghi thêm
        with session() as s:
            queued = [j.episode_id for j in s.exec(select(Job).where(Job.kind == "redo", Job.status.in_(["queued", "running"])).order_by(Job.id))]
        add = [e for e in dict.fromkeys(sorted(redo.redoing()) + queued) if ("làm lại", e) not in have]
        if add:
            at = next((i for i, ln in enumerate(lines) if ln.startswith("## Người")), len(lines))
            while at and not lines[at - 1].strip():
                at -= 1
            lines[at:at] = [f"- [ ] làm lại tập {e}: {_title(e)}" for e in add] + ([""] if at < len(lines) and lines[at].strip() else [])
        out, left = [], 0
        for ln in lines:
            m = ITEM.match(ln)
            if not m or m[1] == "-":
                if m and m[2] == "làm lại":
                    _drop_queued(int(m[3]))
                out.append(ln)
                continue
            kind, eid, done = m[2], int(m[3]), m[1] in "xX"
            try:
                if kind == "làm lại" and not done:
                    done = _remade(eid)
                    if not done and resume and not _active(eid) and (k := _resume_redo(eid)):
                        log.info("Việc dở: làm lại tập %s, chạy tiếp từ bước %s", eid, k)
                elif kind == "đăng" and not done:
                    p = _new_post(eid)
                    done = bool(p and p.video_id)
                    from modules.publish.service import may_upload
                    if not done and _remade(eid) and may_upload(eid):
                        _post(eid, resume)
            except Exception as e:  # noqa: BLE001  (một mục lỗi không chặn các mục khác, lần sau thử lại)
                log.warning("Việc dở '%s': %s", ln, e)
            left += not done
            out.append(f"- [{'x' if done else ' '}] {kind} tập {eid}{m[4]}")
            if kind == "làm lại" and done and ("đăng", eid) not in have and not redo.manual(eid):   # bản bạn tự đăng: xem /posts/dang-tay
                have.add(("đăng", eid))
                posted = (p := _new_post(eid)) is not None and bool(p.video_id)
                out.append(f"- [{'x' if posted else ' '}] đăng tập {eid}: {p.title if p else _title(eid)}")
                left += not posted
        text = "\n".join(out).rstrip() + "\n"
        if text != before:
            if FILE.exists() and FILE.read_text(encoding="utf-8") != before:
                return left                 # bạn vừa sửa file: để lần sau, không ghi đè
            tmp = FILE.with_suffix(".tmp")
            tmp.write_text(text, encoding="utf-8", newline="\n")
            tmp.replace(FILE)
        return left


def start(every: int = 60) -> None:
    def loop():
        first = True
        while True:
            try:
                n = sync(resume=first)
                if first:
                    log.info("Đã đọc %s: còn %s việc dở", FILE.name, n)
                first = False
            except Exception as e:  # noqa: BLE001
                log.warning("Đọc sổ việc dở lỗi: %s", e)
            time.sleep(every)
    threading.Thread(target=loop, name="todo", daemon=True).start()
