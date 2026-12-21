(function () {
"use strict";
/* RSC Dashboard : afficheurs de rapport a 7 segments (photo), chaque segment s'allume tout seul, couleur au choix */
const G = {"m1":{"w":495,"h":732,"el":{"a":[145,168,262,109,328,734],"b":[309,200,126,210,990,0],"f":[88,203,124,206,1118,0],"g":[139,354,219,108,854,734],"e":[66,409,122,204,1369,0],"c":[287,409,123,206,1244,0],"d":[93,535,260,109,592,734],"led1":[74,31,109,111,109,734],"led2":[196,30,107,112,0,734],"led3":[319,31,106,110,220,734]},"off":[0,0]},"m2":{"w":491,"h":732,"el":{"a":[168,118,200,97,1075,734],"f":[121,145,112,180,1493,0],"b":[283,147,110,179,1607,0],"g":[168,276,159,97,1277,734],"e":[102,323,111,173,1719,0],"c":[264,325,109,173,1832,0],"d":[130,428,195,97,1438,734],"led1":[197,577,95,93,1635,734]},"off":[497,0]}};
const FRX = {"alu": {"n": "Alu brossé", "x": 0, "w": 500, "h": 873, "win": [58, 120, 385, 671], "leds": [[158, 68, 20], [250, 66, 20], [342, 66, 20]]}, "titane": {"n": "Titane", "x": 504, "w": 500, "h": 864, "win": [57, 122, 386, 660], "leds": [[162, 68, 20], [252, 70, 20], [340, 70, 20]]}, "anodise": {"n": "Anodisé noir", "x": 1008, "w": 500, "h": 880, "win": [60, 121, 380, 672], "leds": [[158, 68, 20], [250, 70, 20], [340, 68, 20]]}, "carbone_mat": {"n": "Carbone mat", "x": 1512, "w": 500, "h": 879, "win": [63, 127, 374, 659], "leds": [[160, 74, 20], [250, 74, 20], [340, 74, 20]]}, "carbone_brillant": {"n": "Carbone brillant", "x": 2016, "w": 500, "h": 892, "win": [60, 131, 380, 668], "leds": [[158, 76, 20], [250, 76, 20], [340, 76, 20]]}, "carbone_forge": {"n": "Carbone forgé", "x": 2520, "w": 500, "h": 857, "win": [62, 128, 376, 626], "leds": [[155, 70, 20], [250, 70, 20], [343, 70, 20]]}};   // d270 : boitiers assortis aux fonds (gearframes.webp)
const WIN = { m1: [59, 159, 378, 519, 0.05], m2: [81, 84, 334, 466, 0.07] };   // fenetre de l'afficheur dans chaque boitier (x, y, l, h, arrondi)
const SEG = { "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
  R: "eg", N: "ceg", "-": "g", " ": "", P: "abefg", E: "adefg", L: "def" };
const TC = {};
function tinted(img, m, n, col) {                                 // segment blanc -> couleur (mis en cache)
  const key = m + n + col; if (TC[key]) return TC[key]; const e = G[m].el[n], cv = document.createElement("canvas"); cv.width = e[2]; cv.height = e[3];
  const c = cv.getContext("2d"); c.drawImage(img, e[4], e[5], e[2], e[3], 0, 0, e[2], e[3]); c.globalCompositeOperation = "source-in"; c.fillStyle = col; c.fillRect(0, 0, e[2], e[3]);
  return (TC[key] = cv);
}
/* o.frame : boitier "m1" (noir 3 LED), "m2" (carbone) ou "" (sans boitier) ; o.inner : ecran "m1" (noir) ou "m2" (rouge) */
function gearText(c, wi, ch, col, I, o) {        // rapport ecrit avec la police choisie (au lieu des segments photo)
  const g = c.createLinearGradient(0, wi[1], 0, wi[1] + wi[3]); g.addColorStop(0, "#0c0d0f"); g.addColorStop(1, "#040405"); c.fillStyle = g; c.fillRect(wi[0], wi[1], wi[2], wi[3]);
  c.save(); c.globalAlpha = 0.08; c.fillStyle = col; c.fillRect(wi[0], wi[1], wi[2], wi[3]); c.restore();
  let fs = wi[3] * 0.82 * (o.textScale || 1); c.font = o.fontCss(fs); const tw = c.measureText(ch).width; if (tw > wi[2] * 0.86) { fs *= wi[2] * 0.86 / tw; c.font = o.fontCss(fs); }
  const al = o.align || "center"; c.save(); c.textAlign = al; c.textBaseline = "middle"; c.fillStyle = col; c.shadowColor = col; c.shadowBlur = 18 * I; c.globalAlpha = Math.min(1, 0.3 + 0.7 * I);
  c.fillText(ch, al === "center" ? wi[0] + wi[2] / 2 : al === "left" ? wi[0] + wi[2] * 0.08 : wi[0] + wi[2] * 0.92, wi[1] + wi[3] / 2 + fs * 0.04); c.restore();
}
function draw(c, img, m, cx, cy, scale, st, dt, o) {
  o = o || {}; st = st || {}; dt = dt == null ? 1 / 60 : dt; const fr = o.frame === undefined ? m : o.frame, inn = o.inner || m, gi = G[inn]; if (!gi || !img || !img.complete) return;
  const ch = String(st.gear == null ? "N" : st.gear).toUpperCase(), on = SEG[ch] != null ? SEG[ch] : SEG["8"], A = st.A || (st.A = {}), col = o.color || "#ff2a1a";
  const I = o.intensity == null ? 1 : Math.max(0, +o.intensity);      // luminosite (0 a 2)
  const lit = (mm, n, a, colr) => { if (a < 0.01 || I <= 0) return; const e = G[mm].el[n]; c.globalAlpha = Math.min(1, a * I); c.shadowColor = colr; c.shadowBlur = 14 * I;
    c.drawImage(tinted(img, mm, n, colr), e[0], e[1]); if (I > 1) { c.globalCompositeOperation = "lighter"; c.globalAlpha = a * (I - 1) * 0.6; c.drawImage(tinted(img, mm, n, colr), e[0], e[1]); c.globalCompositeOperation = "source-over"; } c.shadowBlur = 0; c.globalCompositeOperation = "screen"; c.globalAlpha = a * 0.22;
    c.drawImage(img, e[4], e[5], e[2], e[3], e[0], e[1], e[2], e[3]); c.globalCompositeOperation = "source-over"; c.globalAlpha = 1; };
  const FX = FRX[fr];
  if (FX) {                                                  /* boitier matiere : ecran dessous, boitier par-dessus, LED dessinees */
    const wi2 = WIN[inn], T2 = FX.win, W2 = FX.w, H2 = FX.h; c.save(); c.translate(cx - W2 * scale / 2, cy - H2 * scale / 2); c.scale(scale, scale);
    c.save(); c.beginPath(); c.rect(T2[0] - 3, T2[1] - 3, T2[2] + 6, T2[3] + 6); c.clip(); c.translate(T2[0] - 3, T2[1] - 3); c.scale((T2[2] + 6) / wi2[2], (T2[3] + 6) / wi2[3]); c.translate(-wi2[0], -wi2[1]);
    if (o.fontCss) gearText(c, wi2, ch, col, I, o); else {
    c.drawImage(img, gi.off[0] + wi2[0], gi.off[1] + wi2[1], wi2[2], wi2[3], wi2[0], wi2[1], wi2[2], wi2[3]);
    "abcdefg".split("").forEach(n => { const t = on.indexOf(n) >= 0 ? 1 : 0; A[n] = A[n] == null ? t : A[n] + (t - A[n]) * Math.min(1, dt * 28); lit(inn, n, A[n], col); }); } c.restore();
    if (o.frameImg && o.frameImg.complete) c.drawImage(o.frameImg, FX.x, 0, W2, H2, 0, 0, W2, H2);
    const lc = o.ledColors || ["#2fe05a", "#ffb020", "#ff2a1a"]; FX.leds.forEach((L, i) => { const want = st.leds ? (st.leds[i] ? 1 : 0) : 0; A["F" + i] = A["F" + i] == null ? want : A["F" + i] + (want - A["F" + i]) * Math.min(1, dt * 30);
      const a = Math.min(1, A["F" + i] * I); if (a < 0.01) return; const cl = lc[i % lc.length], g = c.createRadialGradient(L[0], L[1], 0, L[0], L[1], L[2] * 2.2);
      g.addColorStop(0, cl); g.addColorStop(0.4, cl); g.addColorStop(1, "rgba(0,0,0,0)"); c.globalCompositeOperation = "lighter"; c.globalAlpha = a * 0.55; c.fillStyle = g; c.fillRect(L[0] - L[2] * 2.2, L[1] - L[2] * 2.2, L[2] * 4.4, L[2] * 4.4);
      c.globalCompositeOperation = "source-over"; c.globalAlpha = a; const g2 = c.createRadialGradient(L[0] - L[2] * 0.3, L[1] - L[2] * 0.35, 0, L[0], L[1], L[2] * 0.85); g2.addColorStop(0, "#ffffff"); g2.addColorStop(0.35, cl); g2.addColorStop(1, cl);
      c.fillStyle = g2; c.beginPath(); c.arc(L[0], L[1], L[2] * 0.85, 0, 7); c.fill(); c.globalAlpha = 1; });
    c.restore(); return; }
  const wi = WIN[inn]; let W, H; if (fr) { W = G[fr].w; H = G[fr].h; } else { W = wi[2]; H = wi[3]; }
  c.save(); c.translate(cx - W * scale / 2, cy - H * scale / 2); c.scale(scale, scale);
  let T = [0, 0, wi[2], wi[3]];
  if (fr) { const g = G[fr]; c.drawImage(img, g.off[0], g.off[1], g.w, g.h, 0, 0, g.w, g.h); T = WIN[fr].slice(0, 4); }
  c.save(); c.beginPath(); if (c.roundRect) c.roundRect(T[0], T[1], T[2], T[3], Math.min(T[2], T[3]) * wi[4]); else c.rect(T[0], T[1], T[2], T[3]); c.clip();
  c.translate(T[0], T[1]); c.scale(T[2] / wi[2], T[3] / wi[3]); c.translate(-wi[0], -wi[1]);
  if (o.fontCss) gearText(c, wi, ch, col, I, o); else {
  c.drawImage(img, gi.off[0] + wi[0], gi.off[1] + wi[1], wi[2], wi[3], wi[0], wi[1], wi[2], wi[3]);
  "abcdefg".split("").forEach(n => { const t = on.indexOf(n) >= 0 ? 1 : 0; A[n] = A[n] == null ? t : A[n] + (t - A[n]) * Math.min(1, dt * 28); lit(inn, n, A[n], col); }); }
  c.restore();
  if (fr) { const g = G[fr], leds = Object.keys(g.el).filter(n => n.indexOf("led") === 0).sort(), lc = o.ledColors || ["#2fe05a", "#ffb020", "#ff2a1a"];
    leds.forEach((n, i) => { const want = st.leds ? (st.leds[i] ? 1 : 0) : 0; A["L" + n] = A["L" + n] == null ? want : A["L" + n] + (want - A["L" + n]) * Math.min(1, dt * 30);
      lit(fr, n, A["L" + n], leds.length === 1 ? (o.ledColor || "#ff2a1a") : lc[i % lc.length]); }); }
  c.restore();
}
/* shift lights depuis le regime : fr = rpm / rpm max */
function ledsFor(m, fr, blink, t) { const n = Object.keys(G[m].el).filter(k => k.indexOf("led") === 0).length, out = [];
  if (fr >= 0.97) { const on = (t * 8) % 1 < 0.5; for (let i = 0; i < n; i++) out.push(on); return out; }
  const s = n === 1 ? [0.9] : [0.82, 0.88, 0.93]; for (let i = 0; i < n; i++) out.push(fr >= s[i]); return out; }
const RSCGEAR = { models: G, win: WIN, draw, ledsFor, size: (m, fr) => fr === "" ? [WIN[m][2], WIN[m][3]] : FRX[fr] ? [FRX[fr].w, FRX[fr].h] : [G[fr || m].w, G[fr || m].h], frames: FRX };
if (typeof window !== "undefined") window.RSCGEAR = RSCGEAR;
})();
