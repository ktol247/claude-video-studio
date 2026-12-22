---
name: cai-dat
description: Cài Xưởng video lên máy từ đầu đến lúc mở được app - công cụ hệ thống (uv, ffmpeg, Node), thư viện Python, hai thư viện dựng hình lemo-opuscar và explainer-video (tải từ GitHub gốc), file .env, tên kênh. Dùng khi người dùng chạy /cai-dat, vừa clone repo về, hoặc app báo thiếu công cụ.
---

# Cài Xưởng video

Người chạy lệnh này thường **không biết lập trình**. Tự làm hết, không bắt họ gõ lệnh. Chỉ hỏi những gì chỉ họ trả lời được
(tên kênh, chủ đề). Mỗi bước xong báo một dòng ngắn bằng tiếng Việt ("✓ Đã cài ffmpeg"). Lỗi thì tự sửa rồi chạy lại; chỉ dừng
hỏi khi cần quyền quản trị hoặc người dùng phải bấm gì đó trên màn hình.

Chạy được nhiều lần: bước nào đã xong (công cụ đã có, thư mục đã clone, .env đã có) thì bỏ qua.

## 0. Tìm thư mục dự án

Thư mục dự án (gọi là `ROOT`) là thư mục có `app.py` và `pyproject.toml` chứa `name = "claude-video-studio"`.
- Đang đứng trong đó: dùng luôn.
- Chưa có: máy chưa có `git` thì cài trước (bảng ở bước 2), rồi clone repo mà người dùng đưa link (hoặc link trong README)
  vào thư mục hiện tại, rồi `cd` vào.

Xác định hệ điều hành (Windows / macOS / Linux). Trên Windows, dùng Bash (Git Bash) cho các lệnh `sh`, PowerShell cho `winget`.

## 1. Hỏi một lần, ngay đầu

Dùng AskUserQuestion, gộp vào một lần hỏi:
1. **Tên kênh** (hiện trên video và ảnh bìa). Gợi ý: "Kênh của tôi".
2. **Kênh nói về gì** (vd. "giải thích khoa học đời thường", "lịch sử Việt Nam", "mẹo nấu ăn").
3. **Phụ đề tô từng chữ** (cần tải thêm ~2 GB, cài lâu hơn ~10 phút): Có (khuyên dùng) / Không.
4. **Giờ đăng video mỗi ngày**: 12:00 và 20:00 (khuyên dùng) / 19:00 / 11:30 và 19:00 (người dùng gõ giờ khác cũng được).

## 2. Công cụ hệ thống

Kiểm tra từng cái; thiếu thì cài:

| Công cụ | Kiểm tra | Windows (`winget install -e --id …  --accept-source-agreements --accept-package-agreements`) | macOS | Ubuntu/Debian |
|---|---|---|---|---|
| git | `git --version` | `Git.Git` | `xcode-select --install` | `sudo apt install -y git` |
| uv | `uv --version` | `astral-sh.uv` | `brew install uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |
| ffmpeg ≥ 7 | `ffmpeg -version` | `Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install -y ffmpeg` (bản cũ hơn 7: dùng bản tĩnh từ https://johnvansickle.com/ffmpeg/) |
| Node ≥ 20 | `node -v` | `OpenJS.NodeJS.LTS` | `brew install node` | `curl -fsSL https://deb.nodesource.com/setup_22.x \| sudo -E bash - && sudo apt install -y nodejs` |

- macOS chưa có Homebrew: cài theo https://brew.sh (lệnh cài ở đầu trang), nhắc người dùng nhập mật khẩu máy khi được hỏi.
- Windows: sau `winget`, terminal hiện tại chưa thấy lệnh mới. Nạp lại PATH trước khi kiểm tra lại:
  `$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`
  (trong Bash: tìm đường dẫn thật bằng PowerShell `(Get-Command ffmpeg).Source` rồi gọi bằng đường dẫn đầy đủ). Vẫn không thấy
  thì nói người dùng đóng cửa sổ terminal, mở lại rồi gõ lại `claude "/cai-dat"`: các bước đã xong sẽ được bỏ qua.
- `sudo` cần mật khẩu: nói người dùng chạy đúng lệnh đó (đưa lệnh trong khối code để chép), rồi tiếp tục.

## 3. Thư viện Python của app

```sh
cd ROOT && uv sync
```

uv tự tải Python phù hợp nếu máy chưa có. Lỗi mạng: chạy lại một lần.

## 4. Hai thư viện dựng hình (tải từ GitHub gốc, KHÔNG chép vào repo)

Cả hai nằm trong `ROOT/libs/` (đã có trong `.gitignore`). Dùng đúng cách cài của từng thư viện.

