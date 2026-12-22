"""MẪU để thêm một công cụ dựng mới. File bắt đầu bằng '_' nên app bỏ qua.

Cách dùng:
  1. Chép file này thành providers/<ten_cong_cu>.py
  2. Đổi id, name, note; viết available() và render()
  3. Khởi động lại app: công cụ mới hiện trong ô "Công cụ dựng video" ở Kho ý tưởng, Cài đặt và trang duyệt.
"""
from modules.render.base import Progress, RenderInput, RenderOutput


class MyRenderer:
    id = "my_tool"
    name = "Công cụ của tôi"
    note = "Mô tả ngắn: hợp với loại video nào"

    def available(self):
        # Kiểm tra công cụ đã cài chưa, có khóa API chưa… Trả (False, "lý do") để app làm mờ lựa chọn.
        return True, ""

    def render(self, inp: RenderInput, progress: Progress) -> RenderOutput:
        # inp.scenes: từng cảnh với lời đọc, chữ màn hình, mô tả hình, mốc thời gian khớp với inp.voice_wav
        # Ghi mọi file vào inp.out_dir. Gọi progress(phần trăm, "đang làm gì") để app hiện tiến độ.
        video = inp.out_dir / "video.mp4"
        ...
        return RenderOutput(video=video, thumb=None)


# Bỏ comment dòng dưới khi công cụ đã chạy được:
# PROVIDER = MyRenderer()
