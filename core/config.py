"""Cấu hình: config.yaml (mặc định) + bảng Setting trong studio.db (chọn trong app) + .env (khóa bí mật)."""
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
EPISODES = ROOT / "episodes"
TMP = ROOT / "tmp"
EPISODES.mkdir(exist_ok=True)
TMP.mkdir(exist_ok=True)

load_dotenv(ROOT / ".env")

with open(ROOT / "config.yaml", encoding="utf-8") as f:
    CONFIG: dict = yaml.safe_load(f) or {}


def env(key: str, default: str = "") -> str:
    return os.environ.get(key, default).strip()


def get(path: str, default=None):
    """Đọc một giá trị theo đường dẫn 'a.b.c'. Giá trị chọn trong app (bảng Setting) thắng config.yaml."""
    from core.db import read_setting  # tránh import vòng

    saved = read_setting(path)
    if saved is not None:
        return saved
    node = CONFIG
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return default
        node = node[part]
    return node
