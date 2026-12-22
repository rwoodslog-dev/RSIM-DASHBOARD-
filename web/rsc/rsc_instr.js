(function () {
"use strict";
let FAM = null, TCOL = null, SZ = 1;   // d273 : police et couleur des textes choisies dans l'editeur
/* RSC Dashboard : instruments photo (shift lights, compteurs, jauge, ecrans) — lumieres recolorees, valeurs dessinees en code */
const I = {"shift10":{"w":545,"h":109,"f":[[0,791]],"p":[[35,22,57,66,1477,791],[90,23,47,62,1871,791],[135,24,47,64,1708,791],[180,24,47,61,0,902],[226,22,46,62,1920,791],[271,24,46,66,1536,791],[316,23,46,69,1381,791],[361,22,46,70,1333,791],[406,22,46,67,1429,791],[451,22,56,65,1584,791]]},"shift5":{"w":367,"h":103,"f":[[547,791]],"p":[[45,19,61,62,1968,791],[105,19,55,63,1757,791],[160,19,55,63,1814,791],[214,19,55,61,49,902],[269,18,64,65,1642,791]]},"led_rond":{"w":237,"h":237,"f":[[1596,0]],"p":[[33,35,173,167,860,583]]},"led_carre":{"w":240,"h":237,"f":[[0,344]],"p":[[35,34,168,169,690,583]]},"jauge":{"w":148,"h":342,"f":[[0,0]],"p":[[36,37,76,267,438,0]]},"compteur":{"w":268,"h":266,"f":[[516,0],[786,0],[1056,0],[1326,0]],"p":[],"pv":[132.5,124.015]},"compteur_p":{"w":212,"h":211,"f":[[741,344],[955,344],[1169,344],[1383,344]],"p":[],"pv":[107.46428571428571,101.2525]},"ecran_lcd":{"w":495,"h":206,"f":[[0,583]],"p":[[52,42,393,127,1541,583]]},"ecran_gear":{"w":286,"h":276,"f":[[150,0]],"p":[[50,46,191,188,497,583]]},"ecran_seg":{"w":504,"h":167,"f":[[1035,583]],"p":[[45,43,415,89,916,791]]},"ecran_matrice":{"w":497,"h":212,"f":[[242,344]],"p":[[67,46,24,26,133,902],[90,46,25,25,423,902],[115,46,24,25,450,902],[139,46,25,25,476,902],[164,46,24,25,503,902],[188,46,25,25,529,902],[213,46,24,25,556,902],[237,46,24,25,582,902],[261,46,25,25,608,902],[286,46,24,25,635,902],[310,46,25,25,661,902],[335,46,24,25,688,902],[359,46,25,25,714,902],[384,46,24,25,741,902],[408,46,24,25,767,902],[67,71,23,24,1576,902],[90,70,25,26,159,902],[115,70,24,25,793,902],[139,70,25,26,186,902],[164,70,25,26,213,902],[189,70,24,25,819,902],[213,70,24,24,1601,902],[238,71,24,22,0,965],[262,70,23,24,1627,902],[286,71,24,25,845,902],[310,70,25,25,871,902],[335,71,24,24,1652,902],[359,70,25,25,898,902],[384,70,25,26,240,902],[409,71,22,24,1678,902],[67,95,24,25,925,902],[91,96,24,23,1942,902],[115,95,24,25,951,902],[140,95,24,25,977,902],[164,94,24,25,1003,902],[189,94,24,26,267,902],[213,95,25,24,1702,902],[237,95,25,23,1968,902],[261,95,25,24,1729,902],[286,95,24,25,1029,902],[310,95,25,25,1055,902],[335,94,24,26,293,902],[360,95,24,25,1082,902],[384,95,24,25,1108,902],[408,95,22,25,1134,902],[67,119,23,25,1158,902],[90,119,25,26,319,902],[115,119,24,25,1183,902],[139,119,24,25,1209,902],[164,119,24,26,346,902],[189,118,24,25,1235,902],[213,119,24,24,1756,902],[236,119,26,24,1782,902],[261,119,24,24,1810,902],[286,118,24,25,1261,902],[310,118,25,27,106,902],[359,119,25,25,1287,902],[384,119,24,25,1314,902],[409,119,23,26,372,902],[335,120,24,25,1340,902],[115,143,24,25,1366,902],[213,143,25,24,1836,902],[237,144,25,23,1995,902],[262,143,24,24,1863,902],[286,144,24,23,2022,902],[310,143,25,25,1392,902],[68,144,22,25,1419,902],[90,144,25,25,1443,902],[139,144,25,25,1470,902],[164,144,24,24,1889,902],[188,144,25,24,1915,902],[335,143,24,26,397,902],[359,144,25,25,1497,902],[384,144,25,25,1524,902],[408,144,23,25,1551,902]]}};
const TC = {};
function tint(img, id, j, col) { const k = id + j + col; if (TC[k]) return TC[k]; const p = I[id].p[j], cv = document.createElement("canvas"); cv.width = p[2]; cv.height = p[3];
  const c = cv.getContext("2d"); c.drawImage(img, p[4], p[5], p[2], p[3], 0, 0, p[2], p[3]); c.globalCompositeOperation = "source-in"; c.fillStyle = col; c.fillRect(0, 0, p[2], p[3]); return (TC[k] = cv); }
function frame(c, img, it, i) { const f = it.f[i]; c.drawImage(img, f[0], f[1], it.w, it.h, 0, 0, it.w, it.h); }
/* points de la matrice ranges en vraie grille (ligne puis colonne) */
function grid(it) { if (it._g) return it._g; const P = it.p.map((p, j) => [p[0] + p[2] / 2, p[1] + p[3] / 2, j]); const ys = P.map(p => p[1]).sort((a, b) => a - b), xs = P.map(p => p[0]).sort((a, b) => a - b);
  const cl = (v, n) => { const r = []; for (const a of v) { if (!r.length || a - r[r.length - 1][r[r.length - 1].length - 1] > 8) r.push([a]); else r[r.length - 1].push(a); } return r.map(g => g.reduce((s, x) => s + x, 0) / g.length); };
  const R = cl(ys), C = cl(xs), g = []; for (const p of P) { let ri = 0, ci = 0; R.forEach((y, i) => { if (Math.abs(y - p[1]) < Math.abs(R[ri] - p[1])) ri = i; }); C.forEach((x, i) => { if (Math.abs(x - p[0]) < Math.abs(C[ci] - p[0])) ci = i; }); g[ri * C.length + ci] = p[2]; }
  return (it._g = g); }
/* capuchon metal centre sur le pivot de l'aiguille */
function hub(c, x, y, r) { return (window.RSCHUB = window.RSCHUB || _hub)(c, x, y, r); }
function _hub(c, x, y, r) { c.save(); c.shadowColor = "rgba(0,0,0,.6)"; c.shadowBlur = r * 0.8; c.shadowOffsetY = r * 0.2; const g = c.createRadialGradient(x - r * 0.3, y - r * 0.4, r * 0.1, x, y, r);
  g.addColorStop(0, "#f4f5f6"); g.addColorStop(0.45, "#9ba0a6"); g.addColorStop(0.85, "#3c4045"); g.addColorStop(1, "#1a1c1f"); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); c.shadowColor = "transparent";
  c.fillStyle = "#15171a"; c.beginPath(); c.arc(x, y, r * 0.32, 0, 7); c.fill(); c.restore(); }
let INT = 1;   // luminosite en cours (0 a 2)
function lit(c, img, id, j, a, col, core) { a *= INT; if (a < 0.01) return; const p = I[id].p[j]; c.save(); c.globalAlpha = Math.min(1, a); c.shadowColor = col; c.shadowBlur = 12 * Math.max(0.3, INT);
  c.drawImage(tint(img, id, j, col), p[0], p[1]); c.shadowBlur = 0; if (core !== 0) { c.globalCompositeOperation = "screen"; c.globalAlpha = a * (core || 0.25); c.drawImage(img, p[4], p[5], p[2], p[3], p[0], p[1], p[2], p[3]); } c.restore(); }
function ease(st, k, t, dt, sp) { const A = st.A || (st.A = {}); A[k] = A[k] == null ? t : A[k] + (t - A[k]) * Math.min(1, dt * (sp || 25)); return A[k]; }
const SHIFT = ["#22e04a", "#22e04a", "#22e04a", "#22e04a", "#ffd21a", "#ffd21a", "#ffd21a", "#ff2a1a", "#ff2a1a", "#ff2a1a"];
/* 3x5 pixels pour la matrice de LED */
const F35 = {"0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001111", "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110", "E": "111100110100111", "F": "111100110100100", "G": "011100101101011", "H": "101101111101101", "I": "111010010010111", "J": "001001001101010", "K": "101101110101101", "L": "100100100100111", "M": "101111111101101", "N": "110101101101101", "O": "010101101101010", "P": "110101110100100", "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010", "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101", "Y": "101101010010010", "Z": "111001010100111", " ": "000000000000000", "%": "101001010100101", "-": "000000111000000", "+": "000010111010000", ".": "000000000000010", ":": "000010000010000", "!": "010010010000010", "?": "110001010000010", "/": "001001010100100", ">": "100010001010100", "<": "001010100010001", "°": "010101010000000"};
function draw(c, img, id, cx, cy, scale, st, dt, o) {
  FAM = o && o.fontFam ? "'" + o.fontFam + "',sans-serif" : null; TCOL = o && o.labelColor || null; SZ = o && o.textScale ? o.textScale : 1;
  const it = I[id]; if (!it || !img || !img.complete) return; st = st || {}; o = o || {}; dt = dt == null ? 1 / 60 : dt; const col = o.color || "#ff2a1a", v = st.value || 0; INT = o.intensity == null ? 1 : Math.max(0, +o.intensity);
  c.save(); c.translate(cx - it.w * scale / 2, cy - it.h * scale / 2); c.scale(scale, scale);
  if (id === "shift10" || id === "shift5") { frame(c, img, it, 0); const n = it.p.length, fr = Math.max(0, Math.min(1, v)), lo = o.from || 0.6, flash = fr >= (o.flash || 0.97);
    for (let j = 0; j < n; j++) { const on = flash ? ((st.t || 0) * 9) % 1 < 0.5 : fr >= lo + (1 - lo) * 0.95 * j / n; const cl = flash ? (o.flashColor || "#2a7cff") : (o.colors || SHIFT)[Math.floor(j * 10 / n)];
      lit(c, img, id, j, ease(st, j, on ? 1 : 0, dt, 40), cl); } }
  else if (id === "led_rond" || id === "led_carre") { frame(c, img, it, 0); lit(c, img, id, 0, ease(st, "l", v ? 1 : 0, dt, 30), col, 0.18); }
  else if (id === "jauge") { frame(c, img, it, 0); const p = it.p[0], fr = ease(st, "f", Math.max(0, Math.min(1, v)), dt, 6), h = p[3] * fr;
    c.save(); c.beginPath(); c.rect(p[0], p[1] + p[3] - h, p[2], h); c.clip(); lit(c, img, id, 0, 1, col, 0.15); c.restore(); }
  else if (id === "compteur" || id === "compteur_p") {
    frame(c, img, it, 1); const px = it.w / 2, py = it.h / 2, R = Math.min(it.w, it.h) * (id === "compteur" ? 0.36 : 0.35), a0 = -Math.PI * 1.25, sw = Math.PI * 1.5, n = o.ticks || 10, red = o.redFrom || 0.85;
    for (let i = 0; i <= n * 5; i++) { const q = i / (n * 5), a = a0 + sw * q, maj = i % 5 === 0, r1 = R * (maj ? 0.82 : 0.9);
      c.strokeStyle = q >= red ? "#ff3020" : "#e9ecef"; c.lineWidth = maj ? 3 : 1.4; c.beginPath(); c.moveTo(px + Math.cos(a) * r1, py + Math.sin(a) * r1); c.lineTo(px + Math.cos(a) * R, py + Math.sin(a) * R); c.stroke();
      if (maj && o.labels !== false) { c.fillStyle = q >= red ? "#ff3020" : (TCOL || "#e9ecef"); c.font = "600 " + Math.round(SZ * R * 0.16) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.textAlign = "center"; c.textBaseline = "middle";
        const lb = o.max != null ? Math.round((o.min || 0) + (o.max - (o.min || 0)) * q / (o.div || 1)) : i / 5; c.fillText(lb, px + Math.cos(a) * R * 0.64, py + Math.sin(a) * R * 0.64); } }
    if (o.unit) { c.fillStyle = TCOL || "#9aa1ab"; c.font = "500 " + Math.round(SZ * R * 0.13) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.textAlign = "center"; c.fillText(o.unit, px, py + R * 0.45); }
    const q = ease(st, "n", Math.max(0, Math.min(1, v)), dt, 12), cr = Math.min(it.w, it.h) * 0.07;   // aiguille centree sur le cadran, sans la queue
    c.save(); c.translate(px, py); c.rotate(-sw / 2 + sw * q); c.beginPath(); c.rect(-it.w, -it.h, it.w * 2, it.h + cr); c.clip(); c.translate(-it.pv[0], -it.pv[1]); frame(c, img, it, 2); c.restore(); hub(c, px, py, Math.min(it.w, it.h) * 0.058);
    c.save(); c.globalCompositeOperation = "screen"; c.globalAlpha = 0.16; frame(c, img, it, 3); c.restore(); frame(c, img, it, 0); }
  else if (id === "ecran_matrice") { frame(c, img, it, 0); const txt = String(st.text == null ? "" : st.text).toUpperCase(), cols = 15, rows = 5, G = grid(it);
    const bits = []; for (const ch of txt) { const g = F35[ch] || F35[" "], narrow = ".:!".includes(ch); for (let x = 0; x < 3; x++) { if (narrow && x !== 1) continue; const cl = []; for (let y = 0; y < 5; y++) cl.push(g[y * 3 + x] === "1"); bits.push(cl); } bits.push([0, 0, 0, 0, 0]); }
    bits.pop(); let off;   // tient dans 15 colonnes : centre ; sinon defile
    if (bits.length <= cols) off = Math.floor((cols - bits.length) / 2); else { const L = bits.length + 4, k = Math.floor(((st.t || 0) * (o.speed || 7)) % (L + cols)); off = cols - k; }
    for (let r = 0; r < rows; r++) for (let x0 = 0; x0 < cols; x0++) { const j = G[r * cols + x0]; if (j == null) continue; const x = x0 - off, on = x >= 0 && x < bits.length && bits[x][r]; lit(c, img, id, j, ease(st, j, on ? 1 : 0, dt, 30), col, 0.2); } }
  else { frame(c, img, it, 0); const p = it.p[0]; lit(c, img, id, 0, o.backlight == null ? 0.22 : o.backlight, col, 0);
    const txt = String(st.text == null ? "" : st.text); c.save(); c.beginPath(); c.rect(p[0], p[1], p[2], p[3]); c.clip(); const tc = o.textColor || col; c.fillStyle = tc; c.shadowColor = tc; c.shadowBlur = 10 * INT; c.globalAlpha = Math.min(1, 0.35 + 0.65 * INT);
    const fs = (id === "ecran_gear" ? p[3] * 0.82 : p[3] * 0.62) * SZ, ff = id === "ecran_seg" ? "'DSEG7 Classic','Share Tech Mono',monospace" : id === "ecran_gear" ? "'Russo One','Roboto Condensed',sans-serif" : "'Share Tech Mono','Roboto Mono',monospace";
    const FN = z => o.fontCss ? o.fontCss(z) : (id === "ecran_lcd" ? "400 " : "700 ") + z + "px " + ff;   // police au choix
    c.font = FN(fs); let w = c.measureText(txt).width, f2 = fs; if (w > p[2] * 0.9 && SZ <= 1) { f2 = fs * p[2] * 0.9 / w; c.font = FN(f2); }
    const al = o.align || (id === "ecran_gear" ? "center" : "right"); c.textAlign = al; c.textBaseline = "middle";
    c.fillText(txt, al === "center" ? p[0] + p[2] / 2 : al === "left" ? p[0] + p[2] * 0.06 : p[0] + p[2] * 0.94, p[1] + p[3] / 2 + f2 * 0.04); c.restore();
    c.save(); c.globalCompositeOperation = "screen"; c.globalAlpha = 0.5; frame(c, img, it, 0); c.restore(); }
  c.restore();
}
window.RSCHUB = _hub;
/* grandes matrices de LED (photo des LED eteintes ; les LED allumees sont dessinees en code) */
const MX = {"matrice_1": {"w": 1411, "h": 280, "x": 0, "rows": [78.6, 108.8, 138.7, 168.7, 199.5], "cols": [85.0, 115.0, 146.0, 179.0, 213.0, 243.0, 275.0, 307.0, 339.0, 372.0, 403.0, 435.0, 468.0, 500.0, 533.0, 564.0, 596.0, 629.0, 662.0, 693.0, 725.0, 757.0, 789.0, 824.0, 854.0, 885.0, 917.0, 949.0, 984.0, 1016.0, 1045.0, 1076.0, 1110.0, 1140.0, 1172.0, 1203.0, 1236.0, 1270.0, 1299.0, 1328.0], "d": 21.0, "pitch": 32.0}, "matrice_2": {"w": 1410, "h": 285, "x": 1415, "rows": [76.1, 107.6, 141.2, 173.9, 206.7], "cols": [89.0, 124.0, 162.0, 198.0, 235.0, 271.0, 307.0, 344.0, 379.0, 415.0, 452.0, 488.0, 524.0, 560.0, 595.0, 631.0, 667.0, 702.0, 738.0, 774.0, 815.0, 846.0, 881.0, 917.0, 954.0, 993.0, 1025.0, 1060.0, 1098.0, 1133.0, 1168.0, 1204.0, 1240.0, 1281.0, 1313.0], "d": 22.0, "pitch": 36.0}, "matrice_3": {"w": 1417, "h": 301, "x": 2829, "rows": [79.4, 114.8, 150.2, 183.8, 220.1], "cols": [134.0, 180.0, 221.0, 268.0, 317.0, 364.0, 405.0, 450.0, 496.0, 547.0, 593.0, 638.0, 680.0, 726.0, 772.0, 818.0, 869.0, 915.0, 959.0, 1006.0, 1047.0, 1098.0, 1139.0, 1186.0, 1236.0, 1278.0], "d": 23.0, "pitch": 46.0}};
function textBits(txt) { const bits = []; for (const ch of String(txt == null ? "" : txt).toUpperCase()) { const g = F35[ch] || F35[" "], narrow = ".:!".includes(ch); for (let x = 0; x < 3; x++) { if (narrow && x !== 1) continue; const cl = []; for (let y = 0; y < 5; y++) cl.push(g[y * 3 + x] === "1"); bits.push(cl); } bits.push([0, 0, 0, 0, 0]); } bits.pop(); return bits; }
function matrix(c, img, id, cx, cy, scale, st, dt, o) { const m = MX[id]; if (!m || !img || !img.complete) return; st = st || {}; o = o || {}; dt = dt == null ? 1 / 60 : dt;
  const col = o.color || "#ff2a1a", cols = m.cols.length, bits = textBits(st.text), r = m.d * 0.5; let off; const IN = o.intensity == null ? 1 : Math.max(0, +o.intensity);
  if (bits.length <= cols) off = Math.floor((cols - bits.length) / (o.align === "left" ? 1e9 : 2)); else { const L = bits.length + 4, k = Math.floor(((st.t || 0) * (o.speed || 12)) % (L + cols)); off = cols - k; }
  c.save(); c.translate(cx - m.w * scale / 2, cy - m.h * scale / 2); c.scale(scale, scale); c.drawImage(img, m.x, 0, m.w, m.h, 0, 0, m.w, m.h);
  st.l = st.l || {}; for (let ri = 0; ri < 5; ri++) for (let ci = 0; ci < cols; ci++) { const x = ci - off, on = x >= 0 && x < bits.length && bits[x][ri] ? 1 : 0, key = ri * 100 + ci;
    let a = st.l[key] || 0; a += (on - a) * Math.min(1, dt * 30); st.l[key] = a; a *= IN; if (a < 0.02) continue; const px = m.cols[ci], py = m.rows[ri];
    c.globalAlpha = a; c.globalCompositeOperation = "lighter"; const g = c.createRadialGradient(px, py, 0, px, py, r * 2.1); g.addColorStop(0, col); g.addColorStop(0.45, col); g.addColorStop(1, "rgba(0,0,0,0)"); c.globalAlpha = Math.min(1, a * 0.45); c.fillStyle = g; c.fillRect(px - r * 2.1, py - r * 2.1, r * 4.2, r * 4.2);
    c.globalAlpha = Math.min(1, a); c.globalCompositeOperation = "source-over"; const g2 = c.createRadialGradient(px - r * 0.25, py - r * 0.3, 0, px, py, r * 0.92); g2.addColorStop(0, "#ffffff"); g2.addColorStop(0.35, col); g2.addColorStop(1, col); c.fillStyle = g2; c.beginPath(); c.arc(px, py, r * 0.92, 0, 7); c.fill(); }
  c.restore(); }
window.RSCMATRIX = { items: MX, draw: matrix, size: id => [MX[id].w, MX[id].h], bits: textBits };
const RSCINSTR = { items: I, draw, size: id => [I[id].w, I[id].h] };
if (typeof window !== "undefined") window.RSCINSTR = RSCINSTR;
})();

