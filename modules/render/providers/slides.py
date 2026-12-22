"""Bản sơ khai (cấp 0): mỗi cảnh một khung hình tĩnh vẽ bằng Pillow, ghép với giọng bằng ffmpeg.

Mục đích: dây chuyền chạy trọn vòng ngay từ đầu, kiểm tra kịch bản, nhịp đọc, phụ đề, vùng an toàn.
Hình minh họa thật đến từ công cụ dựng cấp cao hơn (lemo-opuscar…), cắm vào sau.
"""
import importlib.util
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from core.util import run
from modules.render.base import Progress, RenderInput, RenderOutput

GROUND, MAIN, INK, ACCENT = "#DDF3EE", "#0E7C86", "#1D2B3A", "#FF8A3D"
_FONTS = Path("C:/Windows/Fonts")


def font(size: int, bold: bool = False):
    for name in (["arialbd.ttf", "seguisb.ttf"] if bold else ["arial.ttf", "segoeui.ttf"]) + ["DejaVuSans.ttf"]:
        for folder in (_FONTS, Path("/usr/share/fonts/truetype/dejavu")):
            if (folder / name).exists():
                return ImageFont.truetype(str(folder / name), size)
    return ImageFont.load_default(size)


def wrap(draw, text: str, f, width: int, max_lines: int = 99) -> list[str]:
    lines, cur = [], ""
    for word in text.split():
        test = f"{cur} {word}".strip()
        if draw.textlength(test, font=f) <= width or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(".,") + "…"
    return lines


def block(draw, lines, f, cx, top, fill, gap=1.18):
    h = int(f.size * gap)
    for i, ln in enumerate(lines):
        draw.text((cx, top + i * h), ln, font=f, fill=fill, anchor="ma")
    return top + len(lines) * h


class Slides:
    id = "slides"
    name = "Bản sơ khai (khung tĩnh)"
    note = "Chữ và mô tả hình trên nền màu; để duyệt nội dung và nhịp đọc"

    def available(self):
        ok = importlib.util.find_spec("PIL") is not None and shutil.which("ffmpeg") is not None
        return ok, "" if ok else "Cần Pillow và ffmpeg"

    def frame(self, inp: RenderInput, idx: int) -> Image.Image:
        W, H = inp.width, inp.height
        sc = inp.scenes[idx]
        img = Image.new("RGB", (W, H), GROUND)
        d = ImageDraw.Draw(img)
        # dải màu trên cùng và chân
        d.rectangle([0, 0, W, 230], fill=MAIN)
        d.rectangle([0, H - 640, W, H], fill="#C9EAE3")
        # tiến độ các cảnh (nằm dưới vùng bị che phía trên của Shorts)
        n = len(inp.scenes)
        seg = (W - 160) / n
        for i in range(n):
            x0 = 80 + i * seg
            d.rounded_rectangle([x0 + 4, 262, x0 + seg - 4, 274], 6, fill=ACCENT if i <= idx else "#B9DCD5")
        y = block(d, wrap(d, inp.title, font(40, True), W - 200, 2), font(40, True), W // 2, 300, MAIN)
        if inp.safety:
            fs = font(30, True)
            lines = wrap(d, "Lưu ý: " + inp.safety, fs, W - 240, 2)
            d.rounded_rectangle([90, y + 14, W - 90, y + 30 + len(lines) * 36], 14, fill="#FFE1CC")
            block(d, lines, fs, W // 2, y + 22, "#8A3300", gap=1.2)
        # chữ lớn trên màn hình
        fbig = font(92, True)
        big = wrap(d, sc.screen or " ", fbig, W - 180, 4)
        top = 760 - len(big) * 54
        block(d, big, fbig, W // 2, top, INK, gap=1.12)
        # mô tả hình (chỗ hình minh họa sẽ thay vào ở công cụ dựng cấp cao hơn)
        if sc.visual:
            fv = font(28)
            vl = wrap(d, "Hình: " + sc.visual, fv, W - 260, 3)
            d.rounded_rectangle([110, 905, W - 110, 925 + len(vl) * 34], 18, outline=MAIN, width=3)
            block(d, vl, fv, W // 2, 915, "#3D5A66", gap=1.2)
        # phụ đề: nằm trên vùng bị che phía dưới (670 px) của Shorts
        fs = font(44, True)
        sub = wrap(d, sc.voice, fs, W - 220, 3)
        bottom = H - 690
        top = bottom - len(sub) * 54 - 28
        d.rounded_rectangle([90, top, W - 90, bottom], 22, fill=INK)
        block(d, sub, fs, W // 2, top + 16, "#FFFFFF", gap=1.2)
        if inp.trial:
            d.text((W - 60, 120), "BẢN THỬ", font=font(44, True), fill="#FFD2C2", anchor="rm")
        if inp.channel:
            d.text((60, 120), inp.channel, font=font(40, True), fill="#FFFFFF", anchor="lm")
        return img

    def thumb(self, inp: RenderInput, path: Path) -> None:
        img = Image.new("RGB", (1280, 720), MAIN)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 600, 1280, 720], fill=ACCENT)
        f = font(84, True)
        lines = wrap(d, inp.title, f, 1120, 4)
        top = 300 - len(lines) * 48
        for i, ln in enumerate(lines):
            d.text((80, top + i * 98), ln, font=f, fill="#FFFFFF")
        if inp.channel:
            d.text((80, 660), inp.channel, font=font(44, True), fill=INK, anchor="lm")
        img.save(path, quality=90)

    def render(self, inp: RenderInput, progress: Progress) -> RenderOutput:
        frames = inp.out_dir / "frames"
        frames.mkdir(parents=True, exist_ok=True)
        lst = []
        for i, sc in enumerate(inp.scenes):
            progress(5 + 60 * (i + 1) // len(inp.scenes), f"Vẽ cảnh {i + 1}/{len(inp.scenes)}")
            p = frames / f"{sc.id}.png"
            self.frame(inp, i).save(p)
            nxt = inp.scenes[i + 1].start if i + 1 < len(inp.scenes) else inp.duration
            lst += [f"file '{p.as_posix()}'", f"duration {max(0.5, nxt - sc.start):.3f}"]
        lst.append(f"file '{(frames / (inp.scenes[-1].id + '.png')).as_posix()}'")
        (frames / "list.txt").write_text("\n".join(lst), encoding="utf-8")

        progress(70, "Ghép hình với giọng")
        video = inp.out_dir / "video.mp4"
        cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", frames / "list.txt"]
        if inp.voice_wav:
            cmd += ["-i", inp.voice_wav, "-af", "apad,loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k"]
        cmd += ["-vf", f"fps={inp.fps},format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-t", f"{inp.duration:.3f}", "-movflags", "+faststart", video]
        run(cmd, timeout=1200)

        thumb = inp.out_dir / "thumb.jpg"
        self.thumb(inp, thumb)
        return RenderOutput(video=video, thumb=thumb)


PROVIDER = Slides()
