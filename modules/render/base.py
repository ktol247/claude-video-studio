"""KHUÔN CHUNG CHO MỌI CÔNG CỤ DỰNG VIDEO.

Mọi công cụ (bản sơ khai Pillow, lemo-opuscar, HyperFrames, Motion, MoneyPrinterTurbo…) nhận CÙNG MỘT
RenderInput và trả về CÙNG MỘT RenderOutput. Vì vậy:
  - đổi công cụ không phải sửa kịch bản, giọng đọc hay bất kỳ module nào khác;
  - mỗi công cụ ghi vào thư mục riêng renders/<id công cụ>/, nên dựng một tập bằng nhiều công cụ để so sánh;
  - phụ đề .srt, kiểm tra, đăng bài… do module dùng chung làm, công cụ dựng chỉ lo hình.

Thêm công cụ mới: chép providers/_template.py thành providers/<ten>.py, sửa hàm render(). Xong.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Protocol


@dataclass
class Scene:
    id: str
    voice: str            # lời đọc (cũng là phụ đề)
    screen: str           # chữ lớn trên màn hình
    visual: str           # mô tả hình cho người/công cụ vẽ
    start: float          # giây bắt đầu trong voice.wav
    end: float            # giây kết thúc lời đọc của cảnh

    @property
    def dur(self) -> float:
        return self.end - self.start


@dataclass
class RenderInput:
    episode_id: int
    title: str
    scenes: list[Scene]
    voice_wav: Path | None        # None nếu video không có giọng
    duration: float               # tổng thời lượng video (giây)
    width: int
    height: int
    fps: int
    out_dir: Path                 # renders/<id công cụ>/ — công cụ ghi mọi thứ vào đây
    safety: str = ""              # cảnh báo an toàn phải hiện trên màn hình
    trial: bool = False           # True: giọng chỉ để thử → phải đóng dấu "BẢN THỬ"
    channel: str = ""
    words: list = field(default_factory=list)   # [{scene, w, t0, t1}] thời điểm từng chữ (words.json); trống = chia theo ký tự
    extra: dict = field(default_factory=dict)   # chỗ cho tùy chọn riêng của từng công cụ (phong cách, màu…)


@dataclass
class RenderOutput:
    video: Path                   # .mp4, H.264 + AAC, đã có tiếng
    thumb: Path | None = None     # ảnh bìa 1280×720 (.jpg); None thì module tự cắt một khung hình
    notes: str = ""


Progress = Callable[[int, str], None]


def _cues_from_words(words: list, max_words: int) -> list[dict]:
    """Phụ đề theo mốc từng chữ: ngắt ở dấu câu, chuyển cảnh, chỗ nghỉ > 0,25 s; cụm dài chia đều ≤ max_words chữ.
    Mỗi cụm hiện từ chữ đầu tới hết chữ cuối, giữ thêm qua khoảng nghỉ ngắn (tối đa 0,5 s, không đè cụm sau)."""
    phrases, cur = [], []
    for i, w in enumerate(words):
        prev = words[i - 1] if i else None
        if cur and (prev["scene"] != w["scene"] or prev["w"].rstrip("\"'”’)").endswith(tuple(",.;:!?…"))
                    or w["t0"] - prev["t1"] > 0.25):
            phrases.append(cur)
            cur = []
        cur.append(w)
    if cur:
        phrases.append(cur)
    groups = []
    for ph in phrases:
        k = -(-len(ph) // max_words)
        base, rem, i = len(ph) // k, len(ph) % k, 0
        for g in range(k):
            n = base + (1 if g < rem else 0)
            groups.append(ph[i:i + n])
            i += n
    cues = []
    for j, g in enumerate(groups):
        t1 = g[-1]["t1"] + 0.5
        if j + 1 < len(groups):
            t1 = min(t1, groups[j + 1][0]["t0"] - 0.02)
        cues.append({"t0": round(g[0]["t0"], 3), "t1": round(max(t1, g[-1]["t1"]), 3),
                     "text": " ".join(w["w"] for w in g)})
    return cues


def subtitle_cues(scenes: list[Scene], max_words: int = 10, words: list | None = None) -> list[dict]:
    """Chia lời đọc thành các đoạn phụ đề ngắn [{t0, t1, text}]. Có mốc từng chữ (words.json) thì theo đúng lúc
    đọc (khớp cả chỗ ngắt nghỉ), không thì chia thời gian theo số ký tự.
    Dùng chung cho phụ đề in trên hình (nếu công cụ có) và file .srt, nên hai thứ luôn khớp nhau."""
    import re

    if words:
        return _cues_from_words(words, min(max_words, 7))
    cues = []
    for sc in scenes:
        parts = [p.strip() for p in re.split(r"(?<=[.,!?;:])\s+", sc.voice) if p.strip()]
        chunks = []
        for p in parts:
            words = p.split()
            while words:
                chunks.append(" ".join(words[:max_words]))
                words = words[max_words:]
        total = sum(len(c) for c in chunks) or 1
        t = sc.start
        for c in chunks:
            d = sc.dur * len(c) / total
            cues.append({"t0": round(t, 3), "t1": round(t + d, 3), "text": c})
            t += d
    return cues


class Renderer(Protocol):
    id: str
    name: str
    note: str

    def available(self) -> tuple[bool, str]: ...

    def render(self, inp: RenderInput, progress: Progress) -> RenderOutput: ...
