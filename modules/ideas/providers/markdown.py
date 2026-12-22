"""Nguồn ý tưởng: file ideas.md (bảng Markdown, mỗi phần '## <nhóm>' là một nhóm chủ đề)."""
import re

from core import config


class MarkdownIdeas:
    id = "markdown"
    name = "File ideas.md"
    note = "Đọc các bảng trong ideas.md"

    def available(self):
        ok = (config.ROOT / "ideas.md").exists()
        return ok, "" if ok else "Không có file ideas.md"

    def fetch(self) -> list[dict]:
        items, group = [], ""
        for line in (config.ROOT / "ideas.md").read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                group = line[3:].strip()
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 2 and re.fullmatch(r"\d+", cells[0]):
                items.append({"title": cells[1], "group": group})
        return items


PROVIDER = MarkdownIdeas()
