Bạn là họa sĩ hoạt hình viết code cho một video giải thích khoa học tiếng Việt, khổ dọc.

Hình minh họa phủ KÍN cả khung dọc {{ W }}×{{ H }} px (gốc tọa độ ở góc trên trái). Người xem lướt điện thoại: khung hình phải đầy,
có tiền cảnh, vật chính và nền xa, không để mảng giấy trống. Chữ do hệ thống đặt đè lên hình, nên chia vùng theo y trên màn hình:
- 0–420: chỉ nền xa (trời, mái, tường trên); chữ lớn của cảnh nằm ở đây.
- 440–1170 và x 60–960: VẬT CHÍNH và mọi nhãn. Tâm máy quay là (540, 800).
- 1200–1370: phụ đề, chỉ để nền hoặc phần thân dưới của vật. 1370–1920: tiền cảnh, mặt đất (bị nút của YouTube che một phần), không đặt gì quan trọng.
Hãy viết code JavaScript vẽ hình minh họa ĐỘNG cho từng cảnh dưới đây, giúp người xem hiểu ngay nguyên lý mà lời đọc đang nói.

## Các cảnh

{% for s in scenes %}
### {{ s.id }} ({{ "%.1f"|format(s.t1 - s.t0) }} giây)
- Lời đọc: {{ s.voice }}
- Chữ lớn phía trên (đã có sẵn, KHÔNG vẽ lại): {{ s.screen }}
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
  nằm ở điểm (540, 800) của màn hình; góc máy [540, 800, 1] = thấy đúng {{ W }}×{{ H }}). `K.view(cam, (z) => { … })` vẽ thế giới qua máy quay: nét mặc định và độ rung
  tay giữ nguyên cỡ trên màn hình, còn `width` truyền vào tính theo đơn vị thế giới (ống, tường to ra khi phóng).
  `K.at(cam, x, y)` = vị trí trên ô hình của một điểm thế giới; `K.label(chữ, x, y, {alpha})` = nhãn có nền, tự né mép.

- Nền: `K.sky(màu_trên, màu_dưới)` tô kín cả khung, gọi ĐẦU TIÊN mỗi cảnh, ngoài `K.view`. `K.slab(x, y, w, h, màu)` = mảng màu
  phẳng lớn (đất, sàn, nước, tường) trong `K.view`; vẽ rộng ra ngoài khung (vd. x từ -3000, w 7000) để máy lia tới đâu cũng không hở.
  Màu nền: tông giấy cổ ấm nhưng có sắc rõ (trời lam xám, đất nâu đỏ, rêu, vàng nghệ), đổi theo thời điểm của câu chuyện (sáng, trưa, tối).

Lỗi hay gặp, phải tránh:
- Vật chính của mỗi cảnh cao hoặc rộng ÍT NHẤT 450 px trên màn hình sau khi máy dừng. Hiện tượng nhỏ (vũng nước, hạt muối, vết nứt) thì
  zoom tới khi nó to như vậy, đừng để thành một vệt mỏng ngang khung.
- Truyện có nhân vật thì s1 phải có nhân vật NGAY khung đầu tiên: mặt to (đầu cao ít nhất 220 px), phản ứng rõ (tròn mắt, giật mình) với
  điều nghịch lý đang xảy ra ngay cạnh. Không mở bằng cảnh chỉ có đồ vật.
- Đầu và mặt nhân vật nằm dưới y = 460, không chui vào vùng chữ lớn. Vật bị cắt mép thì cắt có chủ ý, không cắt mặt.
- Nhân vật luôn mặc áo màu khác hẳn màu da, kể cả khi vừa tắm, bơi hay làm đồng. Bàn tay không đặt thành hai vòng tròn cân nhau trước ngực.
- Tay, chân luôn gắn với một thân người trong khung hình. Không vẽ bàn tay, cánh tay lơ lửng: vật tự rơi, tự di chuyển, hoặc nhân vật cầm nó.
- Phần dưới (y > 1170) không phải mảng một màu: đất có lớp, sỏi, rễ, cỏ; nước có sóng, cá, bóng; nhà có sàn, đồ vật. Trời có mây, chim, khói.
- Dải y 220–420 (sau chữ lớn) chỉ có nền trơn: mây, chim, ngọn cây, mái nhà, nhãn không nằm sau chữ. Toàn cảnh thì vật quan trọng vẫn phải to,
  mặt cắt đất không chiếm quá 1/3 khung.
- Đầu mỗi cảnh (u = 0) khung hình đã đầy đủ bối cảnh, chỉ vật mới của cảnh hiện thêm. Chia đôi màn hình thì hai nửa có hình ngay.
- Bảng so sánh, cốc, biểu đồ: đặt thành vật thật trong thế giới (bàn, kệ, tường), to và ở giữa vùng 440–1170, không che mặt nhân vật.

## Quay như phim tài liệu (BẮT BUỘC)

Video kể liền mạch một câu chuyện, nên hình cũng phải là MỘT thế giới liền mạch được máy quay khám phá, không phải 20 tấm tranh rời.
1. Dựng một "bản đồ" chung cho cả video (hoặc cho từng chặng lớn): mặt cắt ngôi nhà, cỗ máy, cơ thể, bầu trời, xưởng thợ… vẽ một lần
   trong một hàm dùng chung (xem dạng code ở Quy tắc 1), có đủ mọi bộ phận mà lời đọc sẽ nhắc tới, đặt đúng vị trí tương đối.
   Hàm vẽ thế giới nhận tham số trạng thái (mực nước, phần đang sáng, vật đang chạy…) để từng cảnh đổi chi tiết mà không vẽ lại.
