"""M6 Đăng bài: nghe 'video.approved' (qua pipeline) → soạn bài → đăng (tự đăng YouTube hoặc gói tay) → phát 'post.published'.

Trang Đăng bài là danh sách mọi tập đã có video (kể cả bài đã đăng), thao tác ngay trên từng dòng:
đăng ngay, hẹn giờ, đổi giờ hẹn, chọn bản dựng, sửa tiêu đề/mô tả.
Tự đăng chạy nền qua việc 'post_upload'. Bật `publish.auto` thì bài soạn xong tự xếp vào khung giờ trống kế tiếp.
"""
import json
import shutil
import re
import logging
import threading
import time
from datetime import datetime, timedelta, timezone

from sqlmodel import select

from core import config, events, jobs, registry
from core.db import session
from core.models import Asset, Episode, Idea, Job, Post, now
from core.util import claude, extract_json
from modules.publish import redo
from modules.render import service as render_service

log = logging.getLogger("publish")
EDITABLE = ("nhap", "da_xuat", "loi", "cho_tai")
ACTIVE = ("nhap", "da_xuat", "cho_tai", "dang_tai", "da_hen_gio")

PROMPT = """Soạn bài đăng YouTube Shorts tiếng Việt cho video giải thích sau. Kênh: {channel}.

Kịch bản (JSON):
{script}

Trả lời đúng một khối JSON:
{{"titles": ["3 phương án tiêu đề, mỗi cái tối đa 70 ký tự, gợi tò mò, không giật tít sai sự thật"],
  "description": "mô tả 3–5 câu tóm tắt nguyên lý, cuối có dòng 'Nguồn tham khảo:' liệt kê các nguồn trong kịch bản, rồi 3 hashtag. KHÔNG chép câu hỏi mời bình luận vào mô tả (hệ thống tự đặt ở dòng đầu)",
  "tags": ["8–12 thẻ tiếng Việt, chữ thường"]}}"""


def _fallback(script: dict, title: str = "") -> dict:
    src = "\n".join(f"- {s.get('title', '')}: {s.get('url', '')}" for s in script.get("sources", []))
    title = script.get("title", "") or title
    return {"titles": [title], "description": f"{title}\n\nNguồn tham khảo:\n{src}\n\n#khoahoc #vìsao #shorts",
            "tags": ["khoa học", "vì sao", "giải thích"]}


def _platform_default() -> str:
    yt = registry.providers("publish").get("youtube")
    return "youtube" if yt and yt.available()[0] else config.get("providers.publish", "export")


def _post_of(episode_id: int) -> Post | None:
    with session() as s:
        rows = list(s.exec(select(Post).where(Post.episode_id == episode_id).order_by(Post.id.desc())))
    return next((p for p in rows if p.status != "da_xoa"), rows[0] if rows else None)   # bản còn trên kênh trước bản đã xóa


_EP_NO = re.compile(r"^\s*Tập\s+\d+(\s*/\s*\d+)?\s*:\s*")      # kiểu cũ: "Tập 1/5: …", "Tập 1: …"
_EP_TAIL = re.compile(r"\s*\|\s*Tập\s+\d+\s*[–-].*$")             # kiểu mới ở cuối: " | Tập 1 – Playlist"


def numbered(title: str, n: int | None, playlist: str = "", short: str = "") -> str:
    """Tiêu đề video trong playlist: "<tên nội dung> | Tập <n> – <tên playlist>" (mỗi playlist đánh số lại từ 1).
    Tên playlist dài quá 30 ký tự (vd. "Cung và tên: từ thời đồ đá…") thì dùng tên ngắn (nhóm ý tưởng) cho cả chuỗi."""
    bare = _EP_TAIL.sub("", _EP_NO.sub("", title or "")).strip()
    label = short if short and (not playlist or len(playlist) > 30) else playlist
    if not n or not label:
        return bare
    tail = f" | Tập {n} – {label}"
    if len(bare) + len(tail) > 100:          # quá dài: giữ câu hỏi đầu, bỏ vế phụ phía sau
        first = re.split(r"(?<=[?!])\s", bare, maxsplit=1)[0]
        bare = first if len(first) + len(tail) <= 100 else bare[:100 - len(tail) - 1].rstrip() + "…"
    return bare + tail


def episode_no(episode_id: int, playlist_id: str, group: str = "") -> int | None:
    """Số tập trong playlist = thứ tự của tập (theo mã tập) giữa các tập cùng playlist / cùng nhóm ý tưởng."""
    if not playlist_id:
        return None
    ids = set(playlist_episodes(playlist_id))
    if group:
        with session() as s:
            ids |= {e.id for e in series_episodes(group)}
    ids.add(episode_id)
    return sorted(ids).index(episode_id) + 1


def _new_post(ep: Episode, data: dict) -> Post:
    titles = [t for t in data.get("titles", []) if t] or [ep.title]
    with session() as s:
        idea = s.get(Idea, ep.idea_id)
    plid = (config.get("publish.playlists") or {}).get(idea.group if idea else "", "") or ""
    teaser = teaser_of(ep)                       # tập nào hẹn tập này ở cảnh cuối: vào cùng playlist, ngay sau tập đó
    if teaser and (tp := _post_of(teaser)) and tp.playlist_id:
        plid = tp.playlist_id
    n = episode_no(ep.id, plid, idea.group if idea else "")
    plname = _playlist_names().get(plid, "") if plid else ""
    titles = [numbered(t, n, plname, idea.group if idea else "") for t in titles]
    return Post(episode_id=ep.id, platform=_platform_default(), title=titles[0],
                title_options_json=json.dumps(titles, ensure_ascii=False),
                description=data.get("description", ""), tags=", ".join(data.get("tags", [])),
                privacy=config.get("publish.privacy", "public"), playlist_id=plid)


@jobs.handler("post_draft")
def draft(job_id, episode_id, progress):
    with session() as s:
        ep = s.get(Episode, episode_id)
    script = ep.script
    progress(10, "Claude đang soạn tiêu đề, mô tả, thẻ")
    try:
        reply = claude(PROMPT.format(channel=config.get("channel.name", ""), script=json.dumps(script, ensure_ascii=False)),
                       model=config.get("script.small_model", "sonnet"), cwd=config.EPISODES / ep.dir, timeout=300)
        data = extract_json(reply)
    except Exception:  # noqa: BLE001  (không soạn được thì dùng bản mặc định, bạn sửa tay)
        data = _fallback(script, ep.title)
    ask = script.get("comment", "")
    if ask and ask not in data.get("description", ""):     # câu hỏi mời bình luận lên dòng đầu mô tả
        data["description"] = f"💬 {ask}\n\n{data.get('description', '')}"
    data["description"] = _with_sources(data.get("description", ""), ep)
    old = _post_of(ep.id)
    fresh = _new_post(ep, data)
    with session() as s:
        held = old is not None and old.status == "tam_hoan" and not old.video_id   # tập đã bấm tạm hoãn trước khi đăng
        pending = old is not None and old.status == "dang_tai" and not old.video_id   # đã bấm đăng trước khi soạn xong
        if old and (old.status in EDITABLE or held or pending):   # soạn lại: giữ giờ hẹn, chế độ, bản dựng đã chọn (và giữ tạm hoãn)
            post = s.get(Post, old.id)
            post.title, post.title_options_json = fresh.title, fresh.title_options_json
            post.description, post.tags = fresh.description, fresh.tags
            redraft = True
        else:
            post, redraft = fresh, False
            post.publish_at = redo.slot_for(ep) or next_slot(after=_chain_after(ep.id))
        s.add(post)
        row = s.get(Episode, ep.id)
        if row.status in ("soan_bai", "duyet_video", "loi"):
            row.status, row.updated_at = "san_sang_dang", now()
            s.add(row)
        s.commit()
        s.refresh(post)
    if redo.manual(ep.id):
        progress(100, f"Đã soạn bài, để sẵn cho bạn tự đăng: {export_manual(post.id)}")
        return
    progress(100, "Đã soạn bài, đang tạm hoãn: không tự đăng" if held else "Đã soạn bài")
    if (not redraft or (redo.info(ep) and post.status == "nhap")) and not held and may_upload(ep.id):
        try:
            msg = auto_upload(post.id)
        except RuntimeError as e:  # chưa kết nối YouTube…: bài vẫn nằm ở trang Đăng bài để đăng tay
            if redo.info(ep):            # bản làm lại: chờ, ticker tự tải khi kết nối lại
                with session() as s:
                    row = s.get(Post, post.id)
                    row.status, row.notes = "cho_tai", f"Chờ tải lên: {e}"
                    s.add(row)
                    s.commit()
            progress(100, f"Đã soạn bài, chưa tự đăng được: {e}")
            return
        progress(100, f"Đã soạn bài. {msg}")


