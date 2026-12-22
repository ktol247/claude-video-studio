"""edge-tts: miễn phí, cần mạng. CHỈ ĐỂ THỬ: không phải dịch vụ cấp phép thương mại."""
import asyncio
import importlib.util
import time

from modules.voice.base import to_wav


class Edge:
    id = "edge"
    name = "edge-tts (miễn phí, chỉ để thử)"
    note = "Video dùng giọng này không đăng lên kênh bật kiếm tiền"
    trial_only = True

    def available(self):
        ok = importlib.util.find_spec("edge_tts") is not None
        return ok, "" if ok else "Chưa cài edge-tts"

    def voices(self):
        return [("vi-VN-NamMinhNeural", "Nam Minh (nam, miền Bắc)"), ("vi-VN-HoaiMyNeural", "Hoài My (nữ, miền Bắc)")]

    def default_voice(self):
        return "vi-VN-NamMinhNeural"

    def synth(self, text, voice, rate, out_wav):
        import edge_tts

        mp3 = out_wav.with_suffix(".mp3")
        # Dịch vụ miễn phí chặn tạm khi gọi dồn dập (close code 1006): giãn nhịp, lỗi thì chờ lâu dần rồi thử lại.
        waits = [5, 15, 30, 60, 120]
        time.sleep(1)
        for attempt in range(len(waits) + 1):
            try:
                asyncio.run(edge_tts.Communicate(text, voice, rate=rate).save(str(mp3)))
                break
            except Exception:
                if attempt == len(waits):
                    raise
                time.sleep(waits[attempt])
        to_wav(mp3, out_wav)
        mp3.unlink(missing_ok=True)


PROVIDER = Edge()
