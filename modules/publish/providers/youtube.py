"""Nền tảng cấp 1: đăng thẳng lên YouTube qua Data API v3.

Làm được: tải video (công khai / không công khai / riêng tư / hẹn giờ), ảnh bìa, phụ đề tiếng Việt,
thêm vào playlist, đăng bình luận nguồn tham khảo.

Kết nối một lần:
1. console.cloud.google.com → tạo project → bật "YouTube Data API v3".
2. Credentials → OAuth client ID → loại "Desktop app" → tải JSON, đặt tên `client_secret.json` cạnh app.py
   (hoặc đặt đường dẫn vào YOUTUBE_CLIENT_SECRET trong .env).
3. Trong app: Cài đặt → "Kết nối YouTube". Token lưu ở `token_youtube.json` (không commit).

Chưa gửi Google duyệt (audit) dự án API thì YouTube khóa mọi video tải qua API ở chế độ riêng tư.
"""
import json
import logging
import os
import re
from datetime import datetime, timezone
from functools import lru_cache

from core import config

log = logging.getLogger("youtube")

SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]
TOKEN = config.ROOT / "token_youtube.json"
REDIRECT = "http://127.0.0.1:8000/youtube/callback"
CATEGORY_EDUCATION = "27"


def _secret_path():
    return config.ROOT / (config.env("YOUTUBE_CLIENT_SECRET") or "client_secret.json")


def _libs_ok() -> bool:
    try:
        import google_auth_oauthlib  # noqa: F401
        import googleapiclient  # noqa: F401
    except ImportError:
        return False
    return True


def _clean(text: str, limit: int) -> str:
    """YouTube từ chối dấu < > trong tiêu đề, mô tả."""
    return text.replace("<", "‹").replace(">", "›").strip()[:limit]


def _tags(raw: str) -> list[str]:
    """Tối đa 500 ký tự cho cả danh sách thẻ (thẻ có dấu cách tính thêm 2 ký tự ngoặc kép)."""
    out, total = [], 0
    for t in (x.strip().strip("#") for x in raw.split(",")):
        if not t:
            continue
        cost = len(t) + (2 if " " in t else 0) + (1 if out else 0)
        if total + cost > 500:
            break
        out.append(t)
        total += cost
    return out


