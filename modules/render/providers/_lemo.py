"""Phần chung của các công cụ dựng dùng lemo-opuscar (file bắt đầu bằng '_' nên không tự thành một lựa chọn).

Các bước:
  1. Chép trang dựng (modules/render/lemo_page) vào renders/<id>/page/, ghi content.json (cảnh, mốc thời gian, phụ đề).
  2. Hình minh họa: Claude viết code vẽ cho từng cảnh theo bộ công cụ K (kit.js), kiểm tra bằng validate.mjs,
     sửa một lần nếu lỗi. Code được lưu theo nội dung kịch bản, nên đổi phong cách thì dùng lại, không gọi Claude nữa.
     Khâu này là việc 'draw' riêng, nhiều tập vẽ cùng lúc (draw()); kết quả để ở illustrations/scenes-<khóa>.dung.js cho khâu dựng.
  3. lemo-opuscar chụp từng khung hình thành video (video.mjs), ảnh storyboard (still.mjs).
  4. Nhạc nền tạo bằng code (repo-shorts/tools/music.py), trộn dưới giọng đọc, rồi mux.sh chuẩn −14 LUFS.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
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
_SHOTS = threading.Lock()       # nhiều tập vẽ cùng lúc: mỗi lần chỉ một tập mở trình duyệt chụp khung hình để soát
BOX_W, BOX_H = 1080, 1920      # bố cục 'full': hình phủ kín khung dọc (render.layout trong config.yaml)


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
    def build_page(self, inp: RenderInput, name: str = "page") -> tuple[Path, dict]:
        page = inp.out_dir / name
        if page.exists():
            shutil.rmtree(page)
        shutil.copytree(PAGE, page, ignore=shutil.ignore_patterns("prompt.md", "validate.mjs"))
        content = self._content(inp)
        (page / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=1), encoding="utf-8")
        return page, content

    def _content(self, inp: RenderInput) -> dict:
        scenes = []
        for i, sc in enumerate(inp.scenes):
            t0 = 0.0 if i == 0 else sc.start
            t1 = inp.scenes[i + 1].start if i + 1 < len(inp.scenes) else inp.duration
            scenes.append({"id": sc.id, "t0": round(t0, 3), "t1": round(t1, 3), "voice": sc.voice,
                           "screen": sc.screen, "visual": sc.visual})
        return {
            "W": inp.width, "H": inp.height, "dur": round(inp.duration, 3), "style": self.style,
            "title": inp.title, "safety": inp.safety, "trial": inp.trial, "channel": inp.channel,
            "layout": config.get("render.layout", "full"), "seed": inp.episode_id * 7919 + 13, "scenes": scenes, "cues": subtitle_cues(inp.scenes, words=inp.words), "words": inp.words,
        }

    # ——— 2. hình minh họa (dùng chung cho mọi phong cách) ———
    def _cache(self, inp: RenderInput, content: dict) -> tuple[Path, str]:
        """Thư mục hình đã vẽ của tập và khóa theo nội dung kịch bản + nhịp đọc."""
        key = hashlib.sha1(json.dumps([[s["id"], s["voice"], s["visual"], round(s["t1"] - s["t0"], 1)]
                                       for s in content["scenes"]], ensure_ascii=False).encode()).hexdigest()[:12]
        if content["layout"] == "full":
            key = "full-" + key          # hình vẽ cho khung kín không dùng lẫn với hình của ô 900×560 cũ
        cache = inp.out_dir.parent.parent / "illustrations"
        cache.mkdir(exist_ok=True)
        return cache, key

    def _drawn(self, inp: RenderInput, content: dict) -> Path:
        cache, key = self._cache(inp, content)
        return cache / f"scenes-{key}.dung.js"

    def needs_drawing(self, inp: RenderInput) -> bool:
        """Chưa có hình cho kịch bản này: phải qua khâu vẽ trước khi dựng."""
        content = self._content(inp)
        cache, key = self._cache(inp, content)
        return not (cache / f"scenes-{key}.js").exists() and not self._drawn(inp, content).exists()

    def draw(self, inp: RenderInput, progress: Progress) -> str:
        """Khâu vẽ hình, chạy riêng trong trang tạm (không đụng trang của khâu dựng)."""
        page, content = self.build_page(inp, "page-ve")
        note = self.illustrations(inp, page, content, progress)
        out = self._drawn(inp, content)
        out.with_suffix(".txt").write_text(note, encoding="utf-8")
        shutil.copy2(page / "scenes.js", out)
        shutil.rmtree(page, ignore_errors=True)
        return note

    def illustrations(self, inp: RenderInput, page: Path, content: dict, progress: Progress) -> str:
        cache, key = self._cache(inp, content)
        cached, draft = cache / f"scenes-{key}.js", cache / f"scenes-{key}.nhap.js"
        if cached.exists():
            shutil.copy2(cached, page / "scenes.js")
            return "Dùng lại hình minh họa đã vẽ cho kịch bản này"
        if draft.exists():          # đã vẽ xong, chỉ còn bước tự soát
            shutil.copy2(draft, page / "scenes.js")
            return self._finish(inp, page, content, cache, draft, cached, "Hình minh họa đã vẽ", progress)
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
        shutil.copy2(page / "scenes.js", draft)
        note = f"Hình minh họa: {len(content['scenes']) - len(bad)}/{len(content['scenes'])} cảnh" + (
            f" (cảnh {', '.join(bad)} hiện mô tả hình)" if bad else "")
        return self._finish(inp, page, content, cache, draft, cached, note, progress)

    def _finish(self, inp, page: Path, content: dict, cache: Path, draft: Path, cached: Path, note: str, progress: Progress) -> str:
        """Tự soát: Claude xem khung hình thật của bản nháp rồi sửa code. Bước này lỗi thì dùng nguyên bản nháp."""
        if content["layout"] == "full" and config.get("render.self_review", True):
            progress(22, "Claude đang tự soát hình đã vẽ")
            code = draft.read_text(encoding="utf-8")
            try:
                better = self._review(inp, page, content, cache, code)
                report = self._validate(page, better)
                if report["errors"] or report["missing"]:
                    raise RuntimeError(f"bản sửa lỗi: {report}"[:300])
                note += ", đã tự soát"
            except Exception as e:  # noqa: BLE001
                (page / "scenes.js").write_text(code, encoding="utf-8")
                note += f", tự soát không xong ({str(e)[:200]})"
                return note           # chưa ghi bản chính thức: lần dựng sau soát lại
        shutil.copy2(page / "scenes.js", cached)
        return note

    def _review(self, inp: RenderInput, page: Path, content: dict, cache: Path, code: str) -> str:
        shots = cache / "soat"
        shutil.rmtree(shots, ignore_errors=True)
        shots.mkdir()
        times = [f"{s['t0'] + (s['t1'] - s['t0']) * f:.2f}" for s in content["scenes"] for f in (.02, .4, .85)]
        with _SHOTS:
            run(["node", "core/render/still.mjs", page.as_posix(), *times, "--size", f"{inp.width}x{inp.height}",
                 "--out", shots.as_posix(), "--prefix", "t_"], cwd=lib(), timeout=900)
        files = sorted(shots.glob("t_*.jpg"), key=lambda p: float(p.stem[2:]))
        sheets = []
        for n in range(0, len(files), 12):          # mỗi tấm 4 cảnh × 3 thời điểm
            part, sheet = files[n:n + 12], shots / f"tam{n // 12 + 1}.jpg"
            args = [a for f in part for a in ("-i", f)]
            graph = "".join(f"[{i}:v]scale=360:-1[v{i}];" for i in range(len(part))) + "".join(f"[v{i}]" for i in range(len(part)))
            layout = "|".join(f"{(i % 6) * 360}_{(i // 6) * 640}" for i in range(len(part)))
            run(["ffmpeg", "-y", "-v", "error", *args, "-filter_complex", f"{graph}xstack=inputs={len(part)}:layout={layout}:fill=black[o]",
                 "-map", "[o]", sheet])
            ids = [s["id"] for s in content["scenes"]][n // 3:n // 3 + 4]
            sheets.append(f"- {sheet.as_posix()} : cảnh {', '.join(ids)} (trái sang phải, trên xuống dưới; mỗi cảnh 3 khung: đầu, giữa, gần cuối)")
        rules = Template((PAGE / "prompt.md").read_text(encoding="utf-8")).render(scenes=content["scenes"], W=BOX_W, H=BOX_H)
        ask = (rules + "\n\n## Việc bây giờ: SOÁT VÀ SỬA bản đã vẽ\n\nDùng công cụ Read mở TẤT CẢ các tấm ảnh chụp khung hình thật sau:\n"
               + "\n".join(sheets) + "\n\nSoi từng cảnh theo các quy tắc trên, nhất là mục \"Lỗi hay gặp\": vật chính nhỏ hoặc mỏng, khung trống, "
               "chữ hay nhãn đè lên mặt hoặc lên nhau, nửa dưới một màu, cảnh gần như đứng im, hình không khớp lời đọc, sai vật lý. "
               "Cảnh s1 quan trọng nhất: phải khiến người lướt dừng lại. Sửa mọi lỗi thấy được, giữ nguyên cảnh đã tốt.\n"
               "Trả lời bằng MỘT khối ```js chứa TOÀN BỘ code sau khi sửa (đủ mọi cảnh), không giải thích.\n\nCode hiện tại:\n\n```js\n" + code + "\n```")
        better = self._ask(ask, cache)
        if len(better) < len(code) * .6:
            raise RuntimeError("bản sửa thiếu code")
        return better

    def _ask(self, prompt: str, cwd: Path) -> str:
        reply = claude(prompt, model=config.get("render.illustration_model", "opus"), cwd=cwd, timeout=1800)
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
        drawn = self._drawn(inp, content)
        if drawn.exists():           # khâu vẽ vừa làm xong
            shutil.copy2(drawn, page / "scenes.js")
            note = drawn.with_suffix(".txt").read_text(encoding="utf-8")
        else:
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
        for f in (drawn, drawn.with_suffix(".txt")):      # chỉ dùng một lần: tự soát chưa xong thì lần dựng sau vẽ, soát lại
            f.unlink(missing_ok=True)
        return RenderOutput(video=video, thumb=thumb if thumb.exists() else None, notes=note)
