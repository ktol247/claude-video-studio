# Kênh của tôi: ghi nhớ cho Claude

App làm video giải thích ngắn tiếng Việt cho kênh YouTube (Shorts khổ dọc).
File này được Claude Code tự nạp khi làm việc trong dự án (kể cả lúc app gọi `claude -p` để viết kịch bản), và
mục "Đang áp dụng" bên dưới được chèn thẳng vào prompt viết kịch bản (`modules/script/providers/claude_cli.py`). Giữ file ngắn.

## Kênh
- Kênh "Kênh của tôi", nói về: giải thích khoa học đời thường. (`/cai-dat` sửa dòng này theo câu trả lời của bạn.)

## Dùng app
- Người dùng nói "mở app": chạy nền `uv run app.py` trong thư mục dự án (trình duyệt tự mở http://127.0.0.1:8000).
- Cài lại, thiếu công cụ, chưa kết nối YouTube: làm theo `.claude/skills/cai-dat/SKILL.md` (bước nào đã xong thì bỏ qua).

## Làm video qua chat (người dùng nói chuyện với Claude trong terminal, app phải đang mở)
- "Tạo video về <chủ đề>": `curl -s -X POST http://127.0.0.1:8000/api/videos --data-urlencode "topic=<câu hỏi hấp dẫn về chủ đề>"`
  (đặt chủ đề thành một câu hỏi ngắn kiểu "Vì sao…?"; nhiều chủ đề thì gọi nhiều lần). App tự viết kịch bản (khoảng 1 phút).
- Xem tiến độ, đọc kịch bản: `curl -s http://127.0.0.1:8000/api/episodes/<id>` (status, script.scenes, video). Đọc kịch bản cho
  người dùng gọn từng cảnh. Muốn sửa: mở trang http://127.0.0.1:8000/episodes/<id> để họ sửa trực tiếp (kịch bản lưu trong
  app, sửa file `script.json` không có tác dụng); muốn viết lại cả bài: `curl -s -X POST http://127.0.0.1:8000/episodes/<id>/rewrite`.
- "Duyệt kịch bản": `curl -s -X POST http://127.0.0.1:8000/zones/move -d "kind=script&to=render&id=<id>"` → máy đọc giọng, dựng (vài phút).
- "Cho xem video": mở file `video` trong kết quả ở trên (Windows `start "" "<file>"`, macOS `open "<file>"`).
- "Duyệt video" / "đăng": `curl -s -X POST http://127.0.0.1:8000/zones/move -d "kind=review&to=publish&id=<id>"` → app soạn tiêu đề, mô tả, đăng theo lịch.
- "Hẹn giờ đăng" (bài đã soạn mà chưa có giờ): `curl -s -X POST http://127.0.0.1:8000/zones/move -d "kind=publish&to=channel&id=<id>"` → vào khung đăng trống kế tiếp.
- curl báo không kết nối được: app chưa mở, chạy nền `uv run app.py` rồi đợi vài giây.
- Trả lời người dùng bằng tiếng Việt, ngắn, không nhắc tới lệnh curl.

## Luật cố định của kênh
- Bình luận của kênh dưới mỗi video CHỈ gồm đúng các câu hỏi mà chính video hỏi người xem (câu đố, câu A hay B, câu hỏi cuối), cùng thứ tự, không thêm câu nào khác (trường `comment` của kịch bản). Dòng đầu mô tả cũng là các câu hỏi đó.
- Nguồn tham khảo nằm trong mô tả video, không đăng thành bình luận.
- Mọi video phải có hình minh họa (công cụ dựng `lemo_*` hoặc `explainer_*`), không đăng bản `slides` (chỉ để duyệt nháp).
- Nhịp đọc: mỗi câu đọc riêng, nghỉ sau "." 0,55s · "?" 0,65s · "…" 0,8s. Kịch bản viết câu ngắn (≤ 14 chữ) và dùng "…" ngay trước đáp án hoặc điểm quan trọng (3–5 chỗ mỗi video).
- Chuỗi nhiều tập: tập A hẹn tập B ở cảnh cuối (trường `next`) thì B đăng ngay sau A, cùng playlist.
- Kiểu hình `lemo_engraving`: có khối sáng tối, nét khắc chỉ ở phía tối, màu tươi; nhân vật có da thịt và mặc quần áo (`kit.js`, `prompt.md` trong `modules/render/lemo_page/`).
- Vẽ hình là khâu riêng: `render.draw_parallel` tập vẽ cùng lúc (mặc định 3, trong `config.yaml`); giọng đọc và dựng video chạy từng tập một.

## Làm lại video
- `uv run python tools/redo.py <số tập…>` xem danh sách, thêm `--go` để làm thật; `--look` chỉ dựng lại hình, giữ kịch bản và giọng. App phải đang mở.
- Video đang hẹn giờ: app gỡ lịch bản cũ rồi tải bản mới. Video đang công khai: app không gỡ, không tự đăng; bài viết sẵn ở http://127.0.0.1:8000/posts/dang-tay, file trong `dang-tay/`.
- Việc dở nằm trong `VIEC-DO.md` (app tự tạo), app đọc và làm nốt mỗi lần khởi động. Đọc file này đầu phiên làm việc.

# Cải tiến kịch bản

## Đang áp dụng
- Mỗi video có ít nhất một câu hỏi mời bình luận trả lời được bằng một chữ, một con số hoặc "A hay B", gắn chặt nội dung vừa xem; không xin like, đăng ký.
- Khi chủ đề là một chuỗi, cảnh cuối nhử tập sau bằng một nghịch lý cụ thể của tập sau.

## Đang thử

## Nhật ký
