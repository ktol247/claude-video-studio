"""Sự kiện giữa các module. Module phát sự kiện, module khác nghe; không module nào gọi thẳng module khác.

Mỗi sự kiện được lưu vào bảng Event để xem lại lịch sử của một tập.
"""
import json
import logging

from blinker import Namespace

from core.db import session
from core.models import Event

log = logging.getLogger("events")
_signals = Namespace()


def emit(name: str, episode_id: int | None = None, **payload) -> None:
    with session() as s:
        s.add(Event(name=name, episode_id=episode_id, payload_json=json.dumps(payload, ensure_ascii=False)))
        s.commit()
    log.info("sự kiện %s (tập %s)", name, episode_id)
    _signals.signal(name).send(episode_id, **payload)


def on(name: str):
    """Trang trí một hàm nghe sự kiện: @on('script.approved') def f(episode_id, **payload): ..."""

    def deco(fn):
        _signals.signal(name).connect(fn, weak=False)
        return fn

    return deco
