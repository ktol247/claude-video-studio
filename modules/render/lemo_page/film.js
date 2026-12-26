// Trang dựng video giải thích (khuôn trang của lemo-opuscar): window.render(t) vẽ khung hình ở giây t, không phụ thuộc đồng hồ.
// Dữ liệu từ content.json; hình minh họa từng cảnh từ scenes.js (window.ILLU[id] = function (K) {...}).
(function () {
  'use strict';
  const cv = document.getElementById('c');
  let D, W, H, ctx, K, S;
  const ERR = {};
  const FONT = '"Be Vietnam Pro", Arial, sans-serif';
  const { clamp, lerp, seg, eo, eio, back, hash, vnoise } = (() => {
    const k = makeKit(document.createElement('canvas').getContext('2d'), 'flat');
    return k;
  })();

  // ——— bố cục khổ dọc 1080×1920, chừa vùng bị che của Shorts (trên 250, dưới 670, phải 120) ———
  const L = { prog: 272, title: 318, safety: 368, box: { x: 90, y: 410, w: 900, h: 560 }, screen: 1040, subBottom: 1245 };
  // Bố cục 'full' (content.layout, từ 25/12/2026): hình phủ kín khung, chữ lớn ở trên, phụ đề giữ chỗ cũ; vật chính nằm giữa y 440–1170.
  const FULL = { prog: 236, box: { x: 0, y: 0, w: 1080, h: 1920 }, screen: 330, safety: 1385, cy: 800, safe: [440, 1170] };
  const full = () => D.layout === 'full';

  function font(w, s) { return `${w} ${s}px ${FONT}`; }
  function wrap(txt, maxW, f) {
    ctx.font = f;
    const words = String(txt).split(/\s+/).filter(Boolean), out = [];
    let cur = '';
    for (const w of words) { const n = cur ? cur + ' ' + w : w; if (ctx.measureText(n).width > maxW && cur) { out.push(cur); cur = w; } else cur = n; }
    if (cur) out.push(cur);
    return out;
  }
  function fitSize(txt, maxW, w, s0, s1) { let s = s0; ctx.font = font(w, s); while (s > s1 && ctx.measureText(txt).width > maxW) { s -= 2; ctx.font = font(w, s); } return s; }
  function rrect(x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }

  // ——— nền ———
  let OVERLAY = null;   // lớp chất liệu phủ toàn khung (vẽ sẵn một lần)
  function makeOverlay() {
    if (!S.overlay) return null;
    const c = document.createElement('canvas'); c.width = W; c.height = H;
    const g = c.getContext('2d');
    if (S.overlay === 'halftone') {          // lưới chấm in lụa + hạt mực
      g.fillStyle = 'rgba(0,120,191,.07)';
      for (let y = 0; y < H; y += 9) for (let x = (y / 9) % 2 ? 4.5 : 0; x < W; x += 9) { g.beginPath(); g.arc(x, y, 1.6, 0, 6.283); g.fill(); }
      for (let i = 0; i < 9000; i++) { g.fillStyle = `rgba(35,48,107,${.04 + hash(i * 1.3) * .08})`; g.fillRect(hash(i * 7.1) * W, hash(i * 3.3) * H, 1.5, 1.5); }
    } else if (S.overlay === 'dust') {       // bụi phấn
      for (let i = 0; i < 14000; i++) { g.fillStyle = `rgba(242,239,230,${.02 + hash(i * 2.7) * .05})`; g.fillRect(hash(i * 5.3) * W, hash(i * 9.7) * H, 2, 2); }
    } else if (S.overlay === 'paper') {      // sợi giấy, vết ố, viền tối
      g.strokeStyle = 'rgba(110,68,35,.07)'; g.lineWidth = 1;
      for (let i = 0; i < 2600; i++) { const x = hash(i * 1.7) * W, y = hash(i * 4.9) * H, a = hash(i * 8.3) * 6.283, r = 6 + hash(i) * 16;
        g.beginPath(); g.moveTo(x, y); g.quadraticCurveTo(x + Math.cos(a) * r, y + Math.sin(a + 1) * r, x + Math.cos(a) * r * 2, y + Math.sin(a) * r * 2); g.stroke(); }
      for (let i = 0; i < 40; i++) { const x = hash(i * 6.1) * W, y = hash(i * 2.2) * H, r = 3 + hash(i * 3.9) * 14;
        const rg = g.createRadialGradient(x, y, 0, x, y, r); rg.addColorStop(0, 'rgba(154,106,52,.18)'); rg.addColorStop(1, 'rgba(154,106,52,0)'); g.fillStyle = rg; g.fillRect(x - r, y - r, r * 2, r * 2); }
      const v = g.createRadialGradient(W / 2, H / 2, W * .4, W / 2, H / 2, H * .75); v.addColorStop(0, 'rgba(90,60,30,0)'); v.addColorStop(1, 'rgba(90,60,30,.22)');
      g.fillStyle = v; g.fillRect(0, 0, W, H);
    }
    return c;
  }
  function background(t) {
    if (S.bgKind === 'chalk') {             // bảng đá loang nhẹ, vết lau phấn cũ, khung gỗ
      ctx.fillStyle = S.bg; ctx.fillRect(0, 0, W, H);
      for (let i = 0; i < 6; i++) {
        const x = hash(i * 5.1) * W, y = hash(i * 2.9) * H, r = 300 + hash(i * 3.3) * 400;
        const g = ctx.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, 'rgba(60,90,72,.22)'); g.addColorStop(1, 'rgba(60,90,72,0)');
        ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      }
      ctx.save(); ctx.strokeStyle = 'rgba(242,239,230,.045)'; ctx.lineWidth = 60; ctx.lineCap = 'round';
      for (let i = 0; i < 5; i++) { const y = 450 + i * 260 + hash(i) * 80; ctx.beginPath(); ctx.moveTo(60, y); ctx.bezierCurveTo(W * .3, y - 60, W * .7, y + 60, W - 60, y - 20); ctx.stroke(); }
      ctx.restore();
      ctx.fillStyle = '#5a3b22'; ctx.fillRect(0, 0, W, 22); ctx.fillRect(0, H - 22, W, 22); ctx.fillRect(0, 0, 22, H); ctx.fillRect(W - 22, 0, 22, H);
    } else if (S.bgKind === 'blueprint') {  // giấy xanh, lưới ô ly, vệt phủ ngang
      const g = ctx.createLinearGradient(0, 0, W, H); g.addColorStop(0, '#2A58A6'); g.addColorStop(1, '#18336B');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      ctx.save(); ctx.strokeStyle = 'rgba(231,240,249,.07)'; ctx.lineWidth = 1;
      ctx.beginPath(); for (let x = 0; x <= W; x += 30) { ctx.moveTo(x, 0); ctx.lineTo(x, H); } for (let y = 0; y <= H; y += 30) { ctx.moveTo(0, y); ctx.lineTo(W, y); } ctx.stroke();
      ctx.strokeStyle = 'rgba(231,240,249,.13)'; ctx.beginPath(); for (let x = 0; x <= W; x += 150) { ctx.moveTo(x, 0); ctx.lineTo(x, H); } for (let y = 0; y <= H; y += 150) { ctx.moveTo(0, y); ctx.lineTo(W, y); } ctx.stroke();
      ctx.strokeStyle = 'rgba(231,240,249,.5)'; ctx.lineWidth = 3; ctx.strokeRect(40, 200, W - 80, H - 400);
      ctx.lineWidth = 1; ctx.strokeRect(52, 212, W - 104, H - 424); ctx.restore();
      ctx.save(); ctx.font = font(600, 22); ctx.fillStyle = 'rgba(231,240,249,.55)'; ctx.textAlign = 'right';
      ctx.fillText(`TỜ ${String(sceneAt(t) + 1).padStart(2, '0')}/${String(D.scenes.length).padStart(2, '0')} · ${D.channel || ''}`.toUpperCase(), W - 70, H - 222); ctx.restore();
    } else if (S.bgKind === 'neon') {       // tường gạch tối, quầng sáng tím xanh
      ctx.fillStyle = S.bg; ctx.fillRect(0, 0, W, H);
      ctx.save(); ctx.strokeStyle = 'rgba(120,150,200,.06)'; ctx.lineWidth = 2; ctx.beginPath();
      for (let y = 0, r = 0; y < H; y += 46, r++) { ctx.moveTo(0, y); ctx.lineTo(W, y); for (let x = (r % 2) * 60; x < W; x += 120) { ctx.moveTo(x, y); ctx.lineTo(x, y + 46); } }
      ctx.stroke(); ctx.restore();
      const fl = .85 + .15 * vnoise(t * 3);
      for (const [x, y, c] of [[W * .2, 700, '79,195,255'], [W * .85, 1100, '255,79,163']]) {
        const g = ctx.createRadialGradient(x, y, 0, x, y, 700); g.addColorStop(0, `rgba(${c},${.16 * fl})`); g.addColorStop(1, `rgba(${c},0)`);
        ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      }
    } else if (S.bgKind === 'riso' || S.bgKind === 'paper') {
      ctx.fillStyle = S.bg; ctx.fillRect(0, 0, W, H);
      if (S.bgKind === 'riso') {             // hai mảng mực lệch bản (hồng, vàng) sau thẻ
        ctx.save(); ctx.globalAlpha = .85;
        ctx.fillStyle = '#FFE86A'; ctx.beginPath(); ctx.arc(W * .86 + Math.sin(t * .3) * 16, 930, 170, 0, 6.283); ctx.fill();
        ctx.fillStyle = 'rgba(255,72,176,.55)'; ctx.fillRect(40 + Math.sin(t * .25) * 14, 1290, 420, 240);
        ctx.restore();
      }
    } else if (S.bgKind === 'whiteboard') {
      const g = ctx.createLinearGradient(0, 0, 0, H); g.addColorStop(0, '#fdfcf8'); g.addColorStop(1, '#eeebe3');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      ctx.save(); ctx.strokeStyle = 'rgba(90,100,120,.07)'; ctx.lineWidth = 5; ctx.lineCap = 'round';
      for (let i = 0; i < 14; i++) {        // vết bút cũ mờ trên bảng
        const x = hash(i * 3.1) * W, y = 300 + hash(i * 7.7) * 1100, r = 30 + hash(i * 1.9) * 90;
        ctx.beginPath();
        if (i % 3) ctx.arc(x, y, r, hash(i) * 6, hash(i) * 6 + 2 + hash(i * 5) * 3);
        else { ctx.moveTo(x, y); ctx.lineTo(x + r * 1.6, y + (hash(i * 2) - .5) * 40); }
        ctx.stroke();
      }
      ctx.restore();
      const sx = ((t * 18) % (W * 2)) - W * .5;   // vệt sáng bóng của bảng
      const sg = ctx.createLinearGradient(sx, 0, sx + 500, 500);
      sg.addColorStop(0, 'rgba(255,255,255,0)'); sg.addColorStop(.5, 'rgba(255,255,255,.22)'); sg.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = sg; ctx.fillRect(0, 0, W, H);
    } else {
      ctx.fillStyle = S.bg; ctx.fillRect(0, 0, W, H);
      for (let i = 0; i < 3; i++) {
        const x = W * (.2 + .6 * hash(i * 4.2)) + Math.sin(t * .2 + i * 2) * 120, y = 500 + i * 450 + Math.cos(t * .17 + i) * 90, r = 380 - i * 60;
        const g = ctx.createRadialGradient(x, y, 0, x, y, r);
        g.addColorStop(0, 'rgba(255,255,255,.45)'); g.addColorStop(1, 'rgba(255,255,255,0)');
        ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
      }
    }
  }

  function sceneAt(t) {
    for (let i = 0; i < D.scenes.length; i++) if (t < D.scenes[i].t1 || i === D.scenes.length - 1) return i;
    return 0;
  }

  // ——— tiêu đề, tiến độ, cảnh báo ———
  function header(t, i) {
    const n = D.scenes.length, gap = 10, x0 = 90, wAll = 900, w = (wAll - gap * (n - 1)) / n;
    for (let k = 0; k < n; k++) {
      const s = D.scenes[k], f = k < i ? 1 : k > i ? 0 : clamp((t - s.t0) / (s.t1 - s.t0));
      ctx.fillStyle = S.track;
      rrect(x0 + k * (w + gap), L.prog, w, 10, 5); ctx.fill();
      if (f > 0) { ctx.fillStyle = S.accent; rrect(x0 + k * (w + gap), L.prog, Math.max(10, w * f), 10, 5); ctx.fill(); }
    }
    if (full()) {
      if (D.trial) { ctx.font = font(800, 26); ctx.textAlign = 'right'; ctx.fillStyle = '#c8363a'; ctx.fillText('BẢN THỬ', 960, L.prog - 14); }
      if (D.safety) {
        const fs = fitSize(D.safety, 760, 700, 28, 20);
        ctx.font = font(700, fs); ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
        const tw = ctx.measureText(D.safety).width + 56;
        ctx.save(); ctx.globalAlpha = .9; ctx.fillStyle = S.paper; rrect(W / 2 - tw / 2, L.safety - 26, tw, 48, 24); ctx.fill(); ctx.restore();
        ctx.fillStyle = S.safetyFg || '#8a3300'; ctx.fillText(D.safety, W / 2, L.safety + 8);
      }
      return;
    }
    const ts = fitSize(D.title, 860, 700, 40, 28);
    ctx.font = font(700, ts); ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
    ctx.save(); glow(S.title); ctx.fillStyle = S.title; ctx.fillText(D.title, W / 2, L.title + 12); ctx.restore();
    if (D.trial) { ctx.font = font(800, 26); ctx.textAlign = 'right'; ctx.fillStyle = S.glow || S.bgKind === 'chalk' || S.bgKind === 'blueprint' ? '#ff7a7e' : '#c8363a'; ctx.fillText('BẢN THỬ', 960, L.prog - 14); }
    if (D.safety) {
      const fs = fitSize(D.safety, 820, 700, 26, 18);
      ctx.font = font(700, fs);
      const tw = ctx.measureText(D.safety).width + 60;
      ctx.fillStyle = S.safetyBg || 'rgba(255,138,61,.18)'; rrect(W / 2 - tw / 2, L.safety - 22, tw, 42, 21); ctx.fill();
      ctx.fillStyle = S.safetyFg || '#8a3300'; ctx.textAlign = 'center'; ctx.fillText(D.safety, W / 2, L.safety + 8);
    }
  }
  function glow(c) { if (S.glow) { ctx.shadowColor = c; ctx.shadowBlur = 22; } }

  // khung chứa hình minh họa: thẻ bo góc, khung bản in hai nét, hoặc không khung
  function frame(b) {
    if (S.card === 'card') {
      ctx.save(); ctx.shadowColor = 'rgba(29,43,58,.14)'; ctx.shadowBlur = 40; ctx.shadowOffsetY = 14;
      ctx.fillStyle = S.paper; rrect(b.x, b.y, b.w, b.h, 36); ctx.fill(); ctx.restore();
    } else if (S.card === 'flatcard') {     // risograph: thẻ phẳng, bóng lệch màu hồng thay cho bóng mờ
      ctx.fillStyle = S.accent; rrect(b.x + 14, b.y + 14, b.w, b.h, 8); ctx.fill();
      ctx.fillStyle = S.paper; rrect(b.x, b.y, b.w, b.h, 8); ctx.fill();
      ctx.strokeStyle = S.ink; ctx.lineWidth = 3; ctx.stroke();
    } else if (S.card === 'plate') {
      ctx.fillStyle = S.paper; ctx.fillRect(b.x, b.y, b.w, b.h);
      ctx.strokeStyle = S.ink; ctx.globalAlpha *= .8; ctx.lineWidth = 2.4; ctx.strokeRect(b.x, b.y, b.w, b.h);
      ctx.lineWidth = .9; ctx.strokeRect(b.x + 9, b.y + 9, b.w - 18, b.h - 18); ctx.globalAlpha /= .8;
    }
  }

  // ——— hình minh họa của cảnh ———
  function illustration(t, i) {
    const s = D.scenes[i], b = L.box, u = t - s.t0, d = s.t1 - s.t0;
    const a = full() ? 1 : eo(seg(u, 0, .35)) * (i === D.scenes.length - 1 ? 1 : 1 - eio(seg(u, d - .22, d)));   // full: cắt thẳng, không có khung trống
    ctx.save();
    ctx.globalAlpha = a;
    if (!full()) frame(b);
    ctx.save();
    rrect(b.x, b.y, b.w, b.h, full() ? 0 : S.card === 'card' ? 36 : S.card === 'flatcard' ? 8 : 0); ctx.clip();
    ctx.translate(b.x, b.y);
    K.u = Math.max(0, u); K.d = d;
    const fn = window.ILLU && window.ILLU[s.id];
    let ok = false;
    if (typeof fn === 'function' && !ERR[s.id]) {
      try { ctx.save(); fn(K); ctx.restore(); ok = true; }
      catch (e) { ERR[s.id] = e.message; console.error('ILLU ' + s.id + ': ' + e.message); ctx.restore(); }
    }
    ctx.restore();
    if (!ok) fallback(s, u);
    ctx.restore();
  }
  function fallback(s, u) {          // cảnh chưa có hình: hiện mô tả hình trong khung nét đứt
    const b = L.box;
    ctx.save(); ctx.setLineDash([14, 12]); ctx.strokeStyle = S.second; ctx.lineWidth = 4;
    rrect(b.x + 30, b.y + 30, b.w - 60, b.h - 60, 28); ctx.stroke(); ctx.restore();
    const lines = wrap(s.visual || s.screen || '', b.w - 140, font(500, 34)).slice(0, 6);
    ctx.font = font(500, 34); ctx.fillStyle = S.ink; ctx.textAlign = 'center';
    lines.forEach((ln, k) => ctx.fillText(ln, W / 2, b.y + b.h / 2 - (lines.length - 1) * 23 + k * 46 + 12));
  }

  // ——— chữ lớn của cảnh: từng chữ bật ra ———
  function screenText(t, i) {
    const s = D.scenes[i], u = t - s.t0, d = s.t1 - s.t0;
    if (!s.screen) return;
    const size = fitSize(s.screen, 900, 800, 72, 50);
    const lines = wrap(s.screen, 900, font(800, size)).slice(0, 2);
    const out = i === D.scenes.length - 1 ? 0 : eio(seg(u, d - .22, d));
    let wi = 0;
    lines.forEach((ln, k) => {
      ctx.font = font(800, size);
      const words = ln.split(' '), total = ctx.measureText(ln).width, sp = ctx.measureText(' ').width;
      let x = W / 2 - total / 2;
      const y = L.screen + k * size * 1.12 + (lines.length === 1 ? size * .5 : 0);
      for (const w of words) {
        const p = back(seg(u, .2 + wi * .07, .55 + wi * .07)), ww = ctx.measureText(w).width;
        ctx.save(); ctx.globalAlpha = clamp(p) * (1 - out);
        ctx.translate(x + ww / 2, y + (1 - p) * 30); ctx.textAlign = 'center';
        if (full()) {                        // chữ nằm trên hình: viền màu giấy để luôn đọc được
          ctx.lineJoin = 'round'; ctx.strokeStyle = S.bg; ctx.lineWidth = size * .28; ctx.strokeText(w, 0, 0);
        }
        ctx.fillStyle = S.ink; glow(S.accent);
        ctx.fillText(w, 0, 0); ctx.restore();
        x += ww + sp; wi++;
      }
    });
    if (S.underline && !full()) {                       // gạch chân bút dạ / phấn dưới dòng chữ lớn cuối
      const p = eo(seg(u, .5, 1.1));
      const base = L.screen + (lines.length - 1) * size * 1.12 + (lines.length === 1 ? size * .5 : 0) + 24;
      ctx.save(); ctx.globalAlpha = 1 - out; ctx.strokeStyle = S.accent; ctx.lineWidth = 8; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(W / 2 - 160, base); ctx.lineTo(W / 2 - 160 + 320 * p, base - 3 + Math.sin(p * 3) * 3); ctx.stroke(); ctx.restore();
    }
  }

  // ——— phụ đề từng chữ (có words.json): cụm 2–3 chữ, chữ đang đọc tô vàng, cụm mới nảy ra ———
  const SUB = { font: '"Baloo 2", "Be Vietnam Pro", Arial, sans-serif', size: 76, y: 1280, maxW: 880,   // y = 2/3 chiều cao
                fg: '#ffffff', hi: '#ffc83d', stroke: 'rgba(24,14,8,.92)', maxWords: 3, pop: .2 };
  let CHUNKS = null;
  function chunks() {
    if (CHUNKS) return CHUNKS;
    // cụm ý: ngắt ở dấu câu, chuyển cảnh, chỗ nghỉ > 0.4 s; rồi chia đều mỗi cụm thành nhóm ≤ maxWords chữ (4 → 2+2, 5 → 3+2)
    const ws = D.words, phrases = [], out = [];
    let cur = [];
    ws.forEach((w, i) => {
      const prev = ws[i - 1];
      if (cur.length && (prev.scene !== w.scene || /[.,!?;:…]$/.test(prev.w) || w.t0 - prev.t1 > .4)) { phrases.push(cur); cur = []; }
      cur.push({ ...w, text: w.w.replace(/[.,!?;:…"“”]+$/, '') });
    });
    if (cur.length) phrases.push(cur);
    for (const ph of phrases) {
      const k = Math.ceil(ph.length / SUB.maxWords), base = Math.floor(ph.length / k);
      let rem = ph.length % k, i = 0;
      for (let g = 0; g < k; g++) { const n = base + (rem-- > 0 ? 1 : 0); out.push(ph.slice(i, i + n)); i += n; }
    }
    CHUNKS = out.map((c, k) => {
      const next = out[k + 1];
      return { words: c, t0: c[0].t0 - .04, t1: next ? Math.min(next[0].t0 - .04, c[c.length - 1].t1 + .45) : c[c.length - 1].t1 + .6 };
    });
    return CHUNKS;
  }
  function karaoke(t) {
    const c = chunks().find(c => t >= c.t0 && t < c.t1);
    if (!c) return;
    let size = SUB.size;
    const fnt = s => `800 ${s}px ${SUB.font}`;
    const line = c.words.map(w => w.text).join(' ');
    ctx.font = fnt(size);
    while (size > 44 && ctx.measureText(line).width > SUB.maxW) { size -= 2; ctx.font = fnt(size); }
    const space = ctx.measureText(' ').width, widths = c.words.map(w => ctx.measureText(w.text).width);
    const total = widths.reduce((a, b) => a + b, 0) + space * (c.words.length - 1);
    const p = clamp((t - c.t0) / SUB.pop, 0, 1);                       // nảy: 0.8 → 1.1 → 1
    const sc = p < .6 ? lerp(.8, 1.1, eo(p / .6)) : lerp(1.1, 1, eio((p - .6) / .4));
    ctx.save();
    ctx.translate(W / 2, SUB.y); ctx.scale(sc, sc);
    ctx.font = fnt(size); ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
    ctx.lineJoin = 'round'; ctx.miterLimit = 2;
    let x = -total / 2;
    c.words.forEach((w, k) => {
      const next = c.words[k + 1];
      const on = t >= w.t0 - .03 && (next ? t < next.t0 - .03 : true);
      ctx.save();
      ctx.shadowColor = 'rgba(0,0,0,.5)'; ctx.shadowBlur = 14; ctx.shadowOffsetY = 5;
      ctx.strokeStyle = SUB.stroke; ctx.lineWidth = size * .17; ctx.strokeText(w.text, x, 0);
      ctx.restore();
      ctx.fillStyle = on ? SUB.hi : SUB.fg; ctx.fillText(w.text, x, 0);
      x += widths[k] + space;
    });
    ctx.restore();
  }

  // ——— phụ đề (khớp với file .srt) ———
  function subtitle(t) {
    if (D.words && D.words.length) return karaoke(t);
    const c = D.cues.find(c => t >= c.t0 && t < c.t1 + .12);
    if (!c) return;
    const f = font(600, 38), lines = wrap(c.text, 820, f).slice(0, 2);
    const h = lines.length * 50 + 30, y = L.subBottom - h;
    ctx.fillStyle = S.subBg;
    rrect(90, y, 900, h, S.card === 'plate' ? 4 : 24); ctx.fill();
    if (S.subBorder) { ctx.save(); glow(S.subBorder); ctx.strokeStyle = S.subBorder; ctx.lineWidth = 2; ctx.stroke(); ctx.restore(); }
    ctx.font = f; ctx.textAlign = 'center'; ctx.textBaseline = 'alphabetic';
    ctx.fillStyle = S.subFg;
    lines.forEach((ln, k) => ctx.fillText(ln, W / 2, y + 52 + k * 50));
  }

  function render(t) {
    t = clamp(t, 0, D.dur);
    const i = sceneAt(t);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    background(t);
    if (!full()) header(t, i);
    illustration(t, i);
    if (full()) header(t, i);
    screenText(t, i);
    subtitle(t);
    if (OVERLAY) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.globalAlpha = 1; ctx.drawImage(OVERLAY, 0, 0); }
  }

  async function boot() {
    D = await (await fetch('content.json')).json();
    W = cv.width = D.W; H = cv.height = D.H;
    ctx = cv.getContext('2d');
    S = { ...KIT_STYLES[D.style] || KIT_STYLES.flat };
    if (full()) Object.assign(L, FULL);
    K = makeKit(ctx, D.style, { W: L.box.w, H: L.box.h, font: FONT, cy: full() ? L.cy : 0, safe: full() ? L.safe : null });
    OVERLAY = makeOverlay();
    await Promise.all(['500 38px', '600 38px', '700 38px', '800 72px'].map(s => document.fonts.load(`${s} ${FONT}`)).concat(document.fonts.load(`800 76px "Baloo 2"`, 'Ăâđ')));
    await document.fonts.ready;
    window.DUR = D.dur;
    window.render = render;
    window.TEXTS = t => {
      const i = sceneAt(t), s = D.scenes[i];
      return s.screen ? [{ id: s.id + '-screen', text: s.screen, x0: 90, y0: L.screen - 70, x1: 990, y1: L.screen + 90 }] : [];
    };
    render(0);
    window.READY = true;
  }
  boot();
  void lerp; void vnoise;
})();
