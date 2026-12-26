"""Thêm một ngôn ngữ cho video đã đăng: phụ đề, tiêu đề, mô tả. Không đổi bản gốc tiếng Việt.

  .venv/Scripts/python.exe tools/add_language.py en 30 71 75         # kiểm tra file, không gửi gì
  .venv/Scripts/python.exe tools/add_language.py en 30 71 75 --go    # gửi lên YouTube rồi đọc lại để kiểm tra

Mỗi tập cần episodes/<tập>/i18n/<ngôn ngữ>.srt và <ngôn ngữ>.json ({"title": "...", "description": "..."}).
Tốn khoảng 500 đơn vị hạn mức API mỗi video (phụ đề 400–450, tiêu đề và mô tả 50).
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from core import config  # noqa: E402
from core.db import session  # noqa: E402
from core.models import Episode  # noqa: E402
from modules.publish.providers.youtube import PROVIDER as yt  # noqa: E402
from modules.publish.service import _post_of  # noqa: E402

NAMES = {"en": "English"}


def _sec(t: str) -> float:
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s.replace(",", "."))


def check_srt(path: Path) -> tuple[int, float, list[str]]:
    """(số câu, giây kết thúc, cảnh báo): thời gian tăng dần, không chồng, đủ thời gian đọc."""
    warn, last, blocks = [], 0.0, path.read_text(encoding="utf-8").strip().split("\n\n")
    for b in blocks:
        n, tm, *lines = b.split("\n")
        a, z = (_sec(x) for x in tm.split(" --> "))
        if a < last - .001 or z <= a:
            raise ValueError(f"{path.name} câu {n}: thời gian sai")
        cps = len(" ".join(lines)) / (z - a)
        if cps > 21 or len(lines) > 2 or max(map(len, lines)) > 44:
            warn.append(f"câu {n}: {cps:.0f} ký tự/giây, {len(lines)} dòng")
        last = z
    return len(blocks), last, warn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lang")
    ap.add_argument("episodes", nargs="+", type=int)
    ap.add_argument("--go", action="store_true")
    a = ap.parse_args()
    for eid in a.episodes:
        with session() as s:
            ep = s.get(Episode, eid)
        post, folder = _post_of(eid), config.EPISODES / ep.dir / "i18n"
        srt, meta = folder / f"{a.lang}.srt", json.loads((folder / f"{a.lang}.json").read_text(encoding="utf-8"))
        n, end, warn = check_srt(srt)
        if len(meta["title"]) > 100 or len(meta["description"]) > 5000 or re.search("[<>]", meta["title"] + meta["description"]):
            raise ValueError(f"Tập {eid}: tiêu đề hoặc mô tả quá dài, hoặc có dấu < >")
        print(f"Tập {eid} {post.video_id}: {n} câu, hết ở {end:.1f}s, tiêu đề {len(meta['title'])} ký tự", *warn, sep="\n   ")
        if a.go:
            from googleapiclient.http import MediaFileUpload

            api = yt._api()
            loc = api.videos().list(part="localizations", id=post.video_id).execute()["items"][0].get("localizations", {})
            loc[a.lang] = {"title": meta["title"], "description": meta["description"]}      # giữ mọi ngôn ngữ đã có
            api.videos().update(part="localizations", body={"id": post.video_id, "localizations": loc}).execute()
            tracks = api.captions().list(part="snippet", videoId=post.video_id).execute()["items"]
            old = next((c["id"] for c in tracks if c["snippet"]["language"] == a.lang and c["snippet"]["trackKind"] != "asr"), None)
            media = MediaFileUpload(str(srt), mimetype="application/octet-stream")
            if old:
                api.captions().update(part="snippet", body={"id": old, "snippet": {"isDraft": False}}, media_body=media).execute()
            else:
                api.captions().insert(part="snippet", body={"snippet": {
                    "videoId": post.video_id, "language": a.lang, "name": NAMES.get(a.lang, a.lang)}}, media_body=media).execute()
            v = api.videos().list(part="snippet,localizations,status", id=post.video_id).execute()["items"][0]
            tracks = api.captions().list(part="snippet", videoId=post.video_id).execute()["items"]
            print("   ", v["status"]["privacyStatus"], "|", v["snippet"]["title"], "|", v["localizations"][a.lang]["title"], "|",
                  [(c["snippet"]["language"], c["snippet"]["trackKind"], c["snippet"].get("status")) for c in tracks])


if __name__ == "__main__":
    main()
