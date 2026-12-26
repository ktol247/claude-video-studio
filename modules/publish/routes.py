import unicodedata
from urllib.parse import quote

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlmodel import select

from core import jobs, registry
from core.db import session
from core.models import Idea, Post
from modules.publish import service
from web.ui import page

router = APIRouter()


def _back(msg: str, to: str = "/posts", flt: str = "") -> RedirectResponse:
    """flt: chuỗi truy vấn của bộ lọc đang xem (vd. 'f=da_dang&pl=-&g=1'), để quay lại đúng chỗ."""
    sep = "&" if "?" in to else "?"
    if flt and "=" not in flt:          # kiểu cũ: chỉ có mã trạng thái
        flt = f"f={flt}"
    return RedirectResponse(f"{to}{sep}msg={quote(msg)}" + (f"&{flt}" if flt else ""), status_code=303)


def _plain(text: str) -> str:
    """Chữ thường, bỏ dấu tiếng Việt: tìm "ong nuoc" vẫn ra "ống nước"."""
    text = unicodedata.normalize("NFD", (text or "").lower().replace("đ", "d"))
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


@router.get("/posts")
def index(request: Request, msg: str = "", f: str = "", pl: str = "", g: str = "", s: str = "", o: str = "", d: str = ""):
    synced = service.auto_sync()          # trang luôn khớp kênh: đã xóa / đã đăng / đã hẹn giờ theo YouTube
    if synced and not msg:
        msg = synced
    rows, counts, lists = service.library(f, pl, group=g != "0", order=o if o in dict(service.SORTS) else "", desc=d == "1")   # mặc định gom theo playlist rồi theo tập
    search = s.strip()
    if search:                                 # tìm theo tiêu đề bài đăng, tên tập hoặc mã tập / mã video
        words = _plain(search).split()
        def hay(r):
            p = r.get("post")
            return _plain(" ".join(filter(None, [p.title if p else "", r["ep"].title, f"#{r['ep'].id}", p.video_id if p else ""])))
        rows = [r for r in rows if all(w in hay(r) for w in words)]
    yt = registry.providers("publish").get("youtube")
    yt_ok, yt_why = yt.available() if yt else (False, "chưa có")
    with session() as s:
        groups = sorted({i.group for i in s.exec(select(Idea)) if i.group})
    q = "&".join(f"{k}={quote(v)}" for k, v in (("f", f), ("pl", pl), ("g", g), ("s", search), ("o", o), ("d", d)) if v)
    return page(request, "publish/index.html", nav="posts", rows=rows, counts=counts, filters=service.FILTERS,
                f=q, flt=f, pl=pl, g=g, s=search, o=o, d=d, sorts=service.SORTS, lists=lists, groups=groups, msg=msg, playlists=service.playlists(),
                upcoming=service.schedule_overview(), last_sync=service.last_sync(), related=service.related_todo(), yt_ok=yt_ok, yt_why=yt_why, slot=service.next_slot())


@router.get("/posts/dang-tay")
def by_hand(request: Request):
    """Bản làm lại của các video đang công khai: bài viết sẵn để bạn tự đăng."""
    return page(request, "publish/by_hand.html", nav="posts", **service.manual_list())


@router.post("/posts/ep/{eid}")
def act(eid: int, action: str = Form(...), f: str = Form(""),
        title: str | None = Form(None), description: str | None = Form(None), tags: str | None = Form(None),
        publish_at: str | None = Form(None), privacy: str | None = Form(None), playlist_id: str | None = Form(None),
        video_asset_id: str | None = Form(None)):
    """Mọi nút trên một dòng của danh sách."""
    try:
        if action == "redraft":
            service.redraft(eid)
            return _back("Claude đang soạn lại tiêu đề, mô tả (tải lại trang sau ít phút)", flt=f)
        pid = service.ensure_post(eid)
        if action == "next_slot":
            at = service.next_slot(exclude_post=pid)
            if at is None:
                return _back("Chưa đặt lịch đăng: vào Cài đặt → Tự động đăng bài", flt=f)
            publish_at = at.strftime("%Y-%m-%dT%H:%M")
        service.update(pid, title=title, description=description, tags=tags, publish_at=publish_at,
                       privacy=privacy, playlist_id=playlist_id, video_asset_id=video_asset_id)
        if action == "now":
            service.start_upload(pid, now_=True)
            return _back("Đang tải lên YouTube", flt=f)
        if action == "schedule":
            service.start_upload(pid)
            return _back("Đang tải lên và hẹn giờ trên YouTube", flt=f)
        if action == "export":
            return _back(f"Đã xuất gói đăng vào {service.export(pid)}", flt=f)
        if action == "next_slot":
            return _back(f"Đã chọn khung giờ trống {publish_at.replace('T', ' ')}: bấm Hẹn giờ để tải lên", flt=f)
    except RuntimeError as e:
        return _back(str(e), flt=f)
    return _back("Đã lưu", flt=f)


@router.post("/posts/{pid}/reschedule")
def reschedule(pid: int, action: str = Form("change"), publish_at: str = Form(""), f: str = Form("")):
    try:
        return _back(service.reschedule(pid, publish_at, now_=action == "now"), flt=f)
    except RuntimeError as e:
        return _back(str(e), flt=f)


@router.post("/posts/{pid}/postpone")
def postpone(pid: int, choice: str = Form(...), f: str = Form("")):
    try:
        return _back(service.postpone(pid, choice), flt=f)
    except RuntimeError as e:
        return _back(str(e), flt=f)


@router.post("/posts/{pid}/resume")
def resume(pid: int, f: str = Form("")):
    try:
        return _back(service.resume(pid), flt=f)
    except RuntimeError as e:
        return _back(str(e), flt=f)