# ---- hạn mức API ----
# Mỗi bài tải lên tốn ~2.150 đơn vị (video 1.600, phụ đề 400, ảnh bìa, playlist, bình luận ~150) trên 10.000/ngày.
# Hạn mức về 0 lúc 0 giờ giờ Thái Bình Dương (lấy cố định UTC-8 ≈ 15h giờ Việt Nam).
PACIFIC = timezone(timedelta(hours=-8))


QUOTA_DAY, UPLOAD_COST = 10_000, 2_260      # 2.150 cho bài mới + ~110 gỡ lịch bản cũ khi làm lại


def quota_day_start() -> datetime:
    t = datetime.now(PACIFIC)
    return t.replace(hour=0, minute=0, second=0, microsecond=0).astimezone()


def uploads_today() -> int:
    """Số lần tải lên đã bắt đầu trong ngày hạn mức hiện tại."""
    start = quota_day_start()
    with session() as s:
        return sum(1 for j in s.exec(select(Job).where(Job.kind == "post_upload"))
                   if j.created_at and j.created_at.astimezone() >= start)


def quota_left() -> int:
    blocked = config.get("publish.quota_hit")       # đã gặp quotaExceeded trong ngày hạn mức này
    if blocked and datetime.fromisoformat(blocked) >= quota_day_start():
        return 0
    # luôn chừa publish.quota_reserve đơn vị cho đồng bộ kênh, sửa mô tả, phụ đề…
    fits = (QUOTA_DAY - int(config.get("publish.quota_reserve", 1000))) // UPLOAD_COST
    return max(0, min(int(config.get("publish.uploads_per_day", 4)), fits) - uploads_today())


def may_upload(episode_id: int) -> bool:
    """App được tự tải tập này: "Tự đăng" đang bật, hoặc bạn đã cho riêng tập đó (publish.allow) trong lúc tạm ngừng.
    Bản làm lại của video đang công khai thì không bao giờ: bạn tự đăng."""
    if redo.manual(episode_id):
        return False
    return bool(config.get("publish.auto", False)) or episode_id in (config.get("publish.allow") or [])


def auto_upload(post_id: int) -> str:
    """Tự đăng một bài: tải lên YouTube ngay (YouTube tự công khai đúng giờ hẹn) nếu còn hạn mức trong ngày,
    hết hạn mức thì để 'cho_tai', ticker tải tiếp sau khi hạn mức về lại."""
    _youtube().check_login()
    with session() as s:
        p = s.get(Post, post_id)
        mine = redo.info(s.get(Episode, p.episode_id)).get("old", [])      # bản cũ của chính tập này nhường giờ cho bản làm lại
        clash = p.publish_at is not None and s.exec(select(Post).where(
            Post.id != post_id, Post.id.not_in(mine), Post.publish_at == p.publish_at,
            Post.status.in_(["cho_tai", "dang_tai", "da_hen_gio"]))).first() is not None
        if not p.publish_at or _aware(p.publish_at) <= now() + timedelta(minutes=15) or clash:
            # chưa có giờ, giờ đã lỡ, hoặc trùng giờ với bài khác (vd. soạn lúc bài kia đang lỗi): lấy khung trống kế tiếp
            p.publish_at = next_slot(exclude_post=post_id, after=_chain_after(p.episode_id))
        at = _aware(p.publish_at)
        sooner = sum(1 for w in s.exec(select(Post).where(Post.status == "cho_tai", Post.id != post_id))
                     if w.publish_at and _aware(w.publish_at) < at and may_upload(w.episode_id)) if at else 0
        if quota_left() <= sooner:              # hết lượt hôm nay, hoặc phải nhường các bài lên sóng sớm hơn
            p.status = "cho_tai"
            s.add(p)
            s.commit()
            return f"Hết hạn mức tải lên hôm nay, chờ tải lên (lên sóng {at:%H:%M %d/%m})" if at else "Chờ tải lên"
        s.add(p)
        s.commit()
    start_upload(post_id, now_=at is None)
    return f"Đang tải lên, YouTube tự đăng lúc {at:%H:%M %d/%m}" if at else "Đang tải lên, đăng ngay"


# ---- lịch đăng ----
def _aware(dt: datetime | None) -> datetime | None:
    """Giờ đọc từ SQLite (không múi giờ hoặc UTC) → giờ máy, để hiện và so sánh đúng."""
    return None if dt is None else dt.astimezone()


def _chain_after(episode_id: int) -> datetime | None:
    """Giờ lên sóng của tập đã hẹn tập này ở cảnh cuối: tập này phải lên sóng NGAY SAU giờ đó."""
    with session() as s:
        ep = s.get(Episode, episode_id)
    t = teaser_of(ep) if ep else None
    tp = _post_of(t) if t else None
    return _aware(tp.publish_at) if tp and tp.publish_at else None


def next_slot(exclude_post: int | None = None, after: datetime | None = None) -> datetime | None:
    """Khung giờ trống kế tiếp theo lịch đăng (publish.days, publish.slots); None nếu chưa đặt lịch.
    after: chỉ lấy khung sau mốc này (tập được hẹn đứng ngay sau tập hẹn nó)."""
    slots = sorted(config.get("publish.slots") or [])
    days = set(config.get("publish.days", [0, 1, 2, 3, 4, 5, 6]))
    if not slots or not days:
        return None
    lead = timedelta(minutes=int(config.get("publish.lead_minutes", 60)))
    with session() as s:
        taken = {_aware(p.publish_at).replace(second=0, microsecond=0) for p in s.exec(
            select(Post).where(Post.publish_at.is_not(None), Post.status.in_(["cho_tai", "dang_tai", "da_hen_gio"])))
            if p.id != exclude_post}
    start = max(now() + lead, (after + timedelta(minutes=1)) if after else now())
    for d in range(60):
        day = (start + timedelta(days=d)).date()
        if day.weekday() not in days:
            continue
        for hhmm in slots:
            h, m = (int(x) for x in str(hhmm).split(":"))
            at = datetime(day.year, day.month, day.day, h, m).astimezone()
            if at >= start and at not in taken:
                return at
    return None


# ---- danh sách video ----
FILTERS = [("", "Tất cả"), ("chua_dang", "Chưa đăng"), ("dang_tai", "Đang tải lên"),
           ("da_hen_gio", "Đã hẹn giờ"), ("tam_hoan", "Tạm hoãn"), ("da_dang", "Đã đăng"),
           ("da_xoa", "Đã xóa khỏi kênh"), ("loi", "Lỗi")]
SORTS = [("", "Theo tập"), ("tt", "Theo trạng thái"), ("ngay", "Ngày lên sóng mới nhất")]
STATUS_ORDER = ("da_dang", "da_hen_gio", "tam_hoan", "dang_tai", "chua_dang", "loi", "da_xoa")   # sắp "theo trạng thái"
SHOWN = ("dang_tai", "da_hen_gio", "tam_hoan", "da_dang", "da_xoa", "loi")   # trạng thái hiện thẳng; còn lại = chưa đăng


def _posts_of(episode_id: int) -> list[Post]:
    with session() as s:
        return list(s.exec(select(Post).where(Post.episode_id == episode_id).order_by(Post.id.desc())))


