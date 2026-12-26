"""Xếp các tập cần làm lại vào hàng đợi (app đang chạy sẽ làm lần lượt, xong hẳn từng tập).

  .venv/Scripts/python.exe tools/redo.py 37 38            # đúng các tập này
  .venv/Scripts/python.exe tools/redo.py --scheduled      # mọi tập đang hẹn giờ, theo thứ tự lên sóng
  .venv/Scripts/python.exe tools/redo.py --look 39 40 41  # chỉ dựng lại hình theo kiểu mới, giữ kịch bản và giọng
  Tập đang công khai: app làm bản mới rồi để trong dang-tay/ và /posts/dang-tay cho người dùng tự đăng, không gỡ bản cũ.
  thêm --go để xếp thật; không có --go thì chỉ in danh sách.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from sqlmodel import select  # noqa: E402

from core import jobs  # noqa: E402
from core.db import session  # noqa: E402
from core.models import Episode, Job, Post  # noqa: E402
from modules.publish import redo  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("episodes", nargs="*", type=int)
    ap.add_argument("--scheduled", action="store_true")
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--go", action="store_true")
    a = ap.parse_args()
    with session() as s:
        ids = []
        if a.scheduled:
            ids += [p.episode_id for p in s.exec(select(Post).where(Post.status == "da_hen_gio").order_by(Post.publish_at))]
        ids = list(dict.fromkeys(ids + a.episodes))
        busy = {j.episode_id for j in s.exec(select(Job).where(Job.status.in_(["queued", "running"])))}
        done = redo.redoing()
        for eid in ids:
            ep = s.get(Episode, eid)
            why = "đang có việc" if eid in busy else "đã / đang làm lại" if eid in done and not a.look else ""
            print(f"{eid:>3}  {ep.title}" + (f"   (bỏ qua: {why})" if why else ""))
            if a.go and not why:
                jobs.enqueue("redo_look" if a.look else "redo", eid)


if __name__ == "__main__":
    main()
