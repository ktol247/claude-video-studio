"""Google Cloud Text-to-Speech (REST + API key trong .env: GOOGLE_TTS_KEY)."""
import base64
import json
import urllib.request

from core.config import env
from modules.voice.base import rate_to_float, to_wav


class Google:
    id = "google"
    name = "Google Cloud TTS"
    note = "Giọng chính của kênh; có hạn mức miễn phí hằng tháng"
    trial_only = False

    def available(self):
        ok = bool(env("GOOGLE_TTS_KEY"))
        return ok, "" if ok else "Chưa có GOOGLE_TTS_KEY trong .env"

    def voices(self):
        return [
            ("vi-VN-Neural2-D", "Neural2 D (nam)"), ("vi-VN-Neural2-A", "Neural2 A (nữ)"),
            ("vi-VN-Wavenet-B", "Wavenet B (nam)"), ("vi-VN-Wavenet-D", "Wavenet D (nam)"),
            ("vi-VN-Wavenet-A", "Wavenet A (nữ)"), ("vi-VN-Wavenet-C", "Wavenet C (nữ)"),
        ]

    def default_voice(self):
        return "vi-VN-Neural2-D"

    def synth(self, text, voice, rate, out_wav):
        body = {
            "input": {"text": text},
            "voice": {"languageCode": "vi-VN", "name": voice},
            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 48000, "speakingRate": rate_to_float(rate)},
        }
        req = urllib.request.Request(
            f"https://texttospeech.googleapis.com/v1/text:synthesize?key={env('GOOGLE_TTS_KEY')}",
            data=json.dumps(body).encode(), headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            audio = base64.b64decode(json.load(r)["audioContent"])
        raw = out_wav.with_suffix(".google.wav")
        raw.write_bytes(audio)
        to_wav(raw, out_wav)
        raw.unlink(missing_ok=True)


PROVIDER = Google()