def library(flt: str = "", pl: str = "", group: bool = False, order: str = "", desc: bool = False) -> tuple[list[dict], dict, list]:
    """Một dòng cho MỖI video đã lên kênh (một tập có thể có nhiều bản), cộng một dòng bài nháp nếu tập chưa có
    bản nào còn trên kênh (có video trên kênh = đã đăng). pl: lọc theo playlist ('-' = chưa vào playlist).
    group: xếp các dòng theo playlist. order: "" theo tập, "tt" theo trạng thái (STATUS_ORDER), "ngay" lên sóng mới
    nhất trước (áp dụng trong từng playlist khi gom); desc: đảo ngược thứ tự đó. Trả về (dòng, số đếm theo bộ lọc, [(mã playlist, tên, số dòng)])."""
    _sync_scheduled()
    with session() as s:
        eps = list(s.exec(select(Episode).where(Episode.id.in_(select(Asset.episode_id).where(Asset.kind == "video")))
                          .order_by(Episode.id.desc())))
    rows, counts, per_list = [], {k: 0 for k, _ in FILTERS}, {}
    names = _playlist_names()
    for ep in eps:
        posts = _posts_of(ep.id)
        uploaded = [p for p in posts if p.video_id]
        live = [p for p in uploaded if p.status in LIVE]
        draft = posts[0] if posts and not posts[0].video_id and (not live or posts[0].status == "dang_tai") else None
        if draft is None and not live:
            # chưa soạn bài, hoặc mọi bản đã bị xóa khỏi kênh: dòng nháp điền sẵn từ kịch bản, lưu khi bấm đăng
            draft = _new_post(ep, _fallback(ep.script, ep.title))
            draft.publish_at = None
        videos = render_service.all_videos(ep.id)
        for post in ([draft] if draft else []) + uploaded:
            key = post.status if post.status in SHOWN else "chua_dang"
            plid = post.playlist_id or ""
            in_list, in_status = not pl or (plid or "-") == pl, not flt or flt == key
            if in_list:                 # số đếm theo trạng thái tính trong playlist đang chọn, và ngược lại
                counts[""] += 1
                counts[key] += 1
            if in_status:
                per_list[plid] = per_list.get(plid, 0) + 1
            if not (in_list and in_status):
                continue
            post.publish_at = _aware(post.publish_at)
            chosen = next((v for v in videos if v.id == post.video_asset_id), videos[0] if videos else None)
            rows.append({
                "ep": ep, "post": post, "key": key, "videos": videos, "video": chosen,
                "thumb": _sibling(ep.id, chosen, "thumb"),
                "pack": manual_pack(ep, post, chosen, names),
                "copies": len(live),
                "ep_no": playlist_episodes(plid).index(ep.id) + 1 if plid and ep.id in playlist_episodes(plid) else None,
                "playlist": names.get(plid, "Playlist không còn trên kênh" if names else plid) if plid else "",
                "related": related_hint(ep, post) if post.video_id and post.status in LIVE else None,
                "job": jobs.latest_for(ep.id) if key == "dang_tai" else None,
                "drafting": (j := jobs.latest_for(ep.id)) is not None and j.kind == "post_draft" and j.status in ("queued", "running"),
            })
    if order == "tt":
        rows.sort(key=lambda r: (STATUS_ORDER.index(r["key"]) if r["key"] in STATUS_ORDER else len(STATUS_ORDER),
                                 (r["post"].publish_at.timestamp() if r["key"] == "da_hen_gio" and r["post"].publish_at else 0),
                                 -r["ep"].id))
    elif order == "ngay":
        rows.sort(key=lambda r: (r["post"].publish_at is None, -(r["post"].publish_at.timestamp() if r["post"].publish_at else 0),
                                 -r["ep"].id))
    if desc:
        rows.reverse()
    plids = [plid for plid, _ in names.items()]
    if group:   # theo playlist (thứ tự trên kênh, chưa vào playlist xếp cuối), trong playlist theo số tập / cách sắp đã chọn
        rank = {plid: i for i, plid in enumerate(plids)}
        rows.sort(key=lambda r: (rank.get(r["post"].playlist_id, len(plids) if r["post"].playlist_id else len(plids) + 1),
                                 0 if order else (-r["ep"].id if desc else r["ep"].id)))
    lists = [(plid, names[plid], per_list.get(plid, 0)) for plid in plids]
    lists += [(plid, "Playlist không còn trên kênh" if names else plid, n)       # đã xóa, hoặc chưa đọc được tên
              for plid, n in per_list.items() if plid and plid not in names]
    lists.append(("-", "Chưa vào playlist", per_list.get("", 0)))
    return rows, counts, lists


def _tool(asset: Asset | None) -> str:
    """Tên công cụ dựng từ đường dẫn renders/<công cụ>/…"""
    parts = asset.path.replace("\\", "/").split("/") if asset else []
    return parts[parts.index("renders") + 1] if "renders" in parts and parts.index("renders") + 1 < len(parts) else ""


def _sibling(episode_id: int, video: Asset | None, kind: str) -> Asset | None:
    """Ảnh bìa / phụ đề cùng bản dựng với video đã chọn (cùng thư mục)."""
    if video is None:
        return render_service.latest(episode_id, kind)
    folder = video.path.replace("\\", "/").rsplit("/", 1)[0]
    with session() as s:
        for a in s.exec(select(Asset).where(Asset.episode_id == episode_id, Asset.kind == kind).order_by(Asset.id.desc())):
            if a.path.replace("\\", "/").rsplit("/", 1)[0] == folder:
                return a
    return render_service.latest(episode_id, kind)


def manual_pack(ep: Episode, post: Post, video: Asset | None = None, names: dict | None = None) -> dict:
    """Mọi thứ cần để tự đăng tay: tiêu đề, mô tả, thẻ, bình luận nguồn, giờ gợi ý, file tải về."""
    if video is None:
        videos = render_service.all_videos(ep.id)
        video = next((v for v in videos if v.id == post.video_asset_id), videos[0] if videos else None)
    playlist = (names or {}).get(post.playlist_id, post.playlist_id) if post.playlist_id else ""
    return {
        "key": f"{ep.id}-{post.id or 0}", "title": post.title or ep.title, "title_options": post.title_options,
        "description": _with_sources(post.description, ep), "tags": post.tags, "comment": _question_comment(ep),
        "when": _aware(post.publish_at) or next_slot(exclude_post=post.id), "privacy": post.privacy or "public",
        "playlist": playlist, "video": video, "thumb": _sibling(ep.id, video, "thumb"), "srt": _sibling(ep.id, video, "srt"),
    }


def manual_pack_for(episode_id: int) -> dict | None:
    """Gói đăng tay cho trang của một tập (None nếu tập chưa có video)."""
    with session() as s:
        ep = s.get(Episode, episode_id)
    if not render_service.all_videos(episode_id):
        return None
    post = _post_of(episode_id)
    if post is None or post.status == "da_xoa":
        post = _new_post(ep, _fallback(ep.script, ep.title))
    return manual_pack(ep, post, names=_playlist_names() if post.playlist_id else None)


def _playlist_names() -> dict:
    try:
        return dict(playlists())
    except Exception:  # noqa: BLE001  (mất mạng, chưa kết nối: hiện mã playlist)
        return {}


def schedule_overview() -> list[dict]:
    """Các bài đã hẹn giờ sắp lên sóng, sớm nhất trước."""
    with session() as s:
        rows = list(s.exec(select(Post, Episode).where(Post.episode_id == Episode.id, Post.status == "da_hen_gio")))
    out = [{"at": _aware(p.publish_at), "title": p.title or e.title, "url": p.url} for p, e in rows if p.publish_at]
    return sorted(out, key=lambda r: r["at"])


def playlists() -> tuple:
    yt = registry.providers("publish").get("youtube")
    return yt.playlists() if yt and yt.available()[0] else ()


# ---- thao tác trên một dòng ----
def ensure_post(episode_id: int) -> int:
    """Bài đăng của tập; chưa có thì tạo từ kịch bản (sửa được ngay trên dòng)."""
    post = _post_of(episode_id)
    if post and post.status != "da_xoa":     # bản cũ đã bị xóa khỏi kênh: soạn bài mới để đăng lại
        return post.id
    with session() as s:
        ep = s.get(Episode, episode_id)
    post = _new_post(ep, _fallback(ep.script, ep.title))
    with session() as s:
        s.add(post)
        s.commit()
        s.refresh(post)
    return post.id


def update(post_id: int, *, title=None, description=None, tags=None, publish_at=None, privacy=None,
           playlist_id=None, video_asset_id=None) -> None:
    """Lưu các ô được gửi lên (None = không đổi; publish_at '' = bỏ giờ hẹn)."""
    with session() as s:
        p = s.get(Post, post_id)
        if p.status not in EDITABLE:
            return
        if title is not None and title.strip():
            p.title = title.strip()
        if description is not None:
            p.description = description
        if tags is not None:
            p.tags = tags
        if publish_at is not None:
            p.publish_at = datetime.fromisoformat(publish_at).astimezone() if publish_at else None
        if privacy in ("public", "unlisted", "private"):
            p.privacy = privacy
        if playlist_id is not None:
            p.playlist_id = playlist_id.strip()
        if video_asset_id:
            p.video_asset_id = int(video_asset_id)
        s.add(p)
        s.commit()


def redraft(episode_id: int) -> None:
    jobs.enqueue("post_draft", episode_id)


def _files(ep: Episode, post: Post) -> dict:
    videos = render_service.all_videos(ep.id)
    video = next((v for v in videos if v.id == post.video_asset_id), videos[0] if videos else None)
    if video is None:
        raise RuntimeError("Tập chưa có video: dựng video trước khi đăng")
    files = {"video.mp4": config.EPISODES / video.path}
    for name, kind in (("thumb.jpg", "thumb"), ("subtitles_vi.srt", "srt")):
        a = _sibling(ep.id, video, kind)
        if a:
            files[name] = config.EPISODES / a.path
    return files


