"""Phần chung của các công cụ dựng dùng lemo-opuscar (file bắt đầu bằng '_' nên không tự thành một lựa chọn).

Các bước:
  1. Chép trang dựng (modules/render/lemo_page) vào renders/<id>/page/, ghi content.json (cảnh, mốc thời gian, phụ đề).
  2. Hình minh họa: Claude viết code vẽ cho từng cảnh theo bộ công cụ K (kit.js), kiểm tra bằng validate.mjs,
     sửa một lần nếu lỗi. Code được lưu theo nội dung kịch bản, nên đổi phong cách thì dùng lại, không gọi Claude nữa.
  3. lemo-opuscar chụp từng khung hình thành video (video.mjs), ảnh storyboard (still.mjs).
  4. Nhạc nền tạo bằng code (repo-shorts/tools/music.py), trộn dưới giọng đọc, rồi mux.sh chuẩn −14 LUFS.
"""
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

PAGE = config.ROOT / "modules" / "render" / "lemo_page"


def _ensure_sh() -> None:
    """mux.sh cần sh và các lệnh Unix của Git Bash. App mở từ PowerShell, lối tắt… thì PATH không có chúng:
    tìm thư mục usr/bin của Git rồi thêm vào PATH của app."""
    if shutil.which("sh"):
        return
    git = shutil.which("git")
    roots = [Path(git).resolve().parent.parent] if git else []
    roots += [Path(os.environ.get(k, "")) / "Git" for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for root in roots:
        usr_bin = root / "usr" / "bin"
        if (usr_bin / "sh.exe").exists():
            os.environ["PATH"] = str(usr_bin) + os.pathsep + os.environ.get("PATH", "")
            return


_ensure_sh()
BOX_W, BOX_H = 900, 560


def lib() -> Path:
    """Thư mục lemo-opuscar: libs/lemo-opuscar (nơi /cai-dat tải về); LEMO_LIB trong .env nếu đặt ở chỗ khác."""
    if config.env("LEMO_LIB"):
        return Path(config.env("LEMO_LIB")).resolve()
    local = config.ROOT / "libs" / "lemo-opuscar"
    return (local if local.exists() else config.ROOT.parent.parent / "lemo-opuscar").resolve()


def lib_python() -> Path:
    for p in (lib() / ".venv" / "Scripts" / "python.exe", lib() / ".venv" / "bin" / "python"):
        if p.exists():
            return p
    return Path(shutil.which("python") or "python")


def music_tool() -> Path:
    return Path(config.get("render.music_tool") or config.ROOT.parent.parent / "repo-shorts" / "tools" / "music.py").resolve()


class LemoRenderer:
    id = "lemo"
    name = "lemo-opuscar"
    note = ""
    style = "flat"
    workers = 4

    # ——— sẵn sàng chưa ———
    def available(self):
        L = lib()
        if not (L / "core" / "render" / "video.mjs").exists():
            return False, f"Không thấy lemo-opuscar ở {L} (đặt LEMO_LIB trong .env)"
        if not (L / "node_modules" / "playwright-core").exists():
            return False, "lemo-opuscar chưa cài thư viện: chạy setup.sh deps trong thư mục lemo-opuscar"
        if not shutil.which("node"):
            return False, "Chưa cài Node.js"
        if not shutil.which("sh"):
            return False, "Cần lệnh sh (Git Bash) để ghép tiếng"
        return True, ""

    # ——— 1. trang dựng + dữ liệu ———
    def build_page(self, inp: RenderInput) -> tuple[Path, dict]:
        page = inp.out_dir / "page"
        if page.exists():
            shutil.rmtree(page)
        shutil.copytree(PAGE, page, ignore=shutil.ignore_patterns("prompt.md", "validate.mjs"))
        scenes = []
        for i, sc in enumerate(inp.scenes):
            t0 = 0.0 if i == 0 else sc.start
            t1 = inp.scenes[i + 1].start if i + 1 < len(inp.scenes) else inp.duration
            scenes.append({"id": sc.id, "t0": round(t0, 3), "t1": round(t1, 3), "voice": sc.voice,
                           "screen": sc.screen, "visual": sc.visual})
        content = {
            "W": inp.width, "H": inp.height, "dur": round(inp.duration, 3), "style": self.style,
            "title": inp.title, "safety": inp.safety, "trial": inp.trial, "channel": inp.channel,
            "seed": inp.episode_id * 7919 + 13, "scenes": scenes, "cues": subtitle_cues(inp.scenes, words=inp.words), "words": inp.words,
        }
        (page / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=1), encoding="utf-8")
        return page, content

    # ——— 2. hình minh họa (dùng chung cho mọi phong cách) ———
    def illustrations(self, inp: RenderInput, page: Path, content: dict, progress: Progress) -> str:
        key = hashlib.sha1(json.dumps([[s["id"], s["voice"], s["visual"], round(s["t1"] - s["t0"], 1)]
                                       for s in content["scenes"]], ensure_ascii=False).encode()).hexdigest()[:12]
        cache = inp.out_dir.parent.parent / "illustrations"
        cache.mkdir(exist_ok=True)
        cached = cache / f"scenes-{key}.js"
        if cached.exists():
            shutil.copy2(cached, page / "scenes.js")
            return "Dùng lại hình minh họa đã vẽ cho kịch bản này"
        if not shutil.which("claude"):
            (page / "scenes.js").write_text("// chưa có Claude: các cảnh hiện mô tả hình\n", encoding="utf-8")
            return "Không có Claude: cảnh hiện mô tả hình thay cho hình vẽ"

        progress(8, "Claude đang vẽ hình minh họa cho từng cảnh")
        prompt = Template((PAGE / "prompt.md").read_text(encoding="utf-8")).render(scenes=content["scenes"], W=BOX_W, H=BOX_H)
        code = self._ask(prompt, cache)
        report = self._validate(page, code)
        if report["errors"] or report["missing"]:
            progress(20, "Sửa lỗi trong code hình minh họa")
            problems = "\n".join([f"- {k}: {v}" for k, v in report["errors"].items()] +
                                 [f"- {m}: thiếu hàm" for m in report["missing"]])
            fix = (prompt + "\n\n## Bản trước bị lỗi, hãy sửa và trả lại TOÀN BỘ code\n\n```js\n" + code +
                   "\n```\n\nLỗi:\n" + problems)
            code = self._ask(fix, cache)
            report = self._validate(page, code)
        bad = sorted(set(report["errors"]) | set(report["missing"]))
        if "_file" in bad:
            (page / "scenes.js").write_text("// code hình minh họa lỗi, đã bỏ\n", encoding="utf-8")
            return f"Code hình minh họa lỗi ({report['errors']['_file'][:200]}): các cảnh hiện mô tả hình"
        if bad:
            code += "\n" + "\n".join(f"delete ILLU[{json.dumps(b)}];" for b in bad)
        (page / "scenes.js").write_text(code, encoding="utf-8")
        shutil.copy2(page / "scenes.js", cached)
        return f"Hình minh họa: {len(content['scenes']) - len(bad)}/{len(content['scenes'])} cảnh" + (
            f" (cảnh {', '.join(bad)} hiện mô tả hình)" if bad else "")

    def _ask(self, prompt: str, cwd: Path) -> str:
        reply = claude(prompt, model=config.get("render.illustration_model", "opus"), cwd=cwd, timeout=900)
        m = re.search(r"```(?:js|javascript)?\s*(.*?)```", reply, re.S)
        return (m.group(1) if m else reply).strip()

    def _validate(self, page: Path, code: str) -> dict:
        (page / "scenes.js").write_text(code, encoding="utf-8")
        out = run(["node", PAGE / "validate.mjs", page / "content.json", page / "scenes.js"], timeout=120)
        return json.loads(out)

    # ——— 3. hình ảnh ———
    def picture(self, inp: RenderInput, page: Path, progress: Progress) -> Path:
        out = inp.out_dir / "picture.mp4"
        cmd = ["node", "core/render/video.mjs", page.as_posix(), "--size", f"{inp.width}x{inp.height}",
               "--fps", str(inp.fps), "--workers", str(self.workers), "--out", out.as_posix()]
        p = subprocess.Popen(cmd, cwd=lib(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             encoding="utf-8", errors="replace")
        done, total, tail = {}, round(inp.duration * inp.fps), []
        for line in p.stdout:
            tail = (tail + [line.rstrip()])[-15:]
            m = re.match(r"w(\d+) (\d+)/(\d+)", line.strip())
            if m:
                done[m.group(1)] = int(m.group(2))
                progress(35 + int(50 * min(1, sum(done.values()) / max(1, total))), "Đang chụp từng khung hình")
        if p.wait() != 0 or not out.exists():
            raise RuntimeError("lemo-opuscar dựng hình lỗi:\n" + "\n".join(tail))
        return out

    def storyboard(self, inp: RenderInput, page: Path, content: dict) -> list[Path]:
        board = inp.out_dir / "board"
        board.mkdir(exist_ok=True)
        times = [f"{min(s['t1'] - .3, s['t0'] + (s['t1'] - s['t0']) * .75):.2f}" for s in content["scenes"]]
        run(["node", "core/render/still.mjs", page.as_posix(), *times, "--size", f"{inp.width}x{inp.height}",
             "--out", board.as_posix(), "--prefix", "t_"], cwd=lib(), timeout=600)
        return sorted(board.glob("t_*.jpg"), key=lambda p: float(p.stem[2:]))

    # ——— 4. âm thanh ———
    def soundtrack(self, inp: RenderInput, page: Path) -> Path:
        mix = inp.out_dir / "mix.wav"
        music = None
        tool = music_tool()
        if tool.exists():
            (page / "out").mkdir(exist_ok=True)
            try:
                run([lib_python(), "-I", tool, page], timeout=600)
                music = page / "out" / "music.wav"
            except RuntimeError:
                music = None
        dur = f"{inp.duration:.3f}"
        if music and music.exists():
            graph = ("[0:a]aformat=channel_layouts=stereo,apad,asplit=2[v1][v2];"
                     "[1:a]aformat=channel_layouts=stereo,volume=0.35[m0];"
                     "[m0][v2]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350[m];"
                     "[v1][m]amix=inputs=2:duration=first:normalize=0[out]")
            run(["ffmpeg", "-y", "-v", "error", "-i", inp.voice_wav, "-i", music, "-filter_complex", graph,
                 "-map", "[out]", "-t", dur, "-ar", "48000", mix])
        else:
            run(["ffmpeg", "-y", "-v", "error", "-i", inp.voice_wav, "-af", "apad", "-t", dur, "-ar", "48000", "-ac", "2", mix])
        return mix

    # ——— toàn bộ ———
    def render(self, inp: RenderInput, progress: Progress) -> RenderOutput:
        progress(3, "Chuẩn bị trang dựng")
        page, content = self.build_page(inp)
        note = self.illustrations(inp, page, content, progress)
        progress(30, "Vẽ storyboard")
        board = self.storyboard(inp, page, content)
        picture = self.picture(inp, page, progress)
        progress(88, "Nhạc nền và ghép tiếng")
        mix = self.soundtrack(inp, page)
        video = inp.out_dir / "video.mp4"
        run(["sh", "core/render/mux.sh", picture.as_posix(), mix.as_posix(), video.as_posix(), str(inp.fps), "0"],
            cwd=lib(), timeout=900)
        thumb = inp.out_dir / "thumb.jpg"
        if board:
            shutil.copy2(board[0], thumb)
        return RenderOutput(video=video, thumb=thumb if thumb.exists() else None, notes=note)
