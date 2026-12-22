"""Dữ liệu chung của mọi module. Module chỉ trao đổi với nhau qua các bản ghi này và sự kiện."""
import json
from datetime import datetime
from typing import Optional

from sqlmodel import Field, SQLModel

IDEA_STATUS = {"chua_lam": "Chưa làm", "dang_lam": "Đang làm", "da_dang": "Đã đăng"}

EP_STATUS = {
    "cho": "Đang chờ",
    "viet_kich_ban": "Đang viết kịch bản",
    "duyet_kich_ban": "Chờ duyệt kịch bản",
    "doc_giong": "Đang đọc giọng",
    "dung_video": "Đang dựng video",
    "duyet_video": "Chờ duyệt video",
    "soan_bai": "Đang soạn bài",
    "san_sang_dang": "Sẵn sàng đăng",
    "da_hen_gio": "Đã hẹn giờ",
    "da_dang": "Đã đăng",
    "loi": "Lỗi",
}

POST_STATUS = {"nhap": "Bản nháp", "cho_tai": "Chờ tải lên (tự đăng)", "da_xuat": "Đã xuất gói, chờ đăng", "dang_tai": "Đang tải lên",
               "da_hen_gio": "Đã hẹn giờ", "da_dang": "Đã đăng", "loi": "Đăng lỗi"}

# Nhóm ý tưởng = tên playlist trên kênh: 4 playlist chủ đề Hán Việt (từ 21/12/2026); chuỗi tập nằm liền nhau trong playlist chủ đề
GROUPS = ["Thiên tượng kỳ thú", "Địa cầu kỳ bí", "Trí tuệ cổ nhân", "Khoa kỹ cổ kim"]


def now() -> datetime:
    """Giờ địa phương, có múi giờ (SQLModel bắt buộc)."""
    return datetime.now().astimezone().replace(microsecond=0)


class Idea(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    group: str = ""
    score: Optional[float] = None
    source: str = "nhập tay"
    status: str = "chua_lam"
    note: str = ""
    created_at: datetime = Field(default_factory=now)


class Episode(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    idea_id: int = Field(foreign_key="idea.id")
    title: str
    status: str = "cho"
    format: str = "short"
    dir: str = ""                       # thư mục trong episodes/
    script_json: str = ""               # kịch bản (JSON)
    choices_json: str = "{}"            # nhà cung cấp đã dùng cho tập này
    error: str = ""
    created_at: datetime = Field(default_factory=now)
    updated_at: datetime = Field(default_factory=now)

    @property
    def script(self) -> dict:
        return json.loads(self.script_json) if self.script_json else {}

    @property
    def choices(self) -> dict:
        return json.loads(self.choices_json or "{}")


class Asset(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id")
    kind: str                           # voice | video | thumb | srt | package
    path: str                           # đường dẫn tương đối trong episodes/
    meta_json: str = "{}"
    created_at: datetime = Field(default_factory=now)


class Job(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    kind: str
    episode_id: Optional[int] = None
    status: str = "queued"              # queued | running | done | error
    progress: int = 0
    message: str = ""
    created_at: datetime = Field(default_factory=now)
    finished_at: Optional[datetime] = None


class Post(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id")
    platform: str = "youtube"
    title: str = ""
    title_options_json: str = "[]"
    description: str = ""
    tags: str = ""
    status: str = "nhap"                # nhap | da_xuat | dang_tai | da_hen_gio | da_dang | loi
    url: str = ""
    publish_at: Optional[datetime] = None
    privacy: str = "public"             # public | unlisted | private (nền tảng tự đăng)
    playlist_id: str = ""
    video_id: str = ""
    notes: str = ""                     # bước phụ lỗi (ảnh bìa, phụ đề…) hoặc lỗi đăng
    video_asset_id: Optional[int] = None  # bản dựng chọn để đăng (Asset video); trống = bản mới nhất
    views: int = 0
    related_set: str = ""               # mã video đã đặt làm "Related video" trong Studio (API không đặt được: bạn đánh dấu)
    created_at: datetime = Field(default_factory=now)

    @property
    def title_options(self) -> list:
        return json.loads(self.title_options_json or "[]")


class Feedback(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    episode_id: int = Field(foreign_key="episode.id")
    at_sec: Optional[float] = None
    text: str
    resolved: bool = False
    created_at: datetime = Field(default_factory=now)


class Event(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    episode_id: Optional[int] = None
    payload_json: str = "{}"
    created_at: datetime = Field(default_factory=now)


class Setting(SQLModel, table=True):
    key: str = Field(primary_key=True)
    value_json: str