def export(post_id: int) -> str:
    """Xuất gói đăng tay. Trả về thư mục gói."""
    with session() as s:
        post = s.get(Post, post_id)
        ep = s.get(Episode, post.episode_id)
    registry.providers("publish")["export"].publish(post, _files(ep, post), config.EPISODES / ep.dir)
    with session() as s:
        p = s.get(Post, post_id)
        if p.status in EDITABLE:
            p.status = "da_xuat"
        s.add(p)
        s.commit()
    return str((config.EPISODES / ep.dir / "publish").resolve())


def _youtube():
    yt = registry.providers("publish").get("youtube")
    if yt is None:
        raise RuntimeError("Chưa có nhà cung cấp YouTube")
    ok, why = yt.available()
    if not ok:
        raise RuntimeError(f"YouTube chưa sẵn sàng: {why}")
    return yt


def start_upload(post_id: int, now_: bool = False) -> None:
    """Xếp việc tải lên YouTube. now_=True: bỏ giờ hẹn, đăng ngay."""
    _youtube()
    with session() as s:
        p = s.get(Post, post_id)
        if p.status in ("dang_tai", "da_hen_gio", "da_dang", "tam_hoan", "da_xoa"):
            raise RuntimeError("Bài này đã đăng, đang tải lên hoặc đang tạm hoãn")
        if now_:
            p.publish_at = None
        elif not p.publish_at:
            raise RuntimeError("Chọn giờ hẹn trước khi bấm Hẹn giờ")
        elif _aware(p.publish_at) <= now() + timedelta(minutes=15):
            raise RuntimeError("Giờ hẹn phải sau bây giờ ít nhất 15 phút (hoặc bấm Đăng ngay)")
        p.status, p.notes, p.platform = "dang_tai", "", "youtube"
        s.add(p)
        s.commit()
        episode_id = p.episode_id
    jobs.enqueue("post_upload", episode_id)


def reschedule(post_id: int, publish_at: str = "", now_: bool = False) -> str:
    """Bài đã hẹn giờ: đổi giờ, hoặc cho lên sóng ngay."""
    yt = _youtube()
    with session() as s:
        p = s.get(Post, post_id)
    if p.status != "da_hen_gio" or not p.video_id:
        raise RuntimeError("Chỉ đổi được giờ của bài đã hẹn giờ")
    if now_:
        yt.update_schedule(p.video_id, None, p.privacy or "public")
        mark_posted(post_id, p.url)
        return "Đã cho video lên sóng ngay"
    at = datetime.fromisoformat(publish_at).astimezone() if publish_at else None
    if at is None or at <= now() + timedelta(minutes=15):
        raise RuntimeError("Giờ hẹn mới phải sau bây giờ ít nhất 15 phút")
    yt.update_schedule(p.video_id, at, p.privacy or "public")
    with session() as s:
        row = s.get(Post, post_id)
        row.publish_at = at
        s.add(row)
        s.commit()
    return f"Đã đổi giờ lên sóng: {at:%H:%M %d/%m}"


LIVE = ("da_dang", "da_hen_gio", "tam_hoan")     # bài có video còn trên kênh (tạm hoãn = đang để Riêng tư)
PENDING = ("nhap", "da_xuat", "loi", "cho_tai", "tam_hoan")   # bài chưa tải lên, còn có thể tự đăng


def _post_for_copy(episode_id: int) -> int:
    """Bài để gắn một video trên kênh vào tập: dùng lại bài chưa tải lên nếu có, không thì thêm bài mới
    (chép tiêu đề, mô tả từ bài gần nhất), để một tập giữ được nhiều bản cùng tên."""
    posts = _posts_of(episode_id)
    if posts and not posts[0].video_id and posts[0].status in PENDING:
        return posts[0].id
    with session() as s:
        ep = s.get(Episode, episode_id)
    src = posts[0] if posts else _new_post(ep, _fallback(ep.script, ep.title))
    post = Post(episode_id=episode_id, platform="youtube", title=src.title, title_options_json=src.title_options_json,
                description=src.description, tags=src.tags, privacy=src.privacy, video_asset_id=src.video_asset_id)
    with session() as s:
        s.add(post)
        s.commit()
        s.refresh(post)
    return post.id


def _drop_stale_drafts() -> int:
    """Tập đã có video trên kênh thì coi là đã đăng: bỏ bài nháp / chờ tải lên còn sót, để không tự tải thêm bản trùng."""
    with session() as s:
        posts = list(s.exec(select(Post)))
        live = {p.episode_id for p in posts if p.video_id and p.status in LIVE}
        keep = redo.redoing()
        stale = [p for p in posts if p.episode_id in live - keep and not p.video_id and p.status in PENDING]
        for p in stale:
            s.delete(p)
        s.commit()
    return len(stale)


def _sync_playlists(yt) -> tuple[int, int]:
    """Đọc playlist trên kênh: ghi playlist của từng video vào bài. Trả về (số playlist, số bài đổi playlist)."""
    lists = yt.list_playlists()
    yt.playlists.cache_clear()         # playlist mới tạo trên YouTube hiện ngay trong ô chọn
    member = {}
    for plid, _name in lists:
        for vid in yt.playlist_videos(plid):
            member.setdefault(vid, plid)   # video nằm ở nhiều playlist: lấy playlist đầu
    changed = 0
    with session() as s:
        for p in s.exec(select(Post).where(Post.video_id != "", Post.status.in_(LIVE))):
            new = member.get(p.video_id, "")
            if new != p.playlist_id:
                p.playlist_id = new
                s.add(p)
                changed += 1
        s.commit()
    return len(lists), changed


