"""VieNeu-TTS v3 Turbo: chạy trên máy (CPU, ONNX, không cần PyTorch), miễn phí, không giới hạn số lần đọc.

Giấy phép Apache-2.0: mô hình và 25 giọng có sẵn được dùng cho nội dung thương mại, kiếm tiền
(https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo). Lần đầu chạy tự tải mô hình (~1 phút).
"""
import importlib.util
import threading

from core.util import run
from modules.voice.base import rate_to_float

# (mã giọng, tên hiển thị): mã giọng là tên giọng có sẵn của VieNeu
VOICES = [
    ("Hải Đăng", "Hải Đăng (nam, Bắc, tự nhiên)"), ("Thiện Minh", "Thiện Minh (nam, Bắc, kể chuyện)"),
    ("Thiền Tâm Đức", "Thiền Tâm Đức (nam, Bắc, kể chuyện)"), ("Thanh Bình", "Thanh Bình (nam, Bắc, kể chuyện)"),
    ("Minh Đức", "Minh Đức (nam, Bắc, tin tức)"), ("Phạm Tuyên", "Phạm Tuyên (nam, Bắc, tự nhiên)"),
    ("Xuân Vĩnh", "Xuân Vĩnh (nam, Bắc, tự nhiên)"), ("Quốc Tuấn", "Quốc Tuấn (nam, Bắc, tự nhiên)"),
    ("Adam bựa", "Adam bựa (nam, Bắc, tự nhiên)"), ("Quang Sơn", "Quang Sơn (nam, Trung, tự nhiên)"),
    ("Thái Sơn", "Thái Sơn (nam, Nam, kể chuyện)"), ("Minh Triết", "Minh Triết (nam, Nam, tin tức)"),
    ("Đức Trí", "Đức Trí (nam, Nam, đọc truyện)"), ("Adam", "Adam (nam, Nam, tự nhiên)"),
    ("Mai Anh", "Mai Anh (nữ, Bắc, tin tức)"), ("Trúc Ly", "Trúc Ly (nữ, Bắc, tự nhiên)"),
    ("Ngọc Huyền", "Ngọc Huyền (nữ, Bắc, tự nhiên)"), ("Ngọc Linh", "Ngọc Linh (nữ, Bắc, kể chuyện)"),
    ("Đoan Trang", "Đoan Trang (nữ, Bắc, tự nhiên)"), ("Quỳnh Anh", "Quỳnh Anh (nữ, Bắc, đọc truyện)"),
    ("Ngọc Trân", "Ngọc Trân (nữ, Trung, tự nhiên)"), ("Thùy Dung", "Thùy Dung (nữ, Nam, tin tức)"),
    ("Thục Đoan", "Thục Đoan (nữ, Nam, kể chuyện)"), ("Mỹ Duyên", "Mỹ Duyên (nữ, Nam, đọc truyện)"),
    ("Kim Thanh", "Kim Thanh (nữ, Nam, đọc truyện)"),
]

_model = None
_lock = threading.Lock()      # một mô hình dùng chung cho luồng dựng và nút "Nghe" trong Cài đặt


def _tts():
    global _model
    if _model is None:
        from vieneu import Vieneu

        _model = Vieneu(backend="onnx")
    return _model


class VieNeu:
    id = "vieneu"
    name = "VieNeu-TTS (chạy trên máy, miễn phí)"
    note = "Apache-2.0: dùng được cho kênh bật kiếm tiền; không cần mạng sau lần tải mô hình đầu"
    trial_only = False

    def available(self):
        ok = importlib.util.find_spec("vieneu") is not None
        return ok, "" if ok else "Chưa cài: uv add vieneu"

    def voices(self):
        return VOICES

    def default_voice(self):
        return "Hải Đăng"

    def synth(self, text, voice, rate, out_wav):
        raw = out_wav.with_suffix(".vieneu.wav")
        with _lock:
            tts = _tts()
            tts.save(tts.infer(text, voice=voice), str(raw))
        speed = min(2.0, max(0.5, rate_to_float(rate)))     # VieNeu không có tham số tốc độ: chỉnh bằng ffmpeg atempo
        run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-filter:a", f"atempo={speed:.3f}",
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", out_wav])
        raw.unlink(missing_ok=True)


PROVIDER = VieNeu()
