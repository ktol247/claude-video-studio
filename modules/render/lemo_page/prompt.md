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
- Máy quay: `K.cam([[giây, x, y, zoom], …])` trả về vị trí máy lúc này (lia và phóng mượt giữa các mốc; `(x, y)` là điểm thế giới
  nằm giữa ô hình, zoom 1 = thấy đúng {{ W }}×{{ H }}). `K.view(cam, (z) => { … })` vẽ thế giới qua máy quay: nét mặc định và độ rung
  tay giữ nguyên cỡ trên màn hình, còn `width` truyền vào tính theo đơn vị thế giới (ống, tường to ra khi phóng).
  `K.at(cam, x, y)` = vị trí trên ô hình của một điểm thế giới; `K.label(chữ, x, y, {alpha})` = nhãn có nền, tự né mép.

## Quay như phim tài liệu (BẮT BUỘC)

Video kể liền mạch một câu chuyện, nên hình cũng phải là MỘT thế giới liền mạch được máy quay khám phá, không phải 20 tấm tranh rời.
1. Dựng một "bản đồ" chung cho cả video (hoặc cho từng chặng lớn): mặt cắt ngôi nhà, cỗ máy, cơ thể, bầu trời, xưởng thợ… vẽ một lần
   trong một hàm dùng chung (xem dạng code ở Quy tắc 1), có đủ mọi bộ phận mà lời đọc sẽ nhắc tới, đặt đúng vị trí tương đối.
   Hàm vẽ thế giới nhận tham số trạng thái (mực nước, phần đang sáng, vật đang chạy…) để từng cảnh đổi chi tiết mà không vẽ lại.
2. Nhịp máy quay: cảnh mở đầu là TOÀN CẢNH (establishing shot) cho người xem thấy cả hệ thống; mỗi khi lời đọc nói tới bộ phận nào,
   máy lia và ZOOM CẬN tới đúng bộ phận đó (zoom 2–7); khi chuyển sang ý lớn khác thì LÙI RA cho thấy vị trí của nó trong tổng thể
   rồi mới lao vào chi tiết mới; cảnh kết lùi về toàn cảnh, điểm lại các phần đã nói.
3. Nối cảnh: góc máy ĐẦU mỗi cảnh = góc máy CUỐI cảnh trước (khai báo các góc máy hay dùng thành hằng số chung), để hai cảnh nối
   như một cú máy liền. Mỗi cú di chuyển 0,8–2 giây, dừng lại cho người xem nhìn; không lia liên tục, không giật.
4. Dẫn mắt: bộ phận đang được nói tới có viền sáng nhấp nháy nhẹ (`K.accent`, vẽ BÊN DƯỚI vật để không che màu thật); dòng chảy, khí,
   lực là nét đứt trôi theo đường đi, bong bóng, mũi tên. Mọi thứ chuyển động theo vật lý thật của lời đọc.
5. Nhãn chữ vẽ NGOÀI `K.view`, đặt bằng `K.label(chữ, ...K.at(cam, x, y))` (có thể cộng thêm độ lệch) để chữ luôn cùng cỡ, rõ nét.
   Nhãn của cảnh trước phải mờ đi khi máy rời khỏi chỗ đó.
6. Sáng tạo góc máy theo nội dung: đi dọc theo dòng chảy như máy quay bám theo nước, nhìn xuyên mặt cắt, so sánh hai bên bằng cách lia
   qua lại, phóng tới tận vi mô (phân tử, thớ vật liệu) rồi lùi ra vĩ mô. Chủ đề không có không gian chung (lịch sử, so sánh nhiều thứ)
   thì dựng "bàn làm việc" hoặc "dòng thời gian" làm thế giới và cho máy đi dọc theo nó.

## Quy tắc

1. Viết đúng dạng: phần dùng chung (vẽ thế giới, góc máy, đường ống…) đặt trong MỘT hàm tự chạy bọc ngoài, rồi một hàm cho MỖI cảnh,
   đủ mọi id ở trên:
   ```js
   (function () {
     var TOAN_CANH = [450, 280, 1], CHI_TIET = [270, 350, 4];          // góc máy dùng chung: [x, y, zoom]
     function world(K, cam, st) { K.view(cam, function (z) { /* vẽ cả thế giới, đổi chi tiết theo st */ }); }
     function cam(K, keys) { return K.cam(keys.map(function (k) { return [k[0]].concat(k[1]); })); }
     ILLU.s1 = function (K) {
       var c = cam(K, [[0, TOAN_CANH], [K.d, [450, 285, 1.05]]]);
       world(K, c, {});
       K.label('Nhãn', ...K.at(c, 300, 200), { alpha: K.fade(1, 1.5) });
     };
     // ILLU.s2 = …
   })();
   ```
2. Hình là hàm thuần của `K.u`: KHÔNG dùng Math.random, Date, setTimeout, fetch, document, biến toàn cục giữ trạng thái giữa các lần gọi.
   Cần ngẫu nhiên thì dùng `K.hash(số)`.
3. Vật chính của cảnh to, rõ, ở giữa khung hình sau khi máy quay dừng; tối đa 3 nhãn chữ mỗi cảnh, mỗi nhãn ≤ 4 chữ tiếng Việt.
   Ở toàn cảnh (zoom 1), thế giới nằm gọn trong ô {{ W }}×{{ H }}, chừa lề 30 px.
4. Chuyển động theo thứ tự lời đọc: vật hiện ra lần lượt (vẽ dần bằng `progress`, bật ra bằng `K.pop`), mọi thứ (kể cả nhãn chữ)
   hiện ĐỦ trước 65% thời lượng cảnh (`K.d * .65`), sau đó vẫn chuyển động nhẹ (rung, trôi, lửa cháy) để hình không đứng im.
   Nhãn chữ đặt ở chỗ trống, không để hạt, sóng hay vật khác đè lên.
5. Vẽ đơn giản như tranh giáo khoa hoạt hình: ít hình, nét rõ, so sánh đời thường. Không vẽ người chi tiết (cùng lắm một hình
   người que hay bàn tay đơn giản), không logo, không chữ dài.
6. Mỗi hàm cảnh tối đa khoảng 50 dòng. Hàm và hằng dùng chung chỉ nằm trong hàm tự chạy bọc ngoài, không tạo biến toàn cục,
   không giữ trạng thái giữa các lần gọi (mọi thứ tính lại từ `K.u`).

Chỉ trả lời bằng MỘT khối ```js chứa toàn bộ code, không giải thích.
