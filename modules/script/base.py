"""Khuôn kịch bản chung. Mọi người viết (Claude, viết tay…) đều phải trả về đúng khuôn này;
mọi module sau (giọng, dựng, duyệt) chỉ đọc khuôn này.

{
  "title": "Vì sao tro bếp và mỡ thành xà phòng?",
  "scenes": [
    {"id": "s1", "voice": "lời đọc", "screen": "chữ lớn trên màn hình", "visual": "mô tả hình cho người vẽ"}
  ],
  "sources": [{"title": "…", "url": "…"}],
  "safety": "cảnh báo an toàn, hoặc rỗng",
  "comment": "câu hỏi mời người xem bình luận (đăng thành bình luận đầu tiên và dòng đầu mô tả), hoặc rỗng"
}
"""
from typing import Protocol


class ScriptWriter(Protocol):
    id: str
    name: str

    def available(self) -> tuple[bool, str]: ...

    def write(self, topic: str, group: str, seconds: int, cwd, prev: str = "", upcoming: list[str] | None = None,
              following: str = "", template: str = "") -> dict: ...
    # prev: tiêu đề tập ngay trước; upcoming: ý tưởng chưa làm; following: ý tưởng của tập đã tạo và sẽ lên sóng ngay sau
    # (có thì cảnh cuối giới thiệu tập đó; không có thì chỉ hẹn "tập sau" khi có ý tưởng nối tiếp).


def normalize(data: dict, fallback_title: str = "") -> dict:
    """Kiểm tra và làm sạch kịch bản; ném lỗi rõ ràng nếu thiếu phần bắt buộc."""
    if not isinstance(data, dict):
        raise ValueError("Kịch bản phải là một đối tượng JSON")
    scenes = data.get("scenes") or []
    if not scenes:
        raise ValueError("Kịch bản không có cảnh nào")
    clean = []
    for n, sc in enumerate(scenes, 1):
        voice = str(sc.get("voice", "")).strip()
        if not voice:
            raise ValueError(f"Cảnh {n} thiếu lời đọc")
        clean.append({
            "id": f"s{n}",
            "voice": voice,
            "screen": str(sc.get("screen", "")).strip(),
            "visual": str(sc.get("visual", "")).strip(),
        })
    sources = [
        {"title": str(x.get("title", "")).strip(), "url": str(x.get("url", "")).strip()}
        for x in (data.get("sources") or []) if isinstance(x, dict)
    ]
    return {
        "title": str(data.get("title") or fallback_title).strip(),
        "scenes": clean,
        "sources": sources,
        "safety": str(data.get("safety") or "").strip(),
        "next": str(data.get("next") or "").strip(),   # ý tưởng được hẹn ở cảnh cuối ("tập sau"), rỗng nếu không hẹn
        "comment": str(data.get("comment") or "").strip(),   # câu hỏi mời bình luận
    }
