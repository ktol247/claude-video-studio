"""Phần chung của các công cụ dựng dùng explainer-video (github.com/doorlessai/explainer-video).
File bắt đầu bằng '_' nên không tự thành một lựa chọn; mỗi phong cách là một file explainer_<tên>.py.

Các bước:
  1. Chọn phong cách: cố định theo file, hoặc "auto" thì Claude chọn trong styles/INDEX.md theo chủ đề tập.
  2. Claude viết MỘT trang HTML dựng cả video (ExplainerStage, hàm thuần của t) theo STYLE.md + trang mẫu của phong cách.
     Dữ liệu cảnh, mốc thời gian, phụ đề được chèn sẵn thành window.CONTENT. Trang lưu theo nội dung kịch bản + phong cách,
     dựng lại thì dùng lại, không gọi Claude nữa.
  3. readcheck.mjs kiểm tra chữ tràn/chồng, khung trống; lỗi thì Claude sửa một lần.
  4. render-video.mjs chụp từng khung bằng Chromium không giao diện → picture.mp4.
  5. Ghép giọng đọc, chuẩn −14 LUFS bằng ffmpeg.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from jinja2 import Template

from core import config
from core.util import claude, run
from modules.render.base import Progress, RenderInput, RenderOutput, subtitle_cues

PAGE = config.ROOT / "modules" / "render" / "explainer_page"


def lib() -> Path:
    """Thư mục explainer-video: libs/explainer-video (nơi /cai-dat tải về); EXPLAINER_LIB trong .env nếu đặt ở chỗ khác."""
    if config.env("EXPLAINER_LIB"):
        return Path(config.env("EXPLAINER_LIB")).resolve()
    local = config.ROOT / "libs" / "explainer-video"
    return (local if local.exists() else config.ROOT.parent / "explainer-video").resolve()


def _chrome() -> str | None:
    """render-video.mjs chỉ tự tìm Chrome cài sẵn; máy chỉ có Chromium của Playwright (lemo-opuscar dùng) hoặc Edge."""
    if config.env("CHROME_PATH"):
        return config.env("CHROME_PATH")
    # Chromium của Playwright (lemo-opuscar cài): Windows, macOS, Linux
    caches = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright"),
              os.path.expanduser("~/Library/Caches/ms-playwright"), os.path.expanduser("~/.cache/ms-playwright")]
    found = sorted(p for c in caches for p in glob.glob(os.path.join(c, "chromium_headless_shell-*", "*", "chrome-headless-shell*"))
                   if os.path.basename(p) in ("chrome-headless-shell", "chrome-headless-shell.exe") and os.path.isfile(p))
    found += [p for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                          r"C:\Program Files\Google\Chrome\Application\chrome.exe") if os.path.exists(p)]
    return found[0] if found else None


def _env() -> dict:
    env = dict(os.environ)
    if _chrome():
        env["CHROME_PATH"] = _chrome()
    return env


def styles() -> list[str]:
    return sorted(p.parent.name for p in (lib() / "styles").glob("*/STYLE.md"))


class ExplainerRenderer:
    id = "explainer"
    name = "explainer-video"
    note = ""
    style = "auto"          # slug trong explainer-video/styles, hoặc "auto"

    # ——— sẵn sàng chưa ———
    def available(self):
        L = lib()
        if not (L / "core" / "render" / "render-video.mjs").exists():
            return False, f"Không thấy explainer-video ở {L} (đặt EXPLAINER_LIB trong .env)"
        if not (L / "node_modules" / "three").exists():
            return False, "explainer-video chưa cài thư viện: chạy npm install trong thư mục explainer-video"
        if self.style != "auto" and not (L / "styles" / self.style / "STYLE.md").exists():
            return False, f"explainer-video không có phong cách {self.style}"
        for tool in ("node", "ffmpeg", "claude"):
            if not shutil.which(tool):
                return False, f"Chưa cài {tool}"
        return True, ""

    # ——— 1. phong cách ———
    def pick_style(self, inp: RenderInput, cache: Path) -> str:
        if self.style != "auto":
            return self.style
        memo = cache / f"style-ep{inp.episode_id}.txt"
        if memo.exists():
            return memo.read_text(encoding="utf-8").strip()
        index = (lib() / "styles" / "INDEX.md").read_text(encoding="utf-8")
        story = "\n".join(f"- {s.voice}" for s in inp.scenes)
        reply = claude("Chọn MỘT phong cách hình hợp nhất cho video giải thích khoa học tiếng Việt khổ dọc này "
                       "(ưu tiên phong cách minh họa vật thật, cắt lớp, cơ chế; tránh phong cách dành cho SaaS, "
                       f"bảng số liệu, mạng xã hội).\n\nTiêu đề: {inp.title}\nLời đọc:\n{story}\n\n"
                       f"Danh mục phong cách:\n{index}\n\nChỉ trả lời đúng slug, không gì khác.",
                       model="sonnet", cwd=cache, timeout=300)
        slug = re.sub(r"[^a-z0-9-]", "", reply.strip().strip("`").split()[0].lower()) if reply.strip() else ""
        if slug not in styles():
            slug = "kurzgesagt-cosmos"
        memo.write_text(slug, encoding="utf-8")
        return slug

    # ——— 2. trang dựng ———
    def content(self, inp: RenderInput) -> dict:
        scenes = []
        for i, sc in enumerate(inp.scenes):
            t0 = 0.0 if i == 0 else sc.start
            t1 = inp.scenes[i + 1].start if i + 1 < len(inp.scenes) else inp.duration
            scenes.append({"id": sc.id, "t0": round(t0, 3), "t1": round(t1, 3), "voice": sc.voice,
                           "screen": sc.screen, "visual": sc.visual})
        cues = [{"start": c["t0"], "end": c["t1"], "text": c["text"]}
                for c in subtitle_cues(inp.scenes, words=inp.words)]
        return {"dur": round(inp.duration, 3), "title": inp.title, "safety": inp.safety, "trial": inp.trial,
                "scenes": scenes, "captions": cues}

    def prompt(self, inp: RenderInput, style: str, content: dict) -> str:
        sdir = lib() / "styles" / style
        demo = (sdir / "demo" / "index.html").read_text(encoding="utf-8")
        return Template((PAGE / "prompt.md").read_text(encoding="utf-8")).render(
            channel=inp.channel or "", style_id=style, episode_id=inp.episode_id,
            aspect="9:16" if inp.height > inp.width else "16:9", W=inp.width, H=inp.height, fps=inp.fps,
            dur=content["dur"], scenes=content["scenes"], safety=inp.safety, trial=inp.trial,
            style_md=(sdir / "STYLE.md").read_text(encoding="utf-8"), demo_html=demo[:60000])

    @staticmethod
    def _inject(html: str, content: dict) -> str:
        """Chèn window.CONTENT ngay đầu <head> (trước mọi script module)."""
        data = "<script>window.CONTENT = " + json.dumps(content, ensure_ascii=False).replace("</", "<\\/") + ";</script>"
        html = re.sub(r"<script>window\.CONTENT = .*?;</script>\s*", "", html, flags=re.S)
        m = re.search(r"<head[^>]*>", html, re.I)
        return html[:m.end()] + "\n" + data + html[m.end():] if m else data + "\n" + html

    def _ask(self, prompt: str, cwd: Path) -> str:
        reply = claude(prompt, model=config.get("render.illustration_model", "opus"), cwd=cwd, timeout=1500)
        m = re.search(r"```(?:html)?\s*(.*?)```", reply, re.S)
        return (m.group(1) if m else reply).strip()

    def _readcheck(self, html: Path, aspect: str) -> dict:
        p = subprocess.run(["node", "core/render/readcheck.mjs", str(html), "--aspect", aspect], cwd=lib(),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=_env(), timeout=600)
        m = re.search(r"\{.*\}", p.stdout, re.S)
        try:
            rep = json.loads(m.group(0)) if m else {}
        except ValueError:
            rep = {}
        if not rep:
            rep = {"passed": False, "error": (p.stderr or p.stdout)[-3000:]}
        return rep

    def build_page(self, inp: RenderInput, progress: Progress) -> tuple[Path, str, str]:
        cache = inp.out_dir.parent.parent / "illustrations"
        cache.mkdir(exist_ok=True)
        page = inp.out_dir / "page"
        page.mkdir(parents=True, exist_ok=True)
        html = page / "index.html"
        content = self.content(inp)
        aspect = "9:16" if inp.height > inp.width else "16:9"

        progress(4, "Chọn phong cách explainer-video")
        style = self.pick_style(inp, cache)
        key = hashlib.sha1(json.dumps([style, [[s["id"], s["voice"], s["visual"], round(s["t1"] - s["t0"], 1)]
                                               for s in content["scenes"]]], ensure_ascii=False).encode()).hexdigest()[:12]
        cached = cache / f"explainer-{key}.html"
        if cached.exists():
            html.write_text(self._inject(cached.read_text(encoding="utf-8"), content), encoding="utf-8")
            return html, style, f"Phong cách {style} · dùng lại trang đã vẽ cho kịch bản này"

        progress(8, f"Claude đang dựng cảnh theo phong cách {style}")
        prompt = self.prompt(inp, style, content)
        code = self._ask(prompt, cache)
        html.write_text(self._inject(code, content), encoding="utf-8")
        progress(24, "Kiểm tra chữ tràn, chồng, khung trống")
        rep = self._readcheck(html, aspect)
        if not rep.get("passed"):
            progress(26, "Sửa lỗi trang dựng")
            fix = (prompt + "\n\n## Bản trước chưa qua kiểm tra, hãy sửa và trả lại TOÀN BỘ trang\n\n```html\n" + code +
                   "\n```\n\nBáo cáo readcheck:\n```json\n" + json.dumps(rep, ensure_ascii=False)[:6000] + "\n```")
            code = self._ask(fix, cache)
            html.write_text(self._inject(code, content), encoding="utf-8")
            rep = self._readcheck(html, aspect)
        cached.write_text(code, encoding="utf-8")
        note = f"Phong cách {style}" + ("" if rep.get("passed") else " · readcheck còn cảnh báo, xem storyboard")
        return html, style, note

    # ——— 3. hình ảnh ———
    def picture(self, inp: RenderInput, html: Path, progress: Progress) -> Path:
        out = inp.out_dir / "picture.mp4"
        aspect = "9:16" if inp.height > inp.width else "16:9"
        progress(35, "Đang chụp từng khung hình (Chromium)")
        cmd = ["node", "core/render/render-video.mjs", str(html), "--aspect", aspect, "--fps", str(inp.fps),
               "--duration", f"{inp.duration:.3f}", "--out", out.as_posix()]
        p = subprocess.run(cmd, cwd=lib(), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=_env(), timeout=7200)
        if p.returncode != 0 or not out.exists():
            raise RuntimeError("explainer-video dựng hình lỗi:\n" + (p.stderr or p.stdout)[-3000:])
        return out

    # ——— toàn bộ ———
    def render(self, inp: RenderInput, progress: Progress) -> RenderOutput:
        inp.out_dir.mkdir(parents=True, exist_ok=True)
        html, style, note = self.build_page(inp, progress)
        picture = self.picture(inp, html, progress)
        progress(88, "Ghép giọng đọc, chuẩn −14 LUFS")
        video = inp.out_dir / "video.mp4"
        dur = f"{inp.duration:.3f}"
        if inp.voice_wav:
            run(["ffmpeg", "-y", "-v", "error", "-i", picture, "-i", inp.voice_wav,
                 "-af", "apad,loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2",
                 "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", dur,
                 "-movflags", "+faststart", video], timeout=900)
        else:
            shutil.copy2(picture, video)
        thumb = inp.out_dir / "thumb.jpg"
        first = inp.scenes[0] if inp.scenes else None
        at = (first.start + first.dur * .75) if first else min(2.0, inp.duration / 2)
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{at:.2f}", "-i", picture, "-frames:v", "1", "-q:v", "2", thumb])
        return RenderOutput(video=video, thumb=thumb if thumb.exists() else None, notes=note)
