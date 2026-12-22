"""Giao diện dùng chung: mỗi module có thư mục templates/<module>/ riêng, khung trang chung ở web/templates."""
import json

from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader

from core import config
from core.models import EP_STATUS, GROUPS, IDEA_STATUS, POST_STATUS

_dirs = [config.ROOT / "web" / "templates"] + sorted(
    p for p in (config.ROOT / "modules").glob("*/templates") if p.is_dir()
)
templates = Jinja2Templates(directory=str(_dirs[0]))
templates.env.loader = ChoiceLoader([FileSystemLoader(str(d)) for d in _dirs])
templates.env.globals.update(POST_STATUS=POST_STATUS, EP_STATUS=EP_STATUS, IDEA_STATUS=IDEA_STATUS, GROUPS=GROUPS, cfg=config.get)


# số phiên bản của file tĩnh (thời điểm sửa) gắn vào link: sửa CSS xong trình duyệt tự tải bản mới, không dùng bản cũ trong bộ nhớ đệm
templates.env.globals["asset_v"] = lambda name: int((config.ROOT / "web" / "static" / name).stat().st_mtime)

templates.env.filters["fromjson_renderer"] = lambda s: json.loads(s or "{}").get("renderer_name", "?")


def page(request, name: str, **ctx):
    # Mở trong hộp thoại (htmx) → chỉ trả phần nội dung; mở thẳng URL → cả trang có khung.
    ctx.setdefault("layout", "_dialog.html" if request.headers.get("HX-Request") else "base.html")
    return templates.TemplateResponse(request, name, ctx)
