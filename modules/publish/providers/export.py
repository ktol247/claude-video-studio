"""Nền tảng cấp 0: xuất gói đăng tay (video, ảnh bìa, phụ đề, post.txt) để bạn tự tải lên.

Nền tảng khác (YouTube API, TikTok…) là file khác trong providers/, cùng hàm publish(post, files, folder, progress=…).
"""
import shutil


class Export:
    id = "export"
    name = "Gói đăng tay"
    note = "Thư mục publish/ trong tập: kéo thả vào YouTube Studio"
    auto = False          # True: nền tảng tự đăng và trả về link

    def available(self):
        return True, ""

    def publish(self, post, files: dict, folder, **_) -> str:
        out = folder / "publish"
        out.mkdir(exist_ok=True)
        for name, src in files.items():
            if src and src.exists():
                shutil.copy2(src, out / name)
        tags = ", ".join(t.strip() for t in post.tags.split(",") if t.strip())
        (out / "post.txt").write_text(
            f"TIÊU ĐỀ\n{post.title}\n\nMÔ TẢ\n{post.description}\n\nTHẺ\n{tags}\n", encoding="utf-8")
        return ""        # chưa có link: bạn dán link sau khi đăng


PROVIDER = Export()
