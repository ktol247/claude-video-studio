"""Các phép kiểm tra tự động cơ bản. Mỗi phép kiểm tra trả về (đạt?, mô tả).

Thêm phép kiểm tra: viết thêm một hàm trong CHECKS, hoặc một file mới trong providers/ có PROVIDER.checks.
"""
import json

from core import config
from core.util import duration, run


def _video(ctx):
    return config.EPISODES / ctx["video"].path if ctx.get("video") else None


def has_video(ctx):
    v = _video(ctx)
    return bool(v and v.exists()), "Có file video"


def short_length(ctx):
    v = _video(ctx)
    d = duration(v)
    return d <= 180, f"Thời lượng {d:.1f} giây (Shorts tối đa 3 phút)"   # YouTube nhận Shorts khổ dọc tới 3 phút


def resolution(ctx):
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
               "-of", "csv=p=0", _video(ctx)]).strip()
    w, h = (int(x) for x in out.split(",")[:2])
    return (w, h) == (int(config.get("render.width", 1080)), int(config.get("render.height", 1920))), f"Khung hình {w}×{h}"


def screen_text_short(ctx):
    long = [s["id"] for s in ctx["script"]["scenes"] if len(s["screen"].split()) > 7]
    return not long, "Chữ trên màn hình tối đa 7 chữ" + (f" (quá dài: {', '.join(long)})" if long else "")


def has_sources(ctx):
    n = len([x for x in ctx["script"].get("sources", []) if x.get("url")])
    return n >= 1, f"Có {n} nguồn tham khảo"


def not_trial_voice(ctx):
    trial = json.loads(ctx["video"].meta_json).get("trial") if ctx.get("video") else False
    return not trial, "Giọng đọc dùng được cho kênh" if not trial else "Giọng chỉ để thử (edge-tts): không đăng lên kênh bật kiếm tiền"


class Basic:
    id = "basic"
    name = "Kiểm tra cơ bản"
    checks = [has_video, short_length, resolution, screen_text_short, has_sources, not_trial_voice]

    def available(self):
        return True, ""


PROVIDER = Basic()
