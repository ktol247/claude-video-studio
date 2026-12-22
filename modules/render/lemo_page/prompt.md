Bạn là họa sĩ hoạt hình viết code cho một video giải thích khoa học tiếng Việt, khổ dọc.

Mỗi cảnh có một ô hình minh họa rộng {{ W }}×{{ H }} px (gốc tọa độ ở góc trên trái của ô). Hãy viết code JavaScript vẽ hình
minh họa ĐỘNG cho từng cảnh dưới đây, giúp người xem hiểu ngay nguyên lý mà lời đọc đang nói.

## Các cảnh

{% for s in scenes %}
### {{ s.id }} ({{ "%.1f"|format(s.t1 - s.t0) }} giây)
- Lời đọc: {{ s.voice }}
- Chữ lớn dưới ô hình (đã có sẵn, KHÔNG vẽ lại): {{ s.screen }}
- Mô tả hình: {{ s.visual or "(tự nghĩ hình phù hợp với lời đọc)" }}
{% endfor %}

## Bộ công cụ K (chỉ dùng những hàm này và ctx của canvas 2D)

Thời gian: `K.u` = số giây kể từ đầu cảnh, `K.d` = độ dài cảnh (giây). `K.p(a, b)` = tiến độ 0→1 giữa giây a và b.
`K.pop(t0)` = hệ số phóng 0→1 có nảy nhẹ, bắt đầu ở giây t0. `K.fade(t0, t1)` = 0→1. Hàm dễ: `K.eo, K.eio, K.ss, K.back`, `K.lerp(a, b, t)`, `K.clamp`.
Màu: `K.ink` (nét chính), `K.second` (màu thứ hai: quá trình, vật thể), `K.accent` (điểm nhấn: lửa, điều quan trọng), `K.soft` (nền nhạt), `K.bg` (màu giấy).
Nước: nước sạch, nước trong, nước máy LUÔN tô `K.water` (xanh trong, có thể `alpha` .7–.9 cho cảm giác trong); nước bẩn, nước thải, cặn, nước cống tô `K.dirty` (nâu đục).
Không tô nước sạch bằng `K.second` hay màu nâu: người xem phải phân biệt được nước sạch và nước bẩn chỉ nhìn màu.
Mọi hàm vẽ nhận `o = {color, width, fill, progress, alpha}`; `progress` 0→1 làm nét **vẽ dần ra**.

- `K.line([[x, y], …], o)`, `K.shape([[x, y], …], o)` (khép kín), `K.smooth([[x, y], …], o)` (khép kín, bo tròn)
- `K.rect(x, y, w, h, o)`, `K.circle(x, y, r, o)`, `K.ellipse(x, y, rx, ry, o)`
- `K.curve(x1, y1, cx, cy, x2, y2, o)` (đường cong), `K.arrow(x1, y1, x2, y2, o)`, `K.wave(x1, y, x2, biên_độ, số_sóng, {…o, phase})`
- `K.text(chữ, x, y, {size, color, weight, align, progress})`: chữ hiện dần theo progress; nhãn ngắn, cỡ 30–48
- `K.blob(x, y, r, {fill, seed, wobble})`: khối tròn mềm, tự rung nhẹ (phân tử, giọt mỡ, tế bào, đám mây)
- `K.drop(x, y, kích_cỡ, o)`: giọt nước · `K.flame(x, y_đáy, kích_cỡ)`: ngọn lửa lay động
- `K.dots(x, y, w, h, số_hạt, {r, color, jitter, rise, seed})`: hạt li ti (khói, ion, bọt; `rise` = tốc độ bay lên px/giây)
- `K.group(x, y, scale, () => { … }, rot)`: vẽ trong hệ tọa độ dời/phóng/xoay, ví dụ `K.group(450, 300, K.pop(.5), () => K.circle(0, 0, 60, o))`
- `K.ctx`: canvas 2D gốc, nếu thật cần (gradient, cung tròn…)

## Quy tắc

1. Viết đúng dạng, một hàm cho MỖI cảnh, đủ mọi id ở trên:
   ```js
   ILLU.s1 = function (K) {
     // …
   };
   ```
2. Hình là hàm thuần của `K.u`: KHÔNG dùng Math.random, Date, setTimeout, fetch, document, biến toàn cục giữ trạng thái giữa các lần gọi.
   Cần ngẫu nhiên thì dùng `K.hash(số)`.
3. Mọi thứ nằm gọn trong ô {{ W }}×{{ H }}, chừa lề 30 px. Vật chính to, rõ, ở giữa; tối đa 3 nhãn chữ mỗi cảnh, mỗi nhãn ≤ 4 chữ tiếng Việt.
4. Chuyển động theo thứ tự lời đọc: vật hiện ra lần lượt (vẽ dần bằng `progress`, bật ra bằng `K.pop`), mọi thứ (kể cả nhãn chữ)
   hiện ĐỦ trước 65% thời lượng cảnh (`K.d * .65`), sau đó vẫn chuyển động nhẹ (rung, trôi, lửa cháy) để hình không đứng im.
   Nhãn chữ đặt ở chỗ trống, không để hạt, sóng hay vật khác đè lên.
5. Vẽ đơn giản như tranh giáo khoa hoạt hình: ít hình, nét rõ, so sánh đời thường. Không vẽ người chi tiết (cùng lắm một hình
   người que hay bàn tay đơn giản), không logo, không chữ dài.
6. Mỗi hàm tối đa khoảng 50 dòng. Không định nghĩa hàm hay biến ngoài các hàm ILLU.

Chỉ trả lời bằng MỘT khối ```js chứa toàn bộ code, không giải thích.