@router.post("/posts/ep/{eid}/postpone")
def postpone_draft(eid: int, choice: str = Form(...), f: str = Form("")):
    """Tạm hoãn một tập chưa tải lên (dòng nháp có thể chưa có bài đăng: tạo trước)."""
    try:
        return _back(service.postpone(service.ensure_post(eid), choice), flt=f)
    except RuntimeError as e:
        return _back(str(e), flt=f)


@router.post("/posts/{pid}/thumbnail")
def thumbnail(pid: int, f: str = Form("")):
    try:
        return _back(service.retry_thumbnail(pid), flt=f)
    except RuntimeError as e:
        return _back(f"Đặt ảnh bìa: {e}", flt=f)


@router.post("/posts/{pid}/posted")
def posted(pid: int, url: str = Form(...), f: str = Form("")):
    service.mark_posted(pid, url)
    return _back("Đã đánh dấu đã đăng", flt=f)


@router.post("/posts/{pid}/related-done")
def related_done(pid: int, video_id: str = Form(...), f: str = Form("")):
    service.mark_related(pid, video_id)
    return _back("Đã ghi nhận Related video", flt=f)


@router.post("/posts/{pid}/playlist")
def set_playlist(pid: int, playlist_id: str = Form(""), f: str = Form("")):
    try:
        return _back(service.set_playlist(pid, playlist_id), flt=f)
    except Exception as e:  # noqa: BLE001  (lỗi mạng, hết hạn mức…: báo bằng chữ, không ra trang lỗi)
        return _back(f"Chưa đổi được playlist: {e}", flt=f)


@router.post("/posts/new-playlist")
def new_playlist(title: str = Form(""), description: str = Form(""), group: str = Form(""), f: str = Form("")):
    try:
        service.create_playlist(title, description, group)
    except RuntimeError as e:
        return _back(f"Tạo playlist: {e}", flt=f)
    return _back(f"Đã tạo playlist “{title.strip()}”" + (f", bài sau của nhóm “{group}” tự vào playlist này" if group else ""), flt=f)


@router.post("/posts/group-playlist")
def group_playlist(group: str = Form(...), playlist_id: str = Form(""), f: str = Form("")):
    try:
        return _back(service.group_to_playlist(group, playlist_id), flt=f)
    except RuntimeError as e:
        return _back(f"Playlist: {e}", flt=f)


@router.post("/posts/sync")
def sync(f: str = Form("")):
    try:
        return _back(service.auto_sync(0) or "Đang đồng bộ, tải lại trang sau ít giây", flt=f)
    except Exception as e:  # noqa: BLE001
        return _back(f"Đồng bộ lỗi: {e}", flt=f)


@router.get("/posts/{pid}/progress", response_class=HTMLResponse)
def progress(pid: int):
    """Ô tiến độ tải lên (htmx hỏi mỗi 3 giây); xong thì tải lại trang."""
    with session() as s:
        p = s.get(Post, pid)
    if p is None or p.status != "dang_tai":
        return HTMLResponse("", headers={"HX-Trigger": "reloadView"})
    job = jobs.latest_for(p.episode_id)
    pct = job.progress if job and job.kind == "post_upload" else 0
    text = job.message if job and job.kind == "post_upload" else "Đang chờ tới lượt"
    return HTMLResponse(f'<progress value="{pct}" max="100"></progress><small>{pct}% · {text}</small>')


# ---- kết nối YouTube ----
@router.post("/youtube/secret")
async def youtube_secret(request: Request):
    """Nhận file OAuth client (JSON tải từ Google Cloud) qua nút chọn file, khỏi đổi tên và chép tay cạnh app.py."""
    import json

    from modules.publish.providers.youtube import _secret_path

    form = await request.form()
    f = form.get("file")
    try:
        data = json.loads((await f.read()).decode("utf-8"))
        kind = next(k for k in ("installed", "web") if k in data)
        if not data[kind].get("client_id"):
            raise ValueError
    except Exception:  # noqa: BLE001
        return _back("File không đúng: cần file JSON của OAuth client loại Desktop app tải từ Google Cloud", "/settings")
    if kind == "web":
        return _back("Đây là OAuth client loại Web application. Tạo lại loại Desktop app rồi tải file mới", "/settings")
    _secret_path().write_text(json.dumps(data), encoding="utf-8")
    return RedirectResponse("/youtube/auth", status_code=303)     # đi thẳng sang đăng nhập Google


@router.get("/youtube/auth")
def youtube_auth():
    yt = registry.providers("publish").get("youtube")
    try:
        return RedirectResponse(yt.auth_url(), status_code=303)
    except Exception as e:  # noqa: BLE001
        return _back(f"Không mở được đăng nhập Google: {e}", "/settings")


@router.get("/youtube/callback")
def youtube_callback(request: Request, state: str = "", error: str = ""):
    if error:
        return _back(f"Chưa kết nối YouTube: {error}", "/settings")
    try:
        yt = registry.providers("publish")["youtube"]
        yt.finish_auth(state, str(request.url))
        ch = yt.channel()
    except Exception as e:  # noqa: BLE001
        return _back(f"Kết nối YouTube lỗi: {e}", "/settings")
    from core import config
    from core.db import write_setting
    if config.get("providers.publish") != "youtube":      # đã kết nối thì đăng thẳng lên kênh thay cho gói đăng tay
        write_setting("providers.publish", "youtube")
    return _back(f"Đã kết nối kênh {ch.get('title', '')}", "/settings")


@router.post("/youtube/disconnect")
def youtube_disconnect():
    registry.providers("publish")["youtube"].disconnect()
    return _back("Đã ngắt kết nối YouTube", "/settings")