def sync_channel() -> str:
    """Đối chiếu với kênh YouTube: cập nhật trạng thái, lượt xem, playlist; gom mọi video trên kênh trùng tiêu đề
    với một tập (đăng tay, đăng lại) vào tập đó. Tập có video trên kênh được tính là đã đăng."""
    from core.util import slug

    yt = _youtube()
    remote = yt.uploads()
    by_id = {v["id"]: v for v in remote}
    # Video vừa tải lên có thể chưa có trong danh sách của kênh: hỏi thẳng theo mã trước khi coi là đã xóa.
    with session() as s:
        known = [p.video_id for p in s.exec(select(Post).where(Post.video_id != ""))]
    missing = [vid for vid in known if vid not in by_id]
    if missing:
        for vid, st in yt.stats(missing).items():
            by_id[vid] = {"id": vid, "title": "", "privacy": st["privacy"], "publish_at": st["publish_at"],
                          "views": st["views"], "url": f"https://youtube.com/shorts/{vid}"}
    linked, changed, found, gone = set(), 0, 0, 0
    with session() as s:
        pairs = list(s.exec(select(Post, Episode).where(Post.episode_id == Episode.id)))
        eps = list(s.exec(select(Episode).where(Episode.id.in_(select(Asset.episode_id).where(Asset.kind == "video")))))

    def apply(post_id: int, v: dict) -> str:
        """Ghi trạng thái từ YouTube vào bài; trả về trạng thái mới."""
        at = datetime.fromisoformat(v["publish_at"].replace("Z", "+00:00")).astimezone() if v.get("publish_at") else None
        scheduled = v["privacy"] == "private" and at is not None and at > now()
        hidden = v["privacy"] == "private" and not scheduled     # riêng tư, không hẹn giờ: chưa ai xem được
        with session() as s:
            p = s.get(Post, post_id)
            if p.video_id != v["id"]:          # vừa gắn video này vào bài: lấy đúng link, tiêu đề trên kênh
                p.url = ""
            p.video_id, p.url, p.views = v["id"], p.url or v["url"], v["views"]
            if v.get("title"):
                p.title = v["title"]
            if v["privacy"] in ("public", "unlisted"):
                p.privacy = v["privacy"]       # riêng tư thì giữ chế độ định đăng, để "Tiếp tục" trả về đúng chế độ
            keep = [n for n in (p.notes or "").splitlines() if n and n not in SYNC_NOTES   # giữ ghi chú lỗi ảnh bìa…
                    and (hidden or not n.startswith(("Tạm hoãn", "Tới hạn tạm hoãn", "Tới giờ tải lên", "Hết hạn mức")))]
            if hidden:
                keep.append(NOTE_PRIVATE)
            p.notes = "\n".join(keep)
            if scheduled:
                p.status, p.publish_at = "da_hen_gio", at
                ep = s.get(Episode, p.episode_id)
                if ep.status != "da_dang" and not redo.is_old(p):
                    ep.status, ep.updated_at = "da_hen_gio", now()
                    s.add(ep)
            elif hidden and p.status != "tam_hoan":
                p.status, p.publish_at = "tam_hoan", None   # để riêng tư trên YouTube = tạm hoãn vô thời hạn
            s.add(p)
            s.commit()
            status = p.status
        if not scheduled and not hidden and status != "da_dang":
            mark_posted(post_id, _post_url(post_id) or v["url"])
            status = "da_dang"
        return status

    # 1) bài đã có video_id: cập nhật theo YouTube. Video không còn trên kênh nhưng kênh có video CÙNG TÊN
    #    (xóa rồi đăng tay lại): bài chuyển sang video đó; nếu video đó đã gắn vào bài khác của cùng tập thì gộp làm một.
    holder = {p.video_id: p for p, _ep in pairs if p.video_id}          # video → bài đang giữ nó
    same_name = {}
    for v in reversed(remote):                                          # trùng tên nhiều bản: lấy bản cũ nhất
        same_name.setdefault(slug(v["title"], 200), v)
    merged = 0
    for p, _ep in pairs:
        if not p.video_id:
            continue
        linked.add(p.video_id)
        v = by_id.get(p.video_id)
        if v is None:
            twin = same_name.get(slug(p.title, 200)) if p.title else None
            other = holder.get(twin["id"]) if twin else None
            if twin and other is None:
                apply(p.id, twin)
                holder[twin["id"]] = p
                linked.add(twin["id"])
                changed += 1
                continue
            if twin and other.episode_id == p.episode_id and other.id != p.id:
                with session() as s:
                    s.delete(s.get(Post, p.id))
                    s.commit()
                merged += 1
                continue
            if p.status in ("da_dang", "da_hen_gio", "tam_hoan"):
                with session() as s:
                    row = s.get(Post, p.id)
                    row.status, row.notes = "da_xoa", NOTE_GONE
                    s.add(row)
                    s.commit()
                gone += 1
            continue
        before = p.status
        if apply(p.id, v) != before:
            changed += 1

    # 2) gom video chưa gắn với bài nào vào tập trùng tiêu đề (tên tập, tên kịch bản, mọi tiêu đề đã dùng cho tập,
    #    kể cả bản đã xóa): một tập có thể nhận nhiều video cùng tên (đăng tay, đăng lại)
    owner = {}
    for ep in eps:
        names = {ep.title, ep.script.get("title", "")}
        for p in _posts_of(ep.id):
            names |= {p.title, *p.title_options}
        for n in names:
            if n:
                owner.setdefault(slug(n, 200), ep.id)
    grouped = set()
    for v in reversed(remote):          # cũ trước: bản đăng sớm nhất nhận bài nháp của tập
        eid = owner.get(slug(v["title"], 200))
        if v["id"] in linked or eid is None:
            continue
        apply(_post_for_copy(eid), v)
        linked.add(v["id"])
        grouped.add(eid)
        found += 1
    dropped = _drop_stale_drafts()
    try:
        n_lists, moved = _sync_playlists(yt)
    except Exception as e:  # noqa: BLE001  (đọc playlist lỗi: không xóa playlist đã ghi, báo lên)
        log.warning("đồng bộ playlist lỗi: %s", e)
        n_lists, moved = -1, 0
    parts = [f"Đã đồng bộ {len(remote)} video trên kênh"]
    if found:
        parts.append(f"gom {found} video cùng tên vào {len(grouped)} tập")
    if changed:
        parts.append(f"{changed} bài đổi trạng thái")
    if gone:
        parts.append(f"{gone} video không còn trên kênh")
    if merged:
        parts.append(f"gộp {merged} video đã xóa vào bản đăng lại cùng tên")
    if dropped:
        parts.append(f"bỏ {dropped} bài nháp của tập đã có video trên kênh")
    if n_lists < 0:
        parts.append("chưa đọc được playlist")
    elif n_lists:
        parts.append(f"{n_lists} playlist" + (f", {moved} video đổi playlist" if moved else ""))
    from core.db import write_setting
    write_setting("publish.last_sync", now().isoformat())
    return ", ".join(parts)


def set_playlist(post_id: int, playlist_id: str) -> str:
    """Chuyển một video đã lên kênh sang playlist khác ('' = gỡ khỏi playlist)."""
    yt = _youtube()
    playlist_id = (playlist_id or "").strip()
    with session() as s:
        p = s.get(Post, post_id)
    if not p.video_id or p.status not in LIVE:
        raise RuntimeError("Video chưa lên kênh: chọn playlist trong mục Sửa trước khi đăng")
    if playlist_id == p.playlist_id:
        return "Video đã ở playlist này"
    if p.playlist_id:
        item = yt.playlist_videos(p.playlist_id).get(p.video_id)
        if item:
            yt.remove_from_playlist(item)
    if playlist_id:
        yt.add_to_playlist(playlist_id, p.video_id)
    with session() as s:
        row = s.get(Post, post_id)
        row.playlist_id = playlist_id
        s.add(row)
        s.commit()
    name = dict(playlists()).get(playlist_id, playlist_id)
    return f"Đã đưa video vào playlist {name}" if playlist_id else "Đã gỡ video khỏi playlist"


def create_playlist(title: str, description: str = "", group: str = "") -> str:
    """Tạo playlist công khai trên kênh; có nhóm ý tưởng thì gắn nhóm đó vào playlist (bài sau tự vào)."""
    from core.db import write_setting

    if not title.strip():
        raise RuntimeError("Đặt tên playlist")
    plid = _youtube().create_playlist(title.strip(), description, config.get("publish.privacy", "public"))
    if group:
        mapping = dict(config.get("publish.playlists") or {})
        mapping[group] = plid
        write_setting("publish.playlists", mapping)
    return plid


def group_to_playlist(group: str, playlist_id: str) -> str:
    """Gom mọi video trên kênh của một nhóm ý tưởng vào playlist, và nhớ để bài sau của nhóm tự vào playlist này."""
    from core.db import write_setting

    yt = _youtube()
    if not playlist_id:
        raise RuntimeError("Chọn playlist")
    with session() as s:
        mine = list(s.exec(select(Post).where(Post.episode_id == Episode.id, Episode.idea_id == Idea.id, Idea.group == group)))
    posts = [p for p in mine if p.video_id and p.status in LIVE]
    drafts = [p for p in mine if not p.video_id and p.status in PENDING]   # bài chưa đăng: tải lên là vào playlist luôn
    inside = yt.playlist_videos(playlist_id)
    added = 0
    for p in posts:
        if p.video_id not in inside:
            yt.add_to_playlist(playlist_id, p.video_id)
            added += 1
    with session() as s:
        for p in posts + drafts:
            row = s.get(Post, p.id)
            row.playlist_id = playlist_id
            s.add(row)
        s.commit()
    mapping = dict(config.get("publish.playlists") or {})
    mapping[group] = playlist_id
    write_setting("publish.playlists", mapping)
    name = dict(playlists()).get(playlist_id, playlist_id)
    return (f"Nhóm “{group}”: thêm {added} video vào playlist {name} ({len(posts) - added} video đã có sẵn); "
            f"bài sau của nhóm tự vào playlist này")


NOTE_GONE = "Không còn thấy video trên kênh (đã xóa?)"
NOTE_PRIVATE = "Video đang để Riêng tư trên YouTube"
SYNC_NOTES = (NOTE_GONE, NOTE_PRIVATE)


def retry_thumbnail(post_id: int) -> str:
    """Đặt lại ảnh bìa cho video đã đăng (sau khi xác minh kênh)."""
    yt = _youtube()
    with session() as s:
        post = s.get(Post, post_id)
        ep = s.get(Episode, post.episode_id)
    if not post.video_id:
        raise RuntimeError("Bài chưa có video trên YouTube")
    thumb = _files(ep, post).get("thumb.jpg")
    if not thumb or not thumb.exists():
        raise RuntimeError("Tập chưa có ảnh bìa")
    yt.set_thumbnail(post.video_id, thumb)
    with session() as s:
        p = s.get(Post, post_id)
        p.notes = "\n".join(n for n in (p.notes or "").splitlines() if n and not n.startswith("Đặt ảnh bìa"))
        s.add(p)
        s.commit()
    return "Đã đặt ảnh bìa trên YouTube"


def _post_url(post_id: int) -> str:
    with session() as s:
        return s.get(Post, post_id).url


SOURCES_HEAD = "Nguồn tham khảo:"


