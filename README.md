# Xưởng video: tự làm kênh YouTube với Claude

Một app chạy trên máy bạn, làm video YouTube Shorts tiếng Việt từ đầu đến cuối:

**ý tưởng → Claude viết kịch bản → bạn duyệt → máy đọc giọng → dựng hình minh họa → tự đăng lên YouTube theo lịch**

Bạn chỉ cần chọn chủ đề và bấm duyệt. Cài đặt chỉ cần **một lệnh**.

---

## Cần chuẩn bị

| | Ghi chú |
|---|---|
| Máy tính Windows 10/11 hoặc macOS | Còn trống khoảng 10 GB |
| Tài khoản Claude **Pro** hoặc **Max** | [Đăng ký tại claude.ai](https://claude.ai/upgrade). Claude viết kịch bản và vẽ hình cho từng video |
| Tài khoản Google có kênh YouTube | Chưa có kênh: [tạo kênh tại đây](https://www.youtube.com/create_channel) |

---

## Bước 1: Cài Claude Code (5 phút)

**Windows:**
1. Cài Git: [tải Git cho Windows](https://git-scm.com/downloads/win) → mở file vừa tải → bấm **Next** đến hết.
2. Mở **PowerShell**: bấm phím ⊞ Windows, gõ `powershell`, bấm Enter.
3. Dán lệnh này vào (chuột phải để dán) rồi bấm Enter:

   ```powershell
   irm https://claude.ai/install.ps1 | iex
   ```

**macOS:**
1. Mở **Terminal**: bấm `⌘ + Space`, gõ `terminal`, bấm Enter.
2. Dán lệnh này vào rồi bấm Enter:

   ```sh
   curl -fsSL https://claude.ai/install.sh | bash
   ```

Cài xong, **đóng cửa sổ đó, mở lại** một cửa sổ mới rồi gõ `claude` và Enter. Lần đầu Claude mở trình duyệt để bạn đăng nhập
tài khoản Claude. Đăng nhập xong gõ `/exit` để thoát.

> Gặp khó? Xem [hướng dẫn cài chính thức của Claude Code](https://docs.claude.com/en/docs/claude-code/setup).

---

## Bước 2: Cài Xưởng video bằng một lệnh (15–30 phút, máy tự làm)

Mở lại PowerShell (Windows) hoặc Terminal (macOS), dán **một lệnh** này rồi bấm Enter:

```sh
claude "Cài Xưởng video từ https://github.com/ktol247/claude-video-studio : clone về thư mục claude-video-studio ở đây rồi làm theo claude-video-studio/.claude/skills/cai-dat/SKILL.md"
```

Claude sẽ tự làm hết: tải app, cài các công cụ cần thiết (uv, ffmpeg, Node), tải hai thư viện dựng hình, giọng đọc tiếng Việt,
rồi mở app. Bạn chỉ cần:
- Trả lời **tên kênh** và **kênh nói về gì** khi Claude hỏi.
- Bấm **Yes / Allow** khi Claude xin phép chạy lệnh (hoặc chọn "cho phép luôn" để khỏi hỏi lại).
- Nhập mật khẩu máy nếu được hỏi (macOS).

Xong, trình duyệt tự mở app ở **http://127.0.0.1:8000**.

> Đã tải repo về rồi? Mở terminal trong thư mục đó và gõ `claude "/cai-dat"`.

---

## Bước 3: Kết nối YouTube (5 phút, làm một lần)

Trong app: bấm **Cài đặt** → khung **Kết nối YouTube**. Ở đó có sẵn 6 bước, **mỗi bước một link** mở đúng trang Google cần bấm:

1. Tạo project → 2. Bật YouTube Data API → 3. Tạo màn hình đồng ý → 4. Thêm email của bạn làm người thử →
5. Tạo OAuth client loại **Desktop app** rồi tải file JSON → 6. **Chọn file JSON đó** ngay trong app.

App tự mở trang đăng nhập Google. Nếu Google báo *"Google chưa xác minh ứng dụng này"*, bấm **Tiếp tục** (đây là app của chính
bạn, chạy trên máy bạn). Xong là thấy **"Đã kết nối: tên kênh của bạn"**.

> **Lưu ý:** video tải qua API của project chưa được Google duyệt sẽ bị để ở chế độ **riêng tư**. Gửi
> [đơn duyệt API YouTube](https://support.google.com/youtube/contact/yt_api_form) một lần để đăng công khai.

---

## Bước 4: Lập lịch đăng

Vẫn trong **Cài đặt**, mục **Tự động đăng bài**:
- **Khung giờ đăng:** vd. `11:30, 19:00`. Video mới tự được xếp vào khung trống kế tiếp.
- **Ngày đăng:** tích các ngày trong tuần.
- Bật **"Duyệt video xong thì tự đăng"**.
- Bấm **Lưu cài đặt**.

Vậy là bạn đã có một kênh YouTube tự chạy. 🎉

---

## Làm video

1. Trang chính → **+ Ý tưởng mới** → gõ chủ đề (vd. *"Vì sao bầu trời màu xanh?"*) → **Tạo video**.
2. Claude viết kịch bản (1–2 phút) → bạn đọc, sửa nếu muốn → **Duyệt**.
3. Máy đọc giọng và dựng video (5–15 phút).
4. Xem video → **Duyệt** → app soạn tiêu đề, mô tả rồi đăng theo lịch.

Muốn so sánh các kiểu hình (bảng phấn, tranh khắc, bản vẽ kỹ thuật, giấy cắt…)? Mở **Mẫu video**, bấm **Dựng mẫu**, chọn kiểu ưng ý.

## Lần sau mở app

Mở terminal trong thư mục `claude-video-studio` rồi gõ:

```sh
uv run app.py
```

Hoặc gõ `claude` rồi nói *"mở app"*. Cửa sổ terminal phải để mở trong lúc dùng (máy đọc giọng, dựng, đăng bài đều chạy ở đó).

## Gặp lỗi

| Hiện tượng | Cách xử lý |
|---|---|
| Bất cứ lỗi gì khi cài | Mở terminal trong thư mục `claude-video-studio`, gõ `claude "/cai-dat"`: Claude kiểm tra và sửa lại |
| Gõ `claude` báo không tìm thấy | Đóng terminal, mở lại cửa sổ mới |
| Cổng 8000 bận | App đang mở ở cửa sổ khác: mở thẳng http://127.0.0.1:8000 |
| Video trên YouTube bị riêng tư | Xem lưu ý ở Bước 3 |

Hỏi thẳng Claude cũng được: mở terminal trong thư mục `claude-video-studio`, gõ `claude` rồi mô tả lỗi bằng tiếng Việt.

---

## Ghi công

App dùng các thư viện mã nguồn mở, được tải thẳng từ nguồn gốc lúc cài (không đóng gói lại trong repo này):
- [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar): các kiểu dựng `lemo_*`. Xem giấy phép trong repo đó.
- [explainer-video](https://github.com/doorlessai/explainer-video) (MIT): các kiểu dựng `explainer_*`.
- [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) (Apache-2.0): giọng đọc tiếng Việt chạy trên máy.

## Giấy phép

Code của repo này dùng giấy phép [Apache-2.0](LICENSE). Các thư viện ở mục Ghi công giữ giấy phép riêng của chúng.
