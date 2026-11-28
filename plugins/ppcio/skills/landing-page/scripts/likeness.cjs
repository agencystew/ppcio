// node likeness.cjs <a.png> <b.png> -> "LIKENESS: n" (-100 to 100): how alike two first screens are in layout.
// 0.9.0: version A ("Your page, fixed") must look like their live page, or the owner stops trusting all 4
// versions. Version D ("The bold one") must look different from A.
// The measure: both first screens drawn small in grey (48 x 30), then the correlation of light and dark at each
// place. Raw colour difference failed: two unrelated white pages scored 69 of 100 (28 Nov). The correlation, on
// the kit's past runs: their live page against its copy 100, against the kit's redesign -7 to 39, two unrelated
// live pages -2 to 28. Changed words and small fixes barely move it; a new layout does.
const { chromium } = require('playwright'); const fs = require('fs');
const [A, B] = process.argv.slice(2);
if (!A || !B || !fs.existsSync(A) || !fs.existsSync(B)) { console.log('Usage: kit.sh likeness <a.png> <b.png>'); process.exit(1); }
const url = f => 'data:image/png;base64,' + fs.readFileSync(f).toString('base64');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage();
  const score = await p.evaluate(async ([a, c]) => {
    const grey = src => new Promise(res => { const i = new Image(); i.onload = () => {
      const W = 48, H = 30, cv = document.createElement('canvas'); cv.width = W; cv.height = H; const x = cv.getContext('2d');
      const h = Math.min(i.height, Math.round(i.width * (i.height > i.width ? 844 / 390 : 900 / 1440))); // a phone shot is taller than wide, at any pixel ratio
      x.drawImage(i, 0, 0, i.width, h, 0, 0, W, H); const d = x.getImageData(0, 0, W, H).data; const g = [];
      for (let k = 0; k < d.length; k += 4) g.push(0.299 * d[k] + 0.587 * d[k + 1] + 0.114 * d[k + 2]); res(g); }; i.src = src; });
    const [g1, g2] = await Promise.all([grey(a), grey(c)]);
    const m = g => g.reduce((s, v) => s + v, 0) / g.length; const m1 = m(g1), m2 = m(g2);
    let num = 0, s1 = 0, s2 = 0; for (let k = 0; k < g1.length; k++) { const u = g1[k] - m1, v = g2[k] - m2; num += u * v; s1 += u * u; s2 += v * v; }
    return s1 && s2 ? Math.round(100 * num / Math.sqrt(s1 * s2)) : 0;
  }, [url(A), url(B)]);
  await b.close(); console.log(`LIKENESS: ${score}`);
})();