def export_manual(post_id: int) -> str:
    """Bản làm lại bạn tự đăng: gom video, ảnh bìa, phụ đề, bài viết sẵn (và hình, tiếng tách rời để chỉnh sửa) vào dang-tay/."""
    with session() as s:
        post = s.get(Post, post_id)
        ep = s.get(Episode, post.episode_id)
        post.publish_at = None               # bạn tự chọn giờ: không chiếm khung lịch của các tập app đăng
        post.status = "da_xuat"
        s.add(post)
        s.commit()
        s.refresh(post)
    files = _files(ep, post)
    out = config.ROOT / "dang-tay" / ep.dir
    out.mkdir(parents=True, exist_ok=True)
    renders = files["video.mp4"].parent
    for name, src in {**files, "chinh-sua/hinh-khong-tieng.mp4": renders / "picture.mp4",
                      "chinh-sua/tieng.wav": renders / "mix.wav"}.items():
        if src.exists():
            (out / name).parent.mkdir(exist_ok=True)
            shutil.copy2(src, out / name)
    pk = manual_pack(ep, post, names=_playlist_names() if post.playlist_id else None)
    other = "\n".join(pk["title_options"][1:])
    (out / "bai-dang.txt").write_text("\n\n".join(f"{k}\n{v}" for k, v in (
        ("TIÊU ĐỀ", pk["title"]), ("TIÊU ĐỀ KHÁC", other), ("MÔ TẢ", pk["description"]), ("THẺ", pk["tags"]),
        ("BÌNH LUẬN (đăng rồi ghim)", pk["comment"]), ("PLAYLIST", pk["playlist"])) if v) + "\n", encoding="utf-8")
    return str(out)


def manual_list() -> dict:
    """Trang /posts/dang-tay: tập đã sẵn sàng, tập bạn đã đăng, tập còn đang làm."""
    with session() as s:
        busy = {j.episode_id: j for j in s.exec(select(Job).where(Job.status.in_(["queued", "running"])).order_by(Job.id.desc()))}
        public = set(s.exec(select(Post.episode_id).where(Post.status == "da_dang", Post.video_id != "")))
        eps = {e.id: e for e in s.exec(select(Episode).where(Episode.id.in_(public)))}
    names, ready, posted, waiting = _playlist_names(), [], [], []
    for eid, ep in sorted(eps.items()):
        old = redo.info(ep).get("old", [])
        fresh = next((p for p in _posts_of(eid) if p.id not in old and p.status != "da_xoa"), None) if old else None
        now_ = next((p for p in _posts_of(eid) if p.status == "da_dang" and (not old or p.id in old)), None)
        if eid in busy:
            waiting.append({"ep": ep, "job": busy[eid], "old": now_})
        elif fresh and redo.manual(eid):
            row = {"ep": ep, "old": now_, "post": fresh, "pack": manual_pack(ep, fresh, names=names),
                   "folder": str(config.ROOT / "dang-tay" / ep.dir)}
            (posted if fresh.video_id else ready).append(row)
    waiting.sort(key=lambda r: (r["job"].status != "running", r["job"].kind == "redo", r["job"].id))
    return {"ready": ready, "posted": posted, "waiting": waiting}


def _question_comment(ep: Episode) -> str:
    """Bình luận đầu tiên của kênh: CHỈ câu hỏi mời người xem trả lời (nguồn tham khảo nằm trong mô tả)."""
    return (ep.script.get("comment") or "").strip()


def _with_sources(description: str, ep: Episode) -> str:
    """Mô tả có mục nguồn tham khảo ở cuối (thêm nếu chưa có)."""
    src = [x for x in ep.script.get("sources", []) if x.get("url")]
    if not src or "nguồn tham khảo" in (description or "").lower():
        return description
    block = SOURCES_HEAD + "\n" + "\n".join(f"• {x.get('title', '')}: {x.get('url', '')}" for x in src)
    return f"{(description or '').rstrip()}\n\n{block}"


def finish_live(post_id: int) -> str:
    """Video đã lên sóng: mô tả phải có nguồn tham khảo; bình luận của kênh chỉ là câu hỏi mời trả lời
    (bình luận nguồn cũ được sửa thành câu hỏi, chưa có thì đăng mới). Trả về việc đã làm."""
    with session() as s:
        p = s.get(Post, post_id)
        ep = s.get(Episode, p.episode_id)
    if not p.video_id:
        return ""
    yt, done = _youtube(), []
    desc = yt.description(p.video_id)
    fixed = _with_sources(desc, ep)
    if fixed != desc:
        yt.set_description(p.video_id, fixed)
        with session() as s:
            row = s.get(Post, post_id)
            row.description = fixed
            s.add(row)
            s.commit()
        done.append("thêm nguồn vào mô tả")
    ask = _question_comment(ep)
    head = desc.split("\n\n", 1)
    if ask and fixed.startswith("💬") and head[0] != f"💬 {ask}":      # dòng đầu mô tả = đúng câu hỏi trong video
        fixed = f"💬 {ask}\n\n{fixed.split(chr(10) + chr(10), 1)[1] if chr(10) + chr(10) in fixed else ''}"
        yt.set_description(p.video_id, fixed)
        with session() as s:
            row = s.get(Post, post_id)
            row.description = fixed
            s.add(row)
            s.commit()
        done.append("sửa câu hỏi đầu mô tả")
    mine = yt.own_comments(p.video_id)
    if ask and not any(text.strip() == ask for _cid, text in mine):
        old = mine[0][0] if mine else None
        if old:          # bình luận cũ của kênh (nguồn, hoặc câu hỏi khác): sửa thành đúng câu hỏi trong video
            yt.update_comment(old, ask)
            done.append("sửa bình luận thành câu hỏi trong video")
        else:
            yt.post_comment(p.video_id, ask)
            done.append("đăng câu hỏi")
    return ", ".join(done)


def _comment_when_live(post_id: int) -> None:
    """Video hẹn giờ tải lên ở chế độ riêng tư nên lúc tải chưa bình luận được: khi lên sóng thì chạy finish_live (nền)."""
    if not config.get("publish.sources_comment", True):
        return

    def run():
        try:
            finish_live(post_id)
        except Exception as e:  # noqa: BLE001  (tắt bình luận, mất mạng…: không làm hỏng việc đăng)
            log.warning("Hoàn tất bài %s sau khi lên sóng lỗi: %s", post_id, e)
    threading.Thread(target=run, name=f"live-{post_id}", daemon=True).start()


@jobs.handler("post_upload")
def upload(job_id, episode_id, progress):
    post = _post_of(episode_id)
    with session() as s:
        ep = s.get(Episode, episode_id)
    if post is None:
        raise RuntimeError("Tập chưa có bài đăng")
    post.publish_at = _aware(post.publish_at)
    post.description = _with_sources(post.description, ep)     # nguồn tham khảo nằm trong mô tả, không bình luận
    try:
        redo.before_upload(_youtube(), ep)
        url = _youtube().publish(post, _files(ep, post), config.EPISODES / ep.dir, progress=progress,
                                 sources_comment=_question_comment(ep) if config.get("publish.sources_comment", True) else "")
    except Exception as e:  # noqa: BLE001  (lỗi đăng không làm hỏng tập: bài chuyển 'loi', bấm đăng lại được)
        log.exception("đăng lỗi")
        hit = any(k in str(e) for k in ("quotaExceeded", "uploadLimitExceeded"))
        quota = hit and may_upload(episode_id)
        if hit and not quota:   # chuỗi đăng ngay: ghi lại để chờ hạn mức về rồi tự thử lại
            from core.db import write_setting
            write_setting("publish.quota_hit", now().isoformat())
        if quota:   # hết hạn mức: chờ ngày hạn mức sau rồi tự tải lại
            from core.db import write_setting
            write_setting("publish.quota_hit", now().isoformat())
        with session() as s:
            p = s.get(Post, post.id)
            p.status, p.notes = ("cho_tai", "Hết hạn mức API hoặc giới hạn tải lên của kênh, tự tải lại sau 15h") if quota else ("loi", str(e)[:2000])
            s.add(p)
            s.commit()
        progress(100, f"Đăng lỗi: {str(e)[:300]}")
        return
    scheduled = bool(post.publish_at and post.publish_at > now())
    with session() as s:
        p = s.get(Post, post.id)
        p.url, p.video_id, p.notes, p.description = url, post.video_id, post.notes, post.description
        p.status = "da_hen_gio" if scheduled else "da_dang"
        s.add(p)
        if scheduled:
            row = s.get(Episode, episode_id)
            row.status, row.updated_at = "da_hen_gio", now()
            s.add(row)
        s.commit()
    if scheduled:
        progress(100, f"Đã tải lên, hẹn đăng {post.publish_at:%H:%M %d/%m}")
    else:
        mark_posted(post.id, url)
        progress(100, "Đã đăng lên YouTube")


