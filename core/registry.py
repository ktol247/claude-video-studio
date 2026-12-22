"""Sổ nhà cung cấp: tự tìm mọi file trong modules/<module>/providers/ có biến PROVIDER.

Thêm một công cụ mới = thêm một file; app tự hiện nó trong danh sách chọn.
Mỗi PROVIDER có ít nhất: id, name, và available() -> (bool, lý do).
"""
import importlib
import logging
from functools import cache

from core import config

log = logging.getLogger("registry")


@cache
def providers(module: str) -> dict:
    found = {}
    folder = config.ROOT / "modules" / module / "providers"
    for path in sorted(folder.glob("*.py")):
        if path.stem.startswith("_"):
            continue
        try:
            mod = importlib.import_module(f"modules.{module}.providers.{path.stem}")
        except Exception as e:  # noqa: BLE001
            log.warning("không nạp được %s: %s", path, e)
            continue
        p = getattr(mod, "PROVIDER", None)
        if p is not None:
            found[p.id] = p
    return found


def chosen(module: str, override: str | None = None):
    """Nhà cung cấp cho module: lựa chọn riêng của tập (override) > lựa chọn trong app > config.yaml."""
    items = providers(module)
    pid = override or config.get(f"providers.{module}")
    if pid not in items:
        raise RuntimeError(f"Không có nhà cung cấp '{pid}' cho module {module}. Có: {', '.join(items)}")
    return items[pid]


def for_episode(module: str, episode):
    """Nhà cung cấp mà một tập cụ thể dùng (chọn lúc bấm 'Tạo video' hoặc 'Dựng lại bằng…')."""
    return chosen(module, episode.choices.get(module))


def options(module: str) -> list[dict]:
    """Danh sách để hiện trong ô chọn của app."""
    out = []
    for p in providers(module).values():
        ok, why = p.available()
        out.append({"id": p.id, "name": p.name, "ok": ok, "why": why, "note": getattr(p, "note", "")})
    return out
