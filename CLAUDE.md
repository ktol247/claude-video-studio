# Kênh của tôi: ghi nhớ cho Claude

App làm video giải thích ngắn tiếng Việt cho kênh YouTube (Shorts khổ dọc).
File này được Claude Code tự nạp khi làm việc trong dự án (kể cả lúc app gọi `claude -p` để viết kịch bản), và
mục "Đang áp dụng" bên dưới được chèn thẳng vào prompt viết kịch bản (`modules/script/providers/claude_cli.py`). Giữ file ngắn.

## Kênh
- Kênh "Kênh của tôi", nói về: giải thích khoa học đời thường. (`/cai-dat` sửa dòng này theo câu trả lời của bạn.)

## Dùng app
- Người dùng nói "mở app": chạy nền `uv run app.py` trong thư mục dự án (trình duyệt tự mở http://127.0.0.1:8000).
- Cài lại, thiếu công cụ, chưa kết nối YouTube: làm theo `.claude/skills/cai-dat/SKILL.md` (bước nào đã xong thì bỏ qua).

## Luật cố định của kênh
- Bình luận của kênh dưới mỗi video CHỈ gồm đúng các câu hỏi mà chính video hỏi người xem (câu đố, câu A hay B, câu hỏi cuối), cùng thứ tự, không thêm câu nào khác (trường `comment` của kịch bản). Dòng đầu mô tả cũng là các câu hỏi đó.
- Nguồn tham khảo nằm trong mô tả video, không đăng thành bình luận.
- Mọi video phải có hình minh họa (công cụ dựng `lemo_*` hoặc `explainer_*`), không đăng bản `slides` (chỉ để duyệt nháp).
- Nhịp đọc: mỗi câu đọc riêng, nghỉ sau "." 0,55s · "?" 0,65s · "…" 0,8s. Kịch bản viết câu ngắn (≤ 14 chữ) và dùng "…" ngay trước đáp án hoặc điểm quan trọng (3–5 chỗ mỗi video).
- Chuỗi nhiều tập: tập A hẹn tập B ở cảnh cuối (trường `next`) thì B đăng ngay sau A, cùng playlist.

# Cải tiến kịch bản

## Đang áp dụng
- Mỗi video có ít nhất một câu hỏi mời bình luận trả lời được bằng một chữ, một con số hoặc "A hay B", gắn chặt nội dung vừa xem; không xin like, đăng ký.
- Khi chủ đề là một chuỗi, cảnh cuối nhử tập sau bằng một nghịch lý cụ thể của tập sau.

## Đang thử

## Nhật ký
