"""Azure AI Speech (REST; .env: AZURE_SPEECH_KEY, AZURE_SPEECH_REGION)."""
import urllib.request
from xml.sax.saxutils import escape

from core.config import env
from modules.voice.base import to_wav


class Azure:
    id = "azure"
    name = "Azure AI Speech"
    note = "Giọng dự phòng"
    trial_only = False

    def available(self):
        ok = bool(env("AZURE_SPEECH_KEY"))
        return ok, "" if ok else "Chưa có AZURE_SPEECH_KEY trong .env"

    def voices(self):
        return [("vi-VN-NamMinhNeural", "Nam Minh (nam)"), ("vi-VN-HoaiMyNeural", "Hoài My (nữ)")]

    def default_voice(self):
        return "vi-VN-NamMinhNeural"

    def synth(self, text, voice, rate, out_wav):
        ssml = (
            f'<speak version="1.0" xml:lang="vi-VN"><voice name="{voice}">'
            f'<prosody rate="{escape(rate)}">{escape(text)}</prosody></voice></speak>'
        )
        region = env("AZURE_SPEECH_REGION", "southeastasia")
        req = urllib.request.Request(
            f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", data=ssml.encode("utf-8"),
            headers={
                "Ocp-Apim-Subscription-Key": env("AZURE_SPEECH_KEY"), "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "riff-48khz-16bit-mono-pcm", "User-Agent": "claude-video-studio",
            },
        )
        raw = out_wav.with_suffix(".azure.wav")
        with urllib.request.urlopen(req, timeout=60) as r:
            raw.write_bytes(r.read())
        to_wav(raw, out_wav)
        raw.unlink(missing_ok=True)


PROVIDER = Azure()