/* pneus : voiture vue de dessus (photo) + 4 pneus dessines (couleur = temperature, barre = usure) */
(function () {
let FAM = null, TCOL = null, SZ = 1;
const A = {"gt":{"x":0,"w":400,"h":580,"t":[[71.3,117.0,34.0,60.0,-1.0],[330.7,117.0,34.0,60.0,1.0],[71.3,379.0,34.0,64.0,-1.0],[330.7,379.0,34.0,64.0,1.0]]},"mono":{"x":404,"w":393,"h":556,"t":[[39.7,165.0,46.0,92.0,-1.0],[355.3,165.0,46.0,92.0,1.0],[39.5,413.0,50.0,104.0,-1.0],[356.5,413.0,50.0,104.0,1.0]]},"rallye_wrc":{"x":801,"w":375,"h":566,"t":[[42.0,139.0,35.4,91.4,-1.0],[335.0,139.0,35.4,91.4,1.0],[57.0,410.4,35.4,91.4,-1.0],[322.0,410.4,35.4,91.4,1.0]]},"rallye_groupeb":{"x":1180,"w":381,"h":547,"t":[[41.0,134.4,36.1,88.3,-1.0],[341.0,134.4,36.1,88.3,1.0],[53.0,396.5,36.1,88.3,-1.0],[332.0,396.5,36.1,88.3,1.0]]},"rallye_rally2":{"x":1565,"w":363,"h":554,"t":[[41.0,136.1,34.0,89.4,-1.0],[323.0,136.1,34.0,89.4,1.0],[58.0,401.7,34.0,89.4,-1.0],[311.0,401.7,34.0,89.4,1.0]]},"dtm":{"x":1932,"w":379,"h":551,"t":[[42.0,135.4,35.9,88.9,-1.0],[338.0,135.4,35.9,88.9,1.0],[56.0,399.5,35.9,88.9,-1.0],[326.0,399.5,35.9,88.9,1.0]]},"supertourisme":{"x":2315,"w":382,"h":547,"t":[[41.0,134.4,36.2,88.3,-1.0],[342.0,134.4,36.2,88.3,1.0],[56.0,396.5,36.2,88.3,-1.0],[329.0,396.5,36.2,88.3,1.0]]},"dtm_90":{"x":2701,"w":361,"h":547,"t":[[41.0,134.4,33.7,88.3,-1.0],[321.0,134.4,33.7,88.3,1.0],[56.0,396.5,33.7,88.3,-1.0],[314.0,396.5,33.7,88.3,1.0]]}};
function tcol(t) { const s = [[50, [40, 120, 255]], [75, [40, 210, 120]], [95, [60, 220, 80]], [110, [255, 200, 30]], [125, [255, 40, 30]]]; t = t == null ? 80 : t;
  if (t <= s[0][0]) return "rgb(" + s[0][1] + ")"; for (let i = 1; i < s.length; i++) if (t <= s[i][0]) { const k = (t - s[i - 1][0]) / (s[i][0] - s[i - 1][0]), a = s[i - 1][1], b = s[i][1];
    return "rgb(" + a.map((v, j) => Math.round(v + (b[j] - v) * k)) + ")"; } return "rgb(" + s[s.length - 1][1] + ")"; }
const PN = {"gt_neuf": [0, 0, 105, 190], "gt_use": [106, 0, 102, 190], "gt_tres": [209, 0, 100, 190], "gt_gris": [311, 0, 104, 190], "mono_neuf": [416, 0, 138, 190], "mono_use": [555, 0, 133, 190], "mono_tres": [689, 0, 135, 190], "mono_gris": [825, 0, 132, 190], "pluie": [958, 0, 107, 190], "terre": [1067, 0, 99, 190], "neige": [1167, 0, 104, 190], "pluie_gris": [1273, 0, 104, 190]};
let PIMG = null; function pimg() { if (!PIMG) { PIMG = new Image(); PIMG.src = (window.RSC_BASE || "") + "pneus.webp"; } return PIMG; }
const OFF = document.createElement("canvas");
function tyre(c, kind, x, y, w, h, temp, wear, heat) {               // pneu photo : usure (neuf / use / tres use) + chauffe (gomme grise recoloree)
  const im = pimg(); if (!im.complete || !im.naturalWidth) return false; const P = n => PN[n], X = x - w / 2, Y = y - h / 2;
  const put = (n, a) => { if (a < 0.01) return; const r = P(n); c.globalAlpha = a; c.drawImage(im, r[0], r[1], r[2], r[3], X, Y, w, h); c.globalAlpha = 1; };
  const slick = kind === "gt" || kind === "mono", wr = wear == null ? 1 : Math.max(0, Math.min(1, wear));
  if (slick) { const u = 1 - wr; put(kind + "_neuf", 1); put(kind + "_use", Math.min(1, u * 2)); put(kind + "_tres", Math.max(0, u * 2 - 1)); } else put(kind, 1);
  if (heat !== 0 && temp != null) { const g = slick ? kind + "_gris" : (kind === "pluie" ? "pluie_gris" : kind), r = P(g), W = Math.ceil(w), H2 = Math.ceil(h); OFF.width = W; OFF.height = H2;
    const o = OFF.getContext("2d"); o.drawImage(im, r[0], r[1], r[2], r[3], 0, 0, W, H2); if (!/gris/.test(g)) { o.globalCompositeOperation = "lighter"; o.drawImage(OFF, 0, 0); o.drawImage(OFF, 0, 0); }
    o.globalCompositeOperation = "multiply"; o.fillStyle = tcol(temp); o.fillRect(0, 0, W, H2); o.globalCompositeOperation = "destination-in"; o.drawImage(im, r[0], r[1], r[2], r[3], 0, 0, W, H2);
    c.globalAlpha = heat == null ? 0.7 : heat; c.drawImage(OFF, X, Y, w, h); c.globalAlpha = 1; }
  if (!slick && wear != null && wr < 1) { c.save(); c.globalAlpha = (1 - wr) * 0.5; c.fillStyle = "#000"; c.beginPath(); c.roundRect(X, Y, w, h, w * 0.25); c.fill(); c.restore(); }
  return true;
}
function draw(c, img, id, cx, cy, scale, st, o) { FAM = o && o.fontFam ? "'" + o.fontFam + "',sans-serif" : null; TCOL = o && o.labelColor || null; SZ = o && o.textScale ? o.textScale : 1; const a = A[id]; if (!a || !img.complete) return; st = st || {}; o = o || {}; const kind = o.tyre || (id === "mono" ? "mono" : "gt");
  const out = o.out == null ? 0.5 : o.out, ts = o.tsize || 1;               // sortie des pneus : 0 = affleurant (depasse a peine), 1 = bien sorti
  c.save(); c.translate(cx - a.w * scale / 2, cy - a.h * scale / 2); c.scale(scale, scale);
  const pos = a.t.map(t => { const [ex, y, w0, h0, side] = t, w = w0 * 1.25 * ts, h = h0 * 1.12 * ts; return [ex + side * (-w / 2 + 3 + out * w * 0.9), y, w, h, side]; });
  pos.forEach((p, i) => { const [x, y, w, h] = p; if (!tyre(c, kind, x, y, w, h, (st.temp || [])[i], (st.wear || [])[i], o.heat)) { c.fillStyle = tcol((st.temp || [])[i]); c.fillRect(x - w / 2, y - h / 2, w, h); } });
  if (o.shadow !== false) { c.save(); c.shadowColor = "rgba(0,0,0,.7)"; c.shadowBlur = 22; c.shadowOffsetY = 6; c.globalAlpha = 0.6; c.drawImage(img, a.x, 0, a.w, a.h, 0, 0, a.w, a.h); c.restore(); }
  c.drawImage(img, a.x, 0, a.w, a.h, 0, 0, a.w, a.h);
  if (o.color) c.drawImage(paint(img, id, o.color, o.finish), 0, 0, a.w, a.h);              // carrosserie a la couleur choisie
  if (o.number) { c.save(); c.fillStyle = TCOL || "rgba(255,255,255,.92)"; c.strokeStyle = "rgba(0,0,0,.5)"; c.lineWidth = 3; c.font = "900 " + Math.round(SZ * a.w * 0.16) + "px " + (FAM || "'Russo One','Roboto Condensed',sans-serif");
    c.textAlign = "center"; c.textBaseline = "middle"; c.strokeText(o.number, a.w / 2, a.h * 0.6); c.fillText(o.number, a.w / 2, a.h * 0.6); c.restore(); }
  /* d285 : phares et feux arriere = halos places a la main (feux.html) : couleur, forme (rond / carre / rectangle), direction, coupe ; rien tant qu'ils ne sont pas places */
  const FX = (window.RSC_FEUX || {})[id], HC = [[255, 196, 120], [205, 225, 255], [255, 238, 205], [255, 168, 70]][Math.max(0, Math.min(3, +o.haloIdx || 0))];
  const rgb = (h, def) => { const m = /^#?([0-9a-f]{6})$/i.exec(h || ""); if (!m) return def; const n = parseInt(m[1], 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; };
  const cut = (L, x, y, R) => { if (!L.cut || L.cut === "none") return; const p = (+L.cp || 0) * R, B = R * 40;       /* garder une partie seulement (ex. demi-halo sur la carrosserie) */
    c.beginPath(); if (L.cut === "haut") c.rect(x - B, y - B, 2 * B, B + p); else if (L.cut === "bas") c.rect(x - B, y + p, 2 * B, B); else if (L.cut === "gauche") c.rect(x - B, y - B, B + p, 2 * B); else c.rect(x + p, y - B, B, 2 * B); c.clip(); };
  const turn = (L, x, y) => { if (+L.rot) { c.translate(x, y); c.rotate(+L.rot * Math.PI / 180); c.translate(-x, -y); } };   /* d286 : rotation du halo / faisceau */
  const glow = (L, x, y, R, col, al) => { const sh = L.sh || "rond"; c.save(); turn(L, x, y); cut(L, x, y, R);
    if (sh === "rond") { const g = c.createRadialGradient(x, y, 0, x, y, R); g.addColorStop(0, "rgba(" + col + "," + al + ")"); g.addColorStop(0.45, "rgba(" + col + "," + (al * 0.45) + ")"); g.addColorStop(1, "rgba(" + col + ",0)"); c.fillStyle = g; c.fillRect(x - R, y - R, 2 * R, 2 * R); }
    else { const w = R * 0.9, h = sh === "carre" ? w : w * (+L.hr || 0.35); c.filter = "blur(" + Math.max(1, Math.round(R * 0.25)) + "px)"; c.fillStyle = "rgba(" + col + "," + (al * 0.6) + ")"; c.fillRect(x - w, y - h, 2 * w, 2 * h);
      c.filter = "blur(" + Math.max(1, Math.round(R * 0.08)) + "px)"; c.fillStyle = "rgba(" + col + "," + al + ")"; c.fillRect(x - w * 0.6, y - h * 0.6, w * 1.2, h * 1.2); }
    c.restore(); };
  if (FX && o.lights && o.halo !== null && (FX.f || []).length) { c.save(); c.globalCompositeOperation = "lighter";
    FX.f.forEach(L => { const col = rgb(L.c, HC), x = L.x * a.w, y = L.y * a.h, w0 = (L.r || 0.05) * a.w, len = (L.l || 0.45) * a.h, w1 = w0 * 3.2, dir = L.dir === "arriere" ? -1 : 1, g = c.createLinearGradient(0, y, 0, y - dir * len);
      g.addColorStop(0, "rgba(" + col + ",0.5)"); g.addColorStop(0.4, "rgba(" + col + ",0.18)"); g.addColorStop(1, "rgba(" + col + ",0)");
      c.save(); turn(L, x, y); cut(L, x, y, w0 * 1.6); c.filter = "blur(" + Math.round(a.w * 0.03) + "px)"; c.fillStyle = g; const dx = (L.x - 0.5) * a.w * 0.2;
      if (len > 0.01 * a.h) { c.beginPath(); c.moveTo(x - w0, y); c.lineTo(x - w1 + dx, y - dir * len); c.lineTo(x + w1 + dx, y - dir * len); c.lineTo(x + w0, y); c.closePath(); c.fill(); } c.restore();
      glow(L, x, y, w0 * 1.6, col, 0.45); });
    c.restore(); }
  const br = st.brake == null ? (o.lights ? 0.3 : 0) : Math.max(o.lights ? 0.3 : 0, Math.min(1, st.brake * 1.2));   // veilleuse + plus fort au freinage
  if (FX && br > 0.01 && (FX.r || []).length) { c.save(); c.globalCompositeOperation = "lighter";
    FX.r.forEach(L => glow(L, L.x * a.w, L.y * a.h, (L.r || 0.06) * a.w * 1.8, rgb(L.c, [255, 30, 20]), Math.min(1, br)));
    c.restore(); }
  if (out < 0.35) pos.forEach((p, i) => { const [x, y, w, h, side] = p, temp = (st.temp || [])[i]; if (temp == null) return;   // pneu presque cache : liseré de couleur pour voir la chauffe
    c.save(); c.globalAlpha = 0.9; c.fillStyle = tcol(temp); c.shadowColor = tcol(temp); c.shadowBlur = 8; c.fillRect(side < 0 ? x - w / 2 - 3 : x + w / 2, y - h * 0.42, 3, h * 0.84); c.restore(); });
  if (o.labels !== false) pos.forEach((p, i) => { const [x, y, w, h, side] = p, temp = (st.temp || [])[i], wear = (st.wear || [])[i], X = x - w / 2, f = a.t[i][2];
    c.fillStyle = "#e8eaed"; c.font = "700 " + Math.round(SZ * f * 0.62) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.textBaseline = "middle"; c.textAlign = side > 0 ? "left" : "right";
    const tx = side > 0 ? X + w + 8 : X - 8; c.fillText((temp == null ? "--" : Math.round(temp)) + "°", tx, y - h * 0.18); c.fillStyle = "#9aa1ab"; c.font = "500 " + Math.round(SZ * f * 0.48) + "px " + (FAM || "'Roboto Condensed',sans-serif");
    c.fillText(wear == null ? "" : Math.round(wear * 100) + "%", tx, y + h * 0.22); });
  c.restore(); }
const PC = {};
function paint(img, id, col, finish) { const k = id + col + finish; if (PC[k]) return PC[k]; const a = A[id], cv = document.createElement("canvas"); cv.width = a.w; cv.height = a.h; const o = cv.getContext("2d");
  o.filter = "brightness(2.3) contrast(1.15)"; o.drawImage(img, a.x, 0, a.w, a.h, 0, 0, a.w, a.h); o.filter = "none";
  o.globalCompositeOperation = "multiply"; o.fillStyle = col; o.fillRect(0, 0, a.w, a.h);
  if (finish === "brillant") { o.globalCompositeOperation = "soft-light"; const g = o.createLinearGradient(0, 0, a.w, a.h); g.addColorStop(0, "rgba(255,255,255,.55)"); g.addColorStop(0.5, "rgba(255,255,255,0)"); g.addColorStop(1, "rgba(255,255,255,.35)"); o.fillStyle = g; o.fillRect(0, 0, a.w, a.h); }
  o.globalCompositeOperation = "destination-in"; o.drawImage(img, a.x, 0, a.w, a.h, 0, 0, a.w, a.h);
  try { const src = document.createElement("canvas"); src.width = a.w; src.height = a.h; const sc = src.getContext("2d"); sc.drawImage(img, a.x, 0, a.w, a.h, 0, 0, a.w, a.h);   // vitres et pieces noires : on garde l'origine
    const S = sc.getImageData(0, 0, a.w, a.h).data, P = o.getImageData(0, 0, a.w, a.h); for (let i = 0; i < S.length; i += 4) { const l = (S[i] * 0.3 + S[i + 1] * 0.59 + S[i + 2] * 0.11) / 255, k = Math.max(0, Math.min(1, (l - 0.13) / 0.08));
      P.data[i + 3] = P.data[i + 3] * k; } o.putImageData(P, 0, 0); } catch (e) {}
  // garder les vitres sombres : on repasse la photo d'origine la ou elle est tres sombre
  o.globalCompositeOperation = "source-over"; o.filter = "brightness(1)"; return (PC[k] = cv); }
/* vue classique : juste les 4 pneus, temperature au-dessus (dash GT / rallye) */
function classic(c, cx, cy, W, H, st, o) { o = o || {}; FAM = o.fontFam ? "'" + o.fontFam + "',sans-serif" : null; TCOL = o.labelColor || null; SZ = o.textScale ? o.textScale : 1; st = st || {}; const kind = o.tyre || "gt", tw = W * 0.2, th = Math.min(H * 0.33, tw * 1.9), gx = W * 0.2, gy = H * 0.07;
  const xL = cx - (tw / 2 + gx / 2), xR = cx + (tw / 2 + gx / 2), yF = cy - (th / 2 + gy) + th * 0.18, yR = cy + (th / 2 + gy) + th * 0.18, mid = o.center || "chassis";
  c.save(); c.strokeStyle = "rgba(232,234,237,.55)"; c.fillStyle = "rgba(232,234,237,.85)"; c.lineWidth = Math.max(2, W * 0.012); c.lineCap = "round";
  if (mid === "chassis") { c.beginPath(); c.moveTo(xL + tw / 2, yF); c.lineTo(xR - tw / 2, yF); c.moveTo(xL + tw / 2, yR); c.lineTo(xR - tw / 2, yR); c.moveTo(cx, yF); c.lineTo(cx, yR); c.stroke();
    c.beginPath(); c.arc(cx, yF, W * 0.02, 0, 7); c.arc(cx, yR, W * 0.02, 0, 7); c.fill(); }
  else if (mid === "silhouette") { const w = gx * 1.15, h = (yR - yF) + th * 0.9; c.globalAlpha = 0.35; c.beginPath(); c.roundRect(cx - w / 2, cy + th * 0.18 - h / 2, w, h, w * 0.45); c.fill(); c.globalAlpha = 1;
    c.fillStyle = "rgba(14,15,17,.85)"; c.beginPath(); c.roundRect(cx - w * 0.34, cy + th * 0.18 - h * 0.18, w * 0.68, h * 0.2, w * 0.15); c.fill(); }
  else if (mid === "infos") { const t = st.temp || [], av = t.length ? t.reduce((p, v) => p + v, 0) / t.length : null, fr = t.length ? ((t[0] + t[1]) - (t[2] + t[3])) / 2 : 0;
    c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = tcol(av); c.font = "700 " + Math.round(SZ * gx * 0.42) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.fillText(av == null ? "--" : Math.round(av) + "°", cx, cy + th * 0.1);
    c.fillStyle = "#9aa1ab"; c.font = "500 " + Math.round(SZ * gx * 0.2) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.fillText("MOY.", cx, cy - th * 0.18); c.fillText((fr >= 0 ? "AV +" : "AR +") + Math.abs(Math.round(fr)) + "°", cx, cy + th * 0.4); }
  else if (mid === "freins") { (st.brakeT || [300, 300, 250, 250]).forEach((bt, i) => { const x = cx + (i % 2 ? 1 : -1) * gx * 0.22, y = i < 2 ? yF : yR, r = gx * 0.17, col = bt > 650 ? "#ff3a1a" : bt > 450 ? "#ffb020" : bt > 200 ? "#22e04a" : "#2a7cff";
      c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = "#26282c"; c.fill(); c.lineWidth = r * 0.45; c.strokeStyle = col; c.shadowColor = col; c.shadowBlur = 8; c.beginPath(); c.arc(x, y, r * 0.75, 0, 7); c.stroke(); c.shadowBlur = 0; }); }
  c.restore();
  [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([sx, sy], i) => { const x = cx + sx * (tw / 2 + gx / 2), y = cy + sy * (th / 2 + gy) + th * 0.18, temp = (st.temp || [])[i], wear = (st.wear || [])[i];
    if (!tyre(c, kind, x, y, tw, th, temp, wear, o.heat == null ? 0.85 : o.heat)) { c.fillStyle = tcol(temp); c.fillRect(x - tw / 2, y - th / 2, tw, th); }
    c.fillStyle = tcol(temp); c.font = "700 " + Math.round(SZ * tw * 0.42) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.textAlign = "center"; c.textBaseline = "bottom";
    c.fillText(temp == null ? "--" : Math.round(temp) + "°", x, y - th / 2 - 4);
    if (wear != null) { c.fillStyle = "#e8eaed"; c.font = "600 " + Math.round(SZ * tw * 0.3) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.textBaseline = "middle"; c.fillText(Math.round(wear * 100) + "%", x, y); } });
}
window.RSCAUTO = { cars: A, draw, classic, size: id => [A[id].w, A[id].h], tcol };
})();

/* cadrans photo (bague, cadran, aiguille, verre) + graduations dessinees */
(function () {
let FAM = null, TCOL = null, SZ = 1;
const D = {"blanc":{"bague":{"w":256,"h":253,"x":0,"y":0},"cadran":{"w":251,"h":249,"x":258,"y":0},"aiguille":{"w":44,"h":230,"pv":[21.5,131.0],"x":511,"y":0},"verre":{"w":243,"h":242,"x":557,"y":0}},"carbone":{"bague":{"w":264,"h":263,"x":802,"y":0},"cadran":{"w":259,"h":261,"x":1068,"y":0},"aiguille":{"w":46,"h":239,"pv":[22.5,137.0],"x":1329,"y":0},"verre":{"w":247,"h":250,"x":0,"y":265}},"orange":{"bague":{"w":267,"h":267,"x":249,"y":265},"cadran":{"w":259,"h":262,"x":518,"y":265},"aiguille":{"w":46,"h":239,"pv":[22.5,138.0],"x":779,"y":265},"verre":{"w":248,"h":256,"x":827,"y":265}},"demi":{"bague":{"w":277,"h":146,"x":1077,"y":265},"cadran":{"w":265,"h":140,"x":0,"y":534},"aiguille":{"w":39,"h":180,"pv":[19.0,132.0],"x":267,"y":534},"verre":{"w":274,"h":148,"x":308,"y":534}}};
const INK = { blanc: "#1b1c1f", orange: "#1b1c1f", carbone: "#eef0f2", demi: "#eef0f2" };
function part(c, img, e, x, y, s) { c.drawImage(img, e.x, e.y, e.w, e.h, x - e.w * s / 2, y - e.h * s / 2, e.w * s, e.h * s); }
function draw(c, img, st, cx, cy, size, v, o) { const d = D[st]; if (!d || !img.complete) return; o = o || {}; FAM = o.fontFam ? "'" + o.fontFam + "',sans-serif" : null; TCOL = o.labelColor || null; SZ = o.textScale ? o.textScale : 1; const demi = st === "demi", s = size / d.bague.w, R = d.cadran.w * s / 2;
  const py = demi ? cy + d.cadran.h * s / 2 - 10 * s : cy, a0 = demi ? Math.PI : Math.PI * 0.75, sw = demi ? Math.PI : Math.PI * 1.5, ink = o.ink || INK[st], red = o.redFrom == null ? 0.85 : o.redFrom;
  c.save(); part(c, img, d.cadran, cx, cy, s);
  const n = o.ticks || (demi ? 6 : 8), rr = R * (demi ? 0.86 : 0.8);
  for (let i = 0; i <= n * 5; i++) { const q = i / (n * 5), a = a0 + sw * q, maj = i % 5 === 0, r1 = rr * (maj ? 0.84 : 0.92);
    c.strokeStyle = q >= red ? "#e0281a" : ink; c.lineWidth = (maj ? 3 : 1.4) * s * 2; c.beginPath(); c.moveTo(cx + Math.cos(a) * r1, py + Math.sin(a) * r1); c.lineTo(cx + Math.cos(a) * rr, py + Math.sin(a) * rr); c.stroke();
    if (maj && o.labels !== false) { c.fillStyle = q >= red ? "#e0281a" : (TCOL || ink); c.font = "700 " + Math.round(SZ * rr * 0.17) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.textAlign = "center"; c.textBaseline = "middle";
      const lb = o.max != null ? Math.round((o.min || 0) + (o.max - (o.min || 0)) * q) : i / 5; c.fillText(lb, cx + Math.cos(a) * rr * 0.66, py + Math.sin(a) * rr * 0.66); } }
  if (o.unit) { c.fillStyle = TCOL || ink; c.globalAlpha = 0.7; c.font = "500 " + Math.round(SZ * rr * 0.13) + "px " + (FAM || "'Roboto Condensed',sans-serif"); c.textAlign = "center"; c.fillText(o.unit, cx, py + (demi ? -rr * 0.3 : rr * 0.42)); c.globalAlpha = 1; }
  const e = d.aiguille, ns = rr * 0.92 / e.pv[1], q = Math.max(0, Math.min(1, v)); c.save(); c.translate(cx, py); c.rotate(a0 + sw * q + Math.PI / 2);
  c.beginPath(); c.rect(-e.w * ns, -e.pv[1] * ns - 2, e.w * 2 * ns, e.pv[1] * ns + e.w * 0.55 * ns); c.clip();   // seulement l'aiguille du haut + le moyeu
  c.drawImage(img, e.x, e.y, e.w, e.h, -e.pv[0] * ns, -e.pv[1] * ns, e.w * ns, e.h * ns); c.restore(); window.RSCHUB(c, cx, py, rr * 0.1);
  c.save(); c.globalCompositeOperation = "screen"; c.globalAlpha = 0.14; part(c, img, d.verre, cx, cy, s); c.restore(); part(c, img, d.bague, cx, cy, s); c.restore(); }
window.RSCDIAL = { styles: D, draw };
})();
