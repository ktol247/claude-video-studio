"""Khuôn chung cho mọi dịch vụ giọng đọc. Thêm dịch vụ mới = thêm một file trong providers/ có PROVIDER."""
from pathlib import Path
from typing import Protocol

from core.util import run


class VoiceProvider(Protocol):
    id: str
    name: str
    note: str
    trial_only: bool          # True: chỉ để thử, không dùng cho kênh bật kiếm tiền

    def available(self) -> tuple[bool, str]: ...

    def voices(self) -> list[tuple[str, str]]: ...     # [(mã giọng, tên hiển thị)]

    def default_voice(self) -> str: ...

    def synth(self, text: str, voice: str, rate: str, out_wav: Path) -> None: ...


def to_wav(src: Path, dst: Path) -> None:
    """Chuẩn hóa mọi định dạng về WAV 48 kHz mono để các bước sau không phải đoán."""
    run(["ffmpeg", "-y", "-v", "error", "-i", src, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", dst])


def rate_to_float(rate: str) -> float:
    """'+8%' → 1.08"""
    try:
        return 1 + float(str(rate).strip().rstrip("%")) / 100
    except ValueError:
        return 1.0
