(function () {
"use strict";
/* RSC Dashboard : boutons photo (img/btn/boutons.webp), etats en images + transitions animees + couleur au choix */
const S = {"start_noir":{"k":"push","h":0,"n":"Start (bague noire)","w":206,"h2":208,"f":[[0,0],[206,0],[412,0]]},"start_chrome":{"k":"push","h":0,"n":"Start (bague chrome)","w":208,"h2":208,"f":[[618,0],[826,0],[1034,0]]},"power_noir":{"k":"push","h":120,"n":"Power (bague noire)","w":211,"h2":210,"f":[[1242,0],[1453,0],[1664,0]]},"power_chrome":{"k":"push","h":120,"n":"Power (bague chrome)","w":211,"h2":209,"f":[[0,210],[211,210],[422,210]]},"securite":{"k":"cover","h":30,"n":"Interrupteur sécurité","w":133,"h2":219,"f":[[633,210],[766,210],[899,210]]},"bascule_lum":{"k":"rocker3","h":0,"n":"Bascule lumineuse","w":143,"h2":188,"f":[[1032,210],[1175,210],[1318,210]]},"start":{"k":"push","h":0,"n":"Engine start","w":170,"h2":173,"f":[[1461,210],[1631,210],[1801,210]]},"pit":{"k":"push","h":120,"n":"PIT","w":171,"h2":173,"f":[[0,429],[171,429],[342,429]]},"alarm":{"k":"push","h":0,"n":"ALARM","w":247,"h2":241,"f":[[513,429],[760,429],[1007,429]]},"radio":{"k":"push","h":220,"n":"RADIO","w":247,"h2":242,"f":[[1254,429],[1501,429],[1748,429]]},"drs":{"k":"push","h":48,"n":"DRS","w":247,"h2":241,"f":[[0,671],[247,671],[494,671]]},"molette_anneau":{"k":"knobring","h":220,"n":"Molette anneau LED","w":246,"h2":244,"f":[[741,671],[987,671],[1233,671]]},"molette_alu":{"k":"knob","h":null,"n":"Molette alu","w":168,"h2":170,"f":[[1479,671]]},"molette_noire":{"k":"knob","h":null,"n":"Molette graduée","w":169,"h2":170,"f":[[1647,671]]},"molette_led":{"k":"knobled","h":220,"n":"Molette LED","w":169,"h2":170,"f":[[1816,671]]},"levier":{"k":"toggle","h":0,"n":"Interrupteur ON/OFF","w":102,"h2":177,"f":[[0,915],[102,915],[204,915]]},"securite2":{"k":"cover","h":0,"n":"Sécurité (plaque noire)","w":115,"h2":176,"f":[[306,915],[421,915],[536,915]]},"bascule":{"k":"rocker2","h":0,"n":"Bascule","w":116,"h2":172,"f":[[651,915],[767,915]]},"rond_rouge":{"k":"push","h":0,"n":"Poussoir rouge","w":152,"h2":148,"f":[[883,915],[1035,915],[1187,915]]},"rond_vert":{"k":"push","h":120,"n":"Poussoir vert","w":148,"h2":146,"f":[[1339,915],[1487,915],[1635,915]]},"rond_bleu":{"k":"push","h":215,"n":"Poussoir bleu","w":149,"h2":147,"f":[[1783,915],[0,1092],[149,1092]]},"cle":{"k":"key","h":0,"n":"Contact à clé","w":163,"h2":159,"f":[[298,1092],[461,1092],[624,1092],[787,1092]]},"v_rond":{"k":"lamp","h":null,"n":"Voyant rond","w":226,"h2":223,"f":[[950,1092],[1176,1092],[1402,1092]]},"v_carre":{"k":"lamp","h":null,"n":"Voyant carré","w":212,"h2":209,"f":[[1628,1092],[0,1315],[212,1315]]},"v_rect":{"k":"lamp","h":null,"n":"Voyant rectangle","w":244,"h2":123,"f":[[424,1315],[668,1315],[912,1315]]},"b_carre":{"k":"pushsq","h":null,"n":"Bouton carré","w":229,"h2":225,"f":[[1156,1315],[1385,1315],[1614,1315]]},"f_ventilation":{"k":"func","h":null,"n":"Bouton ventilation","w":156,"h2":155,"f":[[1843,1315]]},"f_essuie_glace":{"k":"func","h":null,"n":"Bouton essuie glace","w":156,"h2":155,"f":[[0,1540]]},"f_phares":{"k":"func","h":null,"n":"Bouton phares","w":153,"h2":154,"f":[[156,1540]]},"f_drapeau":{"k":"func","h":null,"n":"Bouton drapeau","w":158,"h2":155,"f":[[309,1540]]},"f_warning":{"k":"func","h":null,"n":"Bouton warning","w":156,"h2":154,"f":[[467,1540]]},"f_carburant":{"k":"func","h":null,"n":"Bouton carburant","w":153,"h2":153,"f":[[623,1540]]},"f_temperature":{"k":"func","h":null,"n":"Bouton temperature","w":152,"h2":153,"f":[[776,1540]]},"f_klaxon":{"k":"func","h":null,"n":"Bouton klaxon","w":156,"h2":154,"f":[[928,1540]]},"dome_jaune":{"k":"push","n":"Poussoir bombé jaune","w":216,"h2":216,"f":[[0,1701],[216,1701],[432,1701]]},"dome_blanc":{"k":"push","n":"Poussoir bombé blanc","w":216,"h2":216,"f":[[652,1701],[868,1701],[1084,1701]]},"dome_turquoise":{"k":"push","n":"Poussoir bombé turquoise","w":216,"h2":216,"f":[[1304,1701],[1520,1701],[1736,1701]]},"dome_orange":{"k":"push","n":"Poussoir bombé orange","w":216,"h2":216,"f":[[0,1921],[216,1921],[432,1921]]},"dome_bleuciel":{"k":"push","n":"Poussoir bombé bleu ciel","w":216,"h2":216,"f":[[652,1921],[868,1921],[1084,1921]]},"dome_gris":{"k":"push","n":"Poussoir bombé anthracite","w":216,"h2":216,"f":[[1304,1921],[1520,1921],[1736,1921]]},"rond_chrome":{"k":"push","n":"Poussoir gris bague chromée","w":300,"h2":300,"f":[[0,2141],[300,2141],[600,2141]]},"molette_rally":{"k":"knob","n":"Molette rallye crantée","w":330,"h2":330,"f":[[910,2141]]},"molette_graduee":{"k":"knobring","n":"Molette rallye graduée","w":370,"h2":370,"f":[[0,2477],[370,2477],[740,2477]]}};
const COLORS = { rouge: 0, orange: 28, jaune: 50, vert: 120, turquoise: 175, bleu: 215, violet: 275, rose: 325, blanc: "w" };
const okF = typeof CanvasRenderingContext2D !== "undefined" && "filter" in CanvasRenderingContext2D.prototype;
function hueOf(hex) { const m = /^#?([0-9a-f]{6})$/i.exec(hex || ""); if (!m) return null; const n = parseInt(m[1], 16), r = (n >> 16) / 255, g = (n >> 8 & 255) / 255, b = (n & 255) / 255;
  const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn; if (d < 0.08) return mx > 0.6 ? "w" : null; let h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; return (h * 60 + 360) % 360; }
function colFilter(sp, col) {                                   // couleur choisie -> filtre (seules les parties colorees changent)
  if (!col || sp.h == null) return "";
  const t = typeof col === "number" ? col : COLORS[col] != null ? COLORS[col] : hueOf(col); if (t == null) return "";
  if (t === "w") return "saturate(0) brightness(1.25)";
  let d = t - sp.h; return Math.abs(d) < 1 ? "" : "hue-rotate(" + Math.round(d) + "deg)" + (t > 35 && t < 70 ? " brightness(1.1)" : "");
}
function ledCss(col) { const t = typeof col === "number" ? col : COLORS[col] != null ? COLORS[col] : hueOf(col); return t === "w" || t == null ? "#ffffff" : "hsl(" + t + ",100%,58%)"; }
const LENS = { v_rond: ["c", 0.5, 0.5, 0.31], v_carre: ["r", 0.15, 0.15, 0.84, 0.85, 0.1], v_rect: ["r", 0.13, 0.24, 0.86, 0.78, 0.06], b_carre: ["r", 0.175, 0.178, 0.808, 0.804, 0.08] };
const P2 = {};                                                   // icones mdi -> Path2D (une seule fois)
function lensPath(c, L, W, H) { c.beginPath(); if (L[0] === "c") c.arc(-W / 2 + W * L[1], -H / 2 + H * L[2], Math.min(W, H) * L[3], 0, 7);
  else { const x = -W / 2 + W * L[1], y = -H / 2 + H * L[2], w = W * (L[3] - L[1]), h = H * (L[4] - L[2]); if (c.roundRect) c.roundRect(x, y, w, h, Math.min(w, h) * L[5] * 2); else c.rect(x, y, w, h); } }
function lensBox(L, W, H) { return L[0] === "c" ? [0, 0, Math.min(W, H) * L[3] * 2, Math.min(W, H) * L[3] * 2] : [-W / 2 + W * (L[1] + L[3]) / 2, -H / 2 + H * (L[2] + L[4]) / 2, W * (L[3] - L[1]), H * (L[4] - L[2])]; }
/* ce qu'il y a sur le verre : icone mdi, texte ou logo (image) ; fill = couleur ; glow = lueur */
function deco(c, d, L, W, H, fill, glow, s) {
  if (!d) return; const [bx, by, bw, bh] = lensBox(L, W, H), m = Math.min(bw, bh);
  c.save(); lensPath(c, L, W, H); c.clip(); c.fillStyle = fill; if (glow) { c.shadowColor = glow; c.shadowBlur = 10 * s; }
  if (d.logo && d.logo.complete && d.logo.naturalWidth) { const r = Math.min(bw * 0.8 / d.logo.naturalWidth, bh * 0.8 / d.logo.naturalHeight), w = d.logo.naturalWidth * r, h = d.logo.naturalHeight * r;
    if (!glow) { c.globalAlpha = 0.35; if (okF) c.filter = "grayscale(1)"; } c.drawImage(d.logo, bx - w / 2, by - h / 2, w, h); }
  else if (d.text) { const FF = d.font ? "'" + d.font + "',sans-serif" : "'Roboto Condensed','Arial Narrow',sans-serif"; if (d.color && fill.indexOf("rgba(12,12,14") < 0) { c.fillStyle = d.color; if (glow) c.shadowColor = d.color; }
    let fs = bh * 0.5 * (d.size || 1); c.font = "700 " + fs + "px " + FF; const tw = c.measureText(d.text).width; if (tw > bw * 0.84) { fs *= bw * 0.84 / tw; c.font = "700 " + fs + "px " + FF; }
    c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(d.text, bx, by + fs * 0.04); }
  else if (d.fn) { d.fn(c, bx, by, m * 0.66, fill); }
  else if (d.icon) { const src = d.icon; let p = P2[src]; if (!p) { try { p = P2[src] = new Path2D(src); } catch (e) { c.restore(); return; } }
    const z = m * 0.66 / 24; c.translate(bx - 12 * z, by - 12 * z); c.scale(z, z); c.fill(p); }
  c.restore();
}
function step(st, dt) { const t = +st.v || 0; if (st.a == null) st.a = t; const k = Math.min(1, dt * 16); st.a += (t - st.a) * k; if (Math.abs(t - st.a) < 0.003) st.a = t;
  if (st.pa == null) st.pa = 0; st.pa += ((st.down ? 1 : 0) - st.pa) * Math.min(1, dt * 35); }
function fr(c, img, sp, i, a, W, H) { if (a <= 0.003) return; const f = sp.f[Math.max(0, Math.min(sp.f.length - 1, i))]; c.globalAlpha = Math.min(1, a); c.drawImage(img, f[0], f[1], sp.w, sp.h2, -W / 2, -H / 2, W, H); c.globalAlpha = 1; }
function mix(c, img, sp, x, W, H) { const i = Math.floor(x), k = x - i; fr(c, img, sp, i, 1, W, H); if (k > 0.003) fr(c, img, sp, i + 1, k, W, H); }
function draw(c, img, id, cx, cy, scale, st, t, dt, col) {
  const sp = S[id]; if (!sp || !img || !img.complete) return; st = st || {}; step(st, dt == null ? 1 / 60 : dt);
  const IN = st.intensity == null ? 1 : Math.max(0, +st.intensity), W = sp.w * scale, H = sp.h2 * scale, on = Math.min(1, (st.a || 0) * Math.min(1, IN)), pr = st.pa || 0, k = sp.k;
  c.save(); c.translate(cx, cy); const f = okF ? colFilter(sp, col) : ""; if (f) c.filter = f;
  if (k === "push" || k === "rocker3") { c.scale(1 - 0.03 * pr, 1 - 0.03 * pr); fr(c, img, sp, 0, 1, W, H); fr(c, img, sp, 1, pr * (1 - on), W, H); fr(c, img, sp, 2, on, W, H); }
  else if (k === "push2" || k === "rocker2") { c.scale(1 - 0.04 * pr, 1 - 0.04 * pr); if (okF && pr > 0.01) c.filter = (f + " brightness(" + (1 - 0.18 * pr) + ")").trim(); fr(c, img, sp, 0, 1, W, H); fr(c, img, sp, 1, on, W, H); }
  else if (k === "toggle") { const x = Math.max(0, Math.min(1, on)) * 2; mix(c, img, sp, Math.min(2, x), W, H); }
  else if (k === "cover" || k === "key") { mix(c, img, sp, Math.max(0, Math.min(sp.f.length - 1, on)), W, H); }
  else if (k === "knobring") { const n = st.n || 6, q = Math.max(0, Math.min(1, on / Math.max(1, n - 1)));   // bague fixe + anneau LED (couleur au choix) + bouton qui tourne
    c.filter = "none"; fr(c, img, sp, 0, 1, W, H); c.save(); c.rotate((q - 0.5) * 2.6); fr(c, img, sp, 2, 1, W, H); c.restore(); if (f) c.filter = f; fr(c, img, sp, 1, st.lit == null ? 1 : st.lit, W, H); }
  else if (k === "knob" || k === "knobled") { const n = st.n || 6, fr2 = Math.max(0, Math.min(1, on / Math.max(1, n - 1))); c.rotate((fr2 - 0.5) * 2.6); fr(c, img, sp, 0, 1, W, H); }
  else if (k === "lamp" || k === "pushsq") {                          // voyant / bouton vierge : base photo + icone, texte ou logo de son choix
    const L = LENS[id], lc = ledCss(col || "orange"), verre = (st.mode || (k === "pushsq" ? "verre" : "icone")) === "verre", d = st.deco;
    if (k === "pushsq") { c.scale(1 - 0.03 * pr, 1 - 0.03 * pr); fr(c, img, sp, 0, 1, W, H); fr(c, img, sp, 1, pr * (1 - on), W, H); } else fr(c, img, sp, 0, 1, W, H);
    if (verre && on > 0.01) { fr(c, img, sp, 2, on, W, H); c.save(); lensPath(c, L, W, H); c.clip(); c.globalCompositeOperation = "multiply"; c.globalAlpha = on; c.fillStyle = lc; c.fillRect(-W / 2, -H / 2, W, H); c.restore(); }
    if (!verre && on > 0.01) { c.save(); lensPath(c, L, W, H); c.clip(); const [bx, by, bw, bh] = lensBox(L, W, H), g = c.createRadialGradient(bx, by, 0, bx, by, Math.max(bw, bh) * 0.7);
      g.addColorStop(0, lc); g.addColorStop(1, "rgba(0,0,0,0)"); c.globalCompositeOperation = "lighter"; c.globalAlpha = Math.min(1, 0.28 * on * IN); c.fillStyle = g; c.fillRect(-W / 2, -H / 2, W, H); c.restore(); }
    const off = k === "pushsq" ? "rgba(225,228,233,0.85)" : "rgba(190,196,204,0.2)";
    if (on < 0.99) { c.save(); c.globalAlpha = 1 - on; deco(c, d, L, W, H, off, null, scale); c.restore(); }
    if (on > 0.01) { c.save(); c.globalAlpha = on; deco(c, d, L, W, H, verre ? "rgba(12,12,14,0.86)" : lc, verre ? null : lc, scale * IN); c.restore(); } }
  else if (k === "func") { c.scale(1 - 0.05 * pr, 1 - 0.05 * pr); fr(c, img, sp, 0, 1, W, H);
    if (on > 0.01) { const lc = ledCss(col || "orange"); c.filter = "none"; c.globalCompositeOperation = "lighter"; c.globalAlpha = on; c.strokeStyle = lc; c.lineWidth = 3 * scale; c.shadowColor = lc; c.shadowBlur = 14 * scale;
      c.beginPath(); c.arc(0, -H * 0.005, Math.min(W, H) * 0.44, 0, 7); c.stroke(); c.globalAlpha = 1; c.globalCompositeOperation = "source-over"; } }
  c.restore();
}
const RSCBTN = { sprites: S, colors: COLORS, draw, size: id => S[id] ? [S[id].w, S[id].h2] : [0, 0], ids: Object.keys(S), hueOf };
if (typeof window !== "undefined") window.RSCBTN = RSCBTN;
if (typeof module !== "undefined") module.exports = RSCBTN;
})();