class YouTube:
    id = "youtube"
    name = "YouTube (tự đăng)"
    note = "Tải thẳng lên kênh qua API: hẹn giờ, phụ đề, playlist, bình luận nguồn"
    auto = True

    _flows: dict = {}

    # ---- kết nối ----
    def available(self):
        if not _libs_ok():
            return False, "chưa cài thư viện (uv sync)"
        if not _secret_path().exists():
            return False, "thiếu client_secret.json"
        if not TOKEN.exists():
            return False, "chưa kết nối (Cài đặt → Kết nối YouTube)"
        return True, ""

    def auth_url(self) -> str:
        from google_auth_oauthlib.flow import Flow

        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")  # chuyển hướng về 127.0.0.1 (http)
        flow = Flow.from_client_secrets_file(str(_secret_path()), scopes=SCOPES, redirect_uri=REDIRECT)
        url, state = flow.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true")
        self._flows[state] = flow
        return url

    def finish_auth(self, state: str, full_url: str) -> None:
        flow = self._flows.pop(state, None)
        if flow is None:
            raise RuntimeError("Phiên đăng nhập đã hết hạn, bấm Kết nối YouTube lại")
        os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
        flow.fetch_token(authorization_response=full_url)
        TOKEN.write_text(flow.credentials.to_json(), encoding="utf-8")
        self.channel.cache_clear()
        self.playlists.cache_clear()

    def disconnect(self) -> None:
        TOKEN.unlink(missing_ok=True)
        self.channel.cache_clear()
        self.playlists.cache_clear()

    def _creds(self):
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        if not TOKEN.exists():
            raise RuntimeError("Chưa kết nối YouTube: vào Cài đặt → Kết nối YouTube")
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
        if not creds.valid:
            if creds.expired and creds.refresh_token:
                creds.refresh(Request())
                TOKEN.write_text(creds.to_json(), encoding="utf-8")
            else:
                raise RuntimeError("Token YouTube hết hạn: vào Cài đặt → Kết nối YouTube lại")
        return creds

    def check_login(self) -> None:
        """Ném RuntimeError nếu đăng nhập YouTube không còn dùng được (token bị thu hồi, hết hạn)."""
        from google.auth.exceptions import RefreshError

        try:
            self._creds()
        except RefreshError as e:
            raise RuntimeError("Đăng nhập YouTube hết hạn: vào Cài đặt → Kết nối YouTube lại") from e

    def _api(self):
        from googleapiclient.discovery import build

        return build("youtube", "v3", credentials=self._creds(), cache_discovery=False)

    @lru_cache(maxsize=1)
    def channel(self) -> dict:
        """Kênh đang kết nối: {'id', 'title', 'url'}; rỗng nếu chưa kết nối hoặc lỗi."""
        try:
            items = self._api().channels().list(part="snippet", mine=True).execute().get("items", [])
        except Exception as e:  # noqa: BLE001
            log.warning("không đọc được kênh: %s", e)
            return {}
        if not items:
            return {}
        c = items[0]
        return {"id": c["id"], "title": c["snippet"]["title"], "url": f"https://www.youtube.com/channel/{c['id']}"}

    @lru_cache(maxsize=1)
    def playlists(self) -> tuple:
        """((id, tên), …) các playlist của kênh, để chọn trong form."""
        try:
            return self.list_playlists()
        except Exception as e:  # noqa: BLE001
            log.warning("không đọc được playlist: %s", e)
            return ()

    def list_playlists(self) -> tuple:
        """Như playlists() nhưng không nhớ đệm và báo lỗi (đồng bộ cần biết đọc hỏng hay kênh thật sự không có)."""
        yt, out, token = self._api(), [], None
        while True:
            res = yt.playlists().list(part="snippet", mine=True, maxResults=50, pageToken=token).execute()
            out += [(p["id"], p["snippet"]["title"]) for p in res.get("items", [])]
            token = res.get("nextPageToken")
            if not token:
                return tuple(out)

    def playlist_videos(self, playlist_id: str) -> dict:
        """{video_id: mã mục trong playlist} (mã mục cần để gỡ video ra khỏi playlist)."""
        from googleapiclient.errors import HttpError

        yt, out, token = self._api(), {}, None
        while True:
            try:
                res = yt.playlistItems().list(part="contentDetails", playlistId=playlist_id, maxResults=50,
                                              pageToken=token).execute()
            except HttpError as e:
                raise RuntimeError(_explain(e)) from e
            for it in res.get("items", []):
                out.setdefault(it["contentDetails"]["videoId"], it["id"])
            token = res.get("nextPageToken")
            if not token:
                return out

    def add_to_playlist(self, playlist_id: str, video_id: str) -> None:
        from googleapiclient.errors import HttpError

        try:
            self._api().playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e

    def remove_from_playlist(self, item_id: str) -> None:
        from googleapiclient.errors import HttpError

        try:
            self._api().playlistItems().delete(id=item_id).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e

    # ---- đăng ----
    def publish(self, post, files: dict, folder, progress=lambda pct, msg="": None, sources_comment: str = "") -> str:
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload

        yt = self._api()
        privacy = post.privacy or "public"
        status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "embeddable": True}
        if post.publish_at and post.publish_at > datetime.now().astimezone():
            # Hẹn giờ: YouTube yêu cầu để riêng tư, tới giờ tự chuyển công khai.
            status["privacyStatus"] = "private"
            status["publishAt"] = post.publish_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        body = {
            "snippet": {
                "title": _clean(post.title, 100),
                "description": _clean(post.description, 5000),
                "tags": _tags(post.tags),
                "categoryId": CATEGORY_EDUCATION,
                "defaultLanguage": "vi",
                "defaultAudioLanguage": "vi",
            },
            "status": status,
        }

        progress(2, "Đang tải video lên YouTube")
        media = MediaFileUpload(str(files["video.mp4"]), mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
        req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
        resp, retries = None, 0
        while resp is None:
            try:
                st, resp = req.next_chunk()
                retries = 0
            except HttpError as e:
                if e.resp.status in (500, 502, 503, 504) and retries < 5:
                    retries += 1
                    continue
                raise RuntimeError(_explain(e)) from e
            if st:
                progress(2 + int(st.progress() * 78), f"Đang tải video lên YouTube {int(st.progress() * 100)}%")
        video_id = resp["id"]
        post.video_id = video_id
        notes = []

        def extra(step: str, pct: int, fn):
            progress(pct, step)
            try:
                fn()
            except Exception as e:  # noqa: BLE001  (video đã lên, bước phụ lỗi thì ghi chú, không hỏng cả bài)
                msg = _explain(e) if isinstance(e, HttpError) else str(e)
                log.warning("%s lỗi: %s", step, msg)
                notes.append(f"{step}: {msg[:200]}")

        thumb = files.get("thumb.jpg")
        if thumb and thumb.exists():
            extra("Đặt ảnh bìa", 82, lambda: self.set_thumbnail(video_id, thumb, yt))
        srt = files.get("subtitles_vi.srt")
        if srt and srt.exists():
            extra("Tải phụ đề", 88, lambda: yt.captions().insert(
                part="snippet", body={"snippet": {"videoId": video_id, "language": "vi", "name": "Tiếng Việt"}},
                media_body=MediaFileUpload(str(srt), mimetype="application/octet-stream")).execute())
        if post.playlist_id:
            extra("Thêm vào playlist", 93, lambda: yt.playlistItems().insert(part="snippet", body={"snippet": {
                "playlistId": post.playlist_id, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute())
        if sources_comment and status["privacyStatus"] == "public":
            # API không ghim được bình luận: vào YouTube Studio bấm Ghim nếu muốn.
            extra("Đăng bình luận nguồn", 97, lambda: yt.commentThreads().insert(part="snippet", body={"snippet": {
                "videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": sources_comment[:9000]}}}}).execute())
        post.notes = "\n".join(notes)
        return f"https://youtube.com/shorts/{video_id}"

    def has_own_comment(self, video_id: str) -> bool:
        """Kênh đã bình luận dưới video này chưa (để không đăng trùng bình luận đầu)."""
        me = self.channel().get("id")
        res = self._api().commentThreads().list(part="snippet", videoId=video_id, maxResults=100).execute()
        return any(it["snippet"]["topLevelComment"]["snippet"].get("authorChannelId", {}).get("value") == me
                   for it in res.get("items", []))

    def own_comments(self, video_id: str) -> list[tuple[str, str]]:
        """[(mã bình luận, nội dung)] các bình luận gốc do chính kênh đăng dưới video."""
        me = self.channel().get("id")
        res = self._api().commentThreads().list(part="snippet", videoId=video_id, maxResults=100,
                                                textFormat="plainText").execute()
        out = []
        for it in res.get("items", []):
            c = it["snippet"]["topLevelComment"]
            if c["snippet"].get("authorChannelId", {}).get("value") == me:
                out.append((c["id"], c["snippet"].get("textOriginal") or c["snippet"].get("textDisplay", "")))
        return out

    def update_comment(self, comment_id: str, text: str) -> None:
        from googleapiclient.errors import HttpError

        try:
            self._api().comments().update(part="snippet", body={"id": comment_id, "snippet": {"textOriginal": text[:9000]}}).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e

    def description(self, video_id: str) -> str:
        items = self._api().videos().list(part="snippet", id=video_id).execute().get("items", [])
        return items[0]["snippet"].get("description", "") if items else ""

    def set_description(self, video_id: str, description: str) -> None:
        """Đổi mô tả, giữ nguyên tiêu đề, thẻ, danh mục (videos.update ghi đè cả snippet nên phải đọc trước)."""
        from googleapiclient.errors import HttpError

        api = self._api()
        items = api.videos().list(part="snippet", id=video_id).execute().get("items", [])
        if not items:
            raise RuntimeError("Không thấy video trên kênh")
        sn = items[0]["snippet"]
        body = {k: sn[k] for k in ("title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if k in sn}
        body["description"] = _clean(description, 5000)
        try:
            api.videos().update(part="snippet", body={"id": video_id, "snippet": body}).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e

    def post_comment(self, video_id: str, text: str) -> None:
        """Đăng bình luận dưới video (API không ghim được: vào YouTube Studio bấm Ghim)."""
        from googleapiclient.errors import HttpError

        try:
            self._api().commentThreads().insert(part="snippet", body={"snippet": {
                "videoId": video_id, "topLevelComment": {"snippet": {"textOriginal": text[:9000]}}}}).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e

    def create_playlist(self, title: str, description: str = "", privacy: str = "public") -> str:
        """Tạo playlist trên kênh, trả về mã playlist."""
        from googleapiclient.errors import HttpError

        try:
            res = self._api().playlists().insert(part="snippet,status", body={
                "snippet": {"title": _clean(title, 150), "description": _clean(description, 5000), "defaultLanguage": "vi"},
                "status": {"privacyStatus": privacy}}).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e
        self.playlists.cache_clear()
        return res["id"]

    def set_thumbnail(self, video_id: str, path, yt=None) -> None:
        """Đặt ảnh bìa tùy chỉnh. Cần kênh đã xác minh số điện thoại (youtube.com/verify)."""
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload

        try:
            (yt or self._api()).thumbnails().set(
                videoId=video_id, media_body=MediaFileUpload(str(path), mimetype="image/jpeg")).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e

    def update_schedule(self, video_id: str, publish_at, privacy: str = "public") -> None:
        """Đổi giờ lên sóng (publish_at) hoặc cho lên sóng ngay (publish_at=None, đặt chế độ privacy)."""
        from googleapiclient.errors import HttpError

        status = {"selfDeclaredMadeForKids": False, "embeddable": True}
        if publish_at:
            status.update(privacyStatus="private",
                          publishAt=publish_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"))
        else:
            status["privacyStatus"] = privacy
        try:
            self._api().videos().update(part="status", body={"id": video_id, "status": status}).execute()
        except HttpError as e:
            raise RuntimeError(_explain(e)) from e

    def stats(self, video_ids: list[str]) -> dict:
        """{video_id: {'privacy', 'publish_at', 'views'}} cho các video còn trên kênh (video đã xóa không có mặt)."""
        out, yt = {}, self._api()
        for i in range(0, len(video_ids), 50):
            res = yt.videos().list(part="status,statistics", id=",".join(video_ids[i:i + 50])).execute()
            for v in res.get("items", []):
                out[v["id"]] = {"privacy": v["status"].get("privacyStatus"), "publish_at": v["status"].get("publishAt"),
                                "views": int(v.get("statistics", {}).get("viewCount", 0))}
        return out

    def uploads(self, limit: int = 200) -> list[dict]:
        """Video trên kênh, mới nhất trước: [{'id', 'title', 'published', 'privacy', 'publish_at', 'views', 'url'}]."""
        yt = self._api()
        ch = yt.channels().list(part="contentDetails", mine=True).execute().get("items", [])
        if not ch:
            return []
        playlist = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, token = [], None
        while len(ids) < limit:
            res = yt.playlistItems().list(part="contentDetails", playlistId=playlist, maxResults=50, pageToken=token).execute()
            ids += [it["contentDetails"]["videoId"] for it in res.get("items", [])]
            token = res.get("nextPageToken")
            if not token:
                break
        out = []
        for i in range(0, len(ids), 50):
            res = yt.videos().list(part="snippet,status,statistics", id=",".join(ids[i:i + 50])).execute()
            for v in res.get("items", []):
                out.append({"id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"].get("publishedAt"),
                            "privacy": v["status"].get("privacyStatus"), "publish_at": v["status"].get("publishAt"),
                            "views": int(v.get("statistics", {}).get("viewCount", 0)),
                            "url": f"https://youtube.com/shorts/{v['id']}"})
        return out


def related_video(video_id: str) -> str | None:
    """Mã video đang gắn ở mục "Video liên quan" của một Short; '' = chưa gắn, None = không đọc được.
    API không trả mục này nên đọc từ trang Shorts công khai (không cần đăng nhập, không tốn hạn mức)."""
    import gzip
    import urllib.request

    req = urllib.request.Request(f"https://www.youtube.com/shorts/{video_id}", headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
        "Accept-Language": "vi", "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            raw = r.read()
            page = (gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw).decode("utf-8", "replace")
        m = re.search(r"ytInitialData\s*=\s*(\{.*?\});</script>", page, re.S)
        if not m or "reelPlayerOverlayRenderer" not in m[1]:     # trang chặn, trang đồng ý cookie, đổi cấu trúc
            return None
        data = json.loads(m[1])
    except (OSError, ValueError) as e:
        log.warning("đọc Related video của %s lỗi: %s", video_id, e)
        return None

    def find(o, inside=False):
        if isinstance(o, dict):
            if inside and isinstance(o.get("videoId"), str) and o["videoId"] != video_id:
                return o["videoId"]
            return next((r for k, v in o.items() if (r := find(v, inside or k == "reelCarouselViewModel"))), "")
        if isinstance(o, list):
            return next((r for v in o if (r := find(v, inside))), "")
        return ""
    return find(data)


def _explain(e) -> str:
    """Đổi lỗi API thành câu dễ hiểu."""
    try:
        err = json.loads(e.content.decode())["error"]
        reason = (err.get("errors") or [{}])[0].get("reason", "")
        msg = err.get("message", "")
    except Exception:  # noqa: BLE001
        return str(e)
    hints = {
        "quotaExceeded": "Hết hạn mức API hôm nay (khoảng 6 video/ngày). Thử lại sau 14h chiều giờ Việt Nam.",
        "uploadLimitExceeded": "Kênh đã chạm giới hạn số video tải lên trong ngày.",
        "forbidden": "Tài khoản không có quyền với kênh này.",
        "invalidPublishAt": "Giờ hẹn không hợp lệ: phải ở tương lai.",
        "insufficientPermissions": "Thiếu quyền: ngắt kết nối rồi Kết nối YouTube lại.",
    }
    low = msg.lower()
    if "thumbnail" in low or "verif" in low:
        text = ("Kênh chưa được dùng ảnh bìa tùy chỉnh: xác minh số điện thoại tại https://www.youtube.com/verify "
                "(có hiệu lực sau vài phút đến 24 giờ), rồi bấm “Đặt lại ảnh bìa”. Video vẫn đăng bình thường.")
    else:
        text = hints.get(reason, "")
    return f"{text} ({reason}: {re.sub('<[^>]+>', '', msg)})" if text else f"{reason}: {re.sub('<[^>]+>', '', msg)}"


PROVIDER = YouTube()
