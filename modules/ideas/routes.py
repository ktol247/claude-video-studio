from fastapi import APIRouter, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse

from core import registry
from core.db import session
from core.models import Idea
from sqlmodel import select
from modules.ideas import service
from web.ui import page

router = APIRouter()


@router.get("/ideas")
def index(request: Request, status: str = "", group: str = "", q: str = "", msg: str = ""):
    return page(
        request, "ideas/index.html", nav="ideas",
        rows=service.listing(status, group, q), counts=service.counts(),
        status=status, group=group, q=q, msg=msg,
        script_opts=registry.options("script"), voice_opts=registry.options("voice"),
        render_opts=registry.options("render"),
    )


@router.post("/ideas")
def add(lines: str = Form(...), group: str = Form("")):
    n = service.add(lines, group)
    return RedirectResponse(f"/ideas?msg=Đã thêm {n} ý tưởng", status_code=303)


@router.post("/ideas/{idea_id}/delete")
def delete(idea_id: int):
    service.delete(idea_id)
    return RedirectResponse("/ideas", status_code=303)


@router.post("/ideas/create-videos")
async def create_videos(request: Request):
    form = await request.form()
    ids = [int(x) for x in form.getlist("idea")]
    if not ids:
        return RedirectResponse("/ideas?msg=Chưa tích ý tưởng nào", status_code=303)
    choices = {m: form.get(m, "") for m in ("script", "voice", "render")}
    service.create_episodes(ids, choices)
    return RedirectResponse("/episodes", status_code=303)


@router.post("/api/videos")
def api_create_video(topic: str = Form(...), group: str = Form("")):
    """Tạo video từ một câu chủ đề (Claude gọi khi người dùng chat "tạo video về …"): thêm ý tưởng rồi bắt đầu viết kịch bản."""
    topic = topic.strip()
    if not topic:
        return JSONResponse({"ok": False, "msg": "Chưa có chủ đề"}, status_code=400)
    service.add(topic, group)
    with session() as s:
        idea = s.exec(select(Idea).where(Idea.title == topic)).first()
    if idea.status != "chua_lam":
        return JSONResponse({"ok": False, "msg": "Chủ đề này đã có video", "idea_id": idea.id}, status_code=409)
    eid = service.create_episodes([idea.id], {})[0]
    return {"ok": True, "idea_id": idea.id, "episode_id": eid, "msg": "Claude đang viết kịch bản"}
