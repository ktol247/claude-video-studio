"""Tiện ích dùng chung: tên thư mục không dấu, chạy lệnh, đo thời lượng, gọi Claude."""
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path


def slug(text: str, limit: int = 48) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:limit].strip("-") or "tap"


def run(cmd: list, cwd: Path | None = None, timeout: int = 600, input_text: str | None = None) -> str:
    p = subprocess.run(
        [str(c) for c in cmd], cwd=cwd, input=input_text, capture_output=True,
        text=True, encoding="utf-8", errors="replace", timeout=timeout,
    )
    if p.returncode != 0:
        raise RuntimeError(f"{Path(str(cmd[0])).name} lỗi ({p.returncode}): {(p.stderr or p.stdout)[-1500:]}")
    return p.stdout


def duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(out.strip())


def claude(prompt: str, model: str = "sonnet", cwd: Path | None = None, timeout: int = 600) -> str:
    """Gọi Claude Code chạy ngầm (dùng gói Claude của bạn). Trả về văn bản trả lời."""
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("Không tìm thấy lệnh 'claude'. Cài Claude Code hoặc chọn nhà cung cấp khác trong Cài đặt.")
    out = run([exe, "-p", "--output-format", "json", "--model", model], cwd=cwd, timeout=timeout, input_text=prompt)
    data = json.loads(out)
    if data.get("is_error"):
        raise RuntimeError(f"Claude báo lỗi: {data.get('result')}")
    return data.get("result", "")


def extract_json(text: str):
    """Lấy khối JSON đầu tiên trong câu trả lời (Claude đôi khi bọc trong ```json)."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    starts = [i for i in (text.find("{"), text.find("[")) if i >= 0]
    if not starts:
        raise ValueError("Câu trả lời không có JSON")
    start = min(starts)
    end = max(text.rfind("}"), text.rfind("]"))
    return json.loads(text[start : end + 1])
