/* RSIM - nouveaux elements de dash par style : RALLYE, GT3, DRIFT (a charger apres rsim.js).
   Chaque element = un type de widget (dessin Canvas 2D) + des modeles prets dans le catalogue de l'editeur. */
"use strict";
(function () {
  const C = window.RSIMC; if (!C || !C.R) return;
  const R = C.R, val = C.val, H = C.H_ || {};
  const nil = v => v === null || v === undefined || (typeof v === "number" && isNaN(v));
  const cl = (v, a, b) => Math.max(a, Math.min(b, v));
  const PI = Math.PI, TAU = PI * 2;
  const F = (f, s, b, it) => `${it ? "italic " : ""}${b === false ? 400 : 700} ${Math.max(1, s)}px "${f || "Roboto"}", "Roboto", Arial, sans-serif`;
  const gearS = g => nil(g) ? "-" : g < 0 ? "R" : g === 0 ? "N" : String(g);
  const rpmF = d => d.maxRpm > 0 && !nil(d.rpm) ? d.rpm / d.maxRpm : 0;
  function T(c, s, x, y, o) {                       /* texte : o = {font,size,color,align,bold,glow,italic,base} */
    o = o || {}; s = String(s);
    if (H.txt && /^(7 Segments|7 Segments penchés|Matrice LED)$/.test(o.font || "")) return H.txt(c, s, x, y, o.font, o.size, o.color, o.align, true, o.glow);
    c.font = F(o.font, o.size || 20, o.bold, o.italic); c.fillStyle = o.color || "#fff"; c.textAlign = o.align || "center"; c.textBaseline = o.base || "middle";
    if (o.glow) { c.shadowColor = o.gc || o.color || "#fff"; c.shadowBlur = o.glow; }
    c.fillText(s, x, y); c.shadowBlur = 0;
  }
  function RR(c, x, y, w, h, r) { r = Math.max(0, Math.min(r || 0, w / 2, h / 2)); c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
  function CUT(c, x, y, w, h, k) { c.beginPath(); c.moveTo(x + k, y); c.lineTo(x + w, y); c.lineTo(x + w, y + h - k); c.lineTo(x + w - k, y + h); c.lineTo(x, y + h); c.lineTo(x, y + k); c.closePath(); }
  function box(c, w, bg, border, bw) {             /* fond de l'element : bg "", couleur, "carbon" ; forme w.cut (coins coupes) ou w.radius */
    if (!bg && !border) return;
    const path = () => w.cut ? CUT(c, w.x, w.y, w.w, w.h, w.cut) : RR(c, w.x, w.y, w.w, w.h, w.radius ?? 10);
    if (bg) { path(); c.fillStyle = bg === "carbon" ? carbon(c) : bg; c.fill(); if (bg === "carbon") { path(); const g = c.createLinearGradient(0, w.y, 0, w.y + w.h); g.addColorStop(0, "rgba(255,255,255,.06)"); g.addColorStop(1, "rgba(0,0,0,.35)"); c.fillStyle = g; c.fill(); } }
    if (border) { path(); c.lineWidth = bw || 2; c.strokeStyle = border; c.stroke(); }
  }
  let CARB = null;
  function carbon(c) {
    if (!CARB) { const o = document.createElement("canvas"); o.width = o.height = 12; const x = o.getContext("2d");
      for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { const v = (i + j) % 2, g = v ? x.createLinearGradient(i * 6, 0, i * 6 + 6, 0) : x.createLinearGradient(0, j * 6, 0, j * 6 + 6);
        g.addColorStop(0, v ? "#0c0d0f" : "#16181c"); g.addColorStop(0.5, v ? "#2a2d33" : "#33373e"); g.addColorStop(1, v ? "#0c0d0f" : "#16181c"); x.fillStyle = g; x.fillRect(i * 6, j * 6, 6, 6); }
      CARB = o; }
    return c.createPattern(CARB, "repeat");
  }
  const mix = (a, b, k) => { const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), A = p(a), B = p(b);
    return "#" + A.map((v, i) => Math.round(v + (B[i] - v) * cl(k, 0, 1)).toString(16).padStart(2, "0")).join(""); };
  const ST = new WeakMap(); const st = w => { let s = ST.get(w); if (!s) ST.set(w, s = {}); return s; };   /* etat par element (traces, score…) */

  /* ================= angle de derive : donne par le jeu (d.driftAngle) sinon calcule (cap vs trajectoire, calibre en ligne droite) ================= */
  const DA = { x: null, z: null, a: 0, off: null };
  function driftAngle(d) {
    if (!nil(d.driftAngle)) return +d.driftAngle;
    if (nil(d.posX) || nil(d.posZ) || nil(d.heading) || (d.speed || 0) < 15) { DA.x = d.posX; DA.z = d.posZ; DA.a *= 0.9; return DA.a; }
    if (DA.x == null) { DA.x = d.posX; DA.z = d.posZ; return DA.a; }
    const dx = d.posX - DA.x, dz = d.posZ - DA.z; if (dx * dx + dz * dz < 0.04) return DA.a;
    DA.x = d.posX; DA.z = d.posZ;
    let a = Math.atan2(dx, dz) - d.heading; a = Math.atan2(Math.sin(a), Math.cos(a));
    if (Math.abs(d.steer || 0) < 0.03 && Math.abs(d.gLat || 0) < 0.15 && d.speed > 40) DA.off = DA.off == null ? a : DA.off * 0.95 + a * 0.05;   /* ligne droite : zero */
    if (DA.off != null) { a -= DA.off; a = Math.atan2(Math.sin(a), Math.cos(a)); }
    if (Math.abs(a) > PI / 2) a = a - Math.sign(a) * PI;          /* convention inverse selon le jeu */
    DA.a = DA.a * 0.6 + a * 180 / PI * 0.4; return DA.a;
  }
  C.driftAngle = driftAngle;

  /* ================= 1. compte-tours / manometre analogique (rallye blanc, VDO, neon, japonais, GT3 carbone) ================= */
  R.tacho = (c, w, d, t) => {
    const fld = w.field || "rpm", isRpm = fld === "rpm";
    let max = isRpm ? (w.max || Math.ceil(((d.maxRpm || 8000) * 1.02) / 1000) * 1000) : (+w.max || 100), min = +w.min || 0;
    const v = nil(val(d, fld)) ? min : +val(d, fld);
    const cx = w.x + w.w / 2, cy = w.y + w.h * (w.cy || 0.5), rad = Math.min(w.w, w.h * (w.cy ? 2 * (1 - w.cy) + 0.2 : 1)) / 2 - (w.pad ?? 6);
    const a0 = (w.a0 ?? 135) * PI / 180, a1 = (w.a1 ?? 405) * PI / 180, k = x => cl((x - min) / (max - min), 0, 1.03), A = x => a0 + (a1 - a0) * k(x);
    const ink = w.ink || "#eee", red = w.red || "#e8231b", step = +w.step || (isRpm ? 1000 : (max - min) / 10), div = +w.div || (isRpm ? 1000 : 1);
    const redFrom = isRpm ? (w.redFrom || (d.maxRpm || max) * 0.9) : w.redFrom;
    /* cadran */
    if (w.bezel) { c.beginPath(); c.arc(cx, cy, rad + 2, 0, TAU); const g = c.createLinearGradient(cx, cy - rad, cx, cy + rad); g.addColorStop(0, "#e9ecef"); g.addColorStop(0.5, "#6d737a"); g.addColorStop(1, "#d5d9de"); c.fillStyle = g; c.fill(); }
    c.beginPath(); c.arc(cx, cy, rad - (w.bezel ? 6 : 0), 0, TAU);
    if (w.face === "carbon") c.fillStyle = carbon(c); else if (w.face) { const g = c.createRadialGradient(cx, cy - rad * 0.3, rad * 0.1, cx, cy, rad); g.addColorStop(0, mix(w.face, "#ffffff", w.faceLight ?? 0.12)); g.addColorStop(1, w.face); c.fillStyle = g; }
    if (w.face) c.fill();
    const R0 = rad - (w.bezel ? 8 : 2);
    if (w.arc) {                                        /* arc qui se remplit (neon) */
      c.lineCap = "butt"; c.lineWidth = w.arcW || R0 * 0.1; c.beginPath(); c.arc(cx, cy, R0 - c.lineWidth / 2, a0, a1); c.strokeStyle = w.arcBg || "rgba(255,255,255,.08)"; c.stroke();
      const g = c.createConicGradient ? c.createConicGradient(a0, cx, cy) : null;
      if (g) { const span = (a1 - a0) / TAU; g.addColorStop(0, w.c1 || "#00f0ff"); g.addColorStop(span * 0.7, w.c2 || "#b000ff"); g.addColorStop(span, w.c3 || "#ff0080"); g.addColorStop(1, w.c3 || "#ff0080"); }
      c.beginPath(); c.arc(cx, cy, R0 - c.lineWidth / 2, a0, A(v)); c.strokeStyle = g || w.c2 || "#ff0080"; c.shadowColor = w.c3 || "#ff0080"; c.shadowBlur = w.glow || 0; c.stroke(); c.shadowBlur = 0;
    }
    if (redFrom && !w.noRed) { c.beginPath(); c.arc(cx, cy, R0 - (w.redIn ?? R0 * 0.05), A(redFrom), a1); c.lineWidth = w.redW || R0 * 0.07; c.strokeStyle = red; c.lineCap = "butt"; c.stroke(); }
    for (let x = min; x <= max + 1e-6; x += step / (w.sub || 2)) {
      const a = A(x), major = Math.abs((x - min) / step - Math.round((x - min) / step)) < 1e-6, r1 = R0 - (w.arc ? (w.arcW || R0 * 0.1) + 4 : 2), r2 = r1 - (major ? R0 * 0.13 : R0 * 0.07);
      c.beginPath(); c.moveTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1); c.lineTo(cx + Math.cos(a) * r2, cy + Math.sin(a) * r2);
      c.lineWidth = major ? R0 * 0.025 : R0 * 0.012; c.strokeStyle = redFrom && x >= redFrom && w.redTicks ? red : ink; c.stroke();
      if (major) { const rn = r2 - R0 * (w.numIn ?? 0.13), q = x / div, lab = Math.abs(q - Math.round(q)) < 1e-6 ? Math.round(q) : q.toFixed(1); T(c, lab, cx + Math.cos(a) * rn, cy + Math.sin(a) * rn,
        { font: w.font || "Roboto Condensed", size: R0 * (w.numSize || 0.16), color: redFrom && x >= redFrom && w.redTicks ? red : ink, glow: w.glow ? w.glow / 3 : 0, italic: w.italic }); }
    }
    if (w.label) T(c, w.label, cx, cy - R0 * (w.labelY ?? 0.32), { font: w.font || "Roboto Condensed", size: R0 * 0.085, color: w.labelColor || ink, bold: false });
    if (w.brand) T(c, w.brand, cx, cy + R0 * 0.62, { font: "Michroma", size: R0 * 0.07, color: w.labelColor || ink, bold: false });
    /* afficheurs dans le cadran */
    if (w.inGear) { const gy = cy + R0 * (w.gearY ?? 0.38), gs = R0 * (w.gearSize || 0.34);
      if (w.gearBox) { RR(c, cx - gs * 0.55, gy - gs * 0.62, gs * 1.1, gs * 1.24, gs * 0.12); c.fillStyle = w.gearBox; c.fill(); }
      T(c, gearS(d.gear), cx, gy, { font: w.gearFont || "Roboto Condensed", size: gs, color: w.gearColor || ink, glow: w.glow }); }
    if (w.inSpeed) { const sy = cy + R0 * (w.speedY ?? (w.inGear ? 0.72 : 0.42));
      if (w.lcd) { RR(c, cx - R0 * 0.36, sy - R0 * 0.13, R0 * 0.72, R0 * 0.26, 4); c.fillStyle = w.lcd; c.fill(); }
      T(c, nil(d.speed) ? "--" : Math.round(d.speed), cx, sy, { font: w.speedFont || "Roboto Mono", size: R0 * (w.speedSize || 0.17), color: w.speedColor || ink, glow: w.glow ? w.glow / 2 : 0 });
      if (w.unit !== false) T(c, w.unitTxt || "km/h", cx, sy + R0 * 0.15, { font: "Roboto", size: R0 * 0.06, color: w.labelColor || ink, bold: false }); }
    if (w.digital) T(c, (w.prefix || "") + (nil(val(d, fld)) ? "--" : (+val(d, fld)).toFixed(w.decimals ?? 0)) + (w.suffix || ""), cx, cy + R0 * (w.digY ?? 0.3), { font: w.digFont || "Roboto Mono", size: R0 * (w.digSize || 0.15), color: w.digColor || ink, glow: w.glow ? w.glow / 2 : 0 });
    /* shift light dans le haut du cadran */
    if (w.shiftDot && isRpm) { const on = rpmF(d) >= (w.shift || 0.95); c.beginPath(); c.arc(cx, cy - R0 * 0.55, R0 * 0.07, 0, TAU); c.fillStyle = on && Math.floor(t * 8) % 2 ? "#ff1a0d" : "#3a0d0b"; if (on) { c.shadowColor = "#ff1a0d"; c.shadowBlur = 18; } c.fill(); c.shadowBlur = 0; }
    /* aiguille */
    if (w.needle !== "none") {
      const a = A(v), len = R0 * (w.needleLen || 0.84), tail = R0 * 0.16;
      c.save(); c.translate(cx, cy); c.rotate(a); c.beginPath(); c.moveTo(-tail, -R0 * 0.025); c.lineTo(len, -R0 * 0.008); c.lineTo(len, R0 * 0.008); c.lineTo(-tail, R0 * 0.025); c.closePath();
      c.fillStyle = w.needle || "#ff5a1f"; if (w.glow) { c.shadowColor = w.needle || "#ff5a1f"; c.shadowBlur = w.glow; } c.fill(); c.restore(); c.shadowBlur = 0;
      c.beginPath(); c.arc(cx, cy, R0 * (w.capR || 0.09), 0, TAU); const g = c.createRadialGradient(cx - 3, cy - 3, 1, cx, cy, R0 * 0.09); g.addColorStop(0, "#666"); g.addColorStop(1, w.cap || "#111"); c.fillStyle = g; c.fill();
    }
    if (w.glass) { c.beginPath(); c.arc(cx, cy, R0, PI * 1.05, PI * 1.95); c.arc(cx, cy - R0 * 0.25, R0 * 0.85, PI * 1.9, PI * 1.1, true); c.closePath(); c.fillStyle = "rgba(255,255,255,.07)"; c.fill(); }
  };

  /* ================= 2. boite sequentielle en echelle (R N 1 2 3 4 5 6) ================= */
  R.seqgear = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const gears = ["R", "N"].concat(Array.from({ length: w.n || 6 }, (_, i) => String(i + 1))), cur = gearS(d.gear), vert = w.h > w.w;
    const n = gears.length, pad = 8, cw = vert ? w.w - pad * 2 : (w.w - pad * 2) / n, ch = vert ? (w.h - pad * 2) / n : w.h - pad * 2;
    gears.forEach((g, i) => { const j = vert ? n - 1 - i : i, x = w.x + pad + (vert ? 0 : j * cw), y = w.y + pad + (vert ? j * ch : 0), on = g === cur;
      RR(c, x + 2, y + 2, cw - 4, ch - 4, w.r ?? 6); c.fillStyle = on ? (g === "R" ? "#ff3b30" : g === "N" ? "#21e05d" : w.on || "#ffd000") : w.off || "rgba(255,255,255,.06)";
      if (on && w.glow) { c.shadowColor = c.fillStyle; c.shadowBlur = w.glow; } c.fill(); c.shadowBlur = 0;
      T(c, g, x + cw / 2, y + ch / 2 + 1, { font: w.font || "Roboto Condensed", size: Math.min(cw, ch) * 0.62, color: on ? (w.onInk || "#111") : (w.ink || "#777") }); });
  };

  /* ================= 3. G-metre (cercles + point + trainee) ================= */
  R.gmeter = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const s = st(w), cx = w.x + w.w / 2, cy = w.y + w.h / 2 + (w.title ? 8 : 0), rad = Math.min(w.w, w.h - (w.title ? 16 : 0)) / 2 - 10, gmax = w.gmax || 2;
    const col = w.color || "#E10600", ink = w.ink || "rgba(255,255,255,.35)";
    for (let g = 0.5; g <= gmax + 1e-6; g += 0.5) { c.beginPath(); c.arc(cx, cy, rad * g / gmax, 0, TAU); c.lineWidth = g % 1 ? 1 : 1.6; c.strokeStyle = ink; c.stroke();
      if (g % 1 === 0) T(c, g + "G", cx + rad * g / gmax - 4, cy - 8, { font: "Roboto Condensed", size: rad * 0.1, color: ink, align: "right", bold: false }); }
    c.beginPath(); c.moveTo(cx - rad, cy); c.lineTo(cx + rad, cy); c.moveTo(cx, cy - rad); c.lineTo(cx, cy + rad); c.lineWidth = 1; c.strokeStyle = ink; c.stroke();
    const gx = cl(+(d.gLat || 0), -gmax, gmax), gy = cl(-(+(d.gLon || 0)), -gmax, gmax), px = cx + gx / gmax * rad, py = cy + gy / gmax * rad;
    s.tr = (s.tr || []).concat([[px, py]]).slice(-(w.trail ?? 40));
    s.tr.forEach((p, i) => { c.beginPath(); c.arc(p[0], p[1], rad * 0.03, 0, TAU); c.globalAlpha = (i / s.tr.length) * 0.5; c.fillStyle = col; c.fill(); }); c.globalAlpha = 1;
    c.beginPath(); c.arc(px, py, rad * 0.075, 0, TAU); c.fillStyle = col; c.shadowColor = col; c.shadowBlur = w.glow ?? 14; c.fill(); c.shadowBlur = 0;
    if (w.title) T(c, w.title, w.x + 10, w.y + 14, { font: w.font || "Rajdhani", size: 15, color: w.titleColor || "#aaa", align: "left" });
    if (w.values) T(c, Math.hypot(gx, gy).toFixed(2) + " G", w.x + w.w - 10, w.y + 14, { font: "Roboto Mono", size: 15, color: "#fff", align: "right" });
  };

  /* ================= 4. DRIFT : jauge d'angle / angle en grand / score + combo / barre gauche-droite ================= */
  const DS = { score: 0, combo: 1, run: 0, last: 0, best: 0, idle: 0, t: 0 };
  function driftScore(d, t) {
    const dt = DS.t ? cl(t - DS.t, 0, 0.2) : 0; DS.t = t;
    const a = Math.abs(driftAngle(d)), sp = d.speed || 0;
    if (a > 10 && sp > 25) { DS.run += a * sp * dt * 0.12 * DS.combo; DS.combo = Math.min(5, DS.combo + dt * 0.25); DS.idle = 0; }
    else { DS.idle += dt; if (DS.idle > 1.6 && DS.run > 0) { DS.score += DS.run; DS.last = DS.run; DS.best = Math.max(DS.best, DS.run); DS.run = 0; DS.combo = 1; } }
    return DS;
  }
  C.driftReset = () => Object.assign(DS, { score: 0, combo: 1, run: 0, last: 0, best: 0 });
  R.drift = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const ang = nil(d._previewAngle) ? driftAngle(d) : d._previewAngle, a = Math.abs(ang), maxA = w.max || 70;
    const hot = a > (w.hot || 45), col = hot ? (w.hotColor || "#ff2bd6") : a > 15 ? (w.color || "#00e5ff") : (w.cold || "#8a93a0"), glow = w.glow ?? 18;
    if (w.mode === "number") {
      if (w.title !== false) T(c, w.title || "DRIFT ANGLE", w.x + w.w / 2, w.y + w.h * 0.17, { font: w.font || "Audiowide", size: w.h * 0.12, color: w.titleColor || "#9aa3ad", bold: false });
      T(c, Math.round(a) + "°", w.x + w.w / 2, w.y + w.h * 0.6, { font: w.font || "Audiowide", size: w.h * 0.5, color: col, glow, italic: w.italic });
      const side = ang > 2 ? "▶" : ang < -2 ? "◀" : ""; if (side) T(c, side, ang > 0 ? w.x + w.w - 18 : w.x + 18, w.y + w.h * 0.6, { size: w.h * 0.16, color: col, glow });
      return;
    }
    if (w.mode === "score") {
      const S = d._previewScore || driftScore(d, t), live = S.run > 0;
      T(c, w.title || "DRIFT SCORE", w.x + w.w / 2, w.y + w.h * 0.14, { font: w.font || "Audiowide", size: w.h * 0.1, color: "#9aa3ad", bold: false });
      T(c, Math.round(S.score + S.run).toLocaleString("fr-FR"), w.x + w.w / 2, w.y + w.h * 0.44, { font: w.font || "Audiowide", size: w.h * 0.3, color: "#ffffff", glow: 10, gc: col, italic: true });
      T(c, live ? "+" + Math.round(S.run).toLocaleString("fr-FR") : "MEILLEUR " + Math.round(S.best).toLocaleString("fr-FR"), w.x + w.w / 2, w.y + w.h * 0.72, { font: "Rajdhani", size: w.h * 0.13, color: live ? col : "#9aa3ad", glow: live ? glow : 0 });
      RR(c, w.x + w.w - w.h * 0.42, w.y + w.h * 0.06, w.h * 0.36, w.h * 0.2, 6); c.fillStyle = S.combo > 1.05 ? (w.hotColor || "#ff2bd6") : "rgba(255,255,255,.08)"; c.fill();
      T(c, "x" + S.combo.toFixed(1), w.x + w.w - w.h * 0.24, w.y + w.h * 0.16, { font: "Audiowide", size: w.h * 0.11, color: "#fff", bold: false });
      const p = cl(a / maxA, 0, 1); RR(c, w.x + 14, w.y + w.h - 18, w.w - 28, 8, 4); c.fillStyle = "rgba(255,255,255,.08)"; c.fill();
      RR(c, w.x + 14, w.y + w.h - 18, (w.w - 28) * p, 8, 4); c.fillStyle = col; c.shadowColor = col; c.shadowBlur = glow; c.fill(); c.shadowBlur = 0; return;
    }
    if (w.mode === "bar") {                                 /* barre gauche <-> droite */
      const cx = w.x + w.w / 2, y = w.y + w.h * 0.55, hw = w.w / 2 - 16, bh = w.h * 0.28, p = cl(ang / maxA, -1, 1);
      RR(c, w.x + 16, y - bh / 2, w.w - 32, bh, bh / 2); c.fillStyle = "rgba(255,255,255,.07)"; c.fill();
      for (let i = -3; i <= 3; i++) { const x = cx + hw * i / 3; c.fillStyle = "rgba(255,255,255,.25)"; c.fillRect(x - 1, y - bh / 2 - 6, 2, bh + 12); }
      c.fillStyle = col; c.shadowColor = col; c.shadowBlur = glow; RR(c, Math.min(cx, cx + hw * p), y - bh / 2 + 3, Math.abs(hw * p), bh - 6, (bh - 6) / 2); c.fill(); c.shadowBlur = 0;
      T(c, Math.round(a) + "°", cx, w.y + w.h * 0.2, { font: w.font || "Audiowide", size: w.h * 0.3, color: col, glow }); return;
    }
    /* jauge demi-cercle ±max */
    const cx = w.x + w.w / 2, cy = w.y + w.h * 0.86, rad = Math.min(w.w / 2, w.h * 0.8) - 10, A = x => -PI / 2 + cl(x / maxA, -1.05, 1.05) * PI * 0.45;
    c.lineCap = "butt";
    for (let z = 0; z < 3; z++) { const [f0, f1, cc] = [[0, 15, "rgba(138,147,160,.35)"], [15, w.hot || 45, "rgba(0,229,255,.45)"], [w.hot || 45, maxA, "rgba(255,43,214,.55)"]][z];
      [1, -1].forEach(sg => { c.beginPath(); c.arc(cx, cy, rad - 8, A(sg * f0), A(sg * f1), sg < 0); c.lineWidth = 14; c.strokeStyle = cc; c.stroke(); }); }
    for (let x = -maxA; x <= maxA; x += 10) { const a2 = A(x), r1 = rad - 18, r2 = r1 - (x % 30 === 0 ? 16 : 8);
      c.beginPath(); c.moveTo(cx + Math.cos(a2) * r1, cy + Math.sin(a2) * r1); c.lineTo(cx + Math.cos(a2) * r2, cy + Math.sin(a2) * r2); c.lineWidth = 2; c.strokeStyle = "#cfd6de"; c.stroke();
      if (x % 30 === 0) T(c, Math.abs(x), cx + Math.cos(a2) * (r2 - 16), cy + Math.sin(a2) * (r2 - 16), { font: "Rajdhani", size: rad * 0.12, color: "#cfd6de" }); }
    const an = A(ang); c.beginPath(); c.moveTo(cx, cy); c.lineTo(cx + Math.cos(an) * (rad - 6), cy + Math.sin(an) * (rad - 6)); c.lineWidth = 5; c.strokeStyle = col; c.lineCap = "round";
    c.shadowColor = col; c.shadowBlur = glow; c.stroke(); c.shadowBlur = 0; c.beginPath(); c.arc(cx, cy, 10, 0, TAU); c.fillStyle = "#222"; c.fill();
    RR(c, cx - rad * 0.36, cy - rad * 0.56, rad * 0.72, rad * 0.56, 10); c.fillStyle = "rgba(6,8,12,.88)"; c.fill();
    T(c, Math.round(a) + "°", cx, cy - rad * 0.36, { font: w.font || "Audiowide", size: rad * 0.28, color: col, glow });
    if (w.title !== false) T(c, w.title || "ANGLE", cx, cy - rad * 0.08, { font: "Rajdhani", size: rad * 0.11, color: "#9aa3ad" });
  };

  /* ================= 5. reglages en tuiles (TC / ABS / BB / MAP…) ================= */
  R.tiles = (c, w, d, t) => {
    const items = w.items || [["TC", "tc", "#ffb000", 0], ["ABS", "abs", "#2f7bff", 0], ["BB", "bb", "#ff3b30", 1], ["MAP", "map", "#21e05d", 0]];
    const n = items.length, cols = w.cols || n, rows = Math.ceil(n / cols), gap = w.gap ?? 6, tw = (w.w - gap * (cols - 1)) / cols, th = (w.h - gap * (rows - 1)) / rows;
    items.forEach((it, i) => { const x = w.x + (i % cols) * (tw + gap), y = w.y + Math.floor(i / cols) * (th + gap), v = val(d, it[1]), col = it[2] || "#E10600";
      if (w.cut) CUT(c, x, y, tw, th, w.cut); else RR(c, x, y, tw, th, w.radius ?? 6); c.fillStyle = w.bg === "carbon" ? carbon(c) : (w.bg || "#101318"); c.fill();
      if (w.look === "solid") { if (w.cut) CUT(c, x, y, tw, th, w.cut); else RR(c, x, y, tw, th, w.radius ?? 6); c.fillStyle = col; c.fill(); }
      else { c.fillStyle = col; c.fillRect(x + (w.cut || 0), y, tw - (w.cut || 0), Math.max(4, th * 0.07)); }
      T(c, it[0], x + tw / 2, y + th * 0.3, { font: w.font || "Rajdhani", size: th * 0.2, color: w.look === "solid" ? "#111" : col });
      T(c, nil(v) ? "--" : (+v).toFixed(it[3] || 0), x + tw / 2, y + th * 0.66, { font: w.vfont || "Roboto Mono", size: th * 0.38, color: w.look === "solid" ? "#111" : "#fff" }); });
  };

  /* ================= 6. temps au tour empiles (en cours / meilleur / dernier / delta) ================= */
  R.laptimes = (c, w, d, t) => {
    box(c, w, w.bg ?? "rgba(10,12,16,.88)", w.border, w.borderW);
    const rows = w.rows || [["TOUR", "cur", "#ffffff"], ["MEILLEUR", "best", "#c86bff"], ["DERNIER", "last", "#cfd6de"], ["DELTA", "delta", null]];
    const rh = w.h / rows.length, fm = C.fmt;
    rows.forEach((r, i) => { const y = w.y + rh * i + rh / 2, v = val(d, r[1]); let col = r[2];
      if (r[1] === "delta") col = nil(v) ? "#888" : v < 0 ? "#21e05d" : v > 0 ? "#ff3b30" : "#fff";
      if (i) { c.fillStyle = "rgba(255,255,255,.07)"; c.fillRect(w.x + 10, w.y + rh * i, w.w - 20, 1); }
      if (w.accent) { c.fillStyle = col; c.fillRect(w.x, y - rh * 0.3, 4, rh * 0.6); }
      T(c, r[0], w.x + 14, y, { font: w.font || "Rajdhani", size: rh * 0.34, color: w.labelColor || "#8b949e", align: "left" });
      T(c, fm(v, { format: r[1] === "delta" ? "delta" : "time", decimals: 3 }), w.x + w.w - 14, y, { font: w.vfont || "Roboto Mono", size: rh * 0.46, color: col, align: "right" }); });
  };

  /* ================= 7. barre de regime horizontale avec echelle (style AiM / MoTeC) ================= */
  R.rpmstrip = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const max = Math.ceil((d.maxRpm || 8000) / 1000) * 1000, f = cl((d.rpm || 0) / max, 0, 1), sh = (d.maxRpm || max) * (w.shift || 0.96) / max;
    const x0 = w.x + 10, bw = w.w - 20, by = w.y + w.h * (w.scale === false ? 0.15 : 0.12), bh = w.h * (w.scale === false ? 0.7 : 0.48), segs = w.segments || 0;
    c.fillStyle = w.track || "rgba(255,255,255,.07)"; c.fillRect(x0, by, bw, bh);
    const colAt = k => k > sh ? (w.c3 || "#ff1a0d") : k > (w.zone || 0.75) ? (w.c2 || "#ffd000") : (w.c1 || "#21e05d");
    const flash = f >= sh && Math.floor(t * 10) % 2;
    if (segs) { const sw = bw / segs; for (let i = 0; i < segs; i++) { const k = (i + 1) / segs; if (k > f + 1e-6) { c.fillStyle = "rgba(255,255,255,.04)"; c.fillRect(x0 + i * sw + 1, by, sw - 2, bh); continue; }
        c.fillStyle = flash ? (w.flash || "#2f7bff") : colAt(k); c.fillRect(x0 + i * sw + 1, by, sw - 2, bh); } }
    else { const g = c.createLinearGradient(x0, 0, x0 + bw, 0); g.addColorStop(0, w.c1 || "#21e05d"); g.addColorStop(w.zone || 0.75, w.c2 || "#ffd000"); g.addColorStop(Math.min(1, sh), w.c3 || "#ff1a0d");
      c.fillStyle = flash ? (w.flash || "#2f7bff") : g; c.fillRect(x0, by, bw * f, bh); }
    c.fillStyle = "rgba(255,26,13,.5)"; c.fillRect(x0 + bw * sh, by - 4, 2, bh + 8);
    if (w.scale !== false) for (let r = 0; r <= max; r += 1000) { const x = x0 + bw * r / max; c.fillStyle = "#aab2bd"; c.fillRect(x - 1, by + bh + 2, 2, 8);
      T(c, r / 1000, x, by + bh + w.h * 0.2, { font: w.font || "Roboto Condensed", size: w.h * 0.18, color: r >= (d.maxRpm || max) * 0.9 ? "#ff3b30" : "#cfd6de" }); }
  };

  /* ================= 8. note du copilote en fleche (droite 4, gauche 2, epingle…) ================= */
  const PNCOL = ["#ff2a1a", "#ff2a1a", "#ff7a00", "#ffd000", "#9be15d", "#21e05d", "#21e05d"];
  function parseNote(s) {
    s = String(s || "").toLowerCase();
    const dir = /gauche|left|\bg\b|\bl\b/.test(s) ? -1 : /droite|right|\bd\b|\br\b/.test(s) ? 1 : 0;
    const hp = /épingle|epingle|hairpin|epi/.test(s), sq = /angle|square|équerre|equerre/.test(s), m = s.match(/\b([1-6])\b/);
    return { dir, g: hp ? 0 : sq ? 1 : m ? +m[1] : 4, hp, sq, extra: /serre|tighten|ferme/.test(s) ? "SERRE" : /ouvre|open|élargit/.test(s) ? "OUVRE" : /crête|crete|crest|saut|jump/.test(s) ? "CRÊTE" : /long/.test(s) ? "LONG" : "" };
  }
  R.pnarrow = (c, w, d, t) => {
    box(c, w, w.bg ?? "rgba(8,10,14,.9)", w.border, w.borderW);
    const pn = d.pn || {}, nx = (pn.next || [])[w.idx || 0];
    if (!nx) { T(c, "—", w.x + w.w / 2, w.y + w.h / 2, { size: w.h * 0.3, color: "#555" }); return; }
    const N = parseNote(nx.t), col = w.mono || PNCOL[N.g] || "#fff", cx = w.x + w.w * 0.36, cy = w.y + w.h * 0.52, sz = Math.min(w.w * 0.62, w.h * 0.8) / 2;
    const bend = N.hp ? PI * 0.95 : (7 - Math.max(1, N.g)) / 6 * PI * 0.6 + 0.12;
    c.save(); c.translate(cx, cy + sz * 0.55); c.lineWidth = sz * 0.24; c.lineCap = "round"; c.strokeStyle = col; c.fillStyle = col; c.shadowColor = col; c.shadowBlur = w.glow ?? 10;
    const r0 = sz * (N.hp ? 0.42 : 0.9), dir = N.dir || 1;
    c.beginPath(); c.moveTo(0, 0); c.lineTo(0, -sz * 0.45);
    const ax = dir * r0, ay = -sz * 0.45; c.arc(ax, ay, r0, dir > 0 ? PI : 0, dir > 0 ? PI + bend : -bend, dir < 0); c.stroke();
    const ea = dir > 0 ? PI + bend : -bend, ex = ax + Math.cos(ea) * r0, ey = ay + Math.sin(ea) * r0, tg = ea + (dir > 0 ? PI / 2 : -PI / 2);
    c.beginPath(); c.moveTo(ex + Math.cos(tg) * sz * 0.32, ey + Math.sin(tg) * sz * 0.32); c.lineTo(ex + Math.cos(tg + 2.4) * sz * 0.24, ey + Math.sin(tg + 2.4) * sz * 0.24);
    c.lineTo(ex + Math.cos(tg - 2.4) * sz * 0.24, ey + Math.sin(tg - 2.4) * sz * 0.24); c.closePath(); c.fill(); c.restore(); c.shadowBlur = 0;
    const tx = w.x + w.w * 0.78;
    T(c, N.hp ? "É" : N.sq ? "⌐" : N.g, tx, w.y + w.h * 0.4, { font: w.font || "Russo One", size: w.h * 0.42, color: col, bold: false, glow: w.glow ?? 10 });
    T(c, N.extra || (N.dir < 0 ? "GAUCHE" : N.dir > 0 ? "DROITE" : ""), tx, w.y + w.h * 0.7, { font: "Rajdhani", size: w.h * 0.12, color: "#e8edf2" });
    if (!nil(nx.in)) T(c, Math.round(nx.in) + " m", tx, w.y + w.h * 0.86, { font: "Roboto Mono", size: w.h * 0.1, color: "#9aa3ad" });
  };

  /* ================= 9. progression de la speciale (horizontale, reperes km) ================= */
  R.stageline = (c, w, d, t) => {
    box(c, w, w.bg ?? "rgba(8,10,14,.85)", w.border, w.borderW);
    const pn = d.pn || {}, len = pn.len || d.stageLen || 0, pos = pn.d ?? d.stageDist ?? 0, p = len ? cl(pos / len, 0, 1) : 0;
    const x0 = w.x + 16, bw = w.w - 32, y = w.y + w.h * 0.58, col = w.color || "#E10600";
    c.fillStyle = "rgba(255,255,255,.12)"; RR(c, x0, y - 4, bw, 8, 4); c.fill();
    c.fillStyle = col; RR(c, x0, y - 4, bw * p, 8, 4); c.fill();
    if (len) for (let k = 1000; k < len; k += 1000) { const x = x0 + bw * k / len; c.fillStyle = "#cfd6de"; c.fillRect(x - 1, y - 9, 2, 18);
      T(c, k / 1000, x, y + 20, { font: "Rajdhani", size: w.h * 0.22, color: "#9aa3ad" }); }
    T(c, "🏁", x0 + bw, y - 16, { size: w.h * 0.26 });
    c.beginPath(); c.arc(x0 + bw * p, y, 9, 0, TAU); c.fillStyle = "#fff"; c.shadowColor = col; c.shadowBlur = 12; c.fill(); c.shadowBlur = 0;
    T(c, (pos / 1000).toFixed(2) + " / " + (len / 1000).toFixed(2) + " km", w.x + 16, w.y + w.h * 0.22, { font: w.font || "Rajdhani", size: w.h * 0.24, color: "#e8edf2", align: "left" });
    T(c, Math.round(p * 100) + " %", w.x + w.w - 16, w.y + w.h * 0.22, { font: w.font || "Rajdhani", size: w.h * 0.24, color: col, align: "right" });
  };

  /* ================= 10. double mini-jauge (eau / huile, turbo / pression…) ================= */
  R.twin = (c, w, d, t) => {
    box(c, w, w.bg ?? "#0b0d10", w.border, w.borderW);
    const G = w.items || [["EAU", "water", 40, 130, 105, "°"], ["HUILE", "oil", 40, 150, 125, "°"]], n = G.length, cw = w.w / n;
    G.forEach((g, i) => { const cx = w.x + cw * i + cw / 2, cy = w.y + w.h * 0.62, rad = Math.min(cw / 2, w.h * 0.55) - 10, v = val(d, g[1]), k = nil(v) ? 0 : cl((v - g[2]) / (g[3] - g[2]), 0, 1);
      const a0 = PI * 0.8, a1 = PI * 2.2, hot = !nil(v) && v >= g[4], col = hot ? "#ff3b30" : (w.color || "#21e05d");
      c.lineCap = "round"; c.lineWidth = rad * 0.16; c.beginPath(); c.arc(cx, cy, rad, a0, a1); c.strokeStyle = "rgba(255,255,255,.08)"; c.stroke();
      c.beginPath(); c.arc(cx, cy, rad, a0 + (a1 - a0) * (g[4] - g[2]) / (g[3] - g[2]), a1); c.strokeStyle = "rgba(255,59,48,.35)"; c.stroke();
      c.beginPath(); c.arc(cx, cy, rad, a0, a0 + (a1 - a0) * k); c.strokeStyle = col; if (w.glow) { c.shadowColor = col; c.shadowBlur = w.glow; } c.stroke(); c.shadowBlur = 0;
      T(c, nil(v) ? "--" : (+v).toFixed(g[6] || 0) + (g[5] || ""), cx, cy, { font: w.font || "Rajdhani", size: rad * 0.5, color: hot && Math.floor(t * 4) % 2 ? "#ff3b30" : "#fff" });
      T(c, g[0], cx, cy + rad * 0.62, { font: "Rajdhani", size: rad * 0.26, color: "#9aa3ad" }); });
  };

  /* ================= 11. ecran GT3 complet (LEDs + rapport + vitesse + delta + temps + reglages) ================= */
  R.motec = (c, w, d, t) => {
    const acc = w.accent || "#E10600", X = w.x, Y = w.y, Wd = w.w, Ht = w.h;
    box(c, w, w.bg || "#07080a", w.border || "#2a2e36", w.borderW || 3);
    /* LEDs */
    const n = 15, lit = cl((rpmF(d) - 0.7) / (0.96 - 0.7), 0, 1), on = Math.round(lit * n), fl = rpmF(d) >= 0.965 && Math.floor(t * 10) % 2, lw = (Wd - 60) / n;
    for (let i = 0; i < n; i++) { const cx = X + 30 + lw * (i + 0.5), cy = Y + Ht * 0.08, col = fl ? "#2f7bff" : i < on ? (i < 5 ? "#21e05d" : i < 10 ? "#ff2a1a" : "#2f7bff") : "#1a1c20";
      c.beginPath(); c.arc(cx, cy, Math.min(lw * 0.36, Ht * 0.04), 0, TAU); c.fillStyle = col; if (i < on || fl) { c.shadowColor = col; c.shadowBlur = 12; } c.fill(); c.shadowBlur = 0; }
    /* rapport */
    const gx = X + Wd / 2, gy = Y + Ht * 0.47; RR(c, gx - Ht * 0.2, Y + Ht * 0.17, Ht * 0.4, Ht * 0.6, 10); c.fillStyle = "#000"; c.fill(); c.lineWidth = 3; c.strokeStyle = acc; c.stroke();
    T(c, gearS(d.gear), gx, gy, { font: w.font || "Roboto Condensed", size: Ht * 0.5, color: d.gear === 0 ? "#21e05d" : "#fff" });
    /* gauche : vitesse + rpm ; droite : delta + tour */
    const L = (lab, s, x, y, col, al) => { T(c, lab, x, y - Ht * 0.08, { font: "Rajdhani", size: Ht * 0.07, color: "#8b949e", align: al }); T(c, s, x, y + Ht * 0.03, { font: w.vfont || "Roboto Mono", size: Ht * 0.13, color: col || "#fff", align: al }); };
    L("KM/H", nil(d.speed) ? "--" : Math.round(d.speed), X + 24, Y + Ht * 0.33, "#fff", "left");
    L("RPM", nil(d.rpm) ? "--" : Math.round(d.rpm), X + 24, Y + Ht * 0.6, "#fff", "left");
    const dl = d.delta; L("DELTA", C.fmt(dl, { format: "delta", decimals: 2 }), X + Wd - 24, Y + Ht * 0.33, nil(dl) ? "#888" : dl < 0 ? "#21e05d" : "#ff3b30", "right");
    L("TOUR", C.fmt(d.cur, { format: "time" }), X + Wd - 24, Y + Ht * 0.6, "#fff", "right");
    /* bas : reglages */
    const it = [["TC", d.tc, "#ffb000"], ["ABS", d.abs, "#2f7bff"], ["BB", nil(d.bb) ? null : (+d.bb).toFixed(1), "#ff3b30"], ["MAP", d.map, "#21e05d"], ["FUEL", nil(d.fuel) ? null : (+d.fuel).toFixed(1), "#ffd000"], ["POS", d.pos, "#ffffff"]];
    const tw = (Wd - 40) / it.length; it.forEach((q, i) => { const x = X + 20 + tw * i, y = Y + Ht * 0.81; RR(c, x + 3, y, tw - 6, Ht * 0.15, 6); c.fillStyle = "#121418"; c.fill();
      c.fillStyle = q[2]; c.fillRect(x + 3, y, tw - 6, 3);
      T(c, q[0], x + tw / 2, y + Ht * 0.04, { font: "Rajdhani", size: Ht * 0.05, color: q[2] }); T(c, nil(q[1]) ? "--" : q[1], x + tw / 2, y + Ht * 0.105, { font: "Roboto Mono", size: Ht * 0.07, color: "#fff" }); });
  };

  /* ================= 12. pastille de delta / position / carburant ================= */
  R.deltapill = (c, w, d, t) => {
    const v = val(d, w.field || "delta"), good = !nil(v) && v < 0, col = nil(v) ? "#3a3f47" : good ? (w.good || "#12a64a") : (w.bad || "#d4231b");
    RR(c, w.x, w.y, w.w, w.h, w.h / 2); c.fillStyle = col; c.fill();
    T(c, nil(v) ? "--" : (good ? "▼ " : "▲ ") + C.fmt(v, { format: "delta", decimals: w.decimals ?? 2 }), w.x + w.w / 2, w.y + w.h / 2 + 1, { font: w.font || "Roboto Mono", size: w.h * 0.5, color: "#fff" });
  };
  R.posbadge = (c, w, d, t) => {
    box(c, w, w.bg || "#0b0d10", w.border, w.borderW); const acc = w.accent || "#E10600";
    c.fillStyle = acc; if (w.cut) CUT(c, w.x, w.y, w.h * 0.9, w.h, w.cut); else RR(c, w.x, w.y, w.h * 0.9, w.h, w.radius ?? 10); c.fill();
    T(c, "P", w.x + w.h * 0.45, w.y + w.h / 2, { font: w.font || "Russo One", size: w.h * 0.55, color: "#fff", bold: false });
    T(c, nil(d.pos) ? "-" : d.pos, w.x + w.h * 0.9 + (w.w - w.h * 0.9) * 0.42, w.y + w.h / 2, { font: w.font || "Russo One", size: w.h * 0.62, color: "#fff", bold: false });
    T(c, "/" + (d.numCars || "--"), w.x + w.w - 10, w.y + w.h * 0.72, { font: "Rajdhani", size: w.h * 0.26, color: "#9aa3ad", align: "right" });
  };
  R.fuelbox = (c, w, d, t) => {
    box(c, w, w.bg || "#0b0d10", w.border, w.borderW);
    const f = d.fuel, cap = d.fuelCap || 100, laps = d.fuelLaps, low = !nil(laps) && laps < (w.warn || 2), col = low ? "#ff3b30" : (w.color || "#ffd000");
    T(c, "⛽ FUEL", w.x + 12, w.y + w.h * 0.18, { font: "Rajdhani", size: w.h * 0.16, color: "#9aa3ad", align: "left" });
    T(c, nil(f) ? "--" : (+f).toFixed(1) + " L", w.x + 12, w.y + w.h * 0.5, { font: w.font || "Roboto Mono", size: w.h * 0.3, color: low && Math.floor(t * 4) % 2 ? "#ff3b30" : "#fff", align: "left" });
    T(c, nil(laps) ? "-- T" : (+laps).toFixed(1) + " T", w.x + w.w - 12, w.y + w.h * 0.5, { font: w.font || "Roboto Mono", size: w.h * 0.22, color: col, align: "right" });
    const p = nil(f) ? 0 : cl(f / cap, 0, 1); RR(c, w.x + 12, w.y + w.h * 0.76, w.w - 24, w.h * 0.12, 4); c.fillStyle = "rgba(255,255,255,.08)"; c.fill();
    RR(c, w.x + 12, w.y + w.h * 0.76, (w.w - 24) * p, w.h * 0.12, 4); c.fillStyle = col; c.fill();
  };

  /* ================= 13. flash de passage de rapport sur le bord de l'ecran ================= */
  R.edgeflash = (c, w, d, t) => {
    const f = rpmF(d), sh = w.shift || 0.96, pre = w.pre || 0.9;
    if (f < pre) return; const on = f >= sh, a = on ? (Math.floor(t * 12) % 2 ? 1 : 0.35) : (f - pre) / (sh - pre) * 0.5, col = on ? (w.color || "#2f7bff") : (w.pre_c || w.color || "#ff1a0d");
    c.save(); c.globalAlpha = a; c.lineWidth = w.thick || 14; c.strokeStyle = col; c.shadowColor = col; c.shadowBlur = 30;
    RR(c, w.x + c.lineWidth / 2, w.y + c.lineWidth / 2, w.w - c.lineWidth, w.h - c.lineWidth, w.radius ?? 18); c.stroke(); c.restore();
  };

  /* ================= 14. fonds a theme : boue, grille neon, bandes livree, nid d'abeille, bitume ================= */
  const BGC = {};
  R.bgfx = (c, w, d, t) => {
    const key = [w.style, w.w, w.h, w.color, w.color2].join("|");
    let o = BGC[key];
    if (!o) { o = document.createElement("canvas"); o.width = Math.max(1, w.w | 0); o.height = Math.max(1, w.h | 0); const x = o.getContext("2d"), Wd = o.width, Ht = o.height;
      let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
      if (w.style === "mud") { x.fillStyle = w.color || "#16130f"; x.fillRect(0, 0, Wd, Ht);
        for (let i = 0; i < Wd * Ht / 900; i++) { const r = rnd() * rnd() * 14 + 1; x.beginPath(); x.ellipse(rnd() * Wd, rnd() * Ht, r * (1 + rnd()), r, rnd() * PI, 0, TAU); x.fillStyle = `rgba(${110 + rnd() * 50 | 0},${80 + rnd() * 30 | 0},${45 + rnd() * 20 | 0},${0.15 + rnd() * 0.35})`; x.fill(); }
        const g = x.createLinearGradient(0, 0, 0, Ht); g.addColorStop(0, "rgba(0,0,0,.45)"); g.addColorStop(1, "rgba(0,0,0,0)"); x.fillStyle = g; x.fillRect(0, 0, Wd, Ht); }
      else if (w.style === "neongrid") { const g = x.createLinearGradient(0, 0, 0, Ht); g.addColorStop(0, "#090018"); g.addColorStop(0.55, "#1a0030"); g.addColorStop(1, "#05000c"); x.fillStyle = g; x.fillRect(0, 0, Wd, Ht);
        const hz = Ht * 0.55, sun = x.createLinearGradient(0, hz - Ht * 0.35, 0, hz); sun.addColorStop(0, "#ffd000"); sun.addColorStop(1, "#ff2bd6");
        x.save(); x.beginPath(); x.arc(Wd / 2, hz, Ht * 0.3, PI, TAU); x.fillStyle = sun; x.shadowColor = "#ff2bd6"; x.shadowBlur = 40; x.fill(); x.restore();
        x.fillStyle = "#1a0030"; for (let k = 0; k < 6; k++) x.fillRect(Wd / 2 - Ht * 0.3, hz - Ht * 0.04 * (k + 1) - k * 2, Ht * 0.6, 3 + k);
        x.strokeStyle = w.color || "#ff2bd6"; x.lineWidth = 1.5; x.shadowColor = x.strokeStyle; x.shadowBlur = 8;
        for (let k = 1; k < 14; k++) { const y = hz + (Ht - hz) * Math.pow(k / 13, 2); x.beginPath(); x.moveTo(0, y); x.lineTo(Wd, y); x.stroke(); }
        for (let k = -16; k <= 16; k++) { x.beginPath(); x.moveTo(Wd / 2 + k * Wd * 0.02, hz); x.lineTo(Wd / 2 + k * Wd * 0.16, Ht); x.stroke(); } }
      else if (w.style === "livery") { x.fillStyle = w.color || "#f4f4f2"; x.fillRect(0, 0, Wd, Ht);
        [[w.color2 || "#0057b8", 0.42, 0.16], ["#E10600", 0.6, 0.07], ["#ffd000", 0.69, 0.04]].forEach(([cc, p, s]) => { x.fillStyle = cc; x.beginPath();
          x.moveTo(Wd * (p - 0.25), Ht); x.lineTo(Wd * (p + s - 0.25), Ht); x.lineTo(Wd * (p + s + 0.15), 0); x.lineTo(Wd * (p + 0.15), 0); x.closePath(); x.fill(); }); }
      else if (w.style === "honeycomb") { x.fillStyle = w.color || "#0b0c0e"; x.fillRect(0, 0, Wd, Ht); const s = 14, hh = s * Math.sqrt(3);
        x.strokeStyle = "rgba(255,255,255,.07)"; x.lineWidth = 2;
        for (let yy = -1; yy * hh / 2 < Ht + hh; yy++) for (let xx = -1; xx * s * 3 < Wd + s * 3; xx++) { const cx = xx * s * 3 + (yy % 2 ? s * 1.5 : 0), cy = yy * hh / 2;
          x.beginPath(); for (let k = 0; k < 6; k++) { const a = k * PI / 3; x.lineTo(cx + Math.cos(a) * s, cy + Math.sin(a) * s); } x.closePath(); x.stroke(); }
        const g = x.createRadialGradient(Wd / 2, Ht * 0.3, 10, Wd / 2, Ht / 2, Wd * 0.7); g.addColorStop(0, "rgba(255,255,255,.06)"); g.addColorStop(1, "rgba(0,0,0,.5)"); x.fillStyle = g; x.fillRect(0, 0, Wd, Ht); }
      else { x.fillStyle = w.color || "#1b1c1e"; x.fillRect(0, 0, Wd, Ht);
        for (let i = 0; i < Wd * Ht / 30; i++) { const v = 30 + rnd() * 60 | 0; x.fillStyle = `rgba(${v},${v},${v},${0.3 + rnd() * 0.4})`; x.fillRect(rnd() * Wd, rnd() * Ht, 1.5, 1.5); }
        if (w.style === "asphaltline") { x.fillStyle = "#e8e8e0"; for (let k = 0; k < 6; k++) x.fillRect(Wd / 2 - 4, k * Ht / 5, 8, Ht / 10); } }
      BGC[key] = o; }
    c.save(); RR(c, w.x, w.y, w.w, w.h, w.radius ?? 0); c.clip(); c.drawImage(o, w.x, w.y, w.w, w.h); c.restore();
  };

  /* ================= 15. pedales en colonnes (accelerateur, frein, embrayage, frein a main) ================= */
  R.pedals3 = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const P = w.items || [["T", "throttle", "#21e05d"], ["B", "brake", "#ff2a1a"], ["C", "clutch", "#2f7bff"], ["HB", "handbrake", "#ffd000"]], n = P.length, gap = 10, bw = (w.w - gap * (n + 1)) / n;
    P.forEach((p, i) => { const x = w.x + gap + i * (bw + gap), y0 = w.y + 10, bh = w.h - 40, v = cl(+(val(d, p[1]) || 0), 0, 1);
      RR(c, x, y0, bw, bh, w.r ?? 4); c.fillStyle = "rgba(255,255,255,.07)"; c.fill();
      if (w.segments) { const sn = w.segments, sh = bh / sn; for (let k = 0; k < sn; k++) if ((k + 1) / sn <= v + 1e-6) { c.fillStyle = p[2]; c.fillRect(x + 2, y0 + bh - (k + 1) * sh + 1, bw - 4, sh - 2); } }
      else { RR(c, x, y0 + bh * (1 - v), bw, bh * v, w.r ?? 4); c.fillStyle = p[2]; if (w.glow) { c.shadowColor = p[2]; c.shadowBlur = w.glow; } c.fill(); c.shadowBlur = 0; }
      T(c, p[0], x + bw / 2, w.y + w.h - 14, { font: w.font || "Rajdhani", size: 16, color: p[2] }); });
  };

  /* ================= 16. angle de volant / contre-braquage ================= */
  R.steerlock = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const lock = w.lock || 900, s0 = cl(+(d.steer || 0), -1, 1), deg = s0 * lock / 2, cx = w.x + w.w / 2, cy = w.y + w.h * 0.5, rad = Math.min(w.w / 2, w.h / 2) - 14;
    const counter = !nil(d.gLat) && Math.abs(s0) > 0.05 && Math.sign(s0) !== Math.sign(-(d.gLat || 0)) && Math.abs(nil(d._previewAngle) ? driftAngle(d) : d._previewAngle) > 10;
    const col = counter ? (w.hot || "#ff2bd6") : (w.color || "#00e5ff");
    c.lineCap = "round"; c.lineWidth = rad * 0.09; c.beginPath(); c.arc(cx, cy, rad, PI * 1.08, PI * 1.92); c.strokeStyle = "rgba(255,255,255,.08)"; c.stroke();
    const k = s0 * PI * 0.42; c.beginPath(); c.arc(cx, cy, rad, PI * 1.5 + Math.min(0, k), PI * 1.5 + Math.max(0, k)); c.strokeStyle = col; c.shadowColor = col; c.shadowBlur = w.glow ?? 14; c.stroke(); c.shadowBlur = 0;
    const wr = rad * 0.62; c.save(); c.translate(cx, cy + rad * 0.08); c.rotate(s0 * lock / 2 * PI / 180);
    c.lineWidth = wr * 0.16; c.strokeStyle = "#e8edf2"; c.beginPath(); c.arc(0, 0, wr, 0, TAU); c.stroke();
    c.lineWidth = wr * 0.14; c.beginPath(); c.moveTo(-wr, 0); c.lineTo(-wr * 0.25, wr * 0.08); c.moveTo(wr, 0); c.lineTo(wr * 0.25, wr * 0.08); c.moveTo(0, wr); c.lineTo(0, wr * 0.25); c.stroke();
    c.beginPath(); c.arc(0, wr * 0.06, wr * 0.28, 0, TAU); c.fillStyle = "#e8edf2"; c.fill();
    c.fillStyle = col; c.fillRect(-wr * 0.07, -wr - wr * 0.08, wr * 0.14, wr * 0.2); c.restore();
    T(c, (deg > 0 ? "+" : "") + Math.round(deg) + "°", cx, w.y + w.h - 18, { font: w.font || "Audiowide", size: w.h * 0.13, color: col, glow: 8 });
    if (counter) T(c, "CONTRE-BRAQUAGE", cx, w.y + 14, { font: "Rajdhani", size: w.h * 0.09, color: col });
  };

  /* ================= 17. vitesse geante (arcade / digital) avec barre ================= */
  R.bigspeed = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const v = nil(d.speed) ? 0 : Math.round(d.speed), col = w.color || "#fff";
    T(c, w.mph ? Math.round(v * 0.6214) : v, w.x + w.w * (w.unit === false ? 0.5 : 0.44), w.y + w.h * 0.48, { font: w.font || "Russo One", size: w.h * 0.62, color: col, glow: w.glow, italic: w.italic, bold: false });
    if (w.unit !== false) T(c, w.mph ? "MPH" : "KM/H", w.x + w.w - 12, w.y + w.h * 0.68, { font: "Rajdhani", size: w.h * 0.16, color: w.unitColor || "#9aa3ad", align: "right" });
    if (w.bar !== false) { const p = cl(v / (w.max || 300), 0, 1), y = w.y + w.h - 12; RR(c, w.x + 12, y, w.w - 24, 6, 3); c.fillStyle = "rgba(255,255,255,.08)"; c.fill();
      const g = c.createLinearGradient(w.x, 0, w.x + w.w, 0); g.addColorStop(0, w.c1 || "#00e5ff"); g.addColorStop(1, w.c2 || "#ff2bd6"); RR(c, w.x + 12, y, (w.w - 24) * p, 6, 3); c.fillStyle = g; c.fill(); }
  };

  /* ================= 18. colonne de LEDs verticale (shift lights rallye) ================= */
  R.ledcol = (c, w, d, t) => {
    box(c, w, w.bg ?? "#08090b", w.border, w.borderW);
    const n = w.count || 10, f = rpmF(d), st0 = w.start ?? 0.7, sh = w.shift ?? 0.96, lit = Math.round(cl((f - st0) / (sh - st0), 0, 1) * n), fl = f >= sh + 0.005 && Math.floor(t * 10) % 2;
    const gh = (w.h - 16) / n;
    for (let i = 0; i < n; i++) { const y = w.y + w.h - 8 - gh * (i + 1), on = i < lit, col = fl ? "#2f7bff" : i < n * 0.5 ? "#21e05d" : i < n * 0.8 ? "#ffd000" : "#ff1a0d";
      RR(c, w.x + 8, y + 2, w.w - 16, gh - 4, w.shape === "round" ? gh : 3); c.fillStyle = on || fl ? col : "rgba(255,255,255,.05)"; if (on || fl) { c.shadowColor = col; c.shadowBlur = 12; } c.fill(); c.shadowBlur = 0; }
  };

  /* ================= 19. chrono de speciale facon afficheur (LCD jaune / rouge / vert) ================= */
  R.stagetimer = (c, w, d, t) => {
    const look = { yellow: ["#1a1500", "#ffd000"], red: ["#140303", "#ff2a1a"], green: ["#021208", "#39ff6a"], white: ["#0a0c10", "#f2f4f7"], lcd: ["#9aa58a", "#1b2116"] }[w.look || "yellow"];
    box(c, w, w.bg || look[0], w.border || "#2a2e36", w.borderW || 3);
    if (w.title !== false) T(c, w.title || (d.stageName ? String(d.stageName).toUpperCase() : "SPÉCIALE"), w.x + 14, w.y + w.h * 0.2, { font: "Rajdhani", size: w.h * 0.16, color: look[1], align: "left" });
    if (w.split !== false && !nil(d.delta)) T(c, C.fmt(d.delta, { format: "delta", decimals: 2 }), w.x + w.w - 14, w.y + w.h * 0.2, { font: "Roboto Mono", size: w.h * 0.15, color: d.delta < 0 ? "#21e05d" : "#ff3b30", align: "right" });
    T(c, C.fmt(val(d, w.field || "cur"), { format: "time2" }), w.x + w.w / 2, w.y + w.h * 0.62, { font: w.font || "7 Segments", size: w.h * 0.5, color: look[1], glow: w.look === "lcd" ? 0 : 10 });
  };

  /* ================= 20. rapport avec cadre a theme (neon, rallye, GT3) ================= */
  R.gearfx = (c, w, d, t) => {
    const g = gearS(d.gear), sh = rpmF(d) >= (w.shift || 0.96), col = g === "N" ? (w.nColor || "#21e05d") : g === "R" ? "#ff3b30" : sh && Math.floor(t * 10) % 2 ? (w.shiftColor || "#2f7bff") : (w.color || "#fff");
    if (w.look === "neon") { RR(c, w.x + 6, w.y + 6, w.w - 12, w.h - 12, 14); c.lineWidth = 4; c.strokeStyle = w.frame || "#ff2bd6"; c.shadowColor = c.strokeStyle; c.shadowBlur = 22; c.stroke(); c.shadowBlur = 0; }
    else if (w.look === "rally") { CUT(c, w.x, w.y, w.w, w.h, w.h * 0.14); c.fillStyle = w.bg || "#ffd000"; c.fill(); }
    else if (w.look === "hex") { c.beginPath(); for (let k = 0; k < 6; k++) { const a = k * PI / 3 + PI / 6; c.lineTo(w.x + w.w / 2 + Math.cos(a) * w.w / 2, w.y + w.h / 2 + Math.sin(a) * w.h / 2); } c.closePath();
      c.fillStyle = w.bg || "#0b0d10"; c.fill(); c.lineWidth = 4; c.strokeStyle = w.frame || "#E10600"; c.stroke(); }
    else box(c, w, w.bg || "#0b0d10", w.frame || "#E10600", 4);
    T(c, g, w.x + w.w / 2, w.y + w.h * 0.53, { font: w.font || "Russo One", size: w.h * 0.72, color: w.look === "rally" ? (w.ink || "#111") : col, glow: w.glow, italic: w.italic, bold: false });
  };

  /* ================= valeurs par defaut ================= */
  Object.assign(C.DEFAULTS, {
    tacho: { w: 340, h: 340 }, seqgear: { w: 90, h: 360 }, gmeter: { w: 260, h: 260 }, drift: { w: 420, h: 260, mode: "gauge" }, tiles: { w: 420, h: 110 },
    laptimes: { w: 360, h: 220 }, rpmstrip: { w: 900, h: 80 }, pnarrow: { w: 300, h: 220 }, stageline: { w: 700, h: 110 }, twin: { w: 360, h: 170 },
    motec: { w: 900, h: 420 }, deltapill: { w: 230, h: 64 }, posbadge: { w: 220, h: 90 }, fuelbox: { w: 300, h: 130 }, edgeflash: { w: 1000, h: 450, x: 0, y: 0 },
    bgfx: { w: 1000, h: 450, x: 0, y: 0, style: "mud" }, pedals3: { w: 260, h: 260 }, steerlock: { w: 260, h: 260 }, bigspeed: { w: 360, h: 170 }, ledcol: { w: 60, h: 360 },
    stagetimer: { w: 420, h: 130 }, gearfx: { w: 170, h: 200 },
  });

  /* ================= catalogue : 3 styles ================= */
  const RALLY = [
    ["Compte-tours rallye blanc (vitesse + rapport)", "tacho", { face: "#f4f2ea", ink: "#121212", needle: "#e10600", bezel: true, inGear: true, inSpeed: true, gearColor: "#121212", redTicks: true, label: "x1000 tr/min", glass: true }],
    ["Compte-tours Groupe B (noir, aiguille orange)", "tacho", { face: "#0c0c0c", ink: "#e9e4d6", needle: "#ff7a00", bezel: true, a0: 150, a1: 390, label: "RPM x1000", brand: "GROUP B", numSize: 0.18, font: "Roboto Condensed" }],
    ["Compte-tours rallye jaune", "tacho", { face: "#f2c400", ink: "#111", needle: "#c40000", bezel: true, inGear: true, gearBox: "#111", gearColor: "#f2c400", redTicks: true, label: "x1000" }],
    ["Turbo / anti-lag (bar)", "tacho", { field: "turbo", min: -1, max: 2.5, step: 0.5, div: 1, redFrom: 2, face: "#0c0c0c", ink: "#e9e4d6", needle: "#ff7a00", bezel: true, label: "TURBO bar", digital: true, decimals: 2, w: 240, h: 240 }],
    ["Chrono de spéciale LCD jaune", "stagetimer", { look: "yellow" }], ["Chrono de spéciale rouge", "stagetimer", { look: "red" }], ["Chrono de spéciale LCD gris (ancien)", "stagetimer", { look: "lcd" }],
    ["Note du copilote en flèche", "pnarrow", {}], ["Note suivante en flèche (2e)", "pnarrow", { idx: 1, w: 220, h: 160 }],
    ["Progression de la spéciale (km)", "stageline", {}],
    ["Boîte séquentielle en échelle", "seqgear", { on: "#ffd000" }], ["Boîte séquentielle horizontale", "seqgear", { w: 420, h: 70, on: "#ffd000" }],
    ["Colonne shift-lights", "ledcol", {}], ["Rapport plaque jaune", "gearfx", { look: "rally" }],
    ["Pédales + frein à main (rallye)", "pedals3", { bg: "#0b0d10", segments: 12 }],
    ["Eau + huile (double jauge)", "twin", {}], ["G-mètre (appuis)", "gmeter", { color: "#ffd000", title: "G-FORCE", bg: "#0b0d10" }],
    ["Fond boue / terre", "bgfx", { style: "mud" }], ["Fond livrée rallye", "bgfx", { style: "livery" }], ["Fond bitume", "bgfx", { style: "asphalt" }],
  ];
  const GT3 = [
    ["Écran GT3 complet (LEDs, rapport, delta, réglages)", "motec", {}],
    ["Barre de régime avec échelle (style AiM)", "rpmstrip", {}], ["Barre de régime segmentée", "rpmstrip", { segments: 40 }], ["Barre de régime fine sans échelle", "rpmstrip", { h: 40, scale: false }],
    ["Réglages en tuiles (TC / ABS / BB / MAP)", "tiles", {}], ["Réglages en tuiles pleines", "tiles", { look: "solid" }], ["Réglages en tuiles carbone (2×2)", "tiles", { bg: "carbon", cols: 2, w: 260, h: 200, cut: 10 }],
    ["Temps au tour (en cours / meilleur / dernier / delta)", "laptimes", {}], ["Temps au tour avec repères", "laptimes", { accent: true, bg: "carbon" }],
    ["Pastille delta", "deltapill", {}], ["Position (P4 / 20)", "posbadge", {}], ["Carburant + tours restants", "fuelbox", {}],
    ["Compte-tours GT3 carbone", "tacho", { face: "carbon", ink: "#ffffff", needle: "#E10600", inGear: true, inSpeed: true, shiftDot: true, label: "RPM x1000", font: "Rajdhani" }],
    ["Rapport hexagonal", "gearfx", { look: "hex" }], ["Rapport cadre rouge", "gearfx", { look: "box" }],
    ["G-mètre GT3", "gmeter", { color: "#E10600", bg: "#0b0d10", values: true, title: "G" }],
    ["Flash shift sur le bord de l'écran", "edgeflash", { color: "#2f7bff", pre_c: "#ff1a0d" }],
    ["Fond nid d'abeille", "bgfx", { style: "honeycomb" }],
  ];
  const DRIFT = [
    ["Compte-tours néon", "tacho", { arc: true, face: "#07000f", ink: "#e8e2ff", needle: "#ff2bd6", glow: 18, inGear: true, inSpeed: true, gearFont: "Audiowide", speedFont: "Audiowide", font: "Audiowide", numSize: 0.13, noRed: true }],
    ["Compte-tours japonais blanc", "tacho", { face: "#f7f7f5", ink: "#111", needle: "#ff6a00", label: "x1000 r/min", a0: 120, a1: 420, numSize: 0.17, capR: 0.13, cap: "#ff6a00", font: "Michroma", redTicks: true }],
    ["Jauge boost (japonaise blanche)", "tacho", { field: "turbo", min: -1, max: 2, step: 0.5, div: 1, redFrom: 1.5, face: "#f7f7f5", ink: "#111", needle: "#ff6a00", label: "BOOST bar", w: 200, h: 200, capR: 0.13, cap: "#ff6a00", font: "Michroma" }],
    ["Jauge boost néon", "tacho", { field: "turbo", min: -1, max: 2, step: 0.5, div: 1, arc: true, face: "#07000f", ink: "#e8e2ff", needle: "#00e5ff", glow: 16, noRed: true, digital: true, decimals: 2, label: "BOOST bar", font: "Audiowide", w: 220, h: 220 }],
    ["Angle de drift (jauge)", "drift", { mode: "gauge" }], ["Angle de drift (chiffre géant)", "drift", { mode: "number", w: 320, h: 200 }],
    ["Angle de drift (barre gauche / droite)", "drift", { mode: "bar", w: 520, h: 120 }], ["Score de drift + combo", "drift", { mode: "score", w: 420, h: 220, bg: "rgba(10,0,20,.85)", border: "#ff2bd6", borderW: 2 }],
    ["Volant / contre-braquage", "steerlock", {}],
    ["Vitesse géante arcade", "bigspeed", { italic: true, glow: 18, color: "#ffffff" }], ["Vitesse néon", "bigspeed", { color: "#00e5ff", glow: 22, font: "Audiowide" }],
    ["Rapport néon", "gearfx", { look: "neon", color: "#ffffff", glow: 18, font: "Audiowide" }],
    ["Pédales néon + frein à main", "pedals3", { glow: 16, items: [["GAZ", "throttle", "#00e5ff"], ["FREIN", "brake", "#ff2bd6"], ["EMB", "clutch", "#b388ff"], ["FàM", "handbrake", "#ffd000"]] }],
    ["G-mètre néon", "gmeter", { color: "#00e5ff", ink: "rgba(255,43,214,.45)", glow: 22 }],
    ["Flash shift néon (bord de l'écran)", "edgeflash", { color: "#ff2bd6" }],
    ["Fond grille néon (synthwave)", "bgfx", { style: "neongrid" }],
  ];
  const OK = C.PLUS_OK || ["CURVES"];          /* categories validees : seules celles-ci apparaissent dans l'editeur */
  if (C.CATALOG && OK.includes("STYLES") && !C.CATALOG.some(x => x[0] === "Style Rallye")) {
    C.CATALOG.unshift(["Style Drift", "💨", DRIFT]); C.CATALOG.unshift(["Style GT3", "🏎", GT3]); C.CATALOG.unshift(["Style Rallye", "🌲", RALLY]);
  }
  C.PLUS = { RALLY, GT3, DRIFT };
  /* =====================================================================================================
     BOUTONS REALISTES (styles en plus du widget "button" : arcade, keypad, inox, verre, panneau, carre lumineux, rotatif)
     ===================================================================================================== */
  const ORIG_BTN = R.button;
  function ledOn(w, d, pressed) { if (pressed) return true; if (!w.ledField) return !!w.ledAlways; const v = val(d, w.ledField); return w.ledOp ? (w.ledOp === ">" ? v > +w.ledV : w.ledOp === "<" ? v < +w.ledV : v == w.ledV) : !!v; }
  function metal(c, cx, cy, r, dark) { const g = c.createConicGradient ? c.createConicGradient(0.6, cx, cy) : null;
    if (g) [["#f4f6f8", 0], ["#8a9099", 0.12], ["#dfe3e8", 0.25], ["#6f757d", 0.4], ["#eef1f4", 0.55], ["#7d838b", 0.7], ["#e4e8ec", 0.85], ["#f4f6f8", 1]].forEach(([k, p]) => g.addColorStop(p, dark ? mix(k, "#000000", 0.45) : k));
    c.beginPath(); c.arc(cx, cy, r, 0, TAU); c.fillStyle = g || "#aab"; c.fill(); }
  const BTN = {
    arcade(c, w, d, t, p) {           /* bouton d'arcade : capuchon translucide eclaire par dessous */
      const cx = w.x + w.w / 2, cy = w.y + w.h / 2, r = Math.min(w.w, w.h) / 2 - 3, col = w.cap || "#ff2a1a", lit = p || ledOn(w, d, p);
      c.beginPath(); c.arc(cx, cy + r * 0.06, r, 0, TAU); c.fillStyle = "#050506"; c.fill();
      c.beginPath(); c.arc(cx, cy, r * 0.97, 0, TAU); const gb = c.createLinearGradient(0, cy - r, 0, cy + r); gb.addColorStop(0, "#3a3d42"); gb.addColorStop(1, "#111214"); c.fillStyle = gb; c.fill();
      const rr = r * (p ? 0.74 : 0.78), oy = p ? r * 0.05 : 0;
      if (lit) { c.shadowColor = col; c.shadowBlur = r * 0.6; }
      c.beginPath(); c.arc(cx, cy + oy, rr, 0, TAU); const g = c.createRadialGradient(cx, cy + oy + rr * 0.25, rr * 0.1, cx, cy + oy, rr);
      g.addColorStop(0, lit ? mix(col, "#ffffff", 0.55) : mix(col, "#000000", 0.25)); g.addColorStop(0.7, lit ? col : mix(col, "#000000", 0.45)); g.addColorStop(1, mix(col, "#000000", lit ? 0.3 : 0.65));
      c.fillStyle = g; c.fill(); c.shadowBlur = 0;
      c.beginPath(); c.ellipse(cx, cy + oy - rr * 0.45, rr * 0.55, rr * 0.22, 0, 0, TAU); c.fillStyle = "rgba(255,255,255,.28)"; c.fill();
      if (w.text) T(c, w.text, cx, cy + oy + rr * 0.1, { font: w.font || "Rajdhani", size: w.size || rr * 0.42, color: "rgba(255,255,255,.92)" });
    },
    keypad(c, w, d, t, p) {           /* touche caoutchouc de clavier motorsport, legende + LED */
      const pad = 4, x = w.x + pad, y = w.y + pad + (p ? 3 : 0), ww = w.w - pad * 2, hh = w.h - pad * 2 - 4, rad = Math.min(ww, hh) * 0.16;
      RR(c, w.x + pad, w.y + pad + 5, ww, hh, rad); c.fillStyle = "#000"; c.fill();
      RR(c, x, y, ww, hh, rad); const g = c.createLinearGradient(0, y, 0, y + hh); g.addColorStop(0, w.bg || "#3a3e44"); g.addColorStop(1, mix(w.bg || "#3a3e44", "#000000", 0.55)); c.fillStyle = g; c.fill();
      RR(c, x + 3, y + 3, ww - 6, hh * 0.45, rad * 0.8); c.fillStyle = "rgba(255,255,255,.06)"; c.fill();
      const lit = ledOn(w, d, p), lc = w.cap || "#21e05d";
      c.beginPath(); c.arc(x + ww - rad * 1.1, y + rad * 1.1, Math.max(3, ww * 0.045), 0, TAU); c.fillStyle = lit ? lc : mix(lc, "#000000", 0.75); if (lit) { c.shadowColor = lc; c.shadowBlur = 12; } c.fill(); c.shadowBlur = 0;
      T(c, w.text || "PIT", x + ww / 2, y + hh * (w.text2 ? 0.42 : 0.52), { font: w.font || "Rajdhani", size: w.size || hh * 0.3, color: w.color || "#f2f4f7" });
      if (w.text2) T(c, w.text2, x + ww / 2, y + hh * 0.72, { font: "Rajdhani", size: hh * 0.16, color: "#9aa3ad" });
    },
    vandal(c, w, d, t, p) {           /* bouton inox anti-vandale, anneau LED */
      const cx = w.x + w.w / 2, cy = w.y + w.h / 2, r = Math.min(w.w, w.h) / 2 - 3, lit = ledOn(w, d, p), lc = w.cap || "#2f9bff";
      metal(c, cx, cy, r); c.beginPath(); c.arc(cx, cy, r * 0.8, 0, TAU); c.fillStyle = "#1a1b1d"; c.fill();
      c.beginPath(); c.arc(cx, cy, r * 0.74, 0, TAU); c.lineWidth = r * 0.07; c.strokeStyle = lit ? lc : mix(lc, "#000000", 0.7); if (lit) { c.shadowColor = lc; c.shadowBlur = r * 0.4; } c.stroke(); c.shadowBlur = 0;
      metal(c, cx, cy + (p ? 2 : 0), r * 0.64, p);
      if (w.icon === "power" || !w.text) { c.save(); c.translate(cx, cy + (p ? 2 : 0)); c.lineWidth = r * 0.07; c.lineCap = "round"; c.strokeStyle = lit ? lc : "#3a3f46"; if (lit) { c.shadowColor = lc; c.shadowBlur = 8; }
        c.beginPath(); c.arc(0, 0, r * 0.28, -PI * 0.3, PI * 1.3); c.stroke(); c.beginPath(); c.moveTo(0, -r * 0.36); c.lineTo(0, -r * 0.08); c.stroke(); c.restore(); c.shadowBlur = 0; }
      else T(c, w.text, cx, cy, { font: w.font || "Rajdhani", size: w.size || r * 0.36, color: lit ? lc : "#2a2e33", glow: lit ? 8 : 0 });
    },
    glass(c, w, d, t, p) {            /* dalle tactile en verre retro-eclairee */
      const lit = ledOn(w, d, p) || w.ledAlways !== false, col = w.cap || "#00d4ff", rad = w.radius ?? 14;
      RR(c, w.x, w.y, w.w, w.h, rad); const g = c.createLinearGradient(w.x, w.y, w.x + w.w, w.y + w.h); g.addColorStop(0, "#1b2027"); g.addColorStop(1, "#06080b"); c.fillStyle = g; c.fill();
      RR(c, w.x + 1, w.y + 1, w.w - 2, w.h - 2, rad); c.lineWidth = 1.5; c.strokeStyle = "rgba(255,255,255,.18)"; c.stroke();
      if (p) { RR(c, w.x, w.y, w.w, w.h, rad); const gr = c.createRadialGradient(w.x + w.w / 2, w.y + w.h / 2, 2, w.x + w.w / 2, w.y + w.h / 2, w.w * 0.7); gr.addColorStop(0, mix(col, "#000000", 0.4)); gr.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = gr; c.fill(); }
      T(c, w.text || "PIT", w.x + w.w / 2, w.y + w.h * (w.text2 ? 0.44 : 0.52), { font: w.font || "Rajdhani", size: w.size || w.h * 0.3, color: lit ? (p ? "#fff" : col) : "#2c3640", glow: lit ? (p ? 22 : 12) : 0, gc: col });
      if (w.text2) T(c, w.text2, w.x + w.w / 2, w.y + w.h * 0.74, { font: "Rajdhani", size: w.h * 0.14, color: "#7f8a96" });
      c.save(); RR(c, w.x, w.y, w.w, w.h, rad); c.clip(); c.beginPath(); c.moveTo(w.x, w.y); c.lineTo(w.x + w.w * 0.55, w.y); c.lineTo(w.x, w.y + w.h * 0.8); c.closePath(); c.fillStyle = "rgba(255,255,255,.05)"; c.fill(); c.restore();
    },
    panel(c, w, d, t, p) {            /* poussoir sur plaque carbone + etiquette gravee */
      box(c, w, "carbon", "#2a2d33", 2);
      const ph = w.h * 0.24, cx = w.x + w.w / 2, cy = w.y + (w.h - ph) / 2 + 2, r = Math.min(w.w, w.h - ph) / 2 - 10, col = w.cap || "#ff2a1a", lit = ledOn(w, d, p);
      metal(c, cx, cy, r, true); c.beginPath(); c.arc(cx, cy, r * 0.84, 0, TAU); c.lineWidth = r * 0.12; c.strokeStyle = lit ? col : mix(col, "#000000", 0.55); if (lit) { c.shadowColor = col; c.shadowBlur = 16; } c.stroke(); c.shadowBlur = 0;
      c.beginPath(); c.arc(cx, cy + (p ? 2 : 0), r * 0.68, 0, TAU); const g = c.createRadialGradient(cx - r * 0.2, cy - r * 0.25, 1, cx, cy, r * 0.7); g.addColorStop(0, "#3d4148"); g.addColorStop(1, "#0b0c0e"); c.fillStyle = g; c.fill();
      RR(c, w.x + 8, w.y + w.h - ph - 6, w.w - 16, ph, 4); const gp = c.createLinearGradient(0, w.y + w.h - ph, 0, w.y + w.h); gp.addColorStop(0, "#d9dde2"); gp.addColorStop(1, "#9aa1a9"); c.fillStyle = gp; c.fill();
      T(c, w.text || "IGNITION", cx, w.y + w.h - ph / 2 - 6, { font: w.font || "Michroma", size: w.size || ph * 0.42, color: "#15171a", bold: false });
    },
    squarelit(c, w, d, t, p) {        /* poussoir carre lumineux type cockpit (2 legendes) */
      const lit = ledOn(w, d, p), col = w.cap || "#ffb000", x = w.x + 4, y = w.y + 4 + (p ? 2 : 0), ww = w.w - 8, hh = w.h - 8;
      RR(c, w.x, w.y, w.w, w.h, 6); c.fillStyle = "#16181b"; c.fill(); RR(c, x, y, ww, hh, 4); c.fillStyle = "#0b0c0e"; c.fill();
      c.fillStyle = "#26292e"; c.fillRect(x + 4, y + hh / 2 - 1, ww - 8, 2);
      T(c, w.text || "PIT", x + ww / 2, y + hh * 0.27, { font: w.font || "Roboto Condensed", size: w.size || hh * 0.24, color: "#e8edf2" });
      const lt = w.text2 || "ON"; RR(c, x + ww * 0.18, y + hh * 0.6, ww * 0.64, hh * 0.28, 3); c.fillStyle = lit ? col : mix(col, "#000000", 0.82); if (lit) { c.shadowColor = col; c.shadowBlur = 16; } c.fill(); c.shadowBlur = 0;
      T(c, lt, x + ww / 2, y + hh * 0.745, { font: "Roboto Condensed", size: hh * 0.18, color: lit ? "#111" : mix(col, "#000000", 0.55) });
    },
    rotary(c, w, d, t, p) {           /* selecteur rotatif 12 positions (pointe sur la valeur du champ) */
      const cx = w.x + w.w / 2, cy = w.y + w.h / 2 + 12, r = Math.min(w.w, w.h - 24) / 2 - 22, n = w.max || 12, v = cl(Math.round(+(val(d, w.field || "tc") ?? 1)), 1, n);
      const A = i => -PI * 0.75 + (i - 1) / (n - 1) * PI * 1.5;
      for (let i = 1; i <= n; i++) { const a = A(i); T(c, i, cx + Math.cos(a - PI / 2) * (r + 12), cy + Math.sin(a - PI / 2) * (r + 12), { font: "Rajdhani", size: r * 0.22, color: i === v ? (w.cap || "#ffd000") : "#8a939e" }); }
      metal(c, cx, cy, r * 0.82, true); c.beginPath(); c.arc(cx, cy, r * 0.66, 0, TAU); const g = c.createRadialGradient(cx - r * 0.2, cy - r * 0.2, 1, cx, cy, r * 0.7); g.addColorStop(0, "#40444b"); g.addColorStop(1, "#0d0e10"); c.fillStyle = g; c.fill();
      for (let k = 0; k < 24; k++) { const a = k / 24 * TAU; c.beginPath(); c.moveTo(cx + Math.cos(a) * r * 0.66, cy + Math.sin(a) * r * 0.66); c.lineTo(cx + Math.cos(a) * r * 0.58, cy + Math.sin(a) * r * 0.58); c.lineWidth = 2; c.strokeStyle = "#1c1e22"; c.stroke(); }
      const a = A(v) - PI / 2; c.beginPath(); c.moveTo(cx + Math.cos(a) * r * 0.15, cy + Math.sin(a) * r * 0.15); c.lineTo(cx + Math.cos(a) * r * 0.6, cy + Math.sin(a) * r * 0.6); c.lineWidth = r * 0.09; c.lineCap = "round"; c.strokeStyle = w.cap || "#ffd000"; c.stroke();
      if (w.text) T(c, w.text, cx, cy + r * 1.08, { font: "Rajdhani", size: r * 0.24, color: "#cfd6de" });
    },
  };
  R.button = (c, w, d, t) => { const f = BTN[w.style]; if (!f) return ORIG_BTN(c, w, d, t);
    const pressed = (w._down) || (w._pressed && t - w._pressed < 0.2); f(c, w, d, t, !!pressed); };

  /* =====================================================================================================
     RAPPORTS REALISTES (afficheurs) : 7 segments LED filtre rouge, LCD transflectif, LCD negatif bleu, VFD, Nixie,
     16 segments, matrice de points, TFT couleur, OLED
     ===================================================================================================== */
  const SEG7 = { "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg", "-": "g", "N": "ceg", "R": "eg", "P": "abefg" };
  function seg7(c, ch, x, y, w, h, col, ghost, glow, slant) {   /* un chiffre 7 segments a bouts biseautes */
    const th = w * 0.17, on = SEG7[ch] || "", g2 = th * 0.12;
    const S = { a: [x + th / 2 + g2, y + th / 2, x + w - th / 2 - g2, y + th / 2], g: [x + th / 2 + g2, y + h / 2, x + w - th / 2 - g2, y + h / 2], d: [x + th / 2 + g2, y + h - th / 2, x + w - th / 2 - g2, y + h - th / 2],
      f: [x + th / 2, y + th / 2 + g2, x + th / 2, y + h / 2 - g2], b: [x + w - th / 2, y + th / 2 + g2, x + w - th / 2, y + h / 2 - g2],
      e: [x + th / 2, y + h / 2 + g2, x + th / 2, y + h - th / 2 - g2], c: [x + w - th / 2, y + h / 2 + g2, x + w - th / 2, y + h - th / 2 - g2] };
    c.save(); if (slant) { c.translate(x + w / 2, y + h / 2); c.transform(1, 0, -slant, 1, 0, 0); c.translate(-x - w / 2, -y - h / 2); }
    for (const k in S) { const [x1, y1, x2, y2] = S[k], lit = on.includes(k), hz = y1 === y2, L = hz ? x2 - x1 : y2 - y1, hw = th / 2;
      c.beginPath(); if (hz) { c.moveTo(x1, y1); c.lineTo(x1 + hw, y1 - hw); c.lineTo(x2 - hw, y1 - hw); c.lineTo(x2, y1); c.lineTo(x2 - hw, y1 + hw); c.lineTo(x1 + hw, y1 + hw); }
      else { c.moveTo(x1, y1); c.lineTo(x1 + hw, y1 + hw); c.lineTo(x1 + hw, y2 - hw); c.lineTo(x1, y2); c.lineTo(x1 - hw, y2 - hw); c.lineTo(x1 - hw, y1 + hw); } c.closePath();
      if (lit) { c.fillStyle = col; c.shadowColor = col; c.shadowBlur = glow || 0; } else { c.fillStyle = ghost; c.shadowBlur = 0; } c.fill(); }
    c.restore(); c.shadowBlur = 0;
  }
  const SEG16 = { "0": "a1 a2 b c d1 d2 e f m n", "1": "b c m", "2": "a1 a2 b g1 g2 e d1 d2", "3": "a1 a2 b c d1 d2 g2", "4": "f g1 g2 b c", "5": "a1 a2 f g1 g2 c d1 d2",
    "6": "a1 a2 f e d1 d2 c g1 g2", "7": "a1 a2 b c", "8": "a1 a2 b c d1 d2 e f g1 g2", "9": "a1 a2 b c d1 d2 f g1 g2", "N": "f e b c j k", "R": "a1 a2 b f e g1 g2 k", "P": "a1 a2 b f e g1 g2", "-": "g1 g2" };
  function seg16(c, ch, x, y, w, h, col, ghost, glow) {       /* afficheur 16 segments */
    const th = w * 0.12, m = x + w / 2, md = y + h / 2, q = th * 0.7, L = {
      a1: [x + q, y, m - q * 0.5, y], a2: [m + q * 0.5, y, x + w - q, y], b: [x + w, y + q, x + w, md - q * 0.5], c: [x + w, md + q * 0.5, x + w, y + h - q],
      d1: [x + q, y + h, m - q * 0.5, y + h], d2: [m + q * 0.5, y + h, x + w - q, y + h], e: [x, md + q * 0.5, x, y + h - q], f: [x, y + q, x, md - q * 0.5],
      g1: [x + q, md, m - q * 0.5, md], g2: [m + q * 0.5, md, x + w - q, md], i: [m, y + q, m, md - q * 0.6], l: [m, md + q * 0.6, m, y + h - q],
      j: [x + q * 1.4, y + q * 1.4, m - q * 0.8, md - q * 0.8], k: [m + q * 0.8, md + q * 0.8, x + w - q * 1.4, y + h - q * 1.4], m: [x + w - q * 1.4, y + q * 1.4, m + q * 0.8, md - q * 0.8], n: [m - q * 0.8, md + q * 0.8, x + q * 1.4, y + h - q * 1.4] };
    const on = new Set((SEG16[ch] || "").split(" ")); c.lineCap = "round"; c.lineWidth = th;
    for (const k in L) { const [x1, y1, x2, y2] = L[k], lit = on.has(k); c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.strokeStyle = lit ? col : ghost;
      c.shadowColor = col; c.shadowBlur = lit ? (glow || 0) : 0; c.stroke(); }
    c.shadowBlur = 0;
  }
  const DOTM = { "1": ["00100", "01100", "10100", "00100", "00100", "00100", "11111"], "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"], "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"], "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"], "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"], "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"], "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"], "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"], "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"] };
  function bezel(c, w, inner) {                                 /* boitier plastique + vitre (rien en mode « chiffre seul ») */
    if (w.bare) return [w.x, w.y, w.w, w.h];
    RR(c, w.x, w.y, w.w, w.h, w.radius ?? 12); const g = c.createLinearGradient(0, w.y, 0, w.y + w.h); g.addColorStop(0, "#2e3136"); g.addColorStop(1, "#0d0e10"); c.fillStyle = g; c.fill();
    const p = Math.min(w.w, w.h) * 0.07; RR(c, w.x + p, w.y + p, w.w - 2 * p, w.h - 2 * p, (w.radius ?? 12) * 0.5); c.fillStyle = inner; c.fill();
    RR(c, w.x + p - 1, w.y + p - 1, w.w - 2 * p + 2, w.h - 2 * p + 2, (w.radius ?? 12) * 0.5); c.lineWidth = 2; c.strokeStyle = "rgba(0,0,0,.8)"; c.stroke();
    return [w.x + p, w.y + p, w.w - 2 * p, w.h - 2 * p];
  }
  function glassOver(c, x, y, ww, hh, k) { if (GB) return; c.save(); RR(c, x, y, ww, hh, 4); c.clip(); const g = c.createLinearGradient(x, y, x + ww * 0.6, y + hh); g.addColorStop(0, `rgba(255,255,255,${0.14 * (k ?? 1)})`); g.addColorStop(0.45, `rgba(255,255,255,${0.03 * (k ?? 1)})`); g.addColorStop(0.46, "rgba(255,255,255,0)"); c.fillStyle = g; c.fillRect(x, y, ww, hh); c.restore(); }
  let GB = false;                                                /* chiffre seul : pas de boitier, de fond, de vitre ni de titre */
  R.gearpro = (c, w, d, t) => { GB = !!w.bare; try { gearpro(c, w, d, t); } finally { GB = false; } };
  function gearpro(c, w, d, t) {
    const ch = gearS(d.gear), f = rpmF(d), shift = f >= (w.shift || 0.965), blink = shift && w.blink !== false && Math.floor(t * 10) % 2, look = w.look || "led";
    const lab = w.label !== false && !GB, gh = col => GB && !w.ghost ? "rgba(0,0,0,0)" : col;
    if (look === "led" || look === "ledgreen" || look === "ledamber" || look === "ledblue") {
      const col = w.color || { led: "#ff2414", ledgreen: "#2bff5a", ledamber: "#ffae00", ledblue: "#2f8bff" }[look];
      const [x, y, ww, hh] = bezel(c, w, mix(col, "#000000", 0.88));
      if (!GB) { c.save(); RR(c, x, y, ww, hh, 4); c.clip(); for (let yy = y; yy < y + hh; yy += 3) { c.fillStyle = "rgba(0,0,0,.18)"; c.fillRect(x, yy, ww, 1); } c.restore(); }
      const dw = Math.min(ww * (GB ? 0.62 : 0.56), hh * (GB ? 0.55 : 0.5)), dh = dw * 1.75; seg7(c, ch, x + (ww - dw) / 2, y + (hh - dh) / 2 - (lab ? hh * 0.04 : 0), dw, dh, blink ? (w.shiftColor || "#2f7bff") : col, gh(mix(col, "#000000", 0.8)), dw * 0.25, w.slant ?? 0.08);
      if (lab) T(c, "GEAR", x + ww / 2, y + hh - hh * 0.07, { font: "Roboto Condensed", size: hh * 0.07, color: mix(col, "#000000", 0.5) });
      glassOver(c, x, y, ww, hh); return; }
    if (look === "lcd" || look === "lcdneg" || look === "lcdamber") {
      const neg = look === "lcdneg", bg = neg ? "#041027" : look === "lcdamber" ? "#d79a22" : "#a9b693", ink = neg ? "#a8e6ff" : "#141a10";
      const [x, y, ww, hh] = bezel(c, w, bg);
      if (!neg && !GB) { const g = c.createLinearGradient(0, y, 0, y + hh); g.addColorStop(0, "rgba(255,255,255,.22)"); g.addColorStop(1, "rgba(0,0,0,.12)"); c.fillStyle = g; c.fillRect(x, y, ww, hh); }
      else if (!GB) { const g = c.createRadialGradient(x + ww / 2, y + hh / 2, 5, x + ww / 2, y + hh / 2, ww * 0.7); g.addColorStop(0, "rgba(40,120,255,.35)"); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.fillRect(x, y, ww, hh); }
      const dw = Math.min(ww * 0.55, hh * 0.5), dh = dw * 1.75, dx = x + (ww - dw) / 2, dy = y + (hh - dh) / 2;
      if (!neg && !GB) seg7(c, ch, dx + dw * 0.05, dy + dw * 0.06, dw, dh, "rgba(0,0,0,.18)", "rgba(0,0,0,0)", 0, 0.06);       /* ombre portee du LCD */
      seg7(c, ch, dx, dy, dw, dh, blink ? (neg ? "#ff5a5a" : "#7a0d0d") : (w.color || (GB && !neg ? "#e8edf2" : ink)), gh(neg ? "rgba(120,180,255,.06)" : "rgba(0,0,0,.045)"), neg ? 10 : 0, 0.06);
      if (lab) T(c, "GEAR", x + ww - 8, y + 12, { font: "Roboto Condensed", size: hh * 0.08, color: neg ? "#4d7fb8" : "#3d4634", align: "right" });
      glassOver(c, x, y, ww, hh, 0.6); return; }
    if (look === "vfd") {
      const col = w.color || "#5dffd8", [x, y, ww, hh] = bezel(c, w, "#06100f");
      const dw = Math.min(ww * 0.55, hh * 0.5), dh = dw * 1.75; seg7(c, ch, x + (ww - dw) / 2, y + (hh - dh) / 2, dw, dh, blink ? "#ff4d6d" : col, gh("rgba(93,255,216,.07)"), dw * 0.35, 0.05);
      if (GB) return; c.save(); RR(c, x, y, ww, hh, 4); c.clip(); c.strokeStyle = "rgba(0,0,0,.35)"; c.lineWidth = 1;
      for (let xx = x; xx < x + ww; xx += 5) { c.beginPath(); c.moveTo(xx, y); c.lineTo(xx, y + hh); c.stroke(); } for (let yy = y; yy < y + hh; yy += 5) { c.beginPath(); c.moveTo(x, yy); c.lineTo(x + ww, yy); c.stroke(); } c.restore();
      c.fillStyle = "rgba(30,60,55,.9)"; for (let k = 0; k < 3; k++) c.fillRect(x + 6, y + hh * (0.25 + k * 0.25), ww - 12, 1.5);         /* filaments */
      glassOver(c, x, y, ww, hh, 0.7); return; }
    if (look === "nixie" && GB) { const col = blink ? "#ff9a3c" : (w.color || "#ff7a1a"), fs = w.h * 0.8; c.globalCompositeOperation = "lighter";
      T(c, ch, w.x + w.w / 2, w.y + w.h / 2, { font: "Roboto Condensed", size: fs, color: "#ffd2a0", bold: false, glow: 28, gc: col }); T(c, ch, w.x + w.w / 2, w.y + w.h / 2, { font: "Roboto Condensed", size: fs, color: col, bold: false, glow: 12 });
      c.globalCompositeOperation = "source-over"; return; }
    if (look === "nixie") {
      const cx = w.x + w.w / 2, top = w.y + 6, hh = w.h - 12, ww = Math.min(w.w - 12, hh * 0.62);
      c.save(); const tx = cx - ww / 2; c.beginPath(); c.moveTo(tx, top + ww / 2); c.arc(cx, top + ww / 2, ww / 2, PI, 0); c.lineTo(tx + ww, top + hh - 14); c.lineTo(tx, top + hh - 14); c.closePath();
      const g = c.createLinearGradient(tx, 0, tx + ww, 0); g.addColorStop(0, "rgba(255,255,255,.14)"); g.addColorStop(0.2, "rgba(40,20,10,.55)"); g.addColorStop(0.8, "rgba(40,20,10,.55)"); g.addColorStop(1, "rgba(255,255,255,.12)"); c.fillStyle = g; c.fill();
      c.lineWidth = 2; c.strokeStyle = "rgba(255,255,255,.25)"; c.stroke(); c.clip();
      const fs = hh * 0.62, gx = cx, gy = top + hh * 0.48;
      ["8", "0", "3", "6", "9", "2"].forEach(s => T(c, s, gx, gy, { font: "Roboto Condensed", size: fs, color: "rgba(120,90,60,.13)", bold: false }));
      const col = blink ? "#ff9a3c" : (w.color || "#ff7a1a"); c.globalCompositeOperation = "lighter";
      T(c, ch, gx, gy, { font: "Roboto Condensed", size: fs, color: "#ffd2a0", bold: false, glow: 28, gc: col }); T(c, ch, gx, gy, { font: "Roboto Condensed", size: fs, color: col, bold: false, glow: 12 });
      c.globalCompositeOperation = "source-over"; c.strokeStyle = "rgba(160,140,120,.25)"; c.lineWidth = 1;
      for (let k = -8; k < 8; k++) { c.beginPath(); c.moveTo(cx + k * 8, top); c.lineTo(cx + k * 8 + hh * 0.3, top + hh); c.stroke(); c.beginPath(); c.moveTo(cx + k * 8, top); c.lineTo(cx + k * 8 - hh * 0.3, top + hh); c.stroke(); }
      c.restore(); RR(c, cx - ww / 2 - 6, w.y + w.h - 22, ww + 12, 18, 4); const gb = c.createLinearGradient(0, w.y + w.h - 22, 0, w.y + w.h); gb.addColorStop(0, "#3a3127"); gb.addColorStop(1, "#14110d"); c.fillStyle = gb; c.fill(); return; }
    if (look === "seg16") {
      const col = w.color || "#ff2a1a", [x, y, ww, hh] = bezel(c, w, "#120303");
      const dw = Math.min(ww * 0.5, hh * 0.45), dh = dw * 1.8; seg16(c, ch, x + (ww - dw) / 2, y + (hh - dh) / 2, dw, dh, blink ? "#2f7bff" : col, gh("rgba(255,40,26,.08)"), dw * 0.25);
      glassOver(c, x, y, ww, hh); return; }
    if (look === "matrix") {
      const col = w.color || "#ffb000", [x, y, ww, hh] = bezel(c, w, "#0d0a04"), M = DOTM[ch] || DOTM["-"];
      const cs = Math.min(ww / 6.2, hh / 8.4), ox = x + (ww - cs * 5) / 2, oy = y + (hh - cs * 7) / 2;
      for (let yy = 0; yy < 7; yy++) for (let xx = 0; xx < 5; xx++) { const lit = M[yy][xx] === "1"; c.beginPath(); c.rect(ox + cs * xx + cs * 0.1, oy + cs * yy + cs * 0.1, cs * 0.8, cs * 0.8);
        c.fillStyle = lit ? (blink ? "#2f7bff" : col) : gh("rgba(255,176,0,.06)"); if (lit) { c.shadowColor = c.fillStyle; c.shadowBlur = cs * 0.7; } else c.shadowBlur = 0; c.fill(); }
      c.shadowBlur = 0; glassOver(c, x, y, ww, hh); return; }
    if (look === "tft" || look === "oled") {
      const oled = look === "oled", [x, y, ww, hh] = bezel(c, w, oled ? "#000" : "#0a0e14");
      const col = blink ? (w.shiftColor || "#2f7bff") : ch === "N" ? "#21e05d" : ch === "R" ? "#ff3b30" : (w.color || "#ffffff");
      if (!oled && !GB) { const g = c.createRadialGradient(x + ww / 2, y + hh * 0.4, 5, x + ww / 2, y + hh / 2, ww * 0.8); g.addColorStop(0, "rgba(40,60,90,.5)"); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.fillRect(x, y, ww, hh); }
      if (lab && !oled) { c.fillStyle = shift ? (w.shiftColor || "#2f7bff") : f > 0.85 ? "#ffd000" : "#21e05d"; c.fillRect(x, y, ww * cl(f, 0, 1), hh * 0.05); }
      T(c, ch, x + ww / 2, y + hh * (GB ? 0.52 : 0.55), { font: w.font || "Roboto Condensed", size: hh * (GB ? 0.9 : 0.78), color: col, glow: oled || GB ? 0 : 6, italic: w.italic });
      if (GB) return;
      if (lab) T(c, oled ? "GEAR" : Math.round(d.speed || 0) + " km/h", x + ww / 2, y + hh - hh * 0.07, { font: "Roboto Condensed", size: hh * 0.08, color: oled ? "#666" : "#9aa3ad", bold: false });
      c.save(); RR(c, x, y, ww, hh, 4); c.clip(); c.globalAlpha = oled ? 0.12 : 0.18;                 /* trame de pixels RVB */
      for (let xx = x; xx < x + ww; xx += 3) { c.fillStyle = ["#ff0000", "#00ff00", "#0000ff"][((xx - x) / 3 | 0) % 3]; c.fillRect(xx, y, 1, hh); }
      c.globalAlpha = 0.25; c.fillStyle = "#000"; for (let yy = y; yy < y + hh; yy += 3) c.fillRect(x, yy, ww, 1); c.restore();
      glassOver(c, x, y, ww, hh, 0.8); return; }
  }

  /* =====================================================================================================
     COURBE DE REGIME MODULABLE : forme (arc, crosse, coude, S, droite, vague), courbure, epaisseur debut/fin,
     segments ou continu, 2 a 5 couleurs (fondu ou zones), fond, lueur, flash au passage, graduations
     ===================================================================================================== */
  function colorAt(w, k) {
    if (w.useGrad === false) return w.color || "#ffffff";                        /* une seule couleur active */
    if (Array.isArray(w.grad) && w.grad.length) {                               /* degrade libre : [[position 0..1, couleur], ...] */
      const g = w.grad.slice().sort((a, b) => a[0] - b[0]);
      if (w.blend === "zones") { let col = g[0][1]; g.forEach(([p, cc]) => { if (k >= p - 1e-6) col = cc; }); return col; }
      if (k <= g[0][0]) return g[0][1];
      for (let i = 0; i < g.length - 1; i++) if (k <= g[i + 1][0]) return mix(g[i][1], g[i + 1][1], (k - g[i][0]) / Math.max(1e-6, g[i + 1][0] - g[i][0]));
      return g[g.length - 1][1];
    }
    const cs = [w.c1 || "#21e05d", w.c2 || "#ffd000", w.c3 || "#ff1a0d", w.c4, w.c5].filter(Boolean), n = cs.length;
    const ps = cs.map((_, i) => i === 0 ? 0 : i === n - 1 ? 1 : (+w["p" + (i + 1)] || i / (n - 1)));
    if (w.blend === "zones") { let col = cs[0]; ps.forEach((p, i) => { if (k >= p - 1e-6 && i < n - 1 && i > 0) col = cs[i]; }); return k >= (+w.pLast || 0.92) ? cs[n - 1] : col; }
    for (let i = 0; i < n - 1; i++) if (k <= ps[i + 1]) return mix(cs[i], cs[i + 1], (k - ps[i]) / Math.max(1e-6, ps[i + 1] - ps[i]));
    return cs[n - 1];
  }
  function curvePt(w, k) {                         /* point de la courbe (k = 0..1) dans la case de l'element */
    const m = w.margin ?? 0.08, x0 = w.x + w.w * m, x1 = w.x + w.w * (1 - m), y0 = w.y + w.h * m, y1 = w.y + w.h * (1 - m), W = x1 - x0, Hh = y1 - y0, b = w.bend ?? 0.6;
    let x, y; const sh = w.shape || "hook";
    if (sh === "arc") { const a0 = (w.a0 ?? 200) * PI / 180, a1 = (w.a1 ?? 340) * PI / 180, a = a0 + (a1 - a0) * k, cx = w.x + w.w / 2, cy = w.y + w.h * (w.cy ?? 0.95), r = Math.min(W / 2 / Math.max(0.3, Math.abs(Math.cos(a0))), (cy - y0)) * (w.rk ?? 1);
      return [cx + Math.cos(a) * r, cy + Math.sin(a) * r]; }
    if (sh === "line") { x = x0 + W * k; y = y0 + Hh * (1 - (w.rise ?? 0)) * 0.5 + Hh * 0.5 - Hh * (w.rise ?? 0) * k; return [x, w.rise ? y1 - Hh * w.rise * k : (y0 + y1) / 2]; }
    if (sh === "bend") { x = x0 + W * k; y = y1 - Hh * Math.pow(k, 1 + b * 3); return [x, y]; }                   /* coude : plat puis monte */
    if (sh === "s") { x = x0 + W * k; const s = k * k * (3 - 2 * k); y = y1 - Hh * (s * (1 - b) + Math.pow(s, 1 + b) * b); return [x, y]; }
    if (sh === "wave") { x = x0 + W * k; y = (y0 + y1) / 2 - Math.sin(k * PI * (w.waves || 1.5)) * Hh * 0.45 * b; return [x, y]; }
    const e = 1 + b * 1.5, q = k * PI / 2;                                                                            /* crosse : monte fort puis s'aplatit */
    x = x0 + W * (1 - Math.pow(Math.cos(q), 2 / e)); y = y1 - Hh * Math.pow(Math.sin(q), 2 / e);
    return [x, y];
  }
  /* forme libre : 2 courbes de Bezier (bord exterieur w.pts, bord interieur w.pin), 4 points chacune, en 0..1 de la case */
  const bez = (p, k) => { const u = 1 - k; return [u * u * u * p[0] + 3 * u * u * k * p[2] + 3 * u * k * k * p[4] + k * k * k * p[6], u * u * u * p[1] + 3 * u * u * k * p[3] + 3 * u * k * k * p[5] + k * k * k * p[7]]; };
  function fitBez(P0, Q1, Q2, P3) {               /* cubique qui passe par 4 points (k = 0, 1/3, 2/3, 1) */
    const c1 = [(-5 * P0[0] + 18 * Q1[0] - 9 * Q2[0] + 2 * P3[0]) / 6, (-5 * P0[1] + 18 * Q1[1] - 9 * Q2[1] + 2 * P3[1]) / 6];
    const c2 = [(2 * P0[0] - 9 * Q1[0] + 18 * Q2[0] - 5 * P3[0]) / 6, (2 * P0[1] - 9 * Q1[1] + 18 * Q2[1] - 5 * P3[1]) / 6];
    return [P0[0], P0[1], c1[0], c1[1], c2[0], c2[1], P3[0], P3[1]].map(v => Math.round(v * 1000) / 1000);
  }
  /* passe une forme toute faite en forme libre (poignees), sans changer son dessin */
  C.rpmToCustom = w => {
    if (w.shape === "custom" && Array.isArray(w.pts) && Array.isArray(w.pin)) return;
    const th0 = (w.thick0 ?? 0.06) * w.h, th1 = (w.thick1 ?? 0.16) * w.h, side = w.side === "out" ? -1 : w.side === "center" ? 0 : 1;
    const P = k => curvePt(w, w.reverse ? 1 - k : k), nrm = k => { const a = P(Math.max(0, k - 0.002)), b = P(Math.min(1, k + 0.002)), dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1; return [-dy / L, dx / L]; };
    const edge = (k, s2) => { const p = P(k), n = nrm(k), th = th0 + (th1 - th0) * k, o = side === 0 ? (s2 ? 0.5 : -0.5) * th : (s2 ? side * th : 0); return [(p[0] + n[0] * o - w.x) / w.w, (p[1] + n[1] * o - w.y) / w.h]; };
    w.pts = fitBez(edge(0, 0), edge(1 / 3, 0), edge(2 / 3, 0), edge(1, 0)); w.pin = fitBez(edge(0, 1), edge(1 / 3, 1), edge(2 / 3, 1), edge(1, 1)); w.shape = "custom";
  };
  C.rpmHandles = w => {                            /* poignees a afficher dans l'editeur : [x, y, "o"|"i", n] en coordonnees du dash */
    const W2 = w.shape === "custom" && w.pts ? w : (() => { const q = JSON.parse(JSON.stringify(w)); C.rpmToCustom(q); return q; })();
    const out = []; for (let i = 0; i < 4; i++) { out.push([w.x + W2.pts[i * 2] * w.w, w.y + W2.pts[i * 2 + 1] * w.h, "o", i]); out.push([w.x + W2.pin[i * 2] * w.w, w.y + W2.pin[i * 2 + 1] * w.h, "i", i]); }
    return out;
  };
  function rpmCustom(c, w, d, t) {
    const maxR = d.maxRpm || +w.max || 9000, f = cl((d.rpm || 0) / maxR, 0, 1), sh = w.shift ?? 0.965, flash = f >= sh && w.flash !== false && Math.floor(t * 10) % 2;
    const O = k => { const p = bez(w.pts, k); return [w.x + p[0] * w.w, w.y + p[1] * w.h]; }, I = k => { const p = bez(w.pin, k); return [w.x + p[0] * w.w, w.y + p[1] * w.h]; };
    const N = w.segments || 0, gap = w.gap ?? 0.3, steps = N || 160;
    for (let i = 0; i < steps; i++) { const k0 = i / steps, k1 = (i + 1) / steps, kk1 = N ? k0 + (k1 - k0) * (1 - gap) : Math.min(1, k1 + 0.002), km = (k0 + k1) / 2;
      const a = O(k0), b = O(kk1), c2 = I(kk1), e = I(k0); c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.lineTo(c2[0], c2[1]); c.lineTo(e[0], e[1]); c.closePath();
      const lit = km <= f || (N && k0 < f);
      if (!lit) { c.fillStyle = w.track || "rgba(255,255,255,.07)"; c.shadowBlur = 0; } else { c.fillStyle = flash ? (w.flashColor || "#2f7bff") : colorAt(w, km); if (w.glow) { c.shadowColor = c.fillStyle; c.shadowBlur = w.glow; } }
      c.fill(); }
    c.shadowBlur = 0;
    if (w.line !== false) { c.beginPath(); for (let i = 0; i <= 80; i++) { const p = I(i / 80); i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1]); } c.lineWidth = w.lineW || 4; c.strokeStyle = w.lineColor || "#000000"; c.stroke(); }
    const step = w.step || 1000;
    for (let r = 0; r <= maxR + 1; r += step) { const k = r / maxR, p = I(k), q = O(k), dx = p[0] - q[0], dy = p[1] - q[1], L = Math.hypot(dx, dy) || 1, nx = dx / L, ny = dy / L, red = k >= (w.redFrom || 0.9);
      if (w.tri !== false) { const s2 = w.h * 0.022, dir = w.triAbove ? -1 : 1, bx = p[0] + nx * dir * 2, by = p[1] + ny * dir * 2, tx = -ny, ty = nx;
        c.beginPath(); c.moveTo(bx, by); c.lineTo(bx + nx * dir * s2 * 1.6 + tx * s2, by + ny * dir * s2 * 1.6 + ty * s2); c.lineTo(bx + nx * dir * s2 * 1.6 - tx * s2, by + ny * dir * s2 * 1.6 - ty * s2); c.closePath();
        c.fillStyle = red ? (w.redColor || "#ff1a0d") : (w.triColor || "#8a939e"); c.fill(); }
      if (w.numbers !== false) { const o = (w.numOff ?? 0.07) * w.h; T(c, Math.round(r / 1000), p[0] + nx * o, p[1] + ny * o, { font: w.font || "Rajdhani", size: (w.numSize || 0.09) * w.h, color: red ? (w.redColor || "#ff1a0d") : (w.ink || "#ffffff"), italic: w.italic }); } }
    if (w.showGear) T(c, gearS(d.gear), w.x + w.w * (w.gearX ?? 0.72), w.y + w.h * (w.gearY ?? 0.66), { font: w.gfont || "Roboto Condensed", size: w.h * (w.gearSize || 0.42), color: flash ? (w.flashColor || "#2f7bff") : (w.gearColor || "#ffffff"), italic: w.italic });
    if (w.showRpm) T(c, Math.round(d.rpm || 0), w.x + w.w * (w.rpmX ?? (w.gearX ?? 0.72)), w.y + w.h * (w.rpmY ?? 0.92), { font: w.rfont || "Roboto Mono", size: w.h * 0.11, color: w.ink || "#cfd6de" });
    if (w.showSpeed) T(c, Math.round(d.speed || 0), w.x + w.w * (w.spX ?? 0.3), w.y + w.h * (w.spY ?? 0.6), { font: w.gfont || "Roboto Condensed", size: w.h * 0.2, color: "#fff", italic: w.italic });
  }
  R.rpmflex = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    if (w.shape === "custom" && Array.isArray(w.pts) && Array.isArray(w.pin)) return rpmCustom(c, w, d, t);

    const maxR = w.maxField === "" ? (+w.max || 9000) : (d.maxRpm || +w.max || 9000), f = cl((d.rpm || 0) / maxR, 0, 1), sh = w.shift ?? 0.965, flash = f >= sh && w.flash !== false && Math.floor(t * 10) % 2;
    const N = w.segments || 0, gap = w.gap ?? 0.3, steps = N || 160, th0 = (w.thick0 ?? 0.06) * w.h, th1 = (w.thick1 ?? 0.16) * w.h;
    const P = k => curvePt(w, w.reverse ? 1 - k : k), nrm = k => { const a = P(Math.max(0, k - 0.002)), b = P(Math.min(1, k + 0.002)), dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1; return [-dy / L, dx / L]; };
    const side = w.side === "out" ? -1 : w.side === "center" ? 0 : 1;   /* epaisseur vers l'interieur / centree / exterieur */
    const quad = (k0, k1) => { const a = P(k0), b = P(k1), na = nrm(k0), nb = nrm(k1), ta = th0 + (th1 - th0) * k0, tb = th0 + (th1 - th0) * k1;
      const off = (p, n, th, s) => [p[0] + n[0] * th * s, p[1] + n[1] * th * s], lo = side === 0 ? -0.5 : 0, hi = side === 0 ? 0.5 : side;
      const A = off(a, na, ta, lo * (side < 0 ? -1 : 1)), B = off(b, nb, tb, lo * (side < 0 ? -1 : 1)), C2 = off(b, nb, tb, hi), D = off(a, na, ta, hi);
      c.beginPath(); c.moveTo(A[0], A[1]); c.lineTo(B[0], B[1]); c.lineTo(C2[0], C2[1]); c.lineTo(D[0], D[1]); c.closePath(); };
    for (let i = 0; i < steps; i++) {
      const k0 = i / steps, k1 = (i + 1) / steps, kk1 = N ? k0 + (k1 - k0) * (1 - gap) : k1 + 0.002, km = (k0 + k1) / 2;
      quad(k0, kk1); const lit = km <= f || (N && k0 < f);
      if (!lit) { c.fillStyle = w.track || "rgba(255,255,255,.07)"; c.shadowBlur = 0; }
      else { c.fillStyle = flash ? (w.flashColor || "#2f7bff") : colorAt(w, km); if (w.glow) { c.shadowColor = c.fillStyle; c.shadowBlur = w.glow; } }
      c.fill();
    }
    c.shadowBlur = 0;
    if (w.redline !== false) { const k = Math.min(1, (w.redFrom || 0.9)); for (let i = 0; i < 40; i++) { const a = k + (1 - k) * i / 40, b = k + (1 - k) * (i + 1) / 40, p1 = P(a), p2 = P(b), n = nrm(a), o = (side === 1 ? -1 : 1) * 5 - (side === 0 ? (th0 + (th1 - th0) * a) / 2 + 2 : 0);
      c.beginPath(); c.moveTo(p1[0] + n[0] * o, p1[1] + n[1] * o); c.lineTo(p2[0] + n[0] * o, p2[1] + n[1] * o); c.lineWidth = 3; c.strokeStyle = w.redColor || "#ff1a0d"; c.stroke(); } }
    if (w.numbers !== false) for (let r = 0; r <= maxR + 1; r += (w.step || 1000)) { const k = r / maxR, p = P(k), n = nrm(k), th = th0 + (th1 - th0) * k, o = side === 1 ? -(w.numOff ?? 16) : th + (w.numOff ?? 16);
      T(c, Math.round(r / 1000), p[0] + n[0] * o, p[1] + n[1] * o, { font: w.font || "Rajdhani", size: (w.numSize || 0.09) * w.h, color: k >= (w.redFrom || 0.9) ? (w.redColor || "#ff1a0d") : (w.ink || "#cfd6de"), italic: w.italic }); }
    if (w.showGear) T(c, gearS(d.gear), w.x + w.w * (w.gearX ?? 0.72), w.y + w.h * (w.gearY ?? 0.66), { font: w.gfont || "Roboto Condensed", size: w.h * (w.gearSize || 0.42), color: flash ? (w.flashColor || "#2f7bff") : (w.gearColor || "#ffffff"), italic: w.italic });
    if (w.showRpm) T(c, Math.round(d.rpm || 0), w.x + w.w * (w.rpmX ?? (w.gearX ?? 0.72)), w.y + w.h * (w.rpmY ?? 0.92), { font: w.rfont || "Roboto Mono", size: w.h * 0.11, color: w.ink || "#cfd6de" });
    if (w.showSpeed) T(c, Math.round(d.speed || 0), w.x + w.w * (w.spX ?? 0.3), w.y + w.h * (w.spY ?? 0.6), { font: w.gfont || "Roboto Condensed", size: w.h * 0.2, color: "#fff", italic: w.italic });
  };

  Object.assign(C.DEFAULTS, { gearpro: { w: 200, h: 260, look: "led" },
    rpmflex: { w: 760, h: 380, shape: "hook", bend: 0.6, useGrad: true, color: "#ffffff", blend: "fondu", segments: 0, gap: 0.3, thick0: 0.06, thick1: 0.16, side: "in",
      track: "#262a30", glow: 0, flashColor: "#2f7bff", shift: 0.965, redFrom: 0.9, redColor: "#ff1a0d", numbers: true, font: "Rajdhani", numSize: 0.09, ink: "#cfd6de",
      tri: true, triAbove: false, line: true, lineColor: "#000000", showGear: false, showRpm: false, showSpeed: false, italic: false, reverse: false } });
  /* reglages de l'editeur : noms en francais + listes de choix */
  C.PLUS_LAB = { shape: "Forme de la courbe", bend: "Courbure", useGrad: "Utiliser un dégradé de couleurs", blend: "Dégradé : fondu ou zones", segments: "Segments (0 = continu)", gap: "Espace entre segments",
    thick0: "Épaisseur au début", thick1: "Épaisseur à la fin", side: "Épaisseur vers", track: "Couleur éteinte", flashColor: "Couleur du flash", shift: "Flash à (part du régime max)", redFrom: "Zone rouge à",
    redColor: "Couleur zone rouge", numbers: "Chiffres", numSize: "Taille des chiffres", ink: "Couleur du texte", tri: "Triangles repères", triAbove: "Triangles au-dessus de la ligne", line: "Trait du bord",
    lineColor: "Couleur du trait", showGear: "Afficher le rapport", showRpm: "Afficher le régime", showSpeed: "Afficher la vitesse", italic: "Italique", reverse: "Sens inversé (droite → gauche)", a0: "Angle de départ", a1: "Angle de fin",
    bare: "Chiffre seul (sans boîtier)", ghost: "Segments éteints visibles", blink: "Clignote au passage", gearColor: "Couleur du rapport" };
  C.PLUS_OPTS = { shape: [["custom", "Libre (poignées)"], ["hook", "Crosse"], ["bend", "Coude"], ["s", "S"], ["arc", "Arc"], ["line", "Droite"], ["wave", "Vague"]],
    blend: [["fondu", "Fondu"], ["zones", "Zones nettes"]], side: [["in", "L'intérieur"], ["center", "Centrée"], ["out", "L'extérieur"]] };

  const BTNS = [
    ["Bouton arcade rouge", "button", { style: "arcade", cap: "#ff2a1a", text: "", w: 140, h: 140 }], ["Bouton arcade bleu (allumé)", "button", { style: "arcade", cap: "#1f7bff", text: "", w: 140, h: 140, ledAlways: true }],
    ["Bouton arcade vert « PIT »", "button", { style: "arcade", cap: "#18c43e", text: "PIT", w: 140, h: 140, ledAlways: true }], ["Bouton arcade jaune", "button", { style: "arcade", cap: "#ffc800", text: "", w: 140, h: 140 }],
    ["Touche clavier motorsport (LED verte)", "button", { style: "keypad", text: "PIT", text2: "LIMITER", w: 150, h: 120, ledAlways: true }], ["Touche clavier (LED rouge)", "button", { style: "keypad", text: "IGN", cap: "#ff2a1a", w: 150, h: 120 }],
    ["Touche clavier rouge", "button", { style: "keypad", text: "START", bg: "#a3141a", cap: "#ffd000", w: 150, h: 120, ledAlways: true }], ["Touche clavier bleue", "button", { style: "keypad", text: "WIPER", bg: "#16408f", w: 150, h: 120 }],
    ["Bouton inox anti-vandale (power)", "button", { style: "vandal", cap: "#2f9bff", icon: "power", w: 140, h: 140, ledAlways: true }], ["Bouton inox anneau rouge", "button", { style: "vandal", cap: "#ff2a1a", text: "ENG", w: 140, h: 140, ledAlways: true }],
    ["Dalle tactile verre (cyan)", "button", { style: "glass", text: "PIT", text2: "LIMITER", w: 170, h: 120 }], ["Dalle tactile verre (orange)", "button", { style: "glass", cap: "#ff8a00", text: "LIGHTS", w: 170, h: 120 }],
    ["Poussoir sur plaque carbone", "button", { style: "panel", cap: "#ff2a1a", text: "IGNITION", w: 160, h: 200, ledAlways: true }], ["Poussoir sur plaque (vert)", "button", { style: "panel", cap: "#21e05d", text: "PIT LIM", w: 160, h: 200 }],
    ["Poussoir cockpit lumineux (ambre)", "button", { style: "squarelit", text: "PIT", text2: "ON", cap: "#ffb000", w: 130, h: 130, ledAlways: true }], ["Poussoir cockpit (vert, éteint)", "button", { style: "squarelit", text: "DRS", text2: "OPEN", cap: "#21e05d", w: 130, h: 130 }],
    ["Sélecteur rotatif 12 positions (TC)", "button", { style: "rotary", field: "tc", text: "TC", max: 12, w: 200, h: 210 }], ["Sélecteur rotatif MAP (8)", "button", { style: "rotary", field: "map", text: "MAP", max: 8, cap: "#ff2a1a", w: 200, h: 210 }],
  ];
  const GEARS = [
    ["Rapport 7 segments LED rouge (filtre)", "gearpro", { look: "led" }], ["Rapport 7 segments LED verte", "gearpro", { look: "ledgreen" }], ["Rapport 7 segments LED ambre", "gearpro", { look: "ledamber" }],
    ["Rapport LCD transflectif (ancien)", "gearpro", { look: "lcd" }], ["Rapport LCD négatif bleu", "gearpro", { look: "lcdneg" }], ["Rapport LCD ambre rétroéclairé", "gearpro", { look: "lcdamber" }],
    ["Rapport VFD (phosphore turquoise)", "gearpro", { look: "vfd" }], ["Rapport tube Nixie", "gearpro", { look: "nixie", w: 170, h: 280 }], ["Rapport 16 segments", "gearpro", { look: "seg16" }],
    ["Rapport matrice de points ambre", "gearpro", { look: "matrix" }], ["Rapport écran TFT (régime + vitesse)", "gearpro", { look: "tft" }], ["Rapport écran OLED", "gearpro", { look: "oled" }],
  ];
  const CURVES = [
    ["Courbe crosse vert → rouge (continue)", "rpmflex", { shape: "hook" }],
    ["Courbe crosse segmentée + rapport", "rpmflex", { shape: "hook", segments: 34, gap: 0.3, showGear: true }],
    ["Courbe coude (plat puis monte)", "rpmflex", { shape: "bend", bend: 0.7, c1: "#ffffff", c2: "#ffb347", c3: "#ff5a00", segments: 50, gap: 0.25, showGear: true, gearX: 0.3, gearY: 0.45 }],
    ["Arc 180° bleu → violet → rose", "rpmflex", { shape: "arc", a0: 180, a1: 360, cy: 0.9, c1: "#00e5ff", c2: "#7c4dff", c3: "#ff2bd6", side: "center", thick0: 0.09, thick1: 0.09, glow: 14, showGear: true, gearX: 0.5, gearY: 0.7 }],
    ["Arc 240° en zones (vert / jaune / rouge)", "rpmflex", { shape: "arc", a0: 150, a1: 390, cy: 0.55, rk: 0.9, blend: "zones", p2: 0.7, p3: 0.9, pLast: 0.9, segments: 40, gap: 0.35, thick0: 0.07, thick1: 0.12, showGear: true, gearX: 0.5, gearY: 0.55 }],
    ["Barre droite qui s'épaissit", "rpmflex", { shape: "line", thick0: 0.05, thick1: 0.35, h: 200, c1: "#21e05d", c2: "#ffd000", c3: "#ff1a0d", side: "center", numbers: false }],
    ["Barre droite segmentée F1 (4 couleurs)", "rpmflex", { shape: "line", segments: 24, gap: 0.2, thick0: 0.3, thick1: 0.3, h: 160, c1: "#21e05d", c2: "#ff1a0d", c3: "#c000ff", c4: "#2f7bff", blend: "zones", p2: 0.45, p3: 0.75, pLast: 0.95, side: "center", numbers: false }],
    ["Courbe en S blanche", "rpmflex", { shape: "s", bend: 0.4, c1: "#d9dde2", c2: "#ffffff", c3: "#ff3b30", thick0: 0.03, thick1: 0.1, glow: 8, showSpeed: true, spX: 0.25, spY: 0.35 }],
    ["Vague néon (drift)", "rpmflex", { shape: "wave", bend: 0.8, waves: 1.2, c1: "#00e5ff", c2: "#ff2bd6", thick0: 0.05, thick1: 0.12, glow: 20, side: "center", numbers: false, showGear: true, gearX: 0.85, gearY: 0.3 }],
    ["Crosse italique jaune → orange (style japonais)", "rpmflex", { shape: "hook", c1: "#fff200", c2: "#ffa000", c3: "#ff4a00", segments: 60, gap: 0.35, italic: true, showGear: true, showRpm: true }],
    ["Crosse inversée (droite → gauche)", "rpmflex", { shape: "hook", reverse: true, c1: "#2f7bff", c2: "#00e5ff", c3: "#ffffff", segments: 30, gap: 0.3 }],
    ["Arc fin 270° (compte-tours sans aiguille)", "rpmflex", { shape: "arc", a0: 135, a1: 405, cy: 0.52, rk: 0.85, thick0: 0.03, thick1: 0.06, side: "center", c1: "#ffffff", c2: "#ffffff", c3: "#ff1a0d", showGear: true, gearX: 0.5, gearY: 0.5, showSpeed: true, spX: 0.5, spY: 0.76 }],
  ];
  if (C.CATALOG && !C.CATALOG.some(x => x[0] === "Courbes de régime")) {
    const add = [OK.includes("BTNS") && ["Boutons réalistes", "🔘", BTNS], OK.includes("GEARS") && ["Rapports réalistes", "🔢", GEARS], OK.includes("CURVES") && ["Courbes de régime", "〰", CURVES]].filter(Boolean);
    C.CATALOG.splice(3, 0, ...add);
  }
  C.PLUS.BTNS = BTNS; C.PLUS.GEARS = GEARS; C.PLUS.CURVES = CURVES;

  /* =====================================================================================================
     FONDS QUI REAGISSENT AU REGIME : clignotent / s'allument au passage de rapport (a mettre en premier, derriere tout)
     ===================================================================================================== */
  R.shiftbg = (c, w, d, t) => {
    const f = rpmF(d), sh = w.shift || 0.965, st0 = w.start ?? 0.85, on = f >= sh, hz = w.hz || 10, blink = on && Math.floor(t * hz) % 2;
    const col = w.color || "#2f7bff", pre = w.pre || "#ff1a0d", base = w.base || "#000000", k = cl((f - st0) / (sh - st0), 0, 1), sty = w.style || "flash";
    const x = w.x, y = w.y, ww = w.w, hh = w.h, cx = x + ww / 2, cy = y + hh / 2;
    c.save(); RR(c, x, y, ww, hh, w.radius ?? 0); c.clip();
    if (base !== "none") { c.fillStyle = base; c.fillRect(x, y, ww, hh); }
    if (sty === "flash") { if (blink) { c.fillStyle = col; c.globalAlpha = w.alpha ?? 0.85; c.fillRect(x, y, ww, hh); } }
    else if (sty === "ramp") {                                        /* se teinte en montant dans les tours, flash au passage */
      if (on) { if (blink) { c.fillStyle = col; c.globalAlpha = w.alpha ?? 0.85; c.fillRect(x, y, ww, hh); } }
      else if (k > 0) { c.fillStyle = mix(w.mid || "#ffd000", pre, k); c.globalAlpha = k * 0.55; c.fillRect(x, y, ww, hh); } }
    else if (sty === "edges") {                                       /* bords qui s'allument */
      const a = on ? (blink ? 1 : 0.3) : k * 0.7, cc = on ? col : pre, e = Math.min(ww, hh) * (w.size || 0.35);
      [[x, y, x + e, y, ww, 0], [x + ww, y, x + ww - e, y, 0, 0], [x, y, x, y + e, 0, 1], [x, y + hh, x, y + hh - e, 0, 1]].forEach(([x1, y1, x2, y2], i) => {
        const g = c.createLinearGradient(x1, y1, x2, y2); g.addColorStop(0, cc); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.globalAlpha = a;
        if (i === 0) c.fillRect(x, y, e, hh); else if (i === 1) c.fillRect(x + ww - e, y, e, hh); else if (i === 2) c.fillRect(x, y, ww, e); else c.fillRect(x, y + hh - e, ww, e); }); }
    else if (sty === "burst") {                                       /* halo qui part du centre */
      const a = on ? (blink ? 1 : 0.35) : k * 0.6, r = Math.max(ww, hh) * (on ? 0.75 : 0.35 + k * 0.4), g = c.createRadialGradient(cx, cy, 5, cx, cy, r);
      g.addColorStop(0, on ? col : pre); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.globalAlpha = a; c.fillRect(x, y, ww, hh); }
    else if (sty === "pulse") {                                       /* respiration douce au lieu d'un clignotement */
      if (on) { c.fillStyle = col; c.globalAlpha = (0.5 + 0.5 * Math.sin(t * TAU * (w.hz || 4))) * (w.alpha ?? 0.8); c.fillRect(x, y, ww, hh); }
      else if (k > 0) { c.fillStyle = pre; c.globalAlpha = k * 0.25; c.fillRect(x, y, ww, hh); } }
    else if (sty === "stripes") {                                     /* bandes de danger qui defilent */
      if (on || k > 0.6) { const sw = hh * 0.2, off = (t * (on ? 300 : 120)) % (sw * 2); c.globalAlpha = on ? (blink ? 0.9 : 0.45) : (k - 0.6) * 1.2; c.fillStyle = on ? col : pre;
        c.beginPath(); for (let xx = x - hh - sw * 2 + off; xx < x + ww + sw; xx += sw * 2) { c.moveTo(xx, y + hh); c.lineTo(xx + sw, y + hh); c.lineTo(xx + sw + hh, y); c.lineTo(xx + hh, y); c.closePath(); } c.fill(); } }
    else if (sty === "bars") {                                        /* bandes haut + bas facon LEDs de F1 */
      const bh = hh * (w.size || 0.12); c.globalAlpha = 1; [y, y + hh - bh].forEach(yy => { c.fillStyle = "rgba(255,255,255,.05)"; c.fillRect(x, yy, ww, bh);
        const n = 20, gw = ww / n, lit = on ? n : Math.round(k * n); for (let i = 0; i < lit; i++) { c.fillStyle = on ? (blink ? col : "rgba(0,0,0,0)") : (i < n * 0.5 ? "#21e05d" : i < n * 0.8 ? "#ffd000" : pre);
          c.fillRect(x + i * gw + 2, yy + 2, gw - 4, bh - 4); } }); }
    c.restore();
  };
  Object.assign(C.DEFAULTS, { shiftbg: { w: 1000, h: 450, x: 0, y: 0, style: "flash" } });
  const SHIFTBG = [
    ["Fond qui clignote au passage (bleu)", "shiftbg", { style: "flash", color: "#2f7bff" }], ["Fond qui clignote au passage (rouge)", "shiftbg", { style: "flash", color: "#ff1a0d" }],
    ["Fond qui se teinte en montant + flash", "shiftbg", { style: "ramp" }], ["Bords lumineux qui montent + flash", "shiftbg", { style: "edges" }],
    ["Halo qui part du centre", "shiftbg", { style: "burst", color: "#ffffff" }], ["Respiration douce au rupteur", "shiftbg", { style: "pulse", color: "#ff2bd6", pre: "#7c4dff" }],
    ["Bandes de danger qui défilent", "shiftbg", { style: "stripes", color: "#ffd000", pre: "#ff7a00" }], ["Bandes LED haut + bas (F1)", "shiftbg", { style: "bars", color: "#2f7bff" }],
  ];
  if (C.CATALOG && OK.includes("SHIFTBG") && !C.CATALOG.some(x => x[0] === "Fonds au rupteur")) C.CATALOG.splice(4, 0, ["Fonds au rupteur", "⚡", SHIFTBG]);
  C.PLUS.SHIFTBG = SHIFTBG;
  GEARS.push(...GEARS.slice(0, 12).map(([n, ty, o]) => [n.replace("Rapport", "Chiffre seul") , ty, Object.assign({}, o, { bare: true, w: 160, h: 220 })]));

  /* =====================================================================================================
     PROGRESSION DE LA SPECIALE (rallye) : horizontale ou verticale, barre / trait / pointilles / segments / route / rails,
     degrade ou couleur, graduations (km, 10 %, 25 %, pas libre), texte % ou km au fil de la speciale, curseur au choix ou PNG / logo
     ===================================================================================================== */
  const IMGS = {};
  function pimg(src) {                                    /* image du curseur (PNG de la galerie ou logo du PC / copie sur le telephone) */
    if (!src) return null; let s2 = src;
    if (/^img\//.test(src) && window.RSIMOFF && RSIMOFF.imgURL) { s2 = RSIMOFF.imgURL(src); if (!s2) return null; }
    let i = IMGS[s2]; if (!i) { i = IMGS[s2] = new Image(); i.src = s2; }
    return i.complete && i.naturalWidth ? i : null;
  }
  C.pimg = pimg;
  C.imgSrc = src => (src && /^img\/(logos|sd)\//.test(src) && window.RSIMOFF && RSIMOFF.imgURL && RSIMOFF.imgURL(src)) || src;   /* <img> : copie locale hors ligne */
  function stageData(d) {
    const pn = d.pn || {}, len = +(pn.len || d.stageLen || 0), pos = +(pn.d ?? d.stageDist ?? 0);
    return { len, pos: cl(pos, 0, len || pos), p: len ? cl(pos / len, 0, 1) : 0 };
  }
  function cursorDraw(c, w, x, y, ang, sz, col) {      /* curseur : ang = sens d'avancee (radians) */
    const k = w.cursor || "dot";
    c.save(); c.translate(x, y);
    if (w.cursorGlow !== false) { c.shadowColor = col; c.shadowBlur = w.cursorGlow ?? 12; }
    c.fillStyle = col; c.strokeStyle = col;
    if (k === "png") { const im = pimg(w.cursorSrc); c.shadowBlur = 0; if (im) { const s = sz * 2, r = im.naturalWidth / im.naturalHeight, iw = r >= 1 ? s : s * r, ih = r >= 1 ? s / r : s;
        if (w.cursorRot) c.rotate(ang); c.drawImage(im, -iw / 2, -ih / 2, iw, ih); } else { c.beginPath(); c.arc(0, 0, sz * 0.6, 0, TAU); c.fillStyle = "rgba(255,255,255,.25)"; c.fill(); } }
    else if (k === "ring") { c.beginPath(); c.arc(0, 0, sz * 0.8, 0, TAU); c.lineWidth = sz * 0.3; c.stroke(); c.beginPath(); c.arc(0, 0, sz * 0.3, 0, TAU); c.fillStyle = "#fff"; c.fill(); }
    else if (k === "triangle" || k === "arrow") { c.rotate(ang); c.beginPath();
      if (k === "triangle") { c.moveTo(sz, 0); c.lineTo(-sz * 0.7, -sz * 0.8); c.lineTo(-sz * 0.7, sz * 0.8); }
      else { c.moveTo(sz, 0); c.lineTo(-sz * 0.6, -sz * 0.75); c.lineTo(-sz * 0.2, 0); c.lineTo(-sz * 0.6, sz * 0.75); } c.closePath(); c.fill(); }
    else if (k === "diamond") { c.beginPath(); c.moveTo(0, -sz); c.lineTo(sz * 0.7, 0); c.lineTo(0, sz); c.lineTo(-sz * 0.7, 0); c.closePath(); c.fill(); }
    else if (k === "line") { c.rotate(ang + PI / 2); RR(c, -sz * 0.15, -sz * 1.3, sz * 0.3, sz * 2.6, sz * 0.15); c.fill(); }
    else if (k === "car") { c.rotate(ang); c.shadowBlur = 0; RR(c, -sz * 1.1, -sz * 0.55, sz * 2.2, sz * 1.1, sz * 0.4); c.fill();
      c.fillStyle = "rgba(0,0,0,.55)"; RR(c, -sz * 0.15, -sz * 0.42, sz * 0.75, sz * 0.84, sz * 0.2); c.fill();
      c.fillStyle = "#111"; [[-0.7, -0.62], [0.6, -0.62], [-0.7, 0.62], [0.6, 0.62]].forEach(([a, b]) => c.fillRect(sz * a - sz * 0.22, sz * b - sz * 0.1, sz * 0.44, sz * 0.2)); }
    else if (k === "flag") { c.shadowBlur = 0; c.fillStyle = "#ddd"; c.fillRect(-sz * 0.08, -sz * 1.6, sz * 0.16, sz * 1.8); const fw = sz * 1.2, fh = sz * 0.8, n = 4;
      for (let i = 0; i < n; i++) for (let j = 0; j < 3; j++) { c.fillStyle = (i + j) % 2 ? "#111" : "#fff"; c.fillRect(sz * 0.08 + i * fw / n, -sz * 1.6 + j * fh / 3, fw / n, fh / 3); } }
    else if (k !== "none") { c.beginPath(); c.arc(0, 0, sz, 0, TAU); c.fill(); c.shadowBlur = 0; c.beginPath(); c.arc(0, 0, sz * 0.45, 0, TAU); c.fillStyle = w.cursorInner || "#ffffff"; c.fill(); }
    c.restore(); c.shadowBlur = 0;
  }
  R.stageprog = (c, w, d, t) => {
    box(c, w, w.bg, w.border, w.borderW);
    const S = d._previewStage || stageData(d), p = w.reverse ? 1 - S.p : S.p;
    const vert = w.orient === "v" || (w.orient !== "h" && w.h > w.w * 1.15), pad = w.pad ?? 0.12;
    const L = vert ? w.h : w.w, X = vert ? w.w : w.h;             /* longueur / largeur de la jauge */
    const m0 = L * (w.margin ?? 0.06), m1 = L - m0, cross = X * (w.trackPos ?? 0.5), th = Math.max(2, X * (w.thick ?? 0.18));
    const pt = (k, o) => vert ? [w.x + cross + (o || 0), w.y + m1 - (m1 - m0) * k] : [w.x + m0 + (m1 - m0) * k, w.y + cross + (o || 0)];  /* vertical : monte du bas vers le haut */
    const seg = (k0, k1, o0, o1) => { const a = pt(k0, o0), b = pt(k1, o1); return vert ? [Math.min(a[0], b[0]), b[1], Math.abs(b[0] - a[0]) || th, a[1] - b[1]] : [a[0], Math.min(a[1], b[1]), b[0] - a[0], Math.abs(b[1] - a[1]) || th]; };
    const st = w.style || "bar", r = w.round === false ? 0 : th / 2, trk = w.track || "rgba(255,255,255,.12)";
    const fill = (k0, k1, col) => { const [x, y, ww, hh] = seg(k0, k1, -th / 2, th / 2); RR(c, x, y, ww, hh, Math.min(r, ww / 2, hh / 2)); c.fillStyle = col; c.fill(); };
    const gradFill = () => { const a = pt(0), b = pt(1), g = c.createLinearGradient(a[0], a[1], b[0], b[1]);
      if (w.useGrad === false) return w.color || "#E10600"; const G = Array.isArray(w.grad) && w.grad.length ? w.grad.slice().sort((x, y) => x[0] - y[0]) : [[0, w.c1 || "#21e05d"], [0.6, w.c2 || "#ffd000"], [1, w.c3 || "#E10600"]];
      if (w.blend === "zones") G.forEach(([q, cc], i) => { g.addColorStop(q, cc); if (G[i + 1]) g.addColorStop(Math.max(q, G[i + 1][0] - 0.0001), cc); }); else G.forEach(([q, cc]) => g.addColorStop(q, cc)); return g; };
    const doneCol = gradFill();
    const lastC = w.useGrad === false ? (w.color || "#E10600") : (Array.isArray(w.grad) && w.grad.length ? w.grad.slice().sort((x, y) => x[0] - y[0]).slice(-1)[0][1] : (w.c3 || "#E10600"));
    c.save(); if (w.glow) { c.shadowColor = w.glowColor || lastC; }
    if (st === "bar" || st === "road") {
      fill(0, 1, st === "road" ? (w.track || "#2b2d31") : trk);
      if (st === "road") { c.strokeStyle = "rgba(255,255,255,.55)"; c.lineWidth = Math.max(1, th * 0.08); c.setLineDash([th * 0.6, th * 0.6]); const a = pt(0), b = pt(1); c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.stroke(); c.setLineDash([]);
        [-1, 1].forEach(s2 => { const a2 = pt(0, s2 * th * 0.42), b2 = pt(1, s2 * th * 0.42); c.beginPath(); c.moveTo(a2[0], a2[1]); c.lineTo(b2[0], b2[1]); c.lineWidth = Math.max(1, th * 0.06); c.strokeStyle = "rgba(255,255,255,.8)"; c.stroke(); }); }
      if (p > 0) { if (w.glow) c.shadowBlur = w.glow; const [x, y, ww, hh] = seg(0, p, -th / 2, th / 2); RR(c, x, y, ww, hh, Math.min(r, ww / 2, hh / 2)); c.fillStyle = doneCol; c.globalAlpha = st === "road" ? 0.55 : 1; c.fill(); c.globalAlpha = 1; c.shadowBlur = 0; }
    } else if (st === "line" || st === "dash" || st === "dots" || st === "rail") {
      const lw = Math.max(1.5, th * (st === "line" ? 0.25 : 0.35)), a = pt(0), b = pt(1), e = pt(p);
      c.lineCap = st === "dots" ? "round" : "butt";
      const stroke = (from, to, col, dashArr, width) => { c.beginPath(); c.moveTo(from[0], from[1]); c.lineTo(to[0], to[1]); c.setLineDash(dashArr || []); c.lineWidth = width; c.strokeStyle = col; c.stroke(); c.setLineDash([]); };
      const dsh = st === "dash" ? [th * 0.9, th * 0.6] : st === "dots" ? [0.1, th * 0.75] : null, ww = st === "dots" ? th * 0.55 : lw;
      if (st === "rail") { [-1, 1].forEach(s2 => { stroke(pt(0, s2 * th * 0.4), pt(1, s2 * th * 0.4), trk, null, lw * 0.6); if (w.glow) c.shadowBlur = w.glow; stroke(pt(0, s2 * th * 0.4), pt(p, s2 * th * 0.4), doneCol, null, lw * 0.6); c.shadowBlur = 0; });
        for (let k = 0; k <= 1.0001; k += 1 / 40) { const s1 = pt(k, -th * 0.55), s2 = pt(k, th * 0.55); c.beginPath(); c.moveTo(s1[0], s1[1]); c.lineTo(s2[0], s2[1]); c.lineWidth = Math.max(1, lw * 0.35); c.strokeStyle = k <= p ? doneCol : trk; c.stroke(); } }
      else { stroke(a, b, trk, dsh, ww); if (p > 0) { if (w.glow) c.shadowBlur = w.glow; stroke(a, e, doneCol, dsh, st === "line" ? lw * (w.doneThick ?? 2.2) : ww); c.shadowBlur = 0; } }
    } else if (st === "segments") {
      const n = w.segments || 20, gap = w.gap ?? 0.25;
      for (let i = 0; i < n; i++) { const k0 = i / n, k1 = (i + 1 - gap) / n, on = (i + 0.5) / n <= p;
        const [x, y, ww, hh] = seg(k0, k1, -th / 2, th / 2); RR(c, x, y, ww, hh, Math.min(w.segRound ?? 3, ww / 2, hh / 2));
        if (on) { c.fillStyle = w.useGrad === false ? (w.color || "#E10600") : colorAtSP(w, (i + 0.5) / n); if (w.glow) { c.shadowColor = c.fillStyle; c.shadowBlur = w.glow; } } else { c.fillStyle = trk; c.shadowBlur = 0; }
        c.fill(); } c.shadowBlur = 0; }
    c.restore();
    /* graduations */
    const tk = w.ticks || "km", step = tk === "km" ? (S.len ? 1000 / S.len : 0) : tk === "pct10" ? 0.1 : tk === "pct25" ? 0.25 : tk === "custom" ? (S.len ? (+w.tickStep || 500) / S.len : 0) : 0;
    if (step > 0 && step < 1) { const side = w.tickSide === "both" ? [-1, 1] : [w.tickSide === "before" ? -1 : 1], tl = th * (w.tickLen ?? 0.7), lab = w.tickLabels !== false;
      let i = 0; for (let k = step; k < 1 - step * 0.2; k += step) { i++; const kk = w.reverse ? 1 - k : k, major = tk !== "km" || i % (w.majorEvery || 1) === 0;
        side.forEach(s2 => { const a = pt(kk, s2 * th / 2 + s2 * 2), b = pt(kk, s2 * (th / 2 + tl * (major ? 1 : 0.55)));
          c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.lineWidth = w.tickW || 2; c.strokeStyle = w.tickColor || "#cfd6de"; c.stroke(); });
        if (lab && major) { const q0 = pt(kk, side[side.length - 1] * (th / 2 + tl + (w.labelSize || 0.16) * X * 0.7)), lsz = (w.labelSize || 0.16) * X,
            q = vert ? [cl(q0[0], w.x + lsz, w.x + w.w - lsz), q0[1]] : [q0[0], cl(q0[1], w.y + lsz * 0.6, w.y + w.h - lsz * 0.6)], s = tk === "km" || tk === "custom" ? ((k * S.len) / 1000).toFixed(tk === "custom" && (+w.tickStep || 500) % 1000 ? 1 : 0) : Math.round(k * 100) + (w.pctSign === false ? "" : "%");
          T(c, s, q[0], q[1], { font: w.font || "Rajdhani", size: (w.labelSize || 0.16) * X, color: w.tickColor || "#cfd6de" }); } } }
    /* depart / arrivee */
    if (w.flags !== false) { const fs = th * 0.9, s0 = pt(w.reverse ? 1 : 0), s1 = pt(w.reverse ? 0 : 1);
      c.fillStyle = "#21e05d"; c.beginPath(); c.arc(s0[0], s0[1], fs * 0.35, 0, TAU); c.fill();
      for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) { c.fillStyle = (i + j) % 2 ? "#111" : "#fff"; c.fillRect(s1[0] - fs * 0.45 + i * fs * 0.3, s1[1] - fs * 0.45 + j * fs * 0.3, fs * 0.3, fs * 0.3); } }
    /* curseur */
    const e = pt(p), ang = vert ? (w.reverse ? PI / 2 : -PI / 2) : (w.reverse ? PI : 0), csz = Math.max(4, X * (w.cursorSize ?? 0.22));
    cursorDraw(c, w, e[0], e[1], ang, csz, w.cursorColor || "#ffffff");
    /* texte : % ou km, au fil de la speciale */
    const dsp = w.display || "pct";
    if (dsp !== "none") {
      const km = S.pos / 1000, tot = S.len / 1000, left = Math.max(0, tot - km);
      const s = dsp === "km" ? km.toFixed(2) + (w.showTotal ? " / " + tot.toFixed(2) : "") + " km" : dsp === "kmLeft" ? "reste " + left.toFixed(2) + " km" : dsp === "both" ? Math.round(S.p * 100) + " % · " + km.toFixed(2) + " km" : Math.round(S.p * 100) + " %";
      const fs = (w.textSize || 0.24) * X, pos = w.textPos || "follow", tc = w.textColor || "#ffffff";
      let q, al = "center";
      if (pos === "follow") q = pt(p, -(th / 2 + csz + fs * 0.6)) ;
      else if (pos === "start") { q = pt(w.reverse ? 1 : 0, -(th / 2 + fs * 0.9)); al = vert ? "center" : "left"; }
      else if (pos === "end") { q = pt(w.reverse ? 0 : 1, -(th / 2 + fs * 0.9)); al = vert ? "center" : "right"; }
      else q = vert ? [w.x + w.w / 2, w.y + fs * 0.7] : [w.x + w.w / 2, w.y + fs * 0.7];
      if (vert && pos === "follow") { q = [Math.min(w.x + w.w - 4, e[0] + th / 2 + csz + 6), e[1]]; al = "left"; }
      q = [q[0], cl(q[1], w.y + fs * 0.6, w.y + w.h - fs * 0.6)];                       /* reste dans la case de l'element */
      if (al === "center" && !vert) { c.font = F(w.tfont || w.font || "Rajdhani", fs); const hw = c.measureText(s).width / 2 + 4; q[0] = cl(q[0], w.x + hw, w.x + w.w - hw); }
      T(c, s, q[0], q[1], { font: w.tfont || w.font || "Rajdhani", size: fs, color: tc, align: al, glow: w.textGlow || 0 });
    }
  };
  function colorAtSP(w, k) { if (Array.isArray(w.grad) && w.grad.length) return colorAt(w, k); return colorAt(Object.assign({}, w, { c1: w.c1 || "#21e05d", c2: w.c2 || "#ffd000", c3: w.c3 || "#E10600" }), k); }
  Object.assign(C.DEFAULTS, { stageprog: { w: 800, h: 110, orient: "auto", style: "bar", thick: 0.2, round: true, track: "#2a2e35", useGrad: true, color: "#E10600", blend: "fondu", glow: 0,
    ticks: "km", tickSide: "after", tickLen: 0.6, tickLabels: true, tickColor: "#cfd6de", labelSize: 0.16, font: "Rajdhani", display: "pct", showTotal: true, textPos: "follow", textSize: 0.22, textColor: "#ffffff",
    cursor: "dot", cursorSize: 0.22, cursorColor: "#ffffff", cursorRot: false, flags: true, reverse: false, segments: 20, gap: 0.25, margin: 0.06 } });
  Object.assign(C.PLUS_LAB, { orient: "Sens", thick: "Épaisseur de la jauge", round: "Bouts arrondis", ticks: "Graduations", tickSide: "Côté des graduations", tickLen: "Longueur des graduations", tickLabels: "Chiffres des graduations",
    tickColor: "Couleur des graduations", tickStep: "Pas des graduations (m)", labelSize: "Taille des chiffres", display: "Affichage", showTotal: "Afficher le total (km)", textPos: "Position du texte", textSize: "Taille du texte",
    textColor: "Couleur du texte", cursor: "Curseur", cursorSize: "Taille du curseur", cursorColor: "Couleur du curseur", cursorRot: "Tourner le curseur dans le sens de la route", flags: "Drapeaux départ / arrivée", margin: "Marge aux bouts", trackPos: "Position de la jauge" });
  Object.assign(C.PLUS_OPTS, { orient: [["auto", "Automatique"], ["h", "Paysage (horizontal)"], ["v", "Portrait (vertical)"]],
    ticks: [["km", "Chaque km"], ["pct10", "Tous les 10 %"], ["pct25", "Tous les 25 %"], ["custom", "Pas libre (m)"], ["none", "Aucune"]],
    tickSide: [["after", "Dessous / droite"], ["before", "Dessus / gauche"], ["both", "Des deux côtés"]],
    display: [["pct", "Pourcentage"], ["km", "Kilomètres faits"], ["kmLeft", "Kilomètres restants"], ["both", "% + km"], ["none", "Rien"]],
    textPos: [["follow", "Suit le curseur"], ["start", "Au départ"], ["end", "À l'arrivée"], ["top", "En haut au centre"]],
    cursor: [["dot", "Point"], ["ring", "Anneau"], ["triangle", "Triangle"], ["arrow", "Flèche"], ["diamond", "Losange"], ["line", "Trait"], ["car", "Voiture"], ["flag", "Drapeau"], ["png", "Image PNG / logo"], ["none", "Aucun"]] });
  C.PLUS_OPTS.style_stageprog = [["bar", "Barre"], ["line", "Trait"], ["dash", "Tirets"], ["dots", "Pointillés"], ["segments", "Segments"], ["road", "Route"], ["rail", "Rails"]];
  const STAGE = [
    ["Progression : barre dégradée (km)", "stageprog", {}],
    ["Progression : barre fine + flèche (%)", "stageprog", { thick: 0.1, cursor: "arrow", ticks: "pct25", display: "pct", h: 90 }],
    ["Progression : trait néon", "stageprog", { style: "line", glow: 14, grad: [[0, "#00e5ff"], [1, "#ff2bd6"]], cursor: "ring", cursorColor: "#00e5ff", display: "km", ticks: "none" }],
    ["Progression : tirets + voiture", "stageprog", { style: "dash", cursor: "car", cursorColor: "#E10600", ticks: "km", display: "kmLeft", textPos: "end" }],
    ["Progression : pointillés + drapeau", "stageprog", { style: "dots", cursor: "flag", ticks: "pct10", tickLabels: false, display: "pct" }],
    ["Progression : segments (zones)", "stageprog", { style: "segments", segments: 24, blend: "zones", grad: [[0, "#21e05d"], [0.5, "#ffd000"], [0.85, "#E10600"]], cursor: "none", display: "both", textPos: "top", h: 120 }],
    ["Progression : route", "stageprog", { style: "road", thick: 0.36, trackPos: 0.45, cursor: "car", cursorColor: "#ffd000", cursorRot: true, cursorSize: 0.2, ticks: "km", tickColor: "#9aa3ad", display: "km", textPos: "start", h: 140 }],
    ["Progression : rails", "stageprog", { style: "rail", thick: 0.32, cursor: "diamond", cursorColor: "#ffd000", ticks: "none", display: "pct", h: 120 }],
    ["Progression verticale (portrait)", "stageprog", { orient: "v", w: 110, h: 520, thick: 0.22, cursor: "triangle", ticks: "km", display: "km", showTotal: false }],
    ["Progression verticale fine + %", "stageprog", { orient: "v", w: 90, h: 520, thick: 0.1, style: "line", cursor: "dot", ticks: "pct25", display: "pct" }],
    ["Progression épaisse unie (rouge RSIM)", "stageprog", { useGrad: false, color: "#E10600", thick: 0.42, round: false, cursor: "line", ticks: "pct10", tickLabels: false, display: "pct", textPos: "end", h: 120 }],
    ["Progression avec ton logo (PNG)", "stageprog", { cursor: "png", cursorSize: 0.3, ticks: "km", display: "km" }],
  ];
  if (C.CATALOG && !C.CATALOG.some(x => x[0] === "Progression spéciale")) { const i = C.CATALOG.findIndex(x => x[0] === "Rallye"); C.CATALOG.splice(i >= 0 ? i + 1 : 4, 0, ["Progression spéciale", "🏁", STAGE]); }
  C.PLUS.STAGE = STAGE;

  /* ---------------- chrono en boitier : jusqu'a 10 ecrans au choix (▲ ▼), ■ = naviguer dans le classement,
     fenetres automatiques quand ABS / TC / FFB / position / stand / essence changent (ou demande a la voix), 2 LED au-dessus de l'ecran.
     Le boitier ne bouge pas : seul l'ecran change. Une seule couleur (w.color) pour tout le boitier. */
  const LT_LAB = { speed: "VITESSE", cur: "TOUR EN COURS", delta: "DELTA", laps: "TEMPS AU TOUR", race: "COURSE", fuel: "ESSENCE", gaps: "ÉCARTS",
    board: "CLASSEMENT", track: "DONNÉES CIRCUIT", car: "DONNÉES VOITURE", tyres: "PNEUS", gmeter: "G-MÈTRE", inputs: "PÉDALES", best: "MEILLEUR", last: "DERNIER", clock: "HEURE" };
  C.LT_SCREENS = Object.keys(LT_LAB).map(k => [k, LT_LAB[k]]);
  const ltRally = d => /rally|wrc|dirt|rbr|richard/i.test((d && d.game) || "");
  const ltScreens = w => String(w.screens || "speed,cur,delta,laps,race,fuel,gaps,board,track,tyres").split(/[\s,;]+/).filter(k => k in LT_LAB).slice(0, 10);
  const shade = (hex, k) => { const h = String(hex || "#1f6fd6").replace("#", ""), n = parseInt(h.length === 3 ? h.split("").map(x => x + x).join("") : h.slice(0, 6), 16) || 0;
    const f = v => Math.max(0, Math.min(255, Math.round(k >= 0 ? v + (255 - v) * k : v * (1 + k)))); return "rgb(" + f(n >> 16 & 255) + "," + f(n >> 8 & 255) + "," + f(n & 255) + ")"; };
  const rr = (c, x, y, w, h, r) => { r = Math.max(0, Math.min(r, w / 2, h / 2)); c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); };
  // nil : deja defini plus haut (valeur absente)
  const tfmt = (v, dec) => { if (nil(v)) return "-:--." + "-".repeat(dec); const m = Math.floor(v / 60), s = v - m * 60; return m + ":" + (s < 10 ? "0" : "") + s.toFixed(dec); };
  const sgn = (v, dec) => nil(v) ? "--.-" : (v < 0 ? "-" : "+") + Math.abs(v).toFixed(dec);
  const LTF = "'Segoe UI', 'Roboto Condensed', 'Barlow Condensed', sans-serif";
  function ltPop(w, d) {                                     // fenetre automatique : une valeur a change (ou demande a la voix)
    const now = performance.now() / 1000, L = w._lv || (w._lv = {}), add = (k, v, txt, tone) => { w._pop = { k, v, txt, tone, t: now }; };
    const watch = [["abs", d.absLvl ?? d.abs, "ABS"], ["tc", d.tcLvl ?? d.tc, "TC"], ["map", d.map, "MOTEUR"], ["bb", d.bb, "FREINS"], ["ffb", d.ffbPct, "FFB"]];
    if (w.popups !== false) {
      watch.forEach(([k, v, lab]) => { if (!nil(v) && L[k] !== undefined && L[k] !== v) add(k, v, lab + " : " + (k === "bb" ? (+v).toFixed(1) : k === "ffb" ? Math.round(v) + " %" : v)); if (!nil(v)) L[k] = v; });
      if (!nil(d.pos) && d.pos > 0) { if (L.pos && L.pos !== d.pos) add("pos", d.pos, "P" + d.pos, d.pos < L.pos ? "up" : "down"); L.pos = d.pos; }
      const pit = !!(d.inPit || d.limiter && (d.speed || 0) < 90 && d.inPit !== false && d.pitLimiter); if (pit && !L.pit) add("pit", 1, "STAND", "pit"); L.pit = pit;
      const lf = !nil(d.fuelLaps) && d.fuelLaps < (+w.fuelWarn || 1.5) && !ltRally(d); if (lf && !L.lf) add("fuel", 1, "ESSENCE BASSE", "alert"); L.lf = lf;
    }
    const sh = d.ltShow; if (sh && sh.t && sh.t !== L.shT) { L.shT = sh.t; const v = { abs: d.absLvl ?? d.abs, tc: d.tcLvl ?? d.tc, ffb: d.ffbPct, fps: d.fps, map: d.map, bb: d.bb }[sh.k];
      add(sh.k, v, (sh.k === "fps" ? "FPS" : sh.k.toUpperCase()) + " : " + (nil(v) ? "--" : sh.k === "ffb" ? Math.round(v) + " %" : sh.k === "bb" ? (+v).toFixed(1) : v)); }
    return w._pop && now - w._pop.t < (+w.popSec || 2.5) ? w._pop : null;
  }
  R.laptimer = (c, w, d, t) => {
    d = d || {};
    const x = w.x, y = w.y, W = w.w, H = w.h, col = w.color || "#1e8fd6", ink = w.ink || "#f4f7fb", oled = w.oled || "#ffffff";
    const scr = ltScreens(w), n = Math.max(1, scr.length), k = w.var || w.id || "lt", idx = ((Math.round(C.ctr ? C.ctr.get(k, 0) : 0) % n) + n) % n;
    const kind = scr[idx] || "cur", rally = ltRally(d), now = performance.now() / 1000;
    if (kind === "inputs" || scr.includes("inputs")) { const hs = w._hist || (w._hist = []); if (!hs.length || now - hs[hs.length - 1][3] > 0.05) { hs.push([d.throttle || 0, d.brake || 0, d.clutch || 0, now]); if (hs.length > 140) hs.shift(); } }
    const pop = ltPop(w, d);
    // ---- boitier
    c.save(); c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = H * 0.07; c.shadowOffsetY = H * 0.035;
    const g = c.createLinearGradient(0, y, 0, y + H); g.addColorStop(0, shade(col, 0.22)); g.addColorStop(0.5, col); g.addColorStop(1, shade(col, -0.4));
    rr(c, x, y, W, H, H * 0.07); c.fillStyle = g; c.fill(); c.restore();
    c.save(); rr(c, x, y, W, H, H * 0.07); c.clip(); c.globalAlpha = 0.07; c.strokeStyle = "#fff"; c.lineWidth = 1;
    for (let i = 0; i < H; i += 3) { c.beginPath(); c.moveTo(x, y + i); c.lineTo(x + W, y + i + (i % 5)); c.stroke(); } c.restore();
    c.lineWidth = Math.max(1.5, H * 0.01); rr(c, x + 1, y + 1, W - 2, H - 2, H * 0.065); c.strokeStyle = shade(col, 0.4); c.stroke();
    const sx = x + W * 0.125, sy = y + H * 0.235, sw = W * 0.695, sh = H * 0.47;
    // ---- 2 LED au-dessus de l'ecran
    let led = [w.ledIdle || "#2b6bff", w.ledIdle || "#2b6bff"];
    if (pop) led = pop.tone === "alert" ? ["#ff2a2a", "#ff2a2a"] : pop.tone === "pit" ? ["#ffb000", "#ffb000"] : pop.tone === "up" ? ["#2bff6a", "#2bff6a"] : pop.tone === "down" ? ["#ff2a2a", "#ff2a2a"] : ["#ffb000", "#2bff6a"];
    else if (!nil(d.delta)) led = d.delta < 0 ? ["#2bff6a", "#2bff6a"] : ["#ff2a2a", "#ff2a2a"];
    if (pop && pop.tone === "alert" && Math.floor(now * 3) % 2) led = ["#300", "#300"];
    [0.36, 0.53].forEach((f, i) => { const lx = x + W * f, ly = y + H * 0.15, lr = H * 0.024;
      c.beginPath(); c.arc(lx, ly, lr * 1.35, 0, Math.PI * 2); c.fillStyle = shade(col, -0.55); c.fill();
      c.save(); c.shadowColor = led[i]; c.shadowBlur = lr * 3; c.beginPath(); c.arc(lx, ly, lr, 0, Math.PI * 2); c.fillStyle = led[i]; c.fill(); c.restore();
      c.beginPath(); c.arc(lx - lr * 0.3, ly - lr * 0.35, lr * 0.35, 0, Math.PI * 2); c.fillStyle = "rgba(255,255,255,.55)"; c.fill(); });
    // ---- ecran
    rr(c, sx - H * 0.018, sy - H * 0.018, sw + H * 0.036, sh + H * 0.036, H * 0.04); c.fillStyle = shade(col, -0.62); c.fill();
    rr(c, sx, sy, sw, sh, H * 0.03); c.fillStyle = "#010203"; c.fill();
    c.save(); rr(c, sx, sy, sw, sh, H * 0.03); c.clip();
    const T = (s, px, py, size, al, wt, cl) => { c.fillStyle = cl || oled; c.font = (wt || 700) + " " + Math.max(6, Math.round(size)) + "px " + LTF; c.textAlign = al || "left"; c.textBaseline = "middle"; c.fillText(s, px, py); };
    const fit = (s, px, py, size, maxW, al, cl) => { let f = size; c.font = "700 " + Math.round(f) + "px " + LTF; while (c.measureText(s).width > maxW && f > 6) { f *= 0.92; c.font = "700 " + Math.round(f) + "px " + LTF; } T(s, px, py, f, al, 700, cl); };
    const box = (lab, bx, by, bw, bh) => { c.fillStyle = oled; c.fillRect(bx, by, bw, bh); T(lab, bx + bw / 2, by + bh / 2 + 1, bh * 0.78, "center", 800, "#000"); };
    const p = sw * 0.03, hh = sh * 0.15;                       // en-tete : titre · heure / position · tours d'essence
    if (!pop) {
      T((kind === "cur" && rally ? "SPÉCIALE" : LT_LAB[kind]) + (kind === "board" && w._nav ? "  ▲▼" : ""), sx + p, sy + hh * 0.62, hh * 0.62, "left", 600);
      const D0 = new Date(), hm = (D0.getHours() < 10 ? "0" : "") + D0.getHours() + ":" + (D0.getMinutes() < 10 ? "0" : "") + D0.getMinutes();
      T(!nil(d.pos) && d.pos > 0 && !rally ? "POS " + d.pos : "HEURE " + hm, sx + sw * 0.5, sy + hh * 0.62, hh * 0.62, "center", 700);
      if (!nil(d.fuelLaps)) { const bw = sw * 0.17; c.fillStyle = oled; c.fillRect(sx + sw - p - bw, sy + hh * 0.18, bw, hh * 0.84); T("⛽ " + d.fuelLaps.toFixed(1) + " T", sx + sw - p - bw / 2, sy + hh * 0.62, hh * 0.6, "center", 800, "#000"); }
      c.fillStyle = oled; c.globalAlpha = 0.5; c.fillRect(sx + p, sy + hh * 1.12, sw - 2 * p, Math.max(1, sh * 0.006)); c.globalAlpha = 1;
      for (let i = 0; i < n; i++) { c.globalAlpha = i === idx ? 1 : 0.28; c.beginPath(); c.arc(sx + sw / 2 - (n - 1) * sh * 0.035 + i * sh * 0.07, sy + sh * 0.95, sh * 0.017, 0, Math.PI * 2); c.fillStyle = oled; c.fill(); }
      c.globalAlpha = 1;
    }
    const top = sy + hh * 1.3, bh = sh * 0.8 - hh * 1.3, mid = top + bh / 2, X0 = sx + p, IW = sw - 2 * p;
    const bar = (v, rng, by, bh2, colr) => { const bx = X0 + IW * 0.03, bw = IW * 0.94, cx = bx + bw / 2;
      c.strokeStyle = oled; c.lineWidth = Math.max(1, sh * 0.01); c.strokeRect(bx, by, bw, bh2);
      for (let i = 1; i < 8; i++) { c.beginPath(); c.moveTo(bx + bw * i / 8, by + bh2 * (i === 4 ? 0 : 0.55)); c.lineTo(bx + bw * i / 8, by + bh2); c.stroke(); }
      if (!nil(v)) { const L = bw / 2 * Math.min(1, Math.abs(v) / rng); c.fillStyle = colr || (v < 0 ? "#2bff6a" : "#ff3b30"); c.fillRect(v < 0 ? cx - L : cx, by + 2, L, bh2 - 4); } };
    if (pop) {                                                 // ---- fenetre automatique (plein ecran)
      const al = pop.tone === "alert", pit = pop.tone === "pit";
      if (al || pit) { rr(c, sx + sw * 0.03, sy + sh * 0.1, sw * 0.94, sh * 0.8, sh * 0.06); c.fillStyle = al ? "#e3141a" : "#8bd400"; c.fill(); }
      const cl = al ? "#fff" : pit ? "#0b1a00" : pop.tone === "up" ? "#2bff6a" : pop.tone === "down" ? "#ff3b30" : oled;
      if (pop.k === "pos") {                                  // place perdue : fleche rouge vers le bas · place gagnee : fleche verte vers le haut
        const ax = sx + sw * 0.3, ay = sy + sh * 0.5, a = sh * 0.3, up = pop.tone === "up";
        c.fillStyle = cl; c.beginPath(); c.moveTo(ax - a * 0.75, ay + (up ? a * 0.35 : -a * 0.35)); c.lineTo(ax + a * 0.75, ay + (up ? a * 0.35 : -a * 0.35)); c.lineTo(ax, ay + (up ? -a * 0.7 : a * 0.7)); c.fill();
        c.fillRect(ax - a * 0.28, up ? ay + a * 0.3 : ay - a * 0.85, a * 0.56, a * 0.55);
        fit(pop.txt, sx + sw * 0.66, ay, sh * 0.62, sw * 0.5, "center", cl);
        T(up ? "PLACE GAGNÉE" : "PLACE PERDUE", sx + sw / 2, sy + sh * 0.9, sh * 0.09, "center", 700, cl);
      } else fit(pop.txt, sx + sw / 2, sy + sh * 0.52, sh * 0.36, sw * 0.86, "center", cl);
      if (pit && !nil(d.speed)) T("VITESSE " + Math.round(d.speed), sx + sw / 2, sy + sh * 0.8, sh * 0.11, "center", 800, cl);
    } else if (kind === "speed") {
      T("RAPPORT", X0, top + bh * 0.12, bh * 0.13, "left", 600); fit(d.gear === -1 ? "R" : d.gear === 0 ? "N" : String(nil(d.gear) ? "-" : d.gear), X0 + IW * 0.1, mid + bh * 0.08, bh * 0.75, IW * 0.18, "center");
      fit(nil(d.speed) ? "--" : String(Math.round(d.speed)), X0 + IW * 0.5, mid + bh * 0.05, bh * 0.85, IW * 0.42, "center");
      T("KM/H", X0 + IW * 0.5, top + bh * 0.97, bh * 0.12, "center", 600);
      w._vmax = Math.max(w._vmax || 0, d.speed || 0); box("VMAX", X0 + IW * 0.8, top + bh * 0.05, IW * 0.2, bh * 0.16); fit(String(Math.round(w._vmax)), X0 + IW * 0.9, mid + bh * 0.1, bh * 0.45, IW * 0.2, "center");
      T("RPM " + (nil(d.rpm) ? "--" : Math.round(d.rpm)), X0, top + bh * 0.97, bh * 0.12, "left", 600);
    } else if (kind === "cur" || kind === "best" || kind === "last") {
      fit(tfmt(d[kind], kind === "cur" ? 1 : 3), X0 + IW * 0.38, mid, bh * 0.82, IW * 0.72, "center");
      if (!rally && !nil(d.lap)) { box("TOUR", X0 + IW * 0.8, top + bh * 0.05, IW * 0.2, bh * 0.18); fit(String(d.lap).padStart(2, "0"), X0 + IW * 0.9, mid + bh * 0.12, bh * 0.5, IW * 0.2, "center"); }
      else if (rally && !nil(d.delta)) { box("DELTA", X0 + IW * 0.8, top + bh * 0.05, IW * 0.2, bh * 0.18); fit(sgn(d.delta, 2), X0 + IW * 0.9, mid + bh * 0.12, bh * 0.42, IW * 0.2, "center", d.delta < 0 ? "#2bff6a" : "#ff3b30"); }
    } else if (kind === "delta") {
      fit(nil(d.delta) ? "--.--" : sgn(d.delta, 2), X0 + IW / 2, top + bh * 0.4, bh * 0.66, IW * 0.8, "center");
      bar(d.delta, +w.range || 2, top + bh * 0.8, bh * 0.2);
    } else if (kind === "laps") {
      box("DERNIER", X0, top, IW * 0.47, bh * 0.16); box("MEILLEUR", X0 + IW * 0.53, top, IW * 0.47, bh * 0.16);
      fit(tfmt(d.last, 2), X0 + IW * 0.235, top + bh * 0.48, bh * 0.4, IW * 0.46, "center"); fit(tfmt(d.best, 2), X0 + IW * 0.765, top + bh * 0.48, bh * 0.4, IW * 0.46, "center");
      if (!nil(d.last) && !nil(d.best)) T("ÉCART " + sgn(d.last - d.best, 2), X0, top + bh * 0.9, bh * 0.15, "left", 700, d.last - d.best <= 0 ? "#2bff6a" : "#ff3b30");
    } else if (kind === "race") {
      const v = !nil(d.sessionLeft) ? tfmt(d.sessionLeft, 0).replace(/\.$/, "") : !nil(d.lapsTotal) && !nil(d.lap) ? d.lap + " / " + d.lapsTotal : "--:--";
      fit(v, X0 + IW * 0.38, mid, bh * 0.8, IW * 0.72, "center");
      box("POSITION", X0 + IW * 0.78, top + bh * 0.05, IW * 0.22, bh * 0.18); fit(nil(d.pos) ? "--" : String(d.pos).padStart(2, "0"), X0 + IW * 0.89, mid + bh * 0.12, bh * 0.5, IW * 0.22, "center");
    } else if (kind === "fuel") {
      const cap = d.fuelCap || 0, f = d.fuel; T("⛽", X0, top + bh * 0.28, bh * 0.32, "left", 400);
      const bx = X0 + IW * 0.1, bw = IW * 0.6, by0 = top + bh * 0.12, bh0 = bh * 0.32; c.strokeStyle = oled; c.lineWidth = 2; c.strokeRect(bx, by0, bw, bh0);
      if (cap > 0 && !nil(f)) { c.fillStyle = f / cap < 0.15 ? "#ff3b30" : "#5be04a"; c.fillRect(bx + 2, by0 + 2, (bw - 4) * Math.min(1, f / cap), bh0 - 4); }
      fit(nil(f) ? "--" : f.toFixed(1) + " L", X0 + IW * 0.86, top + bh * 0.28, bh * 0.36, IW * 0.28, "center");
      T("RESTE " + (nil(d.fuelLaps) ? "--" : d.fuelLaps.toFixed(1) + " TOURS"), X0, top + bh * 0.8, bh * 0.16, "left", 700);
      T("MOY./TOUR " + (d.fuelPerLap > 0 ? d.fuelPerLap.toFixed(2) + " L" : "--"), X0 + IW, top + bh * 0.8, bh * 0.16, "right", 700);
    } else if (kind === "gaps") {
      const ga = C.val(d, "gapAhead"), gb = C.val(d, "gapBehind");
      box("DEVANT", X0, top, IW * 0.47, bh * 0.16); box("DERRIÈRE", X0 + IW * 0.53, top, IW * 0.47, bh * 0.16);
      fit(nil(ga) ? "--.--" : "-" + (+ga).toFixed(2), X0 + IW * 0.235, top + bh * 0.52, bh * 0.5, IW * 0.46, "center", "#2bff6a");
      fit(nil(gb) ? "--.--" : "+" + (+gb).toFixed(2), X0 + IW * 0.765, top + bh * 0.52, bh * 0.5, IW * 0.46, "center", "#ff3b30");
      const b = d.board || [], i = b.findIndex(r => r.me);
      if (i > 0) T(String(b[i - 1].n || "").slice(0, 18), X0, top + bh * 0.92, bh * 0.13, "left", 600);
      if (i >= 0 && b[i + 1]) T(String(b[i + 1].n || "").slice(0, 18), X0 + IW * 0.53, top + bh * 0.92, bh * 0.13, "left", 600);
    } else if (kind === "board") {
      const b = d.board || [], me = Math.max(0, b.findIndex(r => r.me)), rows = Math.max(3, Math.min(6, Math.floor(sh / H * 9))), rh = bh / (rows + 0.6);
      if (!w._nav) w._off = Math.max(0, Math.min(b.length - rows, me - 2));
      const off = Math.max(0, Math.min(Math.max(0, b.length - rows), w._off || 0)); w._off = off;
      T("POS  PILOTE", X0, top + rh * 0.3, rh * 0.5, "left", 600); T("MEILLEUR", X0 + IW * 0.66, top + rh * 0.3, rh * 0.5, "center", 600); T("ÉCART", X0 + IW, top + rh * 0.3, rh * 0.5, "right", 600);
      for (let r = 0; r < rows && b[off + r]; r++) { const q = b[off + r], yy = top + rh * (r + 1.1);
        if (q.me) { c.fillStyle = "#5be04a"; c.fillRect(X0 - 2, yy - rh * 0.45, IW + 4, rh * 0.92); }
        const cl = q.me ? "#000" : oled;
        T(String(q.p || off + r + 1).padStart(2, " ") + "  " + String(q.n || "").slice(0, 20), X0, yy, rh * 0.66, "left", 700, cl);
        T(nil(q.b) ? "" : tfmt(q.b, 3), X0 + IW * 0.66, yy, rh * 0.66, "center", 700, cl);
        T(q.me ? "" : q.gl ? "+" + q.gl + " T" : nil(q.g) ? "" : "+" + (+q.g).toFixed(1), X0 + IW, yy, rh * 0.66, "right", 700, cl); }
    } else if (kind === "track") {
      fit(String(d.track || "—").toUpperCase(), X0, top + bh * 0.15, bh * 0.2, IW, "left");
      box("MÉTÉO", X0, top + bh * 0.38, IW * 0.45, bh * 0.16);
      T("AIR " + (nil(d.airT) ? "--" : Math.round(d.airT) + "°C"), X0, top + bh * 0.72, bh * 0.22, "left", 700);
      T("PISTE " + (nil(d.roadT) ? "--" : Math.round(d.roadT) + "°C"), X0 + IW * 0.5, top + bh * 0.72, bh * 0.22, "left", 700);
    } else if (kind === "car") {
      fit(String(d.car || "—").toUpperCase(), X0, top + bh * 0.12, bh * 0.22, IW, "left");
      const it = [["ABS", d.absLvl ?? d.abs], ["TC", d.tcLvl ?? d.tc], ["MOTEUR", d.map], ["FREINS", nil(d.bb) ? null : (+d.bb).toFixed(1) + " %"], ["EAU", nil(d.water) ? null : Math.round(d.water) + "°"], ["HUILE", nil(d.oil) ? null : Math.round(d.oil) + "°"]];
      it.forEach(([l, v], i) => T(l + " " + (nil(v) ? "--" : v), X0 + (i % 3) * IW / 3, top + bh * (0.5 + Math.floor(i / 3) * 0.32), bh * 0.18, "left", 700));
    } else if (kind === "tyres") {
      const tt = d.tyreT || [], tp = d.tyreP || [], cx = X0 + IW / 2, cy = mid;
      c.fillStyle = shade(oled, -0.3); rr(c, cx - IW * 0.05, cy - bh * 0.38, IW * 0.1, bh * 0.76, IW * 0.03); c.fill();
      [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(([dx, dy], i) => { const tx = cx + dx * IW * 0.14, ty = cy + dy * bh * 0.24, v = tt[i];
        const cl = nil(v) ? "#555" : v < 70 ? "#2f8bff" : v < 100 ? "#5be04a" : v < 110 ? "#ffd400" : "#ff3b30";
        c.fillStyle = cl; rr(c, tx - IW * 0.03, ty - bh * 0.17, IW * 0.06, bh * 0.34, IW * 0.012); c.fill();
        T((nil(v) ? "--" : Math.round(v) + "°") + (nil(tp[i]) ? "" : "  " + (+tp[i]).toFixed(1)), cx + dx * IW * 0.2, ty, bh * 0.17, dx < 0 ? "right" : "left", 700); });
    } else if (kind === "gmeter") {
      const gl = nil(d.gLat) ? null : d.gLat, gx = nil(d.gLon) ? null : d.gLon;
      fit(nil(gl) ? "--" : (gl >= 0 ? "+" : "") + gl.toFixed(1) + " G", X0 + IW * 0.42, top + bh * 0.38, bh * 0.5, IW * 0.6, "center");
      bar(gl, +w.gRange || 2.5, top + bh * 0.8, bh * 0.18, oled);
      const vx = X0 + IW * 0.93, vh = bh * 0.7, vy = top + bh * 0.05; c.strokeStyle = oled; c.strokeRect(vx - IW * 0.025, vy, IW * 0.05, vh);
      if (!nil(gx)) { const L = vh / 2 * Math.min(1, Math.abs(gx) / 2.5); c.fillStyle = oled; c.fillRect(vx - IW * 0.02, gx > 0 ? vy + vh / 2 - L : vy + vh / 2, IW * 0.04, L); }
      T(nil(gx) ? "" : (gx >= 0 ? "+" : "") + gx.toFixed(1), vx - IW * 0.04, vy + vh * 0.1, bh * 0.14, "right", 700);
    } else if (kind === "inputs") {
      const hs = w._hist || [], gx0 = X0 + IW * 0.2, gw = IW * 0.52, gy = top + bh * 0.05, gh = bh * 0.9;
      [["E", d.clutch, "#2f8bff"], ["F", d.brake, "#ff3b30"], ["A", d.throttle, "#5be04a"], ["FFB", nil(d.ffbPct) ? null : d.ffbPct / 100, "#ffd400"]].forEach(([l, v, cl], i) => {
        const bx = X0 + i * IW * 0.045, bw2 = IW * 0.032; c.strokeStyle = shade(oled, -0.5); c.lineWidth = 1; c.strokeRect(bx, gy, bw2, gh * 0.82);
        if (!nil(v)) { const f = Math.max(0, Math.min(1, v)); c.fillStyle = l === "FFB" && f > 0.98 ? "#ff3b30" : cl; c.fillRect(bx + 1, gy + gh * 0.82 * (1 - f), bw2 - 2, gh * 0.82 * f); }
        T(l, bx + bw2 / 2, gy + gh * 0.93, bh * (l === "FFB" ? 0.08 : 0.11), "center", 700, nil(v) ? shade(oled, -0.6) : oled); });
      c.strokeStyle = shade(oled, -0.5); c.strokeRect(gx0, gy, gw, gh);
      [[1, "#ff3b30"], [0, "#5be04a"], [2, "#2f8bff"]].forEach(([ix, cl]) => { c.strokeStyle = cl; c.lineWidth = Math.max(1.5, bh * 0.02); c.beginPath();
        hs.forEach((h, j) => { const px = gx0 + gw * j / 139, py = gy + gh * (1 - Math.min(1, h[ix])); j ? c.lineTo(px, py) : c.moveTo(px, py); }); c.stroke(); });
      const wx = X0 + IW * 0.86, wy = top + bh * 0.42, wr = bh * 0.3, a = (d.steer || 0) * Math.PI * (+w.steerLock || 2.5) / 2;
      c.strokeStyle = oled; c.lineWidth = Math.max(2, wr * 0.16); c.beginPath(); c.arc(wx, wy, wr, 0, Math.PI * 2); c.stroke();
      c.beginPath(); c.moveTo(wx + Math.cos(a + Math.PI) * wr, wy + Math.sin(a + Math.PI) * wr); c.lineTo(wx + Math.cos(a) * wr, wy + Math.sin(a) * wr); c.stroke();
      c.beginPath(); c.moveTo(wx, wy); c.lineTo(wx + Math.cos(a + Math.PI / 2) * wr, wy + Math.sin(a + Math.PI / 2) * wr); c.stroke();
      T(Math.round((d.steer || 0) * (+w.steerLock || 2.5) * 90) + "°", wx, top + bh * 0.92, bh * 0.15, "center", 700);
    } else if (kind === "clock") {
      const D0 = new Date(), p2 = v => (v < 10 ? "0" : "") + v; fit(p2(D0.getHours()) + ":" + p2(D0.getMinutes()) + ":" + p2(D0.getSeconds()), X0 + IW / 2, mid, bh * 0.8, IW * 0.9, "center");
    }
    const gl2 = c.createLinearGradient(0, sy, 0, sy + sh * 0.45); gl2.addColorStop(0, "rgba(255,255,255,.07)"); gl2.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = gl2; c.fillRect(sx, sy, sw, sh * 0.45);
    c.restore();
    // ---- nom sous l'ecran (ton mot)
    const lab = w.label === undefined ? "RSIM" : String(w.label), lgo = w.src && C.drawImg;
    if (lgo && C.drawImg(c, w.src, sx + sw * 0.15, y + H * 0.765, sw * 0.7, H * 0.18, "contain")) { }    // ton logo sous l'ecran (a la place du nom)
    else if (lab) { c.save(); c.fillStyle = ink; c.font = "800 " + Math.round(H * 0.17) + "px " + (w.font ? "'" + w.font + "', " : "") + "'Saira', 'Exo 2', 'Segoe UI', sans-serif";
      if ("letterSpacing" in c) c.letterSpacing = Math.round(H * 0.012) + "px"; c.textAlign = "center"; c.textBaseline = "middle";
      c.shadowColor = "rgba(0,0,0,.35)"; c.shadowBlur = 3; c.fillStyle = shade(ink, -0.12); c.fillText(lab.toUpperCase(), sx + sw / 2, y + H * 0.855, sw); c.restore(); }
    // ---- boutons ▲ ■ ▼ (cliquables)
    const px = x + W * 0.845, py = y + H * 0.105, pw = W * 0.135, ph = H * 0.8;
    rr(c, px, py, pw, ph, pw * 0.16); c.fillStyle = shade(col, -0.5); c.fill(); c.lineWidth = Math.max(1.5, H * 0.012); c.strokeStyle = shade(col, 0.15); c.stroke();
    const br = Math.min(pw * 0.34, ph * 0.13);
    w._zones = [];
    ["up", "ok", "down"].forEach((b, i) => {
      const cx = px + pw / 2, cy0 = py + ph * (0.18 + i * 0.32), down = w._hit === b && now - (w._hitAt || 0) < 0.22, cy = cy0 + (down ? br * 0.08 : 0);
      c.save(); c.shadowColor = "rgba(0,0,0,.5)"; c.shadowBlur = down ? 2 : 8; c.shadowOffsetY = down ? 1 : 3;
      const gb = c.createRadialGradient(cx - br * 0.3, cy - br * 0.4, br * 0.1, cx, cy, br); gb.addColorStop(0, down ? "#c9d2dc" : "#ffffff"); gb.addColorStop(1, down ? "#8f9aa6" : "#c4ccd6");
      c.beginPath(); c.arc(cx, cy, br * (down ? 0.93 : 1), 0, Math.PI * 2); c.fillStyle = gb; c.fill(); c.restore();
      if (down) { c.save(); c.globalAlpha = 0.35 * (1 - (now - w._hitAt) / 0.22); c.beginPath(); c.arc(cx, cy, br * 1.25, 0, Math.PI * 2); c.strokeStyle = "#fff"; c.lineWidth = br * 0.12; c.stroke(); c.restore(); }
      c.lineWidth = Math.max(1.5, br * 0.1); c.strokeStyle = shade(col, -0.35); c.beginPath(); c.arc(cx, cy, br * 0.92, 0, Math.PI * 2); c.stroke();
      c.fillStyle = w.btnInk || shade(col, -0.45); c.beginPath(); const s0 = br * 0.42;
      if (b === "up") { c.moveTo(cx, cy - s0); c.lineTo(cx + s0, cy + s0 * 0.6); c.lineTo(cx - s0, cy + s0 * 0.6); }
      else if (b === "down") { c.moveTo(cx, cy + s0); c.lineTo(cx + s0, cy - s0 * 0.6); c.lineTo(cx - s0, cy - s0 * 0.6); }
      else c.rect(cx - s0 * 0.75, cy - s0 * 0.75, s0 * 1.5, s0 * 1.5);
      c.fill();
      w._zones.push({ b, x: cx - pw / 2, y: cy0 - ph * 0.16, w: pw, h: ph * 0.32 });
    });
    w._kind = kind;
  };
  Object.assign(C.DEFAULTS, { laptimer: { w: 730, h: 300, color: "#1e8fd6", label: "RSIM", screens: "speed,cur,delta,laps,race,fuel,gaps,board,track,tyres", oled: "#ffffff", ink: "#f4f7fb",
    range: 2, popups: true, popSec: 2.5, fuelWarn: 1.5, font: "" } });
  Object.assign(C.PLUS_LAB, { screens: "Écrans (10 max, dans l'ordre) : speed, cur, delta, laps, race, fuel, gaps, board, track, car, tyres, gmeter, inputs, best, last, clock",
    oled: "Couleur de l'écran", ink: "Couleur des boutons / du nom", range: "Barre delta : ± secondes", label: "Nom sous l'écran (ton mot)",
    popups: "Fenêtres auto (ABS, TC, FFB, position, stand, essence)", popSec: "Durée des fenêtres (s)", fuelWarn: "Alerte essence sous (tours)", ledIdle: "Couleur des LED au repos" });
  const LT = [["#1e8fd6", "Bleu"], ["#1f4fb8", "Bleu foncé"], ["#d81e1e", "Rouge"], ["#1c1d20", "Noir"], ["#9aa1a8", "Alu"], ["#f2c200", "Jaune"], ["#18a558", "Vert"], ["#ff6a00", "Orange"], ["#7a2ff0", "Violet"]]
    .map(([cl, nm]) => ["Chrono boîtier " + nm.toLowerCase(), "laptimer", { color: cl, ink: cl === "#f2c200" ? "#111" : "#f4f7fb" }]);
  LT.push(["Chrono boîtier : rallye (spéciale, delta, vitesse, heure)", "laptimer", { screens: "cur,delta,speed,car,tyres,inputs,clock" }],
          ["Chrono boîtier : course (classement, écarts, essence)", "laptimer", { screens: "race,board,gaps,delta,laps,fuel,car,track,tyres,inputs" }]);
  if (C.CATALOG && !C.CATALOG.some(x => x[0] === "Chrono boîtier")) C.CATALOG.splice(1, 0, ["Chrono boîtier", "⏱", LT]);
  C.PLUS.TIMER = LT;
})();