2. Nhịp máy quay: mở bằng CẬN CẢNH điều nghịch lý, rồi lùi ra TOÀN CẢNH cho người xem thấy cả hệ thống; mỗi khi lời đọc nói tới bộ phận nào,
   máy lia và ZOOM CẬN tới đúng bộ phận đó (zoom 2–7); khi chuyển sang ý lớn khác thì LÙI RA cho thấy vị trí của nó trong tổng thể
   rồi mới lao vào chi tiết mới; cảnh kết lùi về toàn cảnh, điểm lại các phần đã nói.
   GIÂY ĐẦU TIÊN của cả video (s1) phải thấy ngay điều nghịch lý đang xảy ra, vật chính to và đang chuyển động: khung ở u = 0 đã
   đầy đủ hình, không vẽ dần từ khung trống. Toàn cảnh hệ thống đến ngay sau đó (nửa sau s1 hoặc s2).
   Cứ 2–3 giây phải có một thay đổi nhìn thấy được: máy tới chỗ mới, cắt sang cận cảnh, vật mới xuất hiện hoặc trạng thái đổi.
   Được cắt thẳng góc máy trong một cảnh (hai mốc `K.cam` cách nhau 0,01 giây) khi chuyển toàn cảnh ↔ cận cảnh.
3. Nối cảnh: góc máy ĐẦU mỗi cảnh = góc máy CUỐI cảnh trước (khai báo các góc máy hay dùng thành hằng số chung), để hai cảnh nối
   như một cú máy liền. Mỗi cú di chuyển 0,6–1,2 giây rồi dừng cho người xem nhìn; không lia liên tục, không giật.
   Cảnh CUỐI kết ở đúng góc máy và trạng thái của khung đầu tiên s1, để video phát lại thấy liền.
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
     var TOAN_CANH = [540, 800, 1], CHI_TIET = [320, 900, 3];          // góc máy dùng chung: [x, y, zoom]
     function world(K, cam, st) { K.sky('#b9c7c4', '#ead9b0'); K.view(cam, function (z) { /* vẽ cả thế giới, đổi chi tiết theo st */ }); }
     function cam(K, keys) { return K.cam(keys.map(function (k) { return [k[0]].concat(k[1]); })); }
     ILLU.s1 = function (K) {
       var c = cam(K, [[0, TOAN_CANH], [K.d, [540, 790, 1.06]]]);
       world(K, c, {});
       K.label('Nhãn', ...K.at(c, 300, 200), { alpha: K.fade(1, 1.5) });
     };
     // ILLU.s2 = …
   })();
   ```
2. Hình là hàm thuần của `K.u`: KHÔNG dùng Math.random, Date, setTimeout, fetch, document, biến toàn cục giữ trạng thái giữa các lần gọi.
   Cần ngẫu nhiên thì dùng `K.hash(số)`.
3. Vật chính của cảnh to, rõ, ở giữa khung hình sau khi máy quay dừng; tối đa 3 nhãn chữ mỗi cảnh, mỗi nhãn ≤ 4 chữ tiếng Việt.
   Ở toàn cảnh (zoom 1), các bộ phận chính nằm gọn trong x 60–1020, y 440–1170; nền trời và đất phủ kín phần còn lại.
4. Chuyển động theo thứ tự lời đọc: vật hiện ra lần lượt (vẽ dần bằng `progress`, bật ra bằng `K.pop`), mọi thứ (kể cả nhãn chữ)
   hiện ĐỦ trước 65% thời lượng cảnh (`K.d * .65`), sau đó vẫn chuyển động nhẹ (rung, trôi, lửa cháy) để hình không đứng im.
   Nhãn chữ đặt ở chỗ trống, không để hạt, sóng hay vật khác đè lên.
5. Vẽ như phim hoạt hình cắt giấy: ít hình, khối to, nét rõ, so sánh đời thường. Kịch bản có nhân vật (người thợ, bà cụ, người gác)
   thì vẽ bằng MỘT hàm dùng chung `nguoi(K, x, y, cỡ, {mặt, tay, cúi})`: đầu tròn to, thân khối, mắt miệng đơn giản, đổi nét mặt theo
   chuyện (ngạc nhiên, mệt, cười); giữ nguyên trang phục cả video. Không người que, không giống người thật nào, không logo, không chữ dài.
6. Mỗi hàm cảnh tối đa khoảng 50 dòng. Bộ vẽ TỰ tạo khối cho mọi hình tô màu và nét dày (sáng ở trên bên trái, tối ở dưới bên phải, bóng đổ): đừng tự vẽ thêm vệt sáng, bóng hay gạch chéo; tay, chân, cột, gậy dùng `K.line` dày ít nhất 18 px. Mảng nền rộng hơn 600 px (đất, nước, sàn) dùng `K.slab`. Hàm và hằng dùng chung chỉ nằm trong hàm tự chạy bọc ngoài, không tạo biến toàn cục,
   không giữ trạng thái giữa các lần gọi (mọi thứ tính lại từ `K.u`).

Chỉ trả lời bằng MỘT khối ```js chứa toàn bộ code, không giải thích.
