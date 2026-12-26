"""Xưởng video: chạy `uv run app.py` rồi mở http://127.0.0.1:8000 (màn hình tổng chia khu, bấm khu mở hộp thoại)"""
import logging
import sys
import threading
import webbrowser

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from core import config, db, jobs, pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

db.init()

# Nạp các module: mỗi service tự đăng ký việc nó xử lý (@jobs.handler)
from modules.ideas import routes as ideas_routes, service as ideas_service  # noqa: E402
from modules.publish import routes as publish_routes, service as _publish  # noqa: E402,F401
from modules.render import service as _render  # noqa: E402,F401
from modules.review import routes as review_routes  # noqa: E402
from modules.script import service as _script  # noqa: E402,F401
from modules.voice import routes as voice_routes, service as _voice  # noqa: E402,F401
from web import home as home_routes, samples as samples_routes, settings as settings_routes  # noqa: E402

pipeline.wire()
ideas_service.seed_if_empty()

app = FastAPI(title="Xưởng video")
app.mount("/static", StaticFiles(directory=config.ROOT / "web" / "static"), name="static")
app.mount("/files", StaticFiles(directory=config.EPISODES), name="files")
app.mount("/tmp", StaticFiles(directory=config.TMP), name="tmp")
for r in (home_routes, ideas_routes, review_routes, publish_routes, voice_routes, samples_routes, settings_routes):
    app.include_router(r.router)


@app.on_event("startup")
def _start():
    jobs.start_worker()
    from modules.publish.service import start_ticker
    from modules.review.service import start_auto_retry
    start_ticker()
    start_auto_retry()
    from modules.publish import todo
    todo.start()          # đọc VIEC-DO.md, làm nốt việc dở


if __name__ == "__main__":
    port = 8000
    if "--no-browser" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")