/* =====================================================================================================
   d01 : VOYANTS CLIQUABLES + nouveaux pictos / logos, FONDS REACTIFS (shift light, drapeaux, pit limiter, donnee libre),
   CARTES TRANSPARENTES + curseur voiture au choix (forme ou PNG). Tout est ajoute ici : rien d'existant n'est change.
   ===================================================================================================== */
;(function () {
  "use strict";
  const C = window.RSIMC; if (!C || !C.R) return;
  const R = C.R, val = C.val, H = C.H_ || {};
  const PI = Math.PI, TAU = PI * 2;
  const nil = v => v === null || v === undefined || (typeof v === "number" && isNaN(v));
  function RR(c, x, y, w, h, r) { r = Math.max(0, Math.min(r || 0, w / 2, h / 2)); c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); }
  const label = (c, s, x, y, size, col) => { c.save(); c.font = "700 " + Math.max(6, size) + "px Rajdhani, Roboto, Arial, sans-serif"; c.fillStyle = col; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(s, x, y); c.restore(); };

  /* ---------------- 1. nouveaux pictos (utilisables dans tous les styles de voyant : plat, verre, pictogramme seul) ---------------- */
  const NEWICONS = {
    camera(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06; c.lineJoin = "round";
      RR(c, x - s * 0.36, y - s * 0.2, s * 0.5, s * 0.4, s * 0.07); c.stroke();
      c.beginPath(); c.moveTo(x + s * 0.14, y - s * 0.05); c.lineTo(x + s * 0.37, y - s * 0.2); c.lineTo(x + s * 0.37, y + s * 0.2); c.lineTo(x + s * 0.14, y + s * 0.05); c.closePath(); c.stroke();
      c.beginPath(); c.arc(x - s * 0.22, y - s * 0.08, s * 0.04, 0, TAU); c.fill(); },
    mirror(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.06; c.lineJoin = "round";
      RR(c, x - s * 0.38, y - s * 0.26, s * 0.76, s * 0.34, s * 0.12); c.stroke();
      c.beginPath(); c.moveTo(x, y + s * 0.08); c.lineTo(x, y + s * 0.24); c.moveTo(x - s * 0.12, y + s * 0.3); c.lineTo(x + s * 0.12, y + s * 0.3); c.stroke();
      c.lineWidth = s * 0.04; c.beginPath(); c.moveTo(x - s * 0.22, y - s * 0.02); c.lineTo(x - s * 0.08, y - s * 0.18); c.moveTo(x - s * 0.04, y - s * 0.02); c.lineTo(x + s * 0.1, y - s * 0.18); c.stroke(); },
    hgate(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.05; c.lineCap = "round";
      const cx = [x - s * 0.26, x, x + s * 0.26], t = y - s * 0.26, b = y + s * 0.26;
      cx.forEach(q => { c.beginPath(); c.moveTo(q, t); c.lineTo(q, b); c.stroke(); });
      c.beginPath(); c.moveTo(cx[0], y); c.lineTo(cx[2], y); c.stroke();
      cx.forEach((q, i) => { label(c, String(i * 2 + 1), q, t - s * 0.1, s * 0.15, col); label(c, String(i * 2 + 2), q, b + s * 0.1, s * 0.15, col); }); c.lineCap = "butt"; },
    seq(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06; c.lineCap = "round";
      c.beginPath(); c.moveTo(x, y - s * 0.2); c.lineTo(x, y + s * 0.2); c.stroke();
      c.beginPath(); c.moveTo(x - s * 0.14, y - s * 0.24); c.lineTo(x, y - s * 0.38); c.lineTo(x + s * 0.14, y - s * 0.24); c.stroke();
      c.beginPath(); c.moveTo(x - s * 0.14, y + s * 0.24); c.lineTo(x, y + s * 0.38); c.lineTo(x + s * 0.14, y + s * 0.24); c.stroke();
      label(c, "+", x - s * 0.3, y - s * 0.2, s * 0.22, col); label(c, "−", x - s * 0.3, y + s * 0.2, s * 0.22, col); c.lineCap = "butt"; },
    shifter(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.07; c.lineCap = "round";
      c.beginPath(); c.arc(x, y - s * 0.2, s * 0.15, 0, TAU); c.fill();
      c.beginPath(); c.moveTo(x, y - s * 0.05); c.lineTo(x, y + s * 0.22); c.stroke();
      RR(c, x - s * 0.28, y + s * 0.22, s * 0.56, s * 0.12, s * 0.04); c.stroke(); c.lineCap = "butt"; },
    wheel(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.07; c.lineCap = "round";
      c.beginPath(); c.arc(x, y, s * 0.34, 0, TAU); c.stroke();
      c.beginPath(); c.arc(x, y, s * 0.07, 0, TAU); c.fill();
      c.beginPath(); c.moveTo(x - s * 0.34, y); c.lineTo(x - s * 0.07, y); c.moveTo(x + s * 0.07, y); c.lineTo(x + s * 0.34, y); c.moveTo(x, y + s * 0.07); c.lineTo(x, y + s * 0.34); c.stroke(); c.lineCap = "butt"; },
    rec(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06;                       // enregistrement : rond plein dans un anneau + REC
      c.beginPath(); c.arc(x, y - s * 0.06, s * 0.3, 0, TAU); c.stroke();
      c.beginPath(); c.arc(x, y - s * 0.06, s * 0.17, 0, TAU); c.fill();
      label(c, "REC", x, y + s * 0.34, s * 0.2, col); },
    photo(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06; c.lineJoin = "round";   // appareil photo : boitier, bosse du viseur, objectif, flash
      RR(c, x - s * 0.38, y - s * 0.2, s * 0.76, s * 0.5, s * 0.08); c.stroke();
      c.beginPath(); c.moveTo(x - s * 0.14, y - s * 0.2); c.lineTo(x - s * 0.08, y - s * 0.32); c.lineTo(x + s * 0.1, y - s * 0.32); c.lineTo(x + s * 0.16, y - s * 0.2); c.stroke();
      c.beginPath(); c.arc(x, y + s * 0.05, s * 0.17, 0, TAU); c.stroke();
      c.beginPath(); c.arc(x + s * 0.27, y - s * 0.1, s * 0.035, 0, TAU); c.fill(); },
    wiper(c, x, y, s, col) { const px = x, py = y + s * 0.3, r = s * 0.56, a1 = -PI * 0.82, a2 = -PI * 0.18;      // essuie-glace : balai, position opposee en transparence, zone balayee, gouttes
      c.strokeStyle = col; c.fillStyle = col; c.lineCap = "round";
      c.lineWidth = s * 0.035; c.beginPath(); c.arc(px, py, r, a1, a2); c.stroke();
      c.lineWidth = s * 0.075; c.beginPath(); c.moveTo(px, py); c.lineTo(px + Math.cos(a1) * r * 0.98, py + Math.sin(a1) * r * 0.98); c.stroke();
      c.save(); c.globalAlpha *= 0.45; c.beginPath(); c.moveTo(px, py); c.lineTo(px + Math.cos(a2) * r * 0.98, py + Math.sin(a2) * r * 0.98); c.stroke(); c.restore();
      c.beginPath(); c.arc(px, py, s * 0.07, 0, TAU); c.fill();
      [[0.3, -0.02, 0.035], [0.2, 0.08, 0.03], [-0.3, 0.02, 0.03]].forEach(([dx, dy, rr]) => { c.beginPath(); c.arc(x + s * dx, y + s * dy, s * rr, 0, TAU); c.fill(); }); c.lineCap = "butt"; },
    replay(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06; c.lineCap = "round";
      c.beginPath(); c.arc(x, y, s * 0.3, -PI * 0.15, PI * 1.45); c.stroke();
      c.beginPath(); c.moveTo(x + s * 0.34, y - s * 0.22); c.lineTo(x + s * 0.34, y - s * 0.02); c.lineTo(x + s * 0.14, y - s * 0.1); c.closePath(); c.fill();
      c.beginPath(); c.moveTo(x - s * 0.06, y - s * 0.1); c.lineTo(x + s * 0.12, y); c.lineTo(x - s * 0.06, y + s * 0.1); c.closePath(); c.fill(); c.lineCap = "butt"; },
  };
  if (C.ICONS) Object.keys(NEWICONS).forEach(k => { if (!C.ICONS[k]) C.ICONS[k] = NEWICONS[k]; });
  if (C.ICON_LIST) Object.keys(NEWICONS).concat(["image"]).forEach(k => { if (!C.ICON_LIST.includes(k)) C.ICON_LIST.push(k); });

  /* ---------------- 1b. GRANDE BIBLIOTHEQUE D'ICONES : touches clavier (key:ESC...) + ~7 400 pictos Material Design (mdi:weather-sunny...) ----------------
     Le choix se fait dans l'editeur (bouton « Choisir parmi des milliers d'icones »). Les pictos mdi: sont dans icons_mdi.js, charge seulement quand il sert. */
  const JS_BASE = ((document.currentScript && document.currentScript.src) || "").replace(/[^\/]*$/, "");
  const KEYS = ["ESC", "TAB", "ENTER", "SPACE", "SHIFT", "CTRL", "ALT", "CAPS", "BACK", "DEL", "INS", "HOME", "END", "PGUP", "PGDN", "PAUSE", "PRTSC", "SCROLL", "NUM", "WIN", "MENU", "←", "↑", "→", "↓"]
    .concat(Array.from({ length: 12 }, (_, i) => "F" + (i + 1)), "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split(""), "0123456789".split(""),
      ["+", "−", "*", "/", "=", ".", ",", ";", ":", "'", "[", "]", "\\", "`", "<", ">", "?", "!", "@", "#", "$", "%", "&", "(", ")", "_", "~", "|"]);
  const keycap = t => (c, x, y, s, col) => {                       // touche de clavier : cadre + relief + libelle
    const arrow = /^[←↑→↓]$/.test(t), W = s * (t.length > 3 ? 0.86 : t.length > 1 && !arrow ? 0.74 : 0.6), H = s * 0.6;
    c.save(); c.strokeStyle = col; c.lineJoin = "round"; c.lineWidth = Math.max(1.5, s * 0.05);
    RR(c, x - W / 2, y - H / 2 - s * 0.02, W, H, s * 0.11); c.stroke();
    c.globalAlpha *= 0.45; c.lineWidth = Math.max(1, s * 0.03); RR(c, x - W / 2 + s * 0.06, y - H / 2 + s * 0.035, W - s * 0.12, H - s * 0.13, s * 0.07); c.stroke();
    c.restore();
    label(c, t, x, y - s * 0.02, s * (arrow ? 0.4 : t.length <= 1 ? 0.38 : t.length === 2 ? 0.28 : t.length === 3 ? 0.23 : t.length === 4 ? 0.19 : 0.16), col);
  };
  if (C.ICONS) KEYS.forEach(k => { C.ICONS["key:" + k] = keycap(k); });
  C.KEYCAPS = KEYS.map(k => "key:" + k);
  const MDI = { st: 0, cbs: [], p2d: {}, done: false };
  function mdiIcon(n) {
    return (c, x, y, s, col) => {
      let p = MDI.p2d[n]; if (!p) { try { p = MDI.p2d[n] = new Path2D(window.RSIM_MDI[n]); } catch (e) { return; } }
      const k = s * 0.8 / 24; c.save(); c.translate(x - 12 * k, y - 12 * k); c.scale(k, k); c.fillStyle = col; c.fill(p); c.restore();
    };
  }
  function mdiRegister() { const L = window.RSIM_MDI; if (!L || MDI.done || !C.ICONS) return; MDI.done = true; Object.keys(L).forEach(n => { C.ICONS["mdi:" + n] = mdiIcon(n); }); }
  function mdiReady(cb) {                                          // charge icons_mdi.js une seule fois puis rappelle cb
    if (window.RSIM_MDI) { mdiRegister(); if (cb) cb(); return; }
    if (cb) MDI.cbs.push(cb);
    if (MDI.st) return; MDI.st = 1;
    const sc = document.createElement("script"); sc.src = JS_BASE + "icons_mdi.js"; sc.async = true;
    sc.onload = () => { MDI.st = 2; mdiRegister(); MDI.cbs.splice(0).forEach(f => { try { f(); } catch (e) {} }); };
    sc.onerror = () => { MDI.st = 0; console.warn("icons_mdi.js introuvable"); };
    document.head.appendChild(sc);
  }
  function ensureIcon(w) { const i = w && w.icon; if (typeof i === "string" && i.startsWith("mdi:") && C.ICONS && !C.ICONS[i]) { C.ICONS[i] = () => {}; mdiReady(); } }   // vide le temps du chargement
  C.mdiReady = mdiReady;
  { const bd = R.dial; if (bd) R.dial = (c, w, d, t) => { ensureIcon(w); return bd(c, w, d, t); }; }

  /* ---------------- 2. voyant : logo / image perso, effet d'appui (le clic lui-meme est gere par RSIMC.hit + pressActions) ---------------- */
  const baseLamp = R.lamp;
  R.lamp = (c, w, d, t) => {
    ensureIcon(w);
    const clickable = !!(w.key || w.act);
    if (w.icon === "image" && w.src) {
      const on = (C.lampOn ? C.lampOn(w, d) : true) && !(w.blink && Math.floor(t * 4) % 2);
      if (H.frame) H.frame(c, w, w.bg);
      c.save(); c.globalAlpha *= on ? 1 : (w.offAlpha === undefined || w.offAlpha === "" ? 0.35 : +w.offAlpha);
      if (on && w.glow !== 0 && w.onColor) { c.shadowColor = w.onColor; c.shadowBlur = w.glow || 10; }
      if (C.drawImg) C.drawImg(c, w.src, w.x + 2, w.y + 2, w.w - 4, w.h - 4, "contain");
      c.restore();
    } else baseLamp(c, w, d, t);
    if (clickable && w._down) { c.save(); RR(c, w.x, w.y, w.w, w.h, w.radius === undefined ? Math.min(w.w, w.h) * 0.2 : w.radius); c.fillStyle = "rgba(255,255,255,.22)"; c.fill(); c.restore(); }   // retour visuel de l'appui
  };

  /* ---------------- 3. fonds reactifs : transparents quand c'est eteint, translucides en couleur quand c'est actif / clignote ---------------- */
  const FLAGS = [["flagBlack", "#ff2a1a"], ["flagBlue", "#1f6bff"], ["flagYellow", "#ffd000"], ["flagWhite", "#ffffff"], ["flagChecker", "#ffffff"]];
  function reactState(w, d) {
    const tr = w.trigger || "shift";
    if (tr === "pit") return { on: !!d.limiter, col: w.color || "#1f6bff" };
    if (tr === "flag") { for (const [k, col] of FLAGS) if (d[k] && +d[k] !== 0) return { on: true, col, flag: true };
      if (w.greenToo && d.flagGreen) return { on: true, col: "#21e05d", flag: true }; return { on: false }; }
    if (tr === "custom") { if (!w.field) return { on: false }; return { on: !!H.test && H.test(val(d, w.field), w.op || ">=", +w.v), col: w.color || "#2f7bff" }; }
    const pct = d.maxRpm > 0 && !nil(d.rpm) ? d.rpm / d.maxRpm * 100 : null;                     // shift light : regime >= seuil (% du max)
    const lim = w.useShiftRpm && d.shiftRpm > 0 && d.maxRpm > 0 ? d.shiftRpm / d.maxRpm * 100 : (+w.v || 96);
    return { on: pct !== null && pct >= lim, col: w.color || "#2f7bff" };
  }
  R.reactbg = (c, w, d, t) => {
    const s = reactState(w, d); if (!s.on) return;                                                 // eteint = rien du tout (transparence totale)
    const fx = w.fx || "fill", hz = Math.max(0.5, +w.hz || 6);
    if (w.blink !== false && fx !== "pulse" && !(s.flag && w.flagSteady) && Math.floor(t * hz * 2) % 2 === 1) return;
    c.save(); RR(c, w.x, w.y, w.w, w.h, w.radius || 0); c.clip();
    if (fx === "pulse") c.globalAlpha *= 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * TAU * Math.min(hz, 4)));
    if (fx === "edges") {
      const e = Math.min(w.w, w.h) * 0.32;
      [[w.x, w.y, w.x + e, w.y, w.x, w.y, e, w.h], [w.x + w.w, w.y, w.x + w.w - e, w.y, w.x + w.w - e, w.y, e, w.h],
       [w.x, w.y, w.x, w.y + e, w.x, w.y, w.w, e], [w.x, w.y + w.h, w.x, w.y + w.h - e, w.x, w.y + w.h - e, w.w, e]].forEach(([x1, y1, x2, y2, rx, ry, rw, rh]) => {
        const g = c.createLinearGradient(x1, y1, x2, y2); g.addColorStop(0, s.col); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.fillRect(rx, ry, rw, rh); });
    } else { c.fillStyle = s.col; c.fillRect(w.x, w.y, w.w, w.h); }
    c.restore();
  };
  C.FULLW = (C.FULLW || []).concat(["reactbg"]);                                                   // l'editeur le cree pleine page
  Object.assign(C.DEFAULTS, { reactbg: { x: 0, y: 0, w: 1000, h: 450, trigger: "shift", color: "#2f7bff", opacity: 0.4, blink: true, hz: 6, fx: "fill", v: 96, radius: 0, field: "tcActive", op: ">=", useShiftRpm: false, flagSteady: false, greenToo: false } });

  /* ---------------- 4. curseur voiture des cartes (GPS 3D, GPS 2D, circuit) : forme au choix ou PNG ---------------- */
  const SHAPES = {
    arrow: [[0, -1.3], [1, 0.8], [0, 0.35], [-1, 0.8]], chevron: [[0, -1.1], [1, 0.9], [0, 0.35], [-1, 0.9]],
    triangle: [[0, -1.2], [0.95, 0.9], [-0.95, 0.9]], diamond: [[0, -1.2], [0.8, 0], [0, 1.2], [-0.8, 0]],
  };
  C.CAR_SHAPES = [["default", "Flèche d'origine"], ["arrow", "Flèche"], ["chevron", "Chevron"], ["triangle", "Triangle"], ["diamond", "Losange"], ["dot", "Point"], ["ring", "Cible"],
    ["pin", "Repère (goutte)"], ["car", "Voiture (dessin vue du dessus)"], ["carpng", "Voiture (image vue du dessus)"], ["png", "Mon image PNG"]];
  C.carMark = (c, w, size, ang) => {
    const k = w.carShape; if (!k || k === "default") return false;
    const s = size * (+w.carSize || 1), col = w.carColor || w.arrow || "#e10600";
    if (k === "png" || k === "carpng") {
      const im = C.pimg ? C.pimg(k === "png" ? w.carSrc : "img/car-top.png") : null; if (!im) return false;
      c.save(); if (ang) c.rotate(ang); const r = im.naturalWidth / im.naturalHeight, hh = s * (k === "carpng" ? 2.4 : 2), ww = hh * r;
      c.shadowColor = "rgba(0,0,0,.6)"; c.shadowBlur = 6; c.drawImage(im, -ww / 2, -hh / 2, ww, hh); c.restore(); return true; }
    c.save(); if (ang) c.rotate(ang); c.fillStyle = col; c.strokeStyle = w.carOutline || "#ffffff"; c.lineWidth = Math.max(1.5, s * 0.14); c.lineJoin = "round";
    c.shadowColor = "rgba(0,0,0,.55)"; c.shadowBlur = 5;
    if (SHAPES[k]) { c.beginPath(); SHAPES[k].forEach(([x, y], i) => i ? c.lineTo(x * s, y * s) : c.moveTo(x * s, y * s)); c.closePath(); c.fill(); c.stroke(); }
    else if (k === "dot") { c.beginPath(); c.arc(0, 0, s * 0.85, 0, TAU); c.fill(); c.stroke(); }
    else if (k === "ring") { c.beginPath(); c.arc(0, 0, s * 0.8, 0, TAU); c.lineWidth = s * 0.3; c.strokeStyle = col; c.stroke(); c.beginPath(); c.moveTo(0, -s * 1.25); c.lineTo(s * 0.4, -s * 0.8); c.lineTo(-s * 0.4, -s * 0.8); c.closePath(); c.fill(); }
    else if (k === "pin") { c.beginPath(); c.moveTo(0, s * 1.2); c.bezierCurveTo(s * 1.3, -s * 0.2, s * 0.9, -s * 1.2, 0, -s * 1.2); c.bezierCurveTo(-s * 0.9, -s * 1.2, -s * 1.3, -s * 0.2, 0, s * 1.2); c.closePath(); c.fill(); c.stroke();
      c.beginPath(); c.arc(0, -s * 0.35, s * 0.28, 0, TAU); c.fillStyle = "#fff"; c.fill(); }
    else if (k === "car") {                                                                         // voiture vue du dessus, nez en haut
      c.shadowBlur = 0; c.fillStyle = "#0b0b0b"; c.lineWidth = Math.max(1, s * 0.06); [[-0.78, -0.72], [0.78, -0.72], [-0.78, 0.72], [0.78, 0.72]].forEach(([x, y]) => { RR(c, (x - 0.16) * s, (y - 0.28) * s, 0.32 * s, 0.56 * s, 0.06 * s); c.fill(); c.stroke(); });
      c.shadowBlur = 5; c.fillStyle = col; c.beginPath(); c.moveTo(0, -1.3 * s); c.bezierCurveTo(0.62 * s, -1.2 * s, 0.6 * s, -0.5 * s, 0.56 * s, -0.2 * s); c.lineTo(0.62 * s, 1.0 * s);
      c.quadraticCurveTo(0.6 * s, 1.3 * s, 0, 1.3 * s); c.quadraticCurveTo(-0.6 * s, 1.3 * s, -0.62 * s, 1.0 * s); c.lineTo(-0.56 * s, -0.2 * s); c.bezierCurveTo(-0.6 * s, -0.5 * s, -0.62 * s, -1.2 * s, 0, -1.3 * s); c.closePath(); c.fill(); c.stroke();
      c.shadowBlur = 0; c.fillStyle = "rgba(0,0,0,.55)"; RR(c, -0.36 * s, -0.55 * s, 0.72 * s, 0.6 * s, 0.18 * s); c.fill(); }
    c.restore(); return true;
  };

  /* ---------------- 5. etiquettes de l'editeur + catalogue ---------------- */
  C.PLUS_LAB = C.PLUS_LAB || {};
  Object.assign(C.PLUS_LAB, { always: "Toujours allumé", offAlpha: "Opacité éteint (0-1)", hz: "Clignotements par seconde", trigger: "Déclencheur", fx: "Effet",
    useShiftRpm: "Seuil = rupteur de la voiture (si connu)", flagSteady: "Drapeaux : sans clignoter", greenToo: "Drapeau vert aussi",
    noInfo: "Sans infos (km, %, nom)", carShape: "Curseur voiture", carSize: "Taille du curseur", carColor: "Couleur du curseur", carOutline: "Contour du curseur" });
  C.PLUS_OPTS = C.PLUS_OPTS || {};
  C.D01 = {
    TRIGGERS: [["shift", "Rupteur / passage de rapport (régime)"], ["pit", "Pit limiter (limiteur stands)"], ["flag", "Drapeaux sur piste (jaune, bleu, blanc, damier, noir)"], ["custom", "Donnée libre (au choix)"]],
    FX: [["fill", "Plein (surcouche translucide)"], ["edges", "Bords lumineux (centre libre)"], ["pulse", "Pulsation douce"]],
    ACTS: [["", "Touche du jeu (ci-dessous)"], ["page_next", "Page suivante du dash"], ["page_prev", "Page précédente du dash"], ["dash_next", "Dash suivant"], ["dash_prev", "Dash précédent"], ["cap_photo", "Photo"], ["cap_video", "Vidéo (début / fin)"], ["cap_replay", "Replay (clip)"]],
  };
  const LB = { w: 120, h: 120 };
  const CLICK = [
    ["Caméra · clic = changer de caméra", "lamp", { icon: "camera", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Rétroviseur · clic = touche du jeu", "lamp", { icon: "mirror", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Boîte en H · clic = touche du jeu", "lamp", { icon: "hgate", always: true, onColor: "#ffffff", key: "", w: 130, h: 130 }],
    ["Boîte séquentielle · clic = touche du jeu", "lamp", { icon: "seq", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Pommeau (shifter) · clic = touche du jeu", "lamp", { icon: "shifter", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Volant · clic = touche du jeu", "lamp", { icon: "wheel", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Replay · clic = touche du jeu", "lamp", { icon: "replay", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Essuie-glaces · clic = touche du jeu", "lamp", { icon: "wiper", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["REC vidéo · clic = début / fin (rouge clignotant quand ça enregistre)", "lamp", { icon: "rec", act: "cap_video", field: "recOn", op: "==", v: 1, onColor: "#ff2a1a", offColor: "#8a8f98", blink: true, key: "", w: 120, h: 120 }],
    ["Photo · clic = prendre une photo", "lamp", { icon: "photo", act: "cap_photo", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Replay · clic = enregistrer un clip (bleu si le replay tourne)", "lamp", { icon: "replay", act: "cap_replay", field: "bufOn", op: "==", v: 1, onColor: "#2f7bff", offColor: "#8a8f98", key: "", w: 120, h: 120 }],
    ["Caméra (style verre)", "lamp", { lens: true, icon: "camera", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Rétroviseur (style verre)", "lamp", { lens: true, icon: "mirror", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Boîte en H (style verre)", "lamp", { lens: true, icon: "hgate", always: true, onColor: "#ffffff", key: "", w: 130, h: 130 }],
    ["Essuie-glaces (style verre)", "lamp", { lens: true, icon: "wiper", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["REC vidéo (style verre)", "lamp", { lens: true, icon: "rec", act: "cap_video", field: "recOn", op: "==", v: 1, onColor: "#ff2a1a", offColor: "#8a8f98", blink: true, key: "", w: 120, h: 120 }],
    ["Photo (style verre)", "lamp", { lens: true, icon: "photo", act: "cap_photo", always: true, onColor: "#ffffff", key: "", w: 120, h: 120 }],
    ["Replay clip (style verre)", "lamp", { lens: true, icon: "replay", act: "cap_replay", field: "bufOn", op: "==", v: 1, onColor: "#2f7bff", offColor: "#8a8f98", key: "", w: 120, h: 120 }],
    ["Mon logo / image (PNG) cliquable", "lamp", { icon: "image", always: true, key: "", w: 140, h: 140 }],
    ["Texte libre cliquable", "lamp", { icon: "text", text: "CAM", always: true, onColor: "#ffffff", key: "", w: 160, h: 80, size: 40 }],
  ];
  const REACT = [
    ["Shift light · fond bleu qui clignote au rupteur", "reactbg", { trigger: "shift", color: "#2f7bff", fx: "fill", opacity: 0.4 }],
    ["Shift light · fond rouge qui clignote", "reactbg", { trigger: "shift", color: "#ff1a0d", fx: "fill", opacity: 0.4 }],
    ["Shift light · bords lumineux (centre libre)", "reactbg", { trigger: "shift", color: "#ff2a1a", fx: "edges", opacity: 0.85 }],
    ["Shift light · pulsation douce", "reactbg", { trigger: "shift", color: "#ff2bd6", fx: "pulse", opacity: 0.35 }],
    ["Pit limiter · fond bleu clignotant", "reactbg", { trigger: "pit", color: "#1f6bff", fx: "fill", opacity: 0.4, hz: 2 }],
    ["Drapeaux sur piste · fond de la couleur du drapeau", "reactbg", { trigger: "flag", fx: "fill", opacity: 0.35, hz: 2 }],
    ["Drapeaux · bords lumineux", "reactbg", { trigger: "flag", fx: "edges", opacity: 0.9, hz: 2 }],
    ["Fond réactif perso (choisis la donnée)", "reactbg", { trigger: "custom", field: "tcActive", op: ">=", v: 1, color: "#2f7bff", fx: "fill", opacity: 0.35 }],
  ];
  const MAPS = [
    ["GPS 3D · tracé seul, fond transparent", "gps", { transparent: true, noInfo: true, carShape: "arrow", carSize: 1, carColor: "#e10600", w: 500, h: 500, view: "3d" }],
    ["GPS 2D spéciale · tracé seul, fond transparent", "stagemap", { transparent: true, noInfo: true, carShape: "arrow", carSize: 1, carColor: "#e10600", w: 500, h: 500 }],
    ["Circuit complet · tracé seul, fond transparent", "trackmap", { transparent: true, noInfo: true, carShape: "arrow", carSize: 1, carColor: "#e10600", w: 600, h: 450 }],
    ["Circuit · tracé seul avec voiture (dessin)", "trackmap", { transparent: true, noInfo: true, carShape: "car", carSize: 1, carColor: "#ff5a14", w: 600, h: 450 }],
  ];
  if (C.CATALOG && !C.CATALOG.some(x => x[0] === "Voyants cliquables")) {
    const at = Math.min(C.CATALOG.length, 2);
    C.CATALOG.splice(at, 0, ["Voyants cliquables", "👆", CLICK], ["Fonds réactifs", "⚡", REACT], ["Cartes transparentes", "🗺", MAPS]);
  }
})();

/* d264 : elements photo RSC (boutons, voyants, rapports, instruments, matrices LED, cadrans, voitures, cadres, habillage, fonds) */
(function () { try { if (window.RSIMC && !document.querySelector('script[data-rscw]')) { const s = document.createElement("script"); s.dataset.rscw = "1"; s.charset = "utf-8";
  s.src = ((document.currentScript && document.currentScript.src) || "").replace(/[^\/]*$/, "") + "rsc/rsc_widgets.js"; document.head.appendChild(s); } } catch (e) {} })();
