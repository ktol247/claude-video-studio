"""Màn hình tổng: chia xưởng thành các khu (ý tưởng, kịch bản, giọng & dựng, duyệt video, đăng bài, kênh, cài đặt).

Bấm vào một khu → mở trang của khu đó trong hộp thoại (htmx), không chuyển trang.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse
from sqlmodel import select

from core import config, jobs, registry
from core.db import session
from core.models import Episode, Idea, Post
from web.ui import page

router = APIRouter()


def _eps(statuses) -> list[dict]:
    with session() as s:
        eps = list(s.exec(select(Episode).where(Episode.status.in_(statuses)).order_by(Episode.updated_at.desc())))
    return [{"ep": e, "job": jobs.latest_for(e.id)} for e in eps]


def zones() -> dict:
    from modules.publish import service as publish

    with session() as s:
        ideas = list(s.exec(select(Idea)))
        posts = list(s.exec(select(Post)))
    idea_counts = {k: sum(1 for i in ideas if i.status == k) for k in ("chua_lam", "dang_lam", "da_dang")}
    top_ideas = sorted((i for i in ideas if i.status == "chua_lam"), key=lambda i: -(i.score or 0))[:4]

    script = _eps(("cho", "viet_kich_ban", "duyet_kich_ban"))
    render = _eps(("doc_giong", "dung_video"))
    review = _eps(("duyet_video", "soan_bai"))
    errors = _eps(("loi",))

    rows, pcounts, _lists = publish.library()
    unposted = [r for r in rows if r["key"] in ("chua_dang", "loi")][:4]
    posted = [p for p in posts if p.status == "da_dang"]

    yt = registry.providers("publish").get("youtube")
    yt_ok = bool(yt and yt.available()[0])
    todo = (sum(1 for r in script if r["ep"].status == "duyet_kich_ban") + sum(1 for r in review if r["ep"].status == "duyet_video")
            + pcounts.get("chua_dang", 0) + len(errors))
    return {
        "idea_counts": idea_counts, "top_ideas": top_ideas,
        "script": script, "render": render, "review": review, "errors": errors,
        "pcounts": pcounts, "unposted": unposted, "upcoming": publish.schedule_overview()[:3],
        "views": sum(p.views for p in posted), "posted_count": len(posted),
        "channel": yt.channel() if yt_ok else {}, "yt_ok": yt_ok, "todo": todo,
        "providers": {m: config.get(f"providers.{m}") for m in ("script", "voice", "render")},
        "auto": config.get("publish.auto", False), "slots": config.get("publish.slots") or [],
    }


@router.get("/")
def home(request: Request):
    return page(request, "home.html", nav="home", z=zones(), layout="base.html")


@router.get("/zones")
def zones_partial(request: Request):
    """Phần thân các khu, tự làm mới định kỳ và sau khi đóng hộp thoại."""
    return page(request, "_zones.html", z=zones())


# Kéo thả trên trang tổng: (khu nguồn, khu đích) → việc tương ứng. Chỉ món đã xong bước hiện tại mới kéo được.
MOVES = {
    ("ideas", "script"): "Tạo video: Claude bắt đầu viết kịch bản",
    ("script", "render"): "Duyệt kịch bản: máy bắt đầu đọc giọng và dựng",
    ("review", "publish"): "Duyệt video: Claude soạn tiêu đề, mô tả",
    ("publish", "channel"): "Hẹn giờ đăng vào khung trống kế tiếp",
}


@router.post("/zones/move")
def move(kind: str = Form(...), to: str = Form(...), id: int = Form(...)):
    from modules.ideas import service as ideas
    from modules.publish import service as publish
    from modules.review import service as review

    if (kind, to) not in MOVES:
        return JSONResponse({"ok": False, "msg": "Không chuyển sang khu này được"}, status_code=400)
    with session() as s:
        exists = s.get(Idea if kind == "ideas" else Episode, id) is not None
    if not exists:
        return JSONResponse({"ok": False, "msg": "Không tìm thấy món này (trang đã cũ?)"}, status_code=404)
    try:
        if kind == "ideas":
            with session() as s:
                fresh = s.get(Idea, id).status == "chua_lam"     # trang cũ: ý tưởng đã thành video rồi thì thôi
            ok = fresh and bool(ideas.create_episodes([id], {}))
        elif kind == "script":
            ok = review.approve_script(id)
        elif kind == "review":
            ok = review.approve_video(id)
        else:
            pid = publish.ensure_post(id)
            with session() as s:
                post = s.get(Post, pid)
            at = publish._aware(post.publish_at) if post.publish_at else None     # giữ giờ hẹn đã soạn (theo chuỗi tập)
            if at is None or at <= datetime.now(timezone.utc):
                at = publish.next_slot(exclude_post=pid, after=publish._chain_after(id))
            if at is None:
                return JSONResponse({"ok": False, "msg": "Chưa đặt lịch đăng: vào Cài đặt → Tự động đăng bài"}, status_code=400)
            publish.update(pid, publish_at=at.astimezone().strftime("%Y-%m-%dT%H:%M"))
            publish.start_upload(pid)
            return {"ok": True, "msg": f"Đang tải lên, hẹn đăng {at.astimezone().strftime('%H:%M %d/%m')}"}
    except RuntimeError as e:
        return JSONResponse({"ok": False, "msg": str(e)}, status_code=400)
    if not ok:
        return JSONResponse({"ok": False, "msg": "Tập chưa xong bước hiện tại"}, status_code=400)
    return {"ok": True, "msg": MOVES[(kind, to)].split(":")[0]}