# ---- chuỗi đăng ngay theo thứ tự ----
def series_episodes(group: str) -> list[Episode]:
    """Các tập của một nhóm ý tưởng theo thứ tự tập (bỏ tập đã hủy)."""
    with session() as s:
        return [e for e, _i in s.exec(select(Episode, Idea).where(Episode.idea_id == Idea.id, Idea.group == group)
                                      .order_by(Episode.id)) if not (e.status == "loi" and e.error == "Đã hủy")]


def _publish_series_now() -> None:
    """Nhóm trong publish.series_now: tập nào có video đã duyệt là đăng ngay, ĐÚNG THỨ TỰ tập, từng tập một
    (tập trước chưa lên kênh thì tập sau chờ), để cảnh cuối "tập sau" và Related video luôn trỏ tới tập đã có."""
    groups = config.get("publish.series_now") or []
    if not groups or not (registry.providers("publish").get("youtube") and _youtube_ok()):
        return
    if quota_left() <= 0:
        return
    for group in groups:
        for ep in series_episodes(group):
            post = _post_of(ep.id)
            if post and post.video_id and post.status in LIVE:
                continue                                   # tập này đã lên kênh: xét tập sau
            if post is None or ep.status != "san_sang_dang" or post.status == "dang_tai":
                break                                      # chưa có video duyệt, hoặc đang tải: giữ thứ tự, chờ
            quota_err = post.status == "loi" and any(k in (post.notes or "") for k in ("quotaExceeded", "uploadLimitExceeded"))
            if post.status not in ("nhap", "da_xuat", "cho_tai") and not quota_err:
                break                                      # lỗi khác hoặc tạm hoãn: để bạn xử lý
            try:
                start_upload(post.id, now_=True)
                log.info("Chuỗi %s: đăng ngay tập %s", group, ep.id)
            except RuntimeError as e:
                log.warning("Chuỗi %s: chưa đăng được tập %s: %s", group, ep.id, e)
            break


def _youtube_ok() -> bool:
    yt = registry.providers("publish").get("youtube")
    return bool(yt and yt.available()[0])


def playlist_episodes(playlist_id: str) -> list[int]:
    """Các tập của một playlist theo thứ tự tập (tập có bài mang playlist này, bỏ bản đã xóa khỏi kênh)."""
    with session() as s:
        return sorted({p.episode_id for p in s.exec(select(Post).where(Post.playlist_id == playlist_id, Post.status != "da_xoa"))})


def teased_episode(ep: Episode) -> int | None:
    """Tập được hẹn ở cảnh cuối kịch bản ("Tập sau sẽ rõ"): trường `next` = tên ý tưởng của tập đó."""
    nxt = (ep.script or {}).get("next") or ""
    if not nxt:
        return None
    with session() as s:
        row = s.exec(select(Episode).join(Idea, Episode.idea_id == Idea.id).where(Idea.title == nxt)).first()
    return row.id if row else None


def teaser_of(ep: Episode) -> int | None:
    """Tập đã hẹn tập này ở cảnh cuối kịch bản (ngược của teased_episode)."""
    with session() as s:
        idea = s.get(Idea, ep.idea_id)
        if not idea:
            return None
        for e in s.exec(select(Episode).where(Episode.script_json.contains(idea.title))):
            if e.id != ep.id and (e.script or {}).get("next") == idea.title:
                return e.id
    return None


def related_hint(ep: Episode, post: Post | None = None) -> dict | None:
    """'Related video' (video liên quan dưới Short) cho tập này. ƯU TIÊN tập được hẹn ở cảnh cuối kịch bản
    (người xem vừa nghe "tập sau sẽ rõ" phải bấm được đúng tập đó, kể cả khi nó ở playlist khác);
    không hẹn tập nào thì lấy tập KẾ TIẾP trong cùng playlist (tập cuối playlist thì không đặt).
    YouTube API không đặt được mục này: đặt tay trong Studio."""
    post = post or _post_of(ep.id)
    if not post or not post.playlist_id:
        return None
    target_id = teased_episode(ep)
    ids = playlist_episodes(post.playlist_id)
    if ep.id not in ids:
        return None
    i = ids.index(ep.id)
    if target_id is None:
        if i + 1 >= len(ids):
            return None
        target_id = ids[i + 1]
    nxt = _post_of(target_id)
    with session() as s:
        target = s.get(Episode, target_id)
    live = nxt if nxt and nxt.video_id and nxt.status in LIVE else None
    in_list = nxt.playlist_id if nxt else ""
    t_ids = playlist_episodes(in_list) if in_list else []
    n = t_ids.index(target_id) + 1 if target_id in t_ids else None
    return {"n": n, "self_n": i + 1, "total": len(ids), "title": (live.title if live else "") or target.title,
            "url": live.url if live else "", "video_id": live.video_id if live else "", "playlist": in_list,
            "teased": target_id == teased_episode(ep)}


def related_todo() -> list[dict]:
    """Việc đặt Related video còn thiếu, theo playlist và thứ tự tập: video đã lên kênh mà tập kế tiếp trong
    playlist cũng đã lên kênh, nhưng chưa đánh dấu là đã đặt đúng video đó."""
    names = _playlist_names()
    with session() as s:
        posts = list(s.exec(select(Post).where(Post.playlist_id != "", Post.video_id != "", Post.status.in_(LIVE))))
        public = {p.video_id: p.title for p in s.exec(select(Post).where(Post.video_id != "", Post.status == "da_dang"))}
    out = []
    for p in posts:
        with session() as s:
            ep = s.get(Episode, p.episode_id)
        hint = related_hint(ep, p)
        # cả hai phải công khai: Studio không cho chọn video chưa lên sóng
        if hint and hint["video_id"] in public and p.video_id in public and p.related_set != hint["video_id"]:
            out.append({"post": p, "n": hint["self_n"], "total": hint["total"],
                        "group": names.get(p.playlist_id, p.playlist_id), "to": hint,
                        "now": public.get(p.related_set, p.related_set)})
    return sorted(out, key=lambda r: (r["group"], r["n"]))


_related_lock = threading.Lock()


def sync_related(everything: bool = False) -> int:
    """Đọc Related video đang gắn trên kênh rồi ghi vào bài. Thường chỉ đọc các video app tưởng là chưa gắn;
    everything=True đọc mọi video công khai (nút Đồng bộ). Trả về số bài đổi."""
    from concurrent.futures import ThreadPoolExecutor

    from modules.publish.providers.youtube import related_video

    if not _related_lock.acquire(blocking=False):
        return 0
    try:
        if everything:
            with session() as s:
                todo = [(p.id, p.video_id) for p in s.exec(select(Post).where(Post.video_id != "", Post.status == "da_dang"))]
        else:
            todo = [(t["post"].id, t["post"].video_id) for t in related_todo()]
        with ThreadPoolExecutor(5) as pool:
            got = list(pool.map(lambda t: related_video(t[1]), todo))
        changed = 0
        with session() as s:
            for (pid, vid), found in zip(todo, got):
                p = s.get(Post, pid)
                if found is None or p is None or p.video_id != vid or p.related_set == found:
                    continue
                p.related_set = found
                s.add(p)
                changed += 1
            s.commit()
        log.info("Related video: đọc %s video, %s không đọc được, %s thay đổi", len(todo), got.count(None), changed)
        return changed
    finally:
        _related_lock.release()


def mark_related(post_id: int, video_id: str) -> None:
    with session() as s:
        p = s.get(Post, post_id)
        p.related_set = video_id
        s.add(p)
        s.commit()


