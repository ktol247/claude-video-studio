// Bộ công cụ vẽ hình minh họa, dùng chung cho trang dựng (trình duyệt) và bước kiểm tra code (Node).
// Code hình của từng cảnh CHỈ gọi các hàm trong K, nên cùng một code chạy được ở mọi phong cách:
// phong cách (bảng trắng, hoạt hình phẳng…) quyết định nét vẽ và màu, không phải code của cảnh.
(function (G) {
  'use strict';
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const lerp = (a, b, t) => a + (b - a) * t;
  const seg = (t, a, b) => (b <= a ? (t >= b ? 1 : 0) : clamp((t - a) / (b - a)));
  const eo = t => 1 - Math.pow(1 - clamp(t), 3);
  const eio = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
  const ss = t => { t = clamp(t); return t * t * (3 - 2 * t); };
  const back = (t, s = 1.7) => { t = clamp(t) - 1; return 1 + t * t * ((s + 1) * t + s); };
  const hash = n => { n = Math.sin(n * 127.1 + 311.7) * 43758.5453; return n - Math.floor(n); };
  const vnoise = x => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(hash(i), hash(i + 1), u); };
  const TAU = Math.PI * 2;

  // Phong cách = màu + chất nét (cho hình minh họa) + cách trình bày trang (film.js đọc các khóa page*).
  //   hand: nét run tay · glow: nét phát sáng · chalk: nét phấn rỗ · hatch: tô khối có sáng tối chéo (tranh khắc)
  //   card: 'card' (thẻ bo góc có bóng) · 'plate' (khung in hai nét) · 'none' (vẽ thẳng lên nền)
  //   bgKind: kiểu nền · overlay: lớp chất liệu phủ toàn khung · track/title/sub*: màu thanh tiến độ, tiêu đề, phụ đề
  const STYLES = {
    // Hoạt hình phẳng: khối màu tươi, thẻ trắng trên nền xanh ngọc
    flat: { water: '#2f9fd8', dirty: '#8a6a3a', bg: '#DDF3EE', paper: '#ffffff', ink: '#1D2B3A', second: '#0E7C86', accent: '#FF8A3D', soft: '#CDEBE4', width: 6, hand: false,
      card: 'card', bgKind: 'flat', track: 'rgba(14,124,134,.18)', title: '#0E7C86', subBg: '#1D2B3A', subFg: '#ffffff' },
    // Bảng trắng: nét bút dạ run tay trên bảng trắng bóng
    whiteboard: { water: '#3a86d1', dirty: '#8a6a3a', bg: '#fbfaf6', paper: '#fbfaf6', ink: '#23262c', second: '#2a5cb3', accent: '#d97757', soft: '#e7e3da', width: 7, hand: true,
      card: 'none', bgKind: 'whiteboard', track: 'rgba(35,38,44,.12)', title: '#23262c', subBg: 'rgba(255,255,255,.92)', subFg: '#23262c',
      subBorder: 'rgba(35,38,44,.18)', underline: true },
    // Bảng phấn (lemo-opuscar/styles/chalkboard): bảng đá xanh đen #0f1c15, phấn trắng, phấn cam, phấn vàng nhạt
    chalkboard: { water: '#8fd3ff', dirty: '#c9a46a', bg: '#0f1c15', paper: '#14241b', ink: '#f2efe6', second: '#f3dd8e', accent: '#f39046', soft: 'rgba(242,239,230,.16)', width: 7, hand: true, chalk: true,
      card: 'none', bgKind: 'chalk', overlay: 'dust', track: 'rgba(242,239,230,.14)', title: '#f3dd8e', subBg: 'rgba(0,0,0,.38)', subFg: '#f2efe6',
      subBorder: 'rgba(242,239,230,.25)', underline: true, safetyBg: 'rgba(243,144,70,.22)', safetyFg: '#ffd2b0' },
    // Bản vẽ kỹ thuật (lemo-opuscar/styles/blueprint): giấy xanh #18336B→#2A58A6, nét trắng xanh #E7F0F9, dấu đỏ #C23B2E
    blueprint: { water: '#bfe6ff', dirty: '#e0b77a', bg: '#1f4589', paper: 'rgba(255,255,255,.04)', ink: '#E7F0F9', second: '#a9cdf5', accent: '#ff6b57', soft: 'rgba(231,240,249,.14)', width: 4, hand: false,
      card: 'plate', bgKind: 'blueprint', track: 'rgba(231,240,249,.18)', title: '#E7F0F9', subBg: 'rgba(13,17,22,.55)', subFg: '#E7F0F9',
      subBorder: 'rgba(231,240,249,.4)', safetyBg: 'rgba(194,59,46,.35)', safetyFg: '#ffe3de' },
    // Đèn neon (lemo-opuscar/styles/neon-tubes): bảng xanh đêm #0a1626, ống argon xanh, hồng neon, nét phát sáng
    neon: { water: '#4fc3ff', dirty: '#c98a3a', bg: '#0a1626', paper: 'rgba(10,22,38,.6)', ink: '#eaf7ff', second: '#4fc3ff', accent: '#ff4fa3', soft: 'rgba(79,195,255,.14)', width: 6, hand: false, glow: true,
      card: 'none', bgKind: 'neon', track: 'rgba(79,195,255,.16)', title: '#4fc3ff', subBg: 'rgba(0,0,0,.5)', subFg: '#eaf7ff',
      subBorder: 'rgba(255,79,163,.6)', safetyBg: 'rgba(255,79,163,.18)', safetyFg: '#ffc4e1' },
    // In risograph (lemo-opuscar/styles/risograph): giấy #F6F1E6, mực xanh Riso #0078BF, hồng huỳnh quang #FF48B0, vàng #FFE800, lưới chấm
    risograph: { water: '#0078BF', dirty: '#8a6a3a', bg: '#F6F1E6', paper: '#FBF7EE', ink: '#23306b', second: '#0078BF', accent: '#FF48B0', soft: '#FFEB6E', width: 6, hand: false,
      card: 'flatcard', bgKind: 'riso', overlay: 'halftone', track: 'rgba(0,120,191,.18)', title: '#0078BF', subBg: '#0078BF', subFg: '#FBF7EE' },
    // Tranh khắc trên giấy cổ (lemo-opuscar/styles/engraving): giấy #f1e8d2, khung bản in #e8ddc2, mực nâu đen, tô khối có sáng tối
    engraving: { water: '#4a8db8', dirty: '#8a6a3a', bg: '#f1e8d2', paper: '#e8ddc2', ink: '#2b1d12', second: '#6e4423', accent: '#a8322a', soft: '#dccaa0', width: 4, hand: true, solid: true, burin: true,
      card: 'plate', bgKind: 'paper', overlay: 'paper', track: 'rgba(43,29,18,.14)', title: '#2b1d12', subBg: 'rgba(43,29,18,.88)', subFg: '#f1e8d2',
      safetyBg: 'rgba(168,50,42,.14)', safetyFg: '#7a1f18' },
  };

  function makeKit(ctx, style, opt) {
    const S = STYLES[style] || STYLES.flat;
    opt = opt || {};
    const K = {
      ctx, style, W: opt.W || 900, H: opt.H || 560, CY: opt.cy || (opt.H || 560) / 2, u: 0, d: 1,   // CY: tâm máy quay theo chiều dọc
      bg: S.paper, ink: S.ink, second: S.second, accent: S.accent, soft: S.soft,
      water: S.water || S.second, dirty: S.dirty || '#8a6a3a',   // nước sạch (xanh trong) và nước bẩn, nước thải (nâu đục)
      clamp, lerp, seg, eo, eio, ss, back, hash, vnoise, TAU,
      font: opt.font || '"Be Vietnam Pro", Arial, sans-serif',
    };
    const hand = S.hand;
    let zoom = 1;                                          // độ phóng của camera đang dùng (K.view): nét, độ rung giữ cỡ trên màn hình
    K.p = (a, b) => seg(K.u, a, b);                       // tiến độ 0→1 giữa giây a và b của cảnh
    K.pop = (t0, dur = .45) => back(seg(K.u, t0, t0 + dur));   // hệ số phóng to khi một vật "bật" ra

    const wob = (x, y, i, seed) => hand
      ? [x + (vnoise(i * .045 + seed) - .5) * 6 / zoom, y + (vnoise(i * .045 + seed + 37.1) - .5) * 6 / zoom]
      : [x, y];

    function setStroke(o) {
      ctx.strokeStyle = o.color || K.ink;
      ctx.lineWidth = o.width || S.width / zoom;
      ctx.lineCap = 'round'; ctx.lineJoin = 'round';
      if (S.glow) { ctx.shadowColor = o.color || K.ink; ctx.shadowBlur = 18; }
    }
    // tranh khắc: tô vùng bằng các nét gạch chéo song song (đường path hiện tại làm vùng cắt)
    function hatchFill(pts, seed) {
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const [x, y] of pts) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
      ctx.save();
      ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath(); ctx.clip();
      ctx.strokeStyle = K.ink; ctx.globalAlpha *= .32; ctx.lineWidth = 1.6 / zoom;
      const h = y1 - y0, step = 8 / zoom;
      ctx.beginPath();
      for (let x = x0 - h; x < x1; x += step) { const j = (hash(x * .37 + seed) - .5) * 2; ctx.moveTo(x + j, y1); ctx.lineTo(x + h + j, y0); }
      ctx.stroke(); ctx.restore();
    }
    // tạo khối: ánh sáng từ trên bên trái, sáng dần ở góc đó, tối ở góc đối diện, viền tối trong và bóng đổ phía sau
    const draw = (pts, dx = 0, dy = 0) => { pts.forEach(([x, y], i) => (i ? ctx.lineTo(x + dx, y + dy) : ctx.moveTo(x + dx, y + dy))); ctx.closePath(); };
    function box(pts) {
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const [x, y] of pts) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
      return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0, m: Math.min(x1 - x0, y1 - y0) };
    }
    const opaque = (f) => typeof f === 'string' && !/^rgba|^hsla/.test(f);
    function castShadow(pts, b) {
      const d = Math.min(12 / zoom, b.m * .09);
      ctx.save(); ctx.fillStyle = 'rgba(24,14,8,.2)'; ctx.beginPath(); draw(pts, d * .8, d); ctx.fill(); ctx.restore();
    }
    // nét dao khắc: chỉ ở phía khuất sáng, uốn theo khối, càng vào tối nét càng to
    function burin(b, round) {
      const gap = 8.5 / zoom; ctx.strokeStyle = K.ink; ctx.lineCap = 'butt';
      if (round) {
        const R = Math.max(b.w, b.h) / 2, cx = b.x0 + b.w / 2 - R * .38, cy = b.y0 + b.h / 2 - R * .42, r0 = R * 1.02, r1 = R * 1.62;
        for (let q = r0; q < r1; q += gap) { const t = (q - r0) / (r1 - r0); ctx.globalAlpha = .3 + .45 * t; ctx.lineWidth = (1 + 2.6 * t) / zoom; ctx.beginPath(); ctx.arc(cx, cy, q, -.75, 2.4); ctx.stroke(); }
      } else {
        const gx = b.w * .9, gy = Math.min(b.h, b.w * 1.6) * .9, L = Math.hypot(gx, gy), ux = gx / L, uy = gy / L, far = b.w * ux + b.h * uy, from = L * .62, E = b.w + b.h;
        for (let q = from; q < far; q += gap) { const t = Math.min(1, (q - from) / (L * .6)); ctx.globalAlpha = .22 + .4 * t; ctx.lineWidth = (.9 + 2.1 * t) / zoom;
          const x = b.x0 + ux * q, y = b.y0 + uy * q; ctx.beginPath(); ctx.moveTo(x - uy * E, y + ux * E); ctx.lineTo(x + uy * E, y - ux * E); ctx.stroke(); }
      }
    }
    function volume(pts, b, round) {
      ctx.save(); ctx.beginPath(); draw(pts); ctx.clip();
      let g;
      if (round) { const R = Math.max(b.w, b.h) / 2, cx = b.x0 + b.w / 2, cy = b.y0 + b.h / 2; g = ctx.createRadialGradient(cx - R * .38, cy - R * .42, R * .05, cx - R * .1, cy - R * .1, R * 1.2); }
      else g = ctx.createLinearGradient(b.x0, b.y0, b.x0 + b.w * .9, b.y0 + Math.min(b.h, b.w * 1.6) * .9);
      g.addColorStop(0, 'rgba(255,246,222,.42)'); g.addColorStop(.42, 'rgba(255,246,222,.04)');
      g.addColorStop(.6, 'rgba(38,18,30,.03)'); g.addColorStop(1, 'rgba(38,18,30,.4)');
      ctx.fillStyle = g; ctx.fillRect(b.x0 - 9, b.y0 - 9, b.w + 18, b.h + 18);
      const d = Math.min(26 / zoom, b.m * .1);          // viền tối phía khuất sáng
      ctx.fillStyle = 'rgba(38,18,30,.17)'; ctx.beginPath(); ctx.rect(b.x0 - 99, b.y0 - 99, b.w + 198, b.h + 198); draw(pts, -d, -d * .8); ctx.fill('evenodd');
      if (S.burin && b.m * zoom > 44) { const ga = ctx.globalAlpha; burin(b, round); ctx.globalAlpha = ga; }
      ctx.restore();
    }
    function dense(pts, closed) {
      const P = closed ? pts.concat([pts[0]]) : pts, out = [];
      for (let i = 0; i < P.length - 1; i++) {
        const [x1, y1] = P[i], [x2, y2] = P[i + 1], n = Math.max(1, Math.ceil(Math.hypot(x2 - x1, y2 - y1) / 6));
        for (let k = 0; k < n; k++) out.push([lerp(x1, x2, k / n), lerp(y1, y2, k / n)]);
      }
      out.push(P[P.length - 1]);
      return out;
    }
    // làm tròn một đa giác khép kín (thuật toán Chaikin)
    function chaikin(pts, times) {
      for (let k = 0; k < times; k++) {
        const out = [];
        for (let i = 0; i < pts.length; i++) {
          const [x1, y1] = pts[i], [x2, y2] = pts[(i + 1) % pts.length];
          out.push([x1 * .75 + x2 * .25, y1 * .75 + y2 * .25], [x1 * .25 + x2 * .75, y1 * .25 + y2 * .75]);
        }
        pts = out;
      }
      return pts.concat([pts[0]]);
    }
    K.smooth = (pts, o = {}) => trace(chaikin(pts, 3), o, true);   // hình khép kín bo tròn từ vài điểm điều khiển
    // vẽ một đường dày đặc điểm, hiện dần theo o.progress (0→1)
    function trace(pts, o, closed) {
      const prog = o.progress === undefined ? 1 : clamp(o.progress);
      if (prog <= 0 || pts.length < 2) return;
      const cum = [0];
      for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
      const lim = cum[cum.length - 1] * prog, seed = o.seed !== undefined ? o.seed : pts[0][0] * .013 + pts[0][1] * .007;
      ctx.save();
      ctx.globalAlpha *= o.alpha === undefined ? 1 : o.alpha;
      const b = S.solid && o.fill && pts.length > 8 ? box(pts) : null, solid = b && opaque(o.fill) && b.m * zoom > 22;
      if (solid && prog >= 1 && b.m * zoom > 60) castShadow(pts, b);
      if (o.fill && (prog >= 1 || !hand)) {
        ctx.save();
        ctx.globalAlpha *= S.solid ? 1 : hand ? .9 : prog;
        ctx.fillStyle = o.fill;
        ctx.beginPath();
        pts.forEach(([x, y], i) => { const [a, b] = wob(x, y, i, seed); i ? ctx.lineTo(a, b) : ctx.moveTo(a, b); });
        ctx.closePath(); ctx.fill(); ctx.restore();
        if (S.hatch && pts.length > 8) hatchFill(pts, seed);
        if (solid) volume(pts, b, o.round);
      }
      if (o.stroke !== false) {
        setStroke(o);
        ctx.beginPath();
        let [x, y] = wob(pts[0][0], pts[0][1], 0, seed);
        ctx.moveTo(x, y);
        for (let i = 1; i < pts.length; i++) {
          if (cum[i] > lim) {
            const f = (lim - cum[i - 1]) / ((cum[i] - cum[i - 1]) || 1);
            [x, y] = wob(lerp(pts[i - 1][0], pts[i][0], f), lerp(pts[i - 1][1], pts[i][1], f), i, seed);
            ctx.lineTo(x, y);
            break;
          }
          [x, y] = wob(pts[i][0], pts[i][1], i, seed);
          ctx.lineTo(x, y);
        }
        ctx.stroke();
        if (S.chalk) {                    // phấn: nét bị rỗ, lộ màu bảng qua những chỗ phấn không bám
          ctx.save(); ctx.shadowBlur = 0; ctx.globalAlpha *= .45; ctx.strokeStyle = S.bg;
          ctx.lineWidth = Math.max(1.5, (o.width || S.width) * .55); ctx.setLineDash([1.5, 4.5, 1, 7]);
          ctx.lineDashOffset = seed * 31; ctx.stroke(); ctx.restore();
        }
      }
      ctx.restore();
    }

    // ——— hình cơ bản (mọi hàm nhận o: {color, width, fill, progress, alpha}) ———
    K.line = (pts, o = {}) => {
      const P = dense(pts, false), w = o.width || 0, tube = S.solid && w * zoom >= 18 && o.color && o.color !== K.ink && opaque(o.color);
      if (!tube) return trace(P, o, false);
      const n = P.length - 1, a = Math.atan2(P[n][1] - P[0][1], P[n][0] - P[0][0]);
      let nx = -Math.sin(a), ny = Math.cos(a); if (nx + ny * 1.2 > 0) { nx = -nx; ny = -ny; }   // pháp tuyến hướng về phía sáng
      const at = (k) => P.map(([x, y]) => [x + nx * w * k, y + ny * w * k]), seed = o.seed !== undefined ? o.seed : P[0][0] * .013 + P[0][1] * .007;
      const al = o.alpha === undefined ? 1 : o.alpha;
      trace(P, { ...o, seed, color: K.ink, width: w + S.width * 2 / zoom }, false);
      trace(P, { ...o, seed }, false);
      for (const [k, t, c] of [[-.2, .6, 'rgba(38,18,30,.1)'], [-.3, .4, 'rgba(38,18,30,.13)'], [-.38, .24, 'rgba(38,18,30,.14)'],
        [.14, .56, 'rgba(255,246,222,.08)'], [.19, .36, 'rgba(255,246,222,.09)'], [.22, .18, 'rgba(255,246,222,.1)']])
        trace(at(k), { ...o, seed, color: c, width: w * t, alpha: al }, false);
      if (S.burin && (o.progress === undefined || o.progress >= 1)) {          // vạch ngang ngắn phía tối của tay, chân, cột
        ctx.save(); ctx.globalAlpha *= al * .5; ctx.strokeStyle = K.ink; ctx.lineWidth = 1.7 / zoom; ctx.beginPath();
        let run = 0; const gap = 8.5 / zoom;
        for (let i = 1; i < n; i++) {
          run += Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]); if (run < gap) continue; run = 0;
          const [x, y] = P[i]; ctx.moveTo(x - nx * w * .5, y - ny * w * .5); ctx.lineTo(x - nx * w * .12, y - ny * w * .12);
        }
        ctx.stroke(); ctx.restore();
      }
    };
    K.shape = (pts, o = {}) => trace(dense(pts, true), o, true);
    K.rect = (x, y, w, h, o = {}) => K.shape([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], o);
    K.circle = (x, y, r, o = {}) => {
      const n = Math.max(24, Math.ceil(r / 2)), a0 = -2.2, over = hand ? .06 : 0, pts = [];
      for (let i = 0; i <= n; i++) { const a = a0 + (TAU * (1 + over)) * i / n; pts.push([x + Math.cos(a) * r, y + Math.sin(a) * r]); }
      trace(pts, { ...o, round: true }, true);
    };
    K.ellipse = (x, y, rx, ry, o = {}) => {
      const pts = [];
      for (let i = 0; i <= 48; i++) { const a = -2.2 + TAU * i / 48; pts.push([x + Math.cos(a) * rx, y + Math.sin(a) * ry]); }
      trace(pts, { ...o, round: true }, true);
    };
    K.curve = (x1, y1, cx, cy, x2, y2, o = {}) => {
      const pts = [];
      for (let i = 0; i <= 40; i++) { const t = i / 40; pts.push([lerp(lerp(x1, cx, t), lerp(cx, x2, t), t), lerp(lerp(y1, cy, t), lerp(cy, y2, t), t)]); }
      trace(pts, o, false);
    };
    K.arrow = (x1, y1, x2, y2, o = {}) => {
      const prog = o.progress === undefined ? 1 : clamp(o.progress);
      K.line([[x1, y1], [x2, y2]], { ...o, progress: seg(prog, 0, .8) });
      const hp = seg(prog, .8, 1);
      if (hp > 0) {
        const a = Math.atan2(y2 - y1, x2 - x1), L = (o.head || 26) * hp;
        K.line([[x2 - Math.cos(a - .5) * L, y2 - Math.sin(a - .5) * L], [x2, y2], [x2 - Math.cos(a + .5) * L, y2 - Math.sin(a + .5) * L]], { ...o, progress: 1 });
      }
    };
    K.wave = (x1, y, x2, amp, waves, o = {}) => {
      const pts = [], n = 60, ph = o.phase || 0;
      for (let i = 0; i <= n; i++) { const t = i / n; pts.push([lerp(x1, x2, t), y + Math.sin(t * waves * TAU + ph) * amp]); }
      trace(pts, o, false);
    };
    K.text = (str, x, y, o = {}) => {
      str = String(str);
      const prog = o.progress === undefined ? 1 : clamp(o.progress);
      const n = Math.round(str.length * prog);
      if (n <= 0) return;
      ctx.save();
      ctx.globalAlpha *= o.alpha === undefined ? 1 : o.alpha;
      ctx.font = `${o.weight || 700} ${o.size || 38}px ${K.font}`;
      ctx.textAlign = o.align || 'center'; ctx.textBaseline = 'middle';
      ctx.fillStyle = o.color || K.ink;
      if (S.glow) { ctx.shadowColor = o.color || K.ink; ctx.shadowBlur = 14; }
      ctx.fillText(str.slice(0, n), x, y);
      ctx.restore();
    };

    // ——— hình hay dùng cho kênh giải thích ———
    K.blob = (x, y, r, o = {}) => {             // khối tròn hữu cơ: phân tử, giọt mỡ, tế bào…
      const seed = o.seed || 1, wob2 = o.wobble === undefined ? .12 : o.wobble, pts = [];
      for (let i = 0; i <= 40; i++) {
        const a = TAU * i / 40, k = 1 + (vnoise(Math.cos(a) * 1.6 + seed * 3.1 + K.u * .6) - .5) * 2 * wob2;
        pts.push([x + Math.cos(a) * r * k, y + Math.sin(a) * r * k]);
      }
      trace(pts, { fill: o.fill === undefined ? K.soft : o.fill, ...o }, true);
    };
    K.drop = (x, y, s, o = {}) => {              // giọt nước, đầu nhọn hướng lên
      const pts = [];
      for (let i = 0; i <= 40; i++) {
        const a = TAU * i / 40;                 // a = 0 ở đỉnh nhọn, a = π ở đáy tròn
        pts.push([x + s * 1.05 * Math.sin(a) * Math.abs(Math.sin(a / 2)) ** 1.2, y - s * (.25 + 1.25 * Math.cos(a))]);
      }
      trace(pts, { fill: o.fill === undefined ? K.second : o.fill, ...o }, true);
    };
    K.flame = (x, y, s, o = {}) => {             // ngọn lửa đáy ở (x, y), cao khoảng 2s, lay động theo thời gian
      for (const [k, col] of [[1, o.color || K.accent], [.55, o.inner || '#FFD166']]) {
        const tip = (vnoise(K.u * 3 + k * 9) - .5) * .6 * s, sw = (vnoise(K.u * 2.3 + k * 5) - .5) * .25 * s;
        const h = 2.1 * s * k, w = .75 * s * k;
        const ctl = [[x - w, y - .3 * h], [x - w * .5 + sw, y - .72 * h], [x + tip, y - h], [x + w * .5 + sw, y - .68 * h],
          [x + w, y - .28 * h], [x + w * .55, y], [x - w * .55, y]];
        trace(chaikin(ctl, 3), { fill: col, color: col, width: 3, alpha: o.alpha, stroke: !hand ? false : undefined }, true);
      }
    };
    K.dots = (x, y, w, h, n, o = {}) => {        // n hạt rải trong ô, lắc nhẹ (khói, bụi, ion, bọt…)
      const r = o.r || 7, jit = o.jitter === undefined ? 6 : o.jitter, vy = o.rise || 0;
      for (let i = 0; i < n; i++) {
        const px = x + hash(i * 3.7 + (o.seed || 0)) * w, py0 = y + hash(i * 9.1 + (o.seed || 0)) * h;
        const py = vy ? y + ((py0 - y - vy * K.u) % h + h) % h : py0;
        const jx = (vnoise(K.u * 1.3 + i * 4.1) - .5) * 2 * jit, jy = (vnoise(K.u * 1.1 + i * 7.3) - .5) * 2 * jit;
        ctx.save(); ctx.globalAlpha *= o.alpha === undefined ? 1 : o.alpha; ctx.fillStyle = o.color || K.second;
        ctx.beginPath(); ctx.arc(px + jx, py + jy, r, 0, TAU); ctx.fill(); ctx.restore();
      }
    };
    K.group = (x, y, scale, fn, rot = 0) => {    // vẽ fn() trong hệ tọa độ dời tới (x, y), phóng scale, xoay rot (radian)
      if (scale <= 0) return;
      ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(scale, scale); fn(); ctx.restore();
    };
    K.fade = (t0, t1 = t0 + .4) => seg(K.u, t0, t1);

    // ——— camera: một "bản đồ" (thế giới) chung, máy quay lia / phóng tới từng phần ———
    // K.cam([[giây, x, y, zoom], …]): vị trí máy quay lúc này; (x, y) là điểm của thế giới nằm giữa ô hình, zoom 1 = thấy W×H.
    // Giữa hai mốc: chuyển động mượt (eio), zoom đổi theo tỉ lệ nên phóng to nhìn đều tay.
    K.cam = (keys) => {
      if (!keys || !keys.length) return { x: K.W / 2, y: K.CY, z: 1 };
      let a = keys[0], b = keys[0];                         // trước mốc đầu: đứng ở mốc đầu; sau mốc cuối: đứng ở mốc cuối
      for (let i = 0; i < keys.length; i++) if (keys[i][0] <= K.u) { a = keys[i]; b = keys[i + 1] || keys[i]; }
      const t = b === a ? 0 : eio(clamp((K.u - a[0]) / Math.max(.01, b[0] - a[0])));
      return { x: lerp(a[1], b[1], t), y: lerp(a[2], b[2], t), z: Math.exp(lerp(Math.log(a[3]), Math.log(b[3]), t)) };
    };
    // K.view(cam, () => {…}): vẽ thế giới qua máy quay. Bên trong, nét mặc định và độ rung tay giữ cỡ trên màn hình;
    // o.width truyền vào tính theo đơn vị thế giới (vật to ra khi phóng, như ống nước, bức tường).
    K.view = (cam, fn) => {
      ctx.save(); ctx.translate(K.W / 2, K.CY); ctx.scale(cam.z, cam.z); ctx.translate(-cam.x, -cam.y);
      const old = zoom; zoom = cam.z;
      try { fn(cam.z); } finally { zoom = old; ctx.restore(); }
    };
    // K.at(cam, x, y): điểm thế giới (x, y) nằm ở đâu trên ô hình; dùng để đặt nhãn chữ cỡ cố định ngoài K.view.
    K.at = (cam, x, y) => [(x - cam.x) * cam.z + K.W / 2, (y - cam.y) * cam.z + K.CY];
    // K.label(chữ, x, y, {alpha, size}): nhãn có nền giấy, tự né mép ô hình.
    K.label = (str, x, y, o = {}) => {
      const a = o.alpha === undefined ? 1 : o.alpha;
      if (a <= 0) return;
      ctx.save(); ctx.globalAlpha *= Math.min(1, a);
      const fs = opt.safe ? Math.max(44, o.size || 0) : o.size || 34;      // khung kín xem trên điện thoại: nhãn không nhỏ hơn 44
      ctx.font = `700 ${fs}px ${K.font}`;
      const w = ctx.measureText(String(str)).width + 28, h = fs * 1.3;
      x = clamp(x, w / 2 + 30, K.W - 30 - w / 2); y = opt.safe ? clamp(y, opt.safe[0] + h / 2, opt.safe[1] - h / 2) : clamp(y, h / 2 + 30, K.H - 30 - h / 2);
      ctx.fillStyle = K.bg; ctx.globalAlpha *= .9; ctx.fillRect(x - w / 2, y - h / 2, w, h); ctx.globalAlpha /= .9;
      ctx.strokeStyle = K.ink; ctx.lineWidth = 2; ctx.strokeRect(x - w / 2, y - h / 2, w, h);
      ctx.fillStyle = K.ink; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(String(str), x, y + 1);
      ctx.restore();
    };
    // K.sky(trên, dưới): tô kín cả khung (trời, tường, nền xa) bằng màu chuyển dọc. Gọi đầu tiên, NGOÀI K.view.
    K.sky = (top, bottom) => {
      const g = ctx.createLinearGradient(0, 0, 0, K.H);
      g.addColorStop(0, top); g.addColorStop(1, bottom || top);
      ctx.save(); ctx.fillStyle = g; ctx.fillRect(0, 0, K.W, K.H); ctx.restore();
    };
    // K.slab(x, y, w, h, màu): mảng màu phẳng lớn (đất, nước, sàn), không viền, không gạch chéo; dùng trong K.view.
    K.slab = (x, y, w, h, color) => { ctx.save(); ctx.fillStyle = color; ctx.fillRect(x, y, w, h); ctx.restore(); };
    return K;
  }

  G.makeKit = makeKit;
  G.KIT_STYLES = STYLES;
})(typeof window !== 'undefined' ? window : globalThis);
