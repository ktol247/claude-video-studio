"""Viết tay: tạo khung 5 phần trống để bạn điền trong trang duyệt kịch bản."""


class Manual:
    id = "manual"
    name = "Tự viết tay"
    note = "Tạo khung 5 phần, bạn điền trong app"

    def available(self):
        return True, ""

    def write(self, topic: str, group: str, seconds: int, cwd, prev: str = "", upcoming: list[str] | None = None,
              following: str = "", template: str = "") -> dict:
        parts = [
            ("Câu hỏi mở đầu", f"{topic}?"),
            ("Hiện tượng", "Chuyện gì xảy ra?"),
            ("Nguyên lý", "Vì sao lại như vậy?"),
            ("Liên hệ", "Người xưa đã biết từ bao giờ?"),
            ("Câu hỏi kết", "Tập sau: …"),
        ]
        return {
            "title": topic,
            "scenes": [{"voice": f"({p}) Điền lời đọc ở đây.", "screen": s, "visual": ""} for p, s in parts],
            "sources": [],
            "safety": "",
        }


PROVIDER = Manual()
