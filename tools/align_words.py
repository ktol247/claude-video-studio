"""Khớp thời điểm từng chữ cho giọng đọc của một tập (lời đã biết trước) bằng stable-ts.

Chạy trong môi trường riêng .venv-align (torch + stable-ts), không import gì của app:
    .venv-align/Scripts/python.exe tools/align_words.py <thư mục tập> [model]
Đọc timings.json + voices/<cảnh>.wav, ghi words.json: [{"scene", "w", "t0", "t1"}] (giây, tính từ đầu video).
"""
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")       # console Windows (cp1252) không in được tiếng Việt
    folder = Path(sys.argv[1])
    name = sys.argv[2] if len(sys.argv) > 2 else "small"
    import stable_whisper

    model = stable_whisper.load_model(name, device="cpu")
    words = []
    for sc in json.loads((folder / "timings.json").read_text(encoding="utf-8")):
        res = model.align(str(folder / "voices" / f"{sc['id']}.wav"), sc["text"], language="vi", verbose=None)
        for w in res.all_words():
            text = w.word.strip()
            if text:
                words.append({"scene": sc["id"], "w": text,
                              "t0": round(sc["start"] + w.start, 3), "t1": round(sc["start"] + w.end, 3)})
    (folder / "words.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    print(f"{len(words)} chữ")


if __name__ == "__main__":
    main()
