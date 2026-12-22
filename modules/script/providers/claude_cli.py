"""Viết kịch bản bằng Claude Code chạy ngầm (`claude -p`), dùng gói Claude của bạn."""
import shutil

from jinja2 import Template

from core import config
from core.util import claude, extract_json


def lessons(limit: int = 8000) -> str:
    """Các cải tiến đang áp dụng trong CLAUDE.md của dự án (ghi tay hoặc nhờ Claude ghi sau mỗi lần xem số liệu kênh).
    Chỉ lấy mục "## Đang áp dụng", để kịch bản mới tự làm theo bài học của các tập trước."""
    path = config.ROOT / "CLAUDE.md"
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    start = text.find("## Đang áp dụng")
    if start < 0:
        return ""
    end = text.find("\n## ", start + 5)
    return text[start:end if end > 0 else None].split("\n", 1)[-1].strip()[:limit]


class ClaudeCLI:
    id = "claude_cli"
    name = "Claude (gói Claude Code)"
    note = "Viết theo khuôn trong modules/script/templates/"

    def available(self):
        ok = shutil.which("claude") is not None
        return ok, "" if ok else "Chưa cài Claude Code"

    def write(self, topic: str, group: str, seconds: int, cwd, prev: str = "", upcoming: list[str] | None = None,
              following: str = "", template: str = "") -> dict:
        name = template or config.get("script.template", "explainer5")
        tpl = (config.ROOT / "modules" / "script" / "templates" / f"{name}.md").read_text(encoding="utf-8")
        prompt = Template(tpl).render(topic=topic, group=group, seconds=seconds, words=int(seconds * float(config.get("script.words_per_second", 4.0))),
                                      prev=prev, upcoming=upcoming or [], following=following, lessons=lessons())
        reply = claude(prompt, model=config.get("script.model", "opus"), cwd=cwd, timeout=900)
        (cwd / "script.raw.txt").write_text(reply, encoding="utf-8")
        return extract_json(reply)


PROVIDER = ClaudeCLI()
