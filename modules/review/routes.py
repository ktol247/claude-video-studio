from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse

from core import config, registry
from modules.publish import service as publish_service
from modules.render import service as render_service
from modules.review import service
from modules.script import service as script_service
from web.ui import page

router = APIRouter()


def back(eid: int, msg: str = ""):
    return RedirectResponse(f"/episodes/{eid}" + (f"?msg={msg}" if msg else ""), status_code=303)


STAGES = {"script": ("cho", "viet_kich_ban", "duyet_kich_ban"), "render": ("doc_giong", "dung_video"),
          "review": ("duyet_video", "soan_bai"), "error": ("loi",)}


def _rows(stage: str):
    rows = service.episodes()
    return [r for r in rows if r["ep"].status in STAGES[stage]] if stage in STAGES else rows


@router.get("/episodes")
def index(request: Request, stage: str = ""):
    return page(request, "review/index.html", nav="episodes", rows=_rows(stage), stage=stage)


@router.get("/episodes/rows")
def rows(request: Request, stage: str = ""):
    return page(request, "review/_rows.html", rows=_rows(stage))


@router.get("/episodes/{eid}")
def detail(request: Request, eid: int, msg: str = ""):
    ep = service.get(eid)
    video = render_service.latest(eid, "video")
    return page(
        request, "review/detail.html", nav="episodes", ep=ep, script=ep.script, msg=msg,
        job=service.jobs.latest_for(eid), video=video, videos=render_service.all_videos(eid),
        checks=service.run_checks(eid) if ep.status == "duyet_video" and video else [],
        feedback=service.feedback(eid), render_opts=registry.options("render"),
        current_renderer=registry.for_episode("render", ep).id,
        pack=publish_service.manual_pack_for(eid),
    )


@router.get("/episodes/{eid}/status")
def status(request: Request, eid: int):
    return page(request, "review/_status.html", ep=service.get(eid), job=service.jobs.latest_for(eid))


@router.post("/episodes/{eid}/script")
async def save_script(request: Request, eid: int):
    form = await request.form()
    try:
        script_service.update_from_form(eid, form)
    except ValueError as e:
        return back(eid, f"Chưa lưu: {e}")
    if form.get("approve"):
        if service.approve_script(eid):
            return back(eid, "Đã duyệt kịch bản, đang đọc giọng")
        return back(eid, "Đã lưu; tập không ở bước chờ duyệt kịch bản nên chưa duyệt")
    return back(eid, "Đã lưu kịch bản")


@router.post("/episodes/{eid}/rewrite")
def rewrite(eid: int):
    service.rewrite_script(eid)
    return back(eid, "Đang viết lại kịch bản")


@router.post("/episodes/{eid}/approve-video")
def approve_video(eid: int):
    if not service.approve_video(eid):
        return back(eid, "Chưa duyệt được: tập chưa có video chờ duyệt")
    return RedirectResponse("/posts", status_code=303)


@router.post("/episodes/{eid}/rerender")
def rerender(eid: int, renderer: str = Form(""), revoice: str = Form("")):
    service.rerender(eid, renderer, bool(revoice))
    return back(eid, "Đang dựng lại")


@router.post("/episodes/{eid}/retry")
def retry(eid: int):
    service.retry(eid)
    return back(eid, "Đang chạy lại bước bị lỗi")


@router.post("/episodes/{eid}/cancel")
def cancel(eid: int):
    service.cancel(eid)
    return RedirectResponse("/episodes", status_code=303)


@router.post("/episodes/{eid}/feedback")
def feedback(eid: int, text: str = Form(...), at: str = Form("")):
    try:
        at_sec = float(at) if at.strip() else None
    except ValueError:
        at_sec = None
    service.add_feedback(eid, text, at_sec)
    return back(eid, "Đã ghi góp ý")


@router.post("/feedback/{fid}/toggle")
def toggle(fid: int, eid: int = Form(...)):
    service.resolve_feedback(fid)
    return back(eid)


@router.get("/api/episodes/{eid}")
def api_episode(eid: int):
    """Trạng thái một tập cho Claude đọc khi người dùng hỏi qua chat (kịch bản, tiến độ, video)."""
    from core.models import EP_STATUS

    ep = service.get(eid)
    job = service.jobs.latest_for(eid)
    video = render_service.latest(eid, "video")
    return {"id": ep.id, "title": ep.title, "status": ep.status, "status_text": EP_STATUS.get(ep.status, ep.status),
            "job": {"message": job.message, "progress": job.progress} if job else None,
            "script": ep.script, "video": str(config.EPISODES / video.path) if video else None, "error": ep.error}
