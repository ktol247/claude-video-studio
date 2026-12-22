"""Tạo / cập nhật file .env thật với mọi giá trị tìm được trên máy (skill /cai-dat chạy ở bước 5).

Chạy:  uv run python tools/setup_env.py

- LEMO_LIB, EXPLAINER_LIB: thư mục libs/ mà /cai-dat vừa tải về.
- CHROME_PATH: trình duyệt Chromium mà lemo-opuscar cài (cache Playwright), không có thì Chrome / Edge cài sẵn.
- YouTube: thấy file client_secret_*.apps.googleusercontent.com.json trong Downloads thì chép thành client_secret.json cạnh app.py
  (app đọc file đó, chỉ còn bấm Kết nối trong Cài đặt).
Giá trị đã có trong .env thì giữ nguyên; khóa giọng trả phí (GOOGLE_TTS_KEY, AZURE_*) không đụng tới.
In ra một dòng cho mỗi giá trị, không in khóa bí mật.
"""
import glob
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = ROOT / ".env"


def chrome() -> str:
    caches = [os.path.join(os.environ.get("LOCALAPPDATA", ""), "ms-playwright"),
              os.path.expanduser("~/Library/Caches/ms-playwright"), os.path.expanduser("~/.cache/ms-playwright")]
    found = sorted((p for c in caches for p in glob.glob(os.path.join(c, "chromium_headless_shell-*", "*", "chrome-headless-shell*"))
                    if os.path.basename(p) in ("chrome-headless-shell", "chrome-headless-shell.exe") and os.path.isfile(p)),
                   reverse=True)       # bản mới nhất trước
    found += [p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                          r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                          "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                          "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if os.path.isfile(p)]
    return found[0] if found else ""


def youtube_secret() -> str:
    """Chép file OAuth mới nhất trong Downloads thành client_secret.json (nếu chưa có). Trả về câu báo."""
    target = ROOT / "client_secret.json"
    if target.exists():
        return "đã có client_secret.json"
    files = sorted(Path.home().joinpath("Downloads").glob("client_secret_*.apps.googleusercontent.com.json"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return "chưa có (làm trong app: Cài đặt → Kết nối YouTube)"
    shutil.copyfile(files[0], target)
    return f"đã chép {files[0].name} thành client_secret.json, chỉ còn bấm Kết nối trong Cài đặt"


def main() -> None:
    values = {
        "LEMO_LIB": ROOT / "libs" / "lemo-opuscar",
        "EXPLAINER_LIB": ROOT / "libs" / "explainer-video",
    }
    values = {k: v.as_posix() for k, v in values.items() if v.exists()}
    if c := chrome():
        values["CHROME_PATH"] = Path(c).as_posix()

    lines = ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []
    have = {}
    for i, line in enumerate(lines):
        key, sep, val = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            have[key.strip()] = (i, val.split(" #")[0].strip())
    for key, val in values.items():
        if key in have and have[key][1]:
            print(f"✓ {key}: giữ giá trị đang có")
            continue
        if key in have:
            lines[have[key][0]] = f"{key}={val}"
        else:
            lines.append(f"{key}={val}")
        print(f"✓ {key}={val}")
    for key in ("GOOGLE_TTS_KEY", "AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION"):     # để sẵn chỗ cho giọng trả phí
        if key not in have:
            lines.append(f"{key}={'southeastasia' if key == 'AZURE_SPEECH_REGION' else ''}")
    ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")
    missing = [k for k in ("LEMO_LIB", "EXPLAINER_LIB", "CHROME_PATH") if k not in values and k not in have]
    for k in missing:
        print(f"✗ {k}: không tìm thấy (chạy lại bước cài thư viện)")
    print(f"YouTube: {youtube_secret()}")
    print(f"Đã ghi {ENV}")


if __name__ == "__main__":
    main()
