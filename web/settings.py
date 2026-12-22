"""Trang Cài đặt: chọn nhà cung cấp mặc định cho từng module, giọng đọc, tên kênh."""
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from core import config, registry
from core.db import write_setting
from web.ui import page

router = APIRouter()
MODULES = [("script", "Viết kịch bản"), ("voice", "Giọng đọc"), ("render", "Công cụ dựng video"), ("publish", "Đăng bài")]


@router.get("/settings")
def index(request: Request, msg: str = ""):
    voice_lists = {pid: p.voices() for pid, p in registry.providers("voice").items()}
    return page(
        request, "settings.html", nav="settings", msg=msg,
        modules=[(m, label, registry.options(m), config.get(f"providers.{m}")) for m, label in MODULES],
        voice_lists=voice_lists, voice=config.get("voice.voice"), rate=config.get("voice.rate", "+0%"),
        channel=config.get("channel.name", ""), seconds=config.get("script.seconds", 45),
        youtube=_youtube(), review_auto=config.get("review.auto", False), pub={
            "auto": config.get("publish.auto", False), "slots": ", ".join(config.get("publish.slots") or []),
            "days": config.get("publish.days", [0, 1, 2, 3, 4, 5, 6]), "privacy": config.get("publish.privacy", "public"),
            "sources_comment": config.get("publish.sources_comment", True)},
    )


def _youtube() -> dict:
    yt = registry.providers("publish").get("youtube")
    if yt is None:
        return {"ok": False, "why": "chưa có nhà cung cấp youtube", "has_secret": False}
    from modules.publish.providers.youtube import _secret_path

    ok, why = yt.available()
    return {"ok": ok, "why": why, "has_secret": _secret_path().exists(), "channel": yt.channel() if ok else {}}


@router.post("/settings")
async def save(request: Request):
    form = await request.form()
    for m, _ in MODULES:
        if form.get(m):
            write_setting(f"providers.{m}", form[m])
    for key in ("voice.voice", "voice.rate", "channel.name"):
        if key in form:
            write_setting(key, str(form[key]).strip())
    if form.get("publish.form"):
        write_setting("publish.auto", bool(form.get("publish.auto")))
        write_setting("review.auto", bool(form.get("review.auto")))
        write_setting("publish.sources_comment", bool(form.get("publish.sources_comment")))
        slots = []
        for x in str(form.get("publish.slots", "")).replace(";", ",").split(","):
            x = x.strip()
            if x:
                h, _, m = x.partition(":")
                if not (h.isdigit() and (m or "0").isdigit() and int(h) < 24 and int(m or 0) < 60):
                    return RedirectResponse(f"/settings?msg=Giờ đăng không hợp lệ: {x} (dạng 19:00)", status_code=303)
                slots.append(f"{int(h):02d}:{int(m or 0):02d}")
        write_setting("publish.slots", sorted(set(slots)))
        write_setting("publish.days", [int(d) for d in form.getlist("publish.days")])
        if form.get("publish.privacy") in ("public", "unlisted", "private"):
            write_setting("publish.privacy", form["publish.privacy"])
    if form.get("script.seconds"):
        write_setting("script.seconds", int(form["script.seconds"]))
    return RedirectResponse("/settings?msg=Đã lưu", status_code=303)
