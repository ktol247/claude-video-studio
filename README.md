# Xưởng video: tự làm kênh YouTube với Claude

Một app chạy trên máy bạn, làm video YouTube Shorts tiếng Việt từ đầu đến cuối:

**ý tưởng → Claude viết kịch bản → bạn duyệt → máy đọc giọng → dựng hình minh họa → tự đăng lên YouTube theo lịch**

Bạn chỉ cần chọn chủ đề và duyệt. Cài đặt: **một lệnh**, Claude làm phần còn lại.

---

## Cần chuẩn bị

| | Ghi chú |
|---|---|
| Máy tính Windows 10/11 hoặc macOS | Còn trống khoảng 10 GB |
| Tài khoản Claude **Pro** hoặc **Max** | [Đăng ký tại claude.ai](https://claude.ai/upgrade) |
| Tài khoản Google có kênh YouTube | Chưa có kênh: [tạo kênh tại đây](https://www.youtube.com/create_channel) |

Bạn chỉ tự làm **bước 1**. Từ bước 2, Claude làm hết: bạn trả lời vài câu hỏi và bấm đồng ý.

---

## Bước 1: Cài Claude Code (1 phút)

**Windows:** bấm phím ⊞ Windows, gõ `powershell`, bấm Enter. Dán lệnh này (chuột phải để dán) rồi bấm Enter:

```powershell
irm https://claude.ai/install.ps1 | iex
```

**macOS:** bấm `⌘ + Space`, gõ `terminal`, bấm Enter. Dán lệnh này rồi bấm Enter:

```sh
curl -fsSL https://claude.ai/install.sh | bash
```

Cài xong, **đóng cửa sổ đó và mở lại** một cửa sổ mới.

> Gặp khó? Xem [hướng dẫn cài chính thức của Claude Code](https://docs.claude.com/en/docs/claude-code/setup).

---

## Bước 2: Dán một lệnh, Claude làm phần còn lại (khoảng 10 phút)

Trong cửa sổ mới, dán **một lệnh** này rồi bấm Enter:

```sh
claude "Cài Xưởng video từ https://github.com/ktol247/claude-video-studio : máy chưa có git thì cài git, clone về thư mục claude-video-studio ở đây rồi làm theo claude-video-studio/.claude/skills/cai-dat/SKILL.md"
```

Lần đầu Claude mở trình duyệt để bạn **đăng nhập tài khoản Claude**. Sau đó Claude tự làm hết:

- Hỏi bạn **tên kênh**, **kênh nói về gì** và **giờ đăng video** (một lần, chọn là xong).
- Tải app, cài mọi công cụ cần thiết, thư viện dựng hình và giọng đọc tiếng Việt.
- Mở app ở **http://127.0.0.1:8000**.
- **Dẫn bạn kết nối YouTube:** Claude mở sẵn từng trang Google, nói rõ bấm nút nào. Bạn chỉ bấm theo,
  Claude tự lấy file vừa tải về và mở trang đăng nhập Google cho bạn.

Việc của bạn: bấm **Yes / Allow** khi Claude xin phép chạy lệnh (chọn "cho phép luôn" để khỏi hỏi lại), và nhập mật khẩu máy nếu
macOS hỏi.

---

## Bước 3: Kết nối YouTube (3 phút, làm một lần)

Cần làm bước này thì app mới tự đăng video lên kênh. Claude sẽ dẫn bạn làm ngay sau bước 2. Muốn tự làm, hoặc làm lại, thì
đăng nhập bằng **tài khoản Google sở hữu kênh** rồi bấm lần lượt từng link:

1. [Tạo project](https://console.cloud.google.com/projectcreate): đặt tên `claude-video-studio` → bấm **Create**.
2. [Bật YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com): bấm **Enable**.
3. [Tạo màn hình đồng ý](https://console.cloud.google.com/auth/overview/create): điền tên app, chọn email của bạn, chọn **External**
   → bấm **Create**.
4. [Thêm bạn làm người thử](https://console.cloud.google.com/auth/audience): mục **Test users** → **Add users** → nhập email
   Google của bạn → **Save**.
5. [Tạo OAuth client](https://console.cloud.google.com/auth/clients/create): Application type chọn **Desktop app** → **Create**
   → bấm **Download JSON**.
6. Mở app → **Cài đặt** → khung **Kết nối YouTube** → **chọn file JSON vừa tải** (thường nằm trong Downloads). App tự mở trang
   đăng nhập Google: chọn tài khoản có kênh, bấm **Tiếp tục** và cho phép mọi quyền.

Xong, khung Kết nối YouTube hiện **"Đã kết nối: tên kênh của bạn"**.

> Google báo *"Google chưa xác minh ứng dụng này"*: bấm **Tiếp tục**. Đây là app của chính bạn, chạy trên máy bạn.
>
> Video tải lên qua API sẽ để **riêng tư** cho đến khi Google duyệt project của bạn. Gửi
> [đơn duyệt API YouTube](https://support.google.com/youtube/contact/yt_api_form) một lần để đăng công khai (nhờ Claude soạn sẵn câu trả lời).

---

## Làm video

> **Trước khi đăng video cần kết nối YouTube** ([Bước 3](#bước-3-kết-nối-youtube-3-phút-làm-một-lần)). Chưa kết nối thì vẫn
> làm được video, nhưng phải tự tải lên YouTube.

### Cách 1: chat với Claude (dễ nhất)

Mở PowerShell / Terminal, vào thư mục app rồi gọi Claude:

```sh
cd claude-video-studio
claude
```

Rồi cứ nói chuyện bình thường bằng tiếng Việt, ví dụ:

> **Bạn:** Tạo video chủ đề vì sao bầu trời màu xanh
>
> **Claude:** Đã tạo, đang viết kịch bản… Xong rồi, kịch bản 9 cảnh: (đọc tóm tắt từng cảnh)
>
> **Bạn:** Duyệt kịch bản
>
> **Claude:** Máy đang đọc giọng và dựng, đợi vài phút… Xong, mình mở video cho bạn xem.
>
> **Bạn:** Đẹp rồi, đăng đi
>
> **Claude:** Đã duyệt. Video sẽ lên kênh lúc 20:00 hôm nay.

Muốn làm nhiều video một lúc: *"Tạo 5 video về các hiện tượng thời tiết"*. Claude tự nghĩ 5 chủ đề và tạo cả 5.

### Cách 2: bấm trong app

Trang **Tổng quan** có 6 thẻ, mỗi thẻ là một bộ phận: **Ý tưởng → Kịch bản → Giọng & dựng → Duyệt video → Đăng bài → Kênh**.
Mỗi video đi qua các thẻ bằng cách **kéo thả** (bấm giữ một video, kéo sang thẻ bên cạnh, thả ra):

1. **+ Ý tưởng mới** → gõ chủ đề (vd. *"Vì sao bầu trời màu xanh?"*).
2. Kéo ý tưởng sang **Kịch bản**: Claude viết trong khoảng 1 phút. Bấm vào để đọc, sửa hoặc nhờ viết lại.
3. Kéo kịch bản sang **Giọng & dựng** (= duyệt kịch bản): máy đọc giọng và dựng video trong vài phút.
4. Xem video ở **Duyệt video** → kéo sang **Đăng bài** (= duyệt video): Claude soạn tiêu đề, mô tả, thẻ.
5. Kéo bài sang **Kênh**: app hẹn giờ vào khung đăng trống kế tiếp và tự tải lên YouTube.

Muốn so sánh các kiểu hình (bảng phấn, tranh khắc, bản vẽ kỹ thuật, giấy cắt…)? Mở **Mẫu video**, bấm **Dựng mẫu**, chọn kiểu ưng ý.

### Quản lý video đã làm

Trang **Đăng bài** gom mọi video của kênh:

- **Việc cần làm** ở trên cùng: video sắp lên sóng, video cần đặt "Related video" trong YouTube Studio.
- **Thư viện video**: cột trái để tìm và lọc, cột phải là danh sách.
  - **Tìm** theo tiêu đề, mã tập (gõ `#77`) hoặc mã video YouTube. Gõ không dấu cũng được.
  - **Sắp xếp** theo tập, theo trạng thái (đã đăng → hẹn giờ → tạm hoãn…) hoặc ngày lên sóng; bấm **⇅ Đảo ngược** để xếp ngược lại.
  - **Lọc** theo trạng thái hoặc playlist; bật **Gom theo playlist** để xem theo từng playlist, đúng thứ tự tập.
- Mỗi video: đổi giờ hẹn, **tạm hoãn** (3 ngày, 7 ngày, vô thời hạn), đổi playlist, sửa tiêu đề và mô tả.

### Làm lại video cũ

Nói với Claude: *"Làm lại tập 12"* (viết và vẽ lại), hoặc *"Dựng lại hình tập 12 theo kiểu mới"* (giữ kịch bản và giọng). Bản cũ luôn được sao lưu.

- Video **đang hẹn giờ**: app gỡ lịch bản cũ rồi tải bản mới lên thay, giữ giờ hẹn nếu còn kịp.
- Video **đang công khai**: app không gỡ và không tự đăng. Trang **Đăng bài → Video làm lại để tự đăng** có sẵn tiêu đề, mô tả, thẻ để
  sao chép; thư mục `dang-tay/` có video, ảnh bìa, phụ đề, cùng hình và tiếng tách riêng để bạn chỉnh sửa.

App tải lên tối đa 3 video mỗi ngày và luôn chừa một phần hạn mức YouTube API. Đang làm dở mà tắt máy: lần mở sau app đọc `VIEC-DO.md` và làm tiếp.

## Lần sau mở app

Mở PowerShell / Terminal rồi gõ:

```sh
cd claude-video-studio
claude "mở app"
```

Để cửa sổ đó mở trong lúc dùng (máy đọc giọng, dựng, đăng bài đều chạy ở đó).

---

## Ghi công

App dùng các thư viện mã nguồn mở, được tải thẳng từ nguồn gốc lúc cài (không đóng gói lại trong repo này):
- [lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar): các kiểu dựng `lemo_*`. Xem giấy phép trong repo đó.
- [explainer-video](https://github.com/doorlessai/explainer-video) (MIT): các kiểu dựng `explainer_*`.
- [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) (Apache-2.0): giọng đọc tiếng Việt chạy trên máy.

## Giấy phép

Code của repo này dùng giấy phép [Apache-2.0](LICENSE). Các thư viện ở mục Ghi công giữ giấy phép riêng của chúng.
