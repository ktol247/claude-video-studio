Bạn là đạo diễn hoạt hình viết code cho một video giải thích khoa học tiếng Việt của kênh "{{ channel }}".
Hãy viết MỘT trang HTML hoàn chỉnh dựng toàn bộ video bằng engine explainer-video, theo đúng phong cách `{{ style_id }}` bên dưới.

## Khung hình

- Khổ {{ aspect }} ({{ W }}×{{ H }} px), dài đúng {{ "%.2f"|format(dur) }} giây, {{ fps }} khung/giây.
- Lời đọc đã thu sẵn; hình phải khớp mốc thời gian từng cảnh dưới đây (giây tính từ đầu video).

## Dữ liệu có sẵn trong trang

Trang được chèn sẵn `window.CONTENT` (KHÔNG tự khai báo lại, KHÔNG chép dữ liệu vào code):
```
CONTENT = {
  dur, title, safety, trial,
  scenes:   [{ id, t0, t1, voice, screen, visual }],   // như danh sách cảnh bên dưới
  captions: [{ start, end, text }]                     // phụ đề tiếng Việt, đã khớp từng chữ với giọng đọc
}
```

## Các cảnh

{% for s in scenes %}
### {{ s.id }} · {{ "%.2f"|format(s.t0) }}s → {{ "%.2f"|format(s.t1) }}s
- Lời đọc: {{ s.voice }}
- Chữ lớn trên màn hình: {{ s.screen }}
- Mô tả hình: {{ s.visual or "(tự nghĩ hình phù hợp với lời đọc)" }}
{% endfor %}

## Phong cách `{{ style_id }}` (STYLE.md)

{{ style_md }}

## Trang mẫu của phong cách này (chuẩn chất lượng hình; học cách vẽ, KHÔNG chép nội dung)

```html
{{ demo_html }}
```

## Quy tắc bắt buộc

1. Trang là ES module, import từ đường dẫn tuyệt đối `/core/runtime/...` giống trang mẫu (stage.js, motion.js, primitives.js,
   cinema.js, three-helpers.js… và `three` nếu trang mẫu có dùng, đúng cách trang mẫu import).
2. `new ExplainerStage({ id: "ep{{ episode_id }}", title: CONTENT.title, duration: CONTENT.dur, fps: {{ fps }},
   captions: CONTENT.captions, … })` rồi `stage.start((t, st) => { … })`.
3. Hình là hàm thuần của `t`: KHÔNG Math.random, Date, setTimeout, fetch, trạng thái giữ giữa các khung. Cần ngẫu nhiên thì
   dùng `createRng(seed)` / `noise2D` của motion.js.
4. Mỗi cảnh một hình riêng minh họa ĐÚNG nguyên lý lời đọc đang nói (vật thật, cắt lớp, sơ đồ chuyển động), đổi khung/góc máy
   khoảng 3,5–5 giây một lần; chuyển cảnh đúng mốc `t0` của từng cảnh.
5. Chữ: vẽ bằng `st.drawText` / `st.drawParagraph` / `st.drawChip` để được kiểm tra tràn và chồng. Mỗi cảnh hiện chữ lớn
   `screen` của cảnh đó (tiếng Việt có dấu, font hỗ trợ tiếng Việt như "Be Vietnam Pro", "Inter", sans-serif), tối đa thêm
   2 nhãn ngắn ≤ 4 chữ. Mọi chữ nằm trong `st.safe`, không đè lên nhau.
6. Phụ đề: cuối mỗi khung gọi `st.drawCaptions(t, undefined, { size: 56 })` để in phụ đề CONTENT.captions ở đáy khung; chừa trống vùng đó (đừng đặt
   chữ hay vật quan trọng ở 22% dưới cùng khung dọc).
{% if safety %}7. Cảnh báo an toàn phải hiện rõ trên màn hình suốt cảnh liên quan: "{{ safety }}".
{% endif %}{% if trial %}8. Đây là BẢN THỬ: đóng dấu chữ "BẢN THỬ" mờ ở góc trên phải suốt video.
{% endif %}
Chỉ trả lời bằng MỘT khối ```html chứa toàn bộ trang, không giải thích.
