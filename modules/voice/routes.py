import time

from fastapi import APIRouter, Form
from fastapi.responses import HTMLResponse

from core import config
from modules.voice import service

router = APIRouter()


@router.post("/voice/preview", response_class=HTMLResponse)
def preview(provider: str = Form(...), voice: str = Form(""), text: str = Form(...)):
    try:
        path = service.synth_preview(provider, voice, text)
    except Exception as e:  # noqa: BLE001
        return f'<p class="bad">Không đọc được: {e}</p>'
    rel = path.relative_to(config.ROOT / "tmp").as_posix()
    return f'<audio controls autoplay src="/tmp/{rel}?t={int(time.time())}"></audio>'