def _sync_scheduled() -> None:
    """Bài hẹn giờ đã qua giờ đăng → coi là đã đăng (YouTube tự chuyển công khai).
    Bài tạm hoãn có hạn đã tới hạn → tiếp tục đăng. Bài chờ tải lên đã tới gần giờ → tải lên."""
    try:
        _publish_series_now()
    except Exception as e:  # noqa: BLE001
        log.warning("Đăng chuỗi lỗi: %s", e)
    with session() as s:
        on_channel = set(s.exec(select(Post.episode_id).where(Post.video_id != "", Post.status.in_(LIVE)))) - redo.redoing()
        waiting = sorted((p for p in s.exec(select(Post).where(Post.status == "cho_tai"))
                          if p.episode_id not in on_channel),               # tập đã có video trên kênh: không tải bản trùng
                         key=lambda p: _aware(p.publish_at) or now())       # bài lên sóng sớm tải trước
        upload_due = [p.id for p in waiting if may_upload(p.episode_id)]   # đang tạm ngừng tự đăng: các bài khác nằm yên
    for pid in upload_due[:quota_left()]:
        try:
            auto_upload(pid)
        except Exception as e:  # noqa: BLE001  (chưa kết nối YouTube, mất mạng…: lần sau thử lại)
            log.warning("Tải lên bài %s lỗi: %s", pid, e)
            with session() as s:
                p = s.get(Post, pid)
                p.notes = f"Tới giờ tải lên nhưng chưa tải được: {e}"
                s.add(p)
                s.commit()
    with session() as s:
        due = [p.id for p in s.exec(select(Post).where(Post.status == "da_hen_gio"))
               if p.publish_at and _aware(p.publish_at) <= now()]
        resume_due = [p.id for p in s.exec(select(Post).where(Post.status == "tam_hoan"))
                      if p.publish_at and _aware(p.publish_at) <= now()]
    for pid in due:
        with session() as s:
            url = s.get(Post, pid).url
        mark_posted(pid, url)
    for pid in resume_due:
        try:
            resume(pid)
        except Exception as e:  # noqa: BLE001  (mất mạng, hết hạn mức…: để lần sau thử lại, ghi lỗi lên bài)
            log.warning("Tiếp tục bài %s lỗi: %s", pid, e)
            with session() as s:
                p = s.get(Post, pid)
                p.notes = f"Tới hạn tạm hoãn nhưng chưa tiếp tục được: {e}"
                s.add(p)
                s.commit()


# ---- tạm hoãn ----
POSTPONE = {"3": 3, "7": 7, "forever": None}     # lựa chọn trên giao diện → số ngày (None = vô thời hạn)


def postpone(post_id: int, choice: str) -> str:
    """Tạm hoãn 3 ngày, 7 ngày hoặc vô thời hạn.
    - Video chưa từng công khai (đã hẹn giờ): dời giờ lên sóng ngay trên YouTube, YouTube tự đăng khi tới giờ.
    - Video đã công khai: chuyển Riêng tư; có hạn thì app tự cho công khai lại khi tới hạn (app phải đang chạy).
    - Bài chưa tải lên: không tự đăng cho tới hết hạn hoãn."""
    if choice not in POSTPONE:
        raise RuntimeError("Chọn tạm hoãn 3 ngày, 7 ngày hoặc vô thời hạn")
    days = POSTPONE[choice]
    with session() as s:
        p = s.get(Post, post_id)
    if p.status in ("dang_tai", "da_xoa"):
        raise RuntimeError("Bài đang tải lên hoặc đã bị xóa khỏi kênh: không tạm hoãn được")
    until = None
    if days:
        base = _aware(p.publish_at) if p.status == "da_hen_gio" and p.publish_at and _aware(p.publish_at) > now() else now()
        until = (base + timedelta(days=days)).replace(second=0, microsecond=0)
    status = "tam_hoan"
    if p.video_id:
        yt = _youtube()
        if p.status == "da_hen_gio" and until:
            yt.update_schedule(p.video_id, until, p.privacy or "public")   # chưa công khai lần nào: YouTube tự đăng
            status = "da_hen_gio"
        else:
            yt.update_schedule(p.video_id, None, "private")
    with session() as s:
        row = s.get(Post, post_id)
        row.status, row.publish_at = status, until
        if row.privacy == "private":
            row.privacy = config.get("publish.privacy", "public")
        keep = [n for n in (row.notes or "").splitlines() if n and n not in SYNC_NOTES and not n.startswith("Tạm hoãn")]
        keep.append(f"Tạm hoãn tới {until:%H:%M %d/%m}" if until else "Tạm hoãn vô thời hạn")
        row.notes = "\n".join(keep)
        s.add(row)
        s.commit()
    if until:
        return f"Đã tạm hoãn tới {until:%H:%M %d/%m}: tới giờ đó " + (
            "YouTube tự đăng" if status == "da_hen_gio" else "app tự tiếp tục (app cần đang chạy)")
    return "Đã tạm hoãn vô thời hạn: " + ("video để Riêng tư, " if p.video_id else "") + "bấm Tiếp tục khi muốn đăng"


def resume(post_id: int) -> str:
    """Hết tạm hoãn: video trên kênh thì cho lên sóng lại; bài chưa tải lên thì về hàng chờ (tự đăng nếu bật)."""
    with session() as s:
        p = s.get(Post, post_id)
    if p.status != "tam_hoan":
        raise RuntimeError("Bài này không đang tạm hoãn")
    keep = "\n".join(n for n in (p.notes or "").splitlines()
                     if n and n not in SYNC_NOTES and not n.startswith(("Tạm hoãn", "Tới hạn tạm hoãn")))
    if p.video_id:
        privacy = p.privacy if p.privacy in ("public", "unlisted") else config.get("publish.privacy", "public")
        _youtube().update_schedule(p.video_id, None, privacy)
        with session() as s:
            row = s.get(Post, post_id)
            row.notes, row.publish_at, row.privacy = keep, None, privacy
            s.add(row)
            s.commit()
        mark_posted(post_id, p.url)
        return "Video đã lên sóng lại"
    with session() as s:
        row = s.get(Post, post_id)
        row.status, row.notes, row.publish_at = "nhap", keep, next_slot(exclude_post=post_id)
        s.add(row)
        s.commit()
    with session() as s:
        ready = s.get(Episode, p.episode_id).status == "san_sang_dang"   # video đã được duyệt
    if ready and config.get("publish.auto", False):
        return "Hết tạm hoãn. " + auto_upload(post_id)
    return "Hết tạm hoãn: bài về mục Chưa đăng" + ("" if ready else " (video chưa duyệt nên chưa tự đăng)")


_sync_lock = threading.Lock()


def last_sync() -> datetime | None:
    at = config.get("publish.last_sync")
    return datetime.fromisoformat(at).astimezone() if at else None


def auto_sync(max_age_min: int | None = None) -> str:
    """Đồng bộ với kênh nếu lần trước đã cũ hơn max_age_min phút (mặc định publish.sync_minutes = 10).
    Mỗi lần tốn khoảng 10–20 đơn vị hạn mức API, nên không đồng bộ liên tục. Trả về thông báo ('' nếu chưa tới lượt)."""
    yt = registry.providers("publish").get("youtube")
    if not (yt and yt.available()[0]):
        return ""
    age = int(config.get("publish.sync_minutes", 10) if max_age_min is None else max_age_min)
    at = last_sync()
    if at and now() - at < timedelta(minutes=age):
        return ""
    if not _sync_lock.acquire(blocking=False):    # đang đồng bộ ở luồng khác
        return ""
    try:
        text = sync_channel()
        # chạy nền: đọc vài chục trang mất chừng nửa phút, không bắt trang Đăng bài phải chờ
        threading.Thread(target=sync_related, args=(max_age_min == 0,), name="related", daemon=True).start()
        return text + (", đang đọc Related video (tải lại trang sau nửa phút)" if max_age_min == 0 else "")
    except Exception as e:  # noqa: BLE001  (mất mạng, hết hạn mức: trang vẫn mở, lần sau thử lại)
        log.warning("Tự đồng bộ kênh lỗi: %s", e)
        return f"Chưa đồng bộ được với kênh: {e}"
    finally:
        _sync_lock.release()


def start_ticker(every: int = 300) -> None:
    """Mỗi `every` giây: cập nhật bài hẹn giờ đã lên sóng và tiếp tục bài tạm hoãn tới hạn;
    mỗi giờ đồng bộ với kênh một lần (video bị xóa, đổi chế độ, đổi giờ trên YouTube Studio)."""
    def loop():
        while True:
            time.sleep(every)
            try:
                _sync_scheduled()
            except Exception as e:  # noqa: BLE001
                log.warning("Kiểm tra lịch đăng lỗi: %s", e)
            auto_sync(60)
    threading.Thread(target=loop, name="publish-ticker", daemon=True).start()


def mark_posted(post_id: int, url: str) -> None:
    with session() as s:
        p = s.get(Post, post_id)
        ep = s.get(Episode, p.episode_id)
        idea = s.get(Idea, ep.idea_id)
        p.status, p.url = "da_dang", url.strip()
        if not redo.is_old(p):           # bản cũ lên sóng khi đang làm lại: không đụng trạng thái của tập
            ep.status, ep.updated_at = "da_dang", now()
        idea.status = "da_dang"
        s.add_all([p, ep, idea])
        s.commit()
    _comment_when_live(post_id)
    events.emit("post.published", ep.id, url=url)
