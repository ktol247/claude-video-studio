// Kiểm tra code hình minh họa trước khi dựng: node validate.mjs content.json scenes.js
// Chạy từng hàm ILLU[id](K) ở nhiều thời điểm với một "canvas giả" và in ra JSON {errors: {id: lỗi}, missing: [id]}.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const [, , contentPath, scenesPath] = process.argv;
const D = JSON.parse(fs.readFileSync(contentPath, 'utf8'));
const code = fs.readFileSync(scenesPath, 'utf8');
const out = { errors: {}, missing: [] };

const banned = [[/Math\.random/, 'Math.random'], [/\bDate\b/, 'Date'], [/performance\.now/, 'performance.now'],
  [/\bfetch\s*\(/, 'fetch'], [/\bdocument\./, 'document'], [/setTimeout|setInterval|requestAnimationFrame/, 'hẹn giờ'],
  [/\bimport\s*\(|\brequire\s*\(/, 'import']];
for (const [re, name] of banned) if (re.test(code)) out.errors._file = (out.errors._file || '') + `không được dùng ${name}; `;

// canvas giả: mọi thuộc tính và lời gọi đều hợp lệ, không vẽ gì
const noop = new Proxy(function () {}, {
  get: (_, k) => (k === 'measureText' ? () => ({ width: 10 }) : k === Symbol.toPrimitive ? () => 0 : noop),
  apply: () => noop,
  set: () => true,
});

const sandbox = { console: { log() {}, error() {} }, Math, ILLU: {} };
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(here, 'kit.js'), 'utf8'), sandbox);
try {
  vm.runInContext(code, sandbox, { timeout: 2000, filename: 'scenes.js' });
} catch (e) {
  out.errors._file = (out.errors._file || '') + e.message;
}

if (!out.errors._file) {
  sandbox.K = sandbox.makeKit(noop, 'flat', D.layout === 'full' ? { W: 1080, H: 1920, cy: 800, safe: [440, 1170] } : { W: 900, H: 560 });
  for (const s of D.scenes) {
    if (typeof sandbox.ILLU[s.id] !== 'function') { out.missing.push(s.id); continue; }
    const d = s.t1 - s.t0;
    for (const u of [0, .3, d * .25, d * .5, d * .75, d]) {
      sandbox.K.u = u; sandbox.K.d = d;
      try {
        vm.runInContext(`ILLU[${JSON.stringify(s.id)}](K)`, sandbox, { timeout: 1000 });
      } catch (e) {
        out.errors[s.id] = `ở giây ${u.toFixed(1)}: ${e.message}`;
        break;
      }
    }
  }
}
process.stdout.write(JSON.stringify(out));