**lemo-opuscar** (https://github.com/lemomo-ai/lemo-opuscar), các công cụ dựng `lemo_*`:
```sh
curl -fsSL https://raw.githubusercontent.com/lemomo-ai/lemo-opuscar/main/plugin/skills/lemo-opuscar/scripts/setup.sh -o "$TMPDIR_or_scratch/lemo-setup.sh"
LEMO_OPUSCAR_HOME="ROOT/libs/lemo-opuscar" sh lemo-setup.sh          # clone lần đầu, cập nhật lần sau
LEMO_OPUSCAR_HOME="ROOT/libs/lemo-opuscar" sh lemo-setup.sh deps     # gói Node, trình duyệt dựng hình, Python của lemo
```
Đọc dòng cuối của lệnh: nó in các công cụ còn thiếu (node, ffmpeg…). Thiếu thì quay lại bước 2.

**explainer-video** (https://github.com/doorlessai/explainer-video, MIT), các công cụ dựng `explainer_*`:
```sh
git clone --depth 1 https://github.com/doorlessai/explainer-video.git ROOT/libs/explainer-video   # đã có: git -C … pull
cd ROOT/libs/explainer-video && npm install --no-audit --no-fund
```
explainer-video quay video bằng trình duyệt Chromium mà lemo-opuscar vừa cài; app tự tìm thấy, không cần cấu hình.

## 5. File .env thật: tự điền

```sh
cd ROOT && uv run python tools/setup_env.py
```
Script tạo (hoặc cập nhật) `ROOT/.env` và tự điền mọi biến tìm được trên máy: `LEMO_LIB`, `EXPLAINER_LIB` (thư mục `libs/`),
`CHROME_PATH` (Chromium lemo-opuscar vừa cài), và chép file OAuth YouTube trong Downloads thành `client_secret.json` nếu có.
Giá trị đã có thì giữ nguyên. Người dùng không phải điền gì. Dòng nào báo ✗ thì làm lại bước cài tương ứng rồi chạy lại script.

## 6. Phụ đề tô từng chữ (chỉ khi người dùng chọn Có ở bước 1)

```sh
cd ROOT
uv venv --python 3.12 .venv-align
uv pip install --python <.venv-align python> torch torchaudio --index-url https://download.pytorch.org/whl/cpu
uv pip install --python <.venv-align python> stable-ts
```
`<.venv-align python>` là `.venv-align/Scripts/python.exe` (Windows) hoặc `.venv-align/bin/python`. Chạy nền được vì lâu; báo người dùng đang tải.

## 7. Cá nhân hóa kênh

- `ROOT/config.yaml`: đặt `channel.name` thành tên kênh, `publish.slots` thành giờ đăng ở bước 1 (vd. `["12:00", "20:00"]`).
- `ROOT/CLAUDE.md`: thay dòng mô tả kênh trong mục "Kênh" bằng tên kênh và chủ đề người dùng nói. Giữ nguyên các mục khác.

## 8. Kiểm tra và mở app

```sh
cd ROOT && uv run python -c "from core import registry; [print(m, o['id'], o['ok'], o.get('why','')) for m in ('voice','render') for o in registry.options(m)]"
```
- `lemo_*` và `explainer_*` phải `True`. Cái nào `False` thì đọc lý do, sửa, kiểm tra lại.
- `vieneu` (giọng đọc): lần đầu dùng sẽ tự tải mô hình (~1 phút). Không cần khóa.

Rồi mở app chạy nền: `uv run app.py` (trình duyệt tự mở http://127.0.0.1:8000).

## 9. Dẫn người dùng kết nối YouTube

Làm ngay sau khi app mở, không bắt người dùng tự đọc hướng dẫn. Bỏ qua nếu `ROOT/token_youtube.json` đã có.
Mở từng trang bằng lệnh của hệ điều hành (Windows: `start "" "<url>"`, macOS: `open "<url>"`), mỗi lần MỘT trang,
nói ngắn gọn bấm gì, rồi hỏi bằng AskUserQuestion "Xong bước này chưa?" (Xong / Bị kẹt) trước khi mở trang sau.
Kẹt thì hỏi họ thấy gì trên màn hình rồi chỉ tiếp.

1. https://console.cloud.google.com/projectcreate : đặt tên `claude-video-studio` → **Create**. (Lần đầu dùng Google Cloud: đồng ý điều khoản.)
2. https://console.cloud.google.com/apis/library/youtube.googleapis.com : bấm **Enable**.
3. https://console.cloud.google.com/auth/overview/create : tên app bất kỳ, chọn email của họ, **External**, điền email liên hệ → **Create**.
4. https://console.cloud.google.com/auth/audience : **Test users** → **Add users** → email Google sở hữu kênh → **Save**.
5. https://console.cloud.google.com/auth/clients/create : Application type **Desktop app** → **Create** → **Download JSON**.

Sau bước 5: `cd ROOT && uv run python tools/setup_env.py` (tự chép file JSON vừa tải trong Downloads thành `client_secret.json`).
Không thấy file thì hỏi họ lưu ở đâu rồi chép vào `ROOT/client_secret.json`. Rồi mở `http://127.0.0.1:8000/youtube/auth`:
họ đăng nhập Google, gặp "Google chưa xác minh ứng dụng này" thì bấm **Tiếp tục**, tích mọi quyền, bấm **Tiếp tục**.
Kiểm tra `ROOT/token_youtube.json` đã có là xong (app tự chuyển sang đăng qua YouTube).

Cuối cùng nhắc: video tải qua API để **riêng tư** cho đến khi Google duyệt project; đề nghị giúp họ điền
[đơn duyệt](https://support.google.com/youtube/contact/yt_api_form) (soạn sẵn các câu trả lời cho họ dán).

## 10. Báo xong

Gửi người dùng một tin ngắn:

> ✅ Đã cài xong. App đang mở ở http://127.0.0.1:8000
>
> Làm video đầu tiên: bấm **+ Ý tưởng mới**, gõ một chủ đề, bấm **Tạo video**. Claude viết kịch bản → bạn duyệt → máy đọc giọng và dựng.
>
> Kênh YouTube đã kết nối: video được duyệt sẽ tự đăng lúc <giờ đăng>.
>
> Lần sau mở app: mở terminal trong thư mục `claude-video-studio`, gõ `claude "mở app"`.

Kèm danh sách những gì đã cài, và bước nào bỏ qua (vd. phụ đề từng chữ, YouTube chưa kết nối).
