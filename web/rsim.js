/* RSIM - moteur de rendu (regroupe) : dash, custom, widgets, dash169, dash169b, dashcars, simhub, multi */

/* ======================= dash.js ======================= */
/* RSIM Dash - rendu des dashboards (Canvas 2D). Toile logique 1000 x 450 (format 20:9). */
"use strict";
const W = 1000, H = 450;
var RSIMC_loadDash = null;
const FONTS = {
  mono: "'Roboto Mono', 'DejaVu Sans Mono', ui-monospace, monospace",
  sans: "'Roboto', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
  serif: "Georgia, 'Times New Roman', serif",
  cond: "'Roboto Condensed', sans-serif-condensed, 'Arial Narrow', 'DejaVu Sans Condensed', sans-serif",
};

/* ---------- utilitaires ---------- */
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const num = (v, d = 0) => (v === null || v === undefined || isNaN(v)) ? "--" : Number(v).toFixed(d);
function fmtTime(s) {
  if (s === null || s === undefined || s <= 0) return "-:--.---";
  const m = Math.floor(s / 60), r = s - m * 60;
  return m + ":" + (r < 10 ? "0" : "") + r.toFixed(3);
}
function fmtClock(s) {
  if (s === null || s === undefined) return "--:--";
  s = Math.max(0, Math.floor(s));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(r).padStart(2, "0");
}
const gearTxt = g => g < 0 ? "R" : g === 0 ? "N" : String(g);
function tempCol(t, cold, ok, hot) {
  if (t === null || t === undefined || isNaN(t)) return "#333";
  if (t < cold) return "#2f7bff";
  if (t < ok) return "#21c55d";
  if (t < hot) return "#ffb000";
  return "#ff3b30";
}
function rr(c, x, y, w, h, r) {
  c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
  c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
}
function text(c, s, x, y, size, color, font, align = "center", weight = "700", base = "middle") {
  c.font = `${weight} ${size}px ${font}`; c.fillStyle = color; c.textAlign = align; c.textBaseline = base; c.fillText(s, x, y);
}
function rpmFrac(d) {
  const max = d.maxRpm > 500 ? d.maxRpm : 8000;
  return clamp(d.rpm / max, 0, 1.05);
}
/* LEDs de rapport : renvoie un tableau de couleurs (null = eteinte) */
function ledColors(d, n, mode, t) {
  const f = rpmFrac(d), start = 0.72, shift = d.shiftRpm && d.maxRpm ? clamp(d.shiftRpm / d.maxRpm, 0.85, 0.99) : 0.965;
  const flash = f >= shift + 0.015;
  if (d.limiter) return Array.from({ length: n }, (_, i) => (Math.floor(t * 4) % 2 ? (i % 2 ? "#2f7bff" : null) : (i % 2 ? null : "#2f7bff")));
  if (flash) return Array(n).fill(Math.floor(t * 10) % 2 ? "#2f7bff" : null);
  const lit = clamp((f - start) / (shift - start), 0, 1);
  const out = Array(n).fill(null);
  if (mode === "center") {
    const half = Math.ceil(n / 2), on = Math.round(lit * half);
    for (let i = 0; i < on; i++) {
      const col = i < half * 0.45 ? "#21e05d" : i < half * 0.8 ? "#ffcc00" : "#ff2a1a";
      out[i] = col; out[n - 1 - i] = col;
    }
  } else {
    const on = Math.round(lit * n);
    for (let i = 0; i < on; i++) out[i] = i < n * 0.4 ? "#21e05d" : i < n * 0.73 ? "#ff2a1a" : "#2f7bff";
  }
  return out;
}
function drawLeds(c, d, x, y, w, h, n, mode, shape, t) {
  const cols = ledColors(d, n, mode, t), gap = w / n;
  for (let i = 0; i < n; i++) {
    const cx = x + gap * i + gap / 2, col = cols[i];
    c.fillStyle = col || "#1a1a1a";
    if (col) { c.shadowColor = col; c.shadowBlur = 18; }
    if (shape === "bar") { rr(c, cx - gap * 0.42, y, gap * 0.84, h, 4); c.fill(); }
    else if (shape === "chevron") {
      c.beginPath(); c.moveTo(cx - gap * 0.38, y); c.lineTo(cx + gap * 0.1, y); c.lineTo(cx + gap * 0.38, y + h / 2);
      c.lineTo(cx + gap * 0.1, y + h); c.lineTo(cx - gap * 0.38, y + h); c.lineTo(cx - gap * 0.1, y + h / 2); c.closePath(); c.fill();
    } else { c.beginPath(); c.arc(cx, y + h / 2, Math.min(gap * 0.36, h / 2), 0, Math.PI * 2); c.fill(); }
    c.shadowBlur = 0;
  }
}
function box(c, x, y, w, h, label, val, th, valCol, big = 44) {
  rr(c, x, y, w, h, 10); c.fillStyle = th.panel; c.fill();
  text(c, label, x + 12, y + 18, 15, th.accent, FONTS[th.font] || FONTS.mono, "left", "700");
  text(c, val, x + w - 12, y + h / 2 + 10, big, valCol || th.text, FONTS[th.font] || FONTS.mono, "right", "700");
}
function tyreQuad(c, x, y, w, h, d, th, label = "PNEUS") {
  const f = FONTS[th.font] || FONTS.mono;
  rr(c, x, y, w, h, 10); c.fillStyle = th.panel; c.fill();
  text(c, label, x + 12, y + 16, 14, th.accent, f, "left");
  const cw = (w - 36) / 2, ch = (h - 42) / 2;
  for (let i = 0; i < 4; i++) {
    const cx = x + 12 + (i % 2) * (cw + 12), cy = y + 28 + Math.floor(i / 2) * (ch + 6);
    const tt = d.tyreT[i], tp = d.tyreP[i];
    rr(c, cx, cy, cw, ch, 6); c.fillStyle = tempCol(tt, 65, 95, 105); c.fill();
    const two = ch > 30;
    text(c, num(tt, 0) + "°", two ? cx + cw * 0.3 : cx + cw / 2, cy + ch / 2 + 1, Math.min(22, ch * 0.75), "#000", f);
    if (two) text(c, tp ? tp.toFixed(tp > 5 ? 1 : 2) : "--", cx + cw * 0.75, cy + ch / 2 + 1, Math.min(16, ch * 0.55), "#000", f, "center", "600");
  }
}
function deltaBar(c, x, y, w, h, delta, th) {
  const f = FONTS[th.font] || FONTS.mono;
  rr(c, x, y, w, h, 10); c.fillStyle = th.panel; c.fill();
  if (delta === null || delta === undefined) { text(c, "Δ --.--", x + w / 2, y + h / 2, 34, th.text, f); return; }
  const v = clamp(delta, -2, 2), col = delta <= 0 ? "#21e05d" : "#ff3b30";
  const mid = x + w / 2, bw = (w / 2 - 10) * Math.abs(v) / 2;
  c.fillStyle = "#222"; c.fillRect(x + 10, y + h - 12, w - 20, 5);
  c.fillStyle = col; c.fillRect(v < 0 ? mid - bw : mid, y + h - 14, bw, 9);
  c.fillStyle = "#fff"; c.fillRect(mid - 1, y + h - 16, 2, 13);
  text(c, (delta > 0 ? "+" : "") + delta.toFixed(2), mid, y + h / 2 - 4, 40, col, f);
}

/* ---------- famille GT3 (ecran couleur type afficheur course moderne) ---------- */
function drawGT3(c, d, th, t) {
  const f = FONTS[th.font] || FONTS.mono;
  c.fillStyle = th.bg; c.fillRect(0, 0, W, H);
  drawLeds(c, d, 20, 10, W - 40, 30, 15, th.leds || "lr", th.ledShape || "dot", t);
  // barre regime fine
  const fr = rpmFrac(d);
  c.fillStyle = "#1a1a1a"; c.fillRect(20, 48, W - 40, 6);
  c.fillStyle = fr > 0.95 ? "#ff2a1a" : th.accent; c.fillRect(20, 48, (W - 40) * clamp(fr, 0, 1), 6);
  const warn = th.warn || "#ff3b30";
  if (th.layout === "B") {
    // rapport a droite, delta au centre
    rr(c, 700, 66, 280, 250, 14); c.fillStyle = th.panel; c.fill();
    text(c, gearTxt(d.gear), 840, 196, 230, th.gear, FONTS.cond, "center", "800");
    text(c, num(d.speed, 0), 840, 290, 42, th.text, f);
    deltaBar(c, 20, 66, 665, 70, d.delta, th);
    box(c, 20, 146, 325, 78, "DERNIER", fmtTime(d.last), th, null, 36);
    box(c, 360, 146, 325, 78, "MEILLEUR", fmtTime(d.best), th, "#c86bff", 36);
    box(c, 20, 234, 160, 82, "TC", num(d.tc), th, d.tcActive ? warn : null);
    box(c, 188, 234, 160, 82, "ABS", num(d.abs), th, d.absActive ? warn : null);
    box(c, 356, 234, 160, 82, "MAP", num(d.map), th);
    box(c, 524, 234, 161, 82, "BB", num(d.bb, 1), th, null, 38);
    box(c, 20, 326, 220, 112, "FUEL L", num(d.fuel, 1), th, null, 52);
    box(c, 250, 326, 200, 112, "TOURS", num(d.fuelLaps, 1), th, d.fuelLaps !== null && d.fuelLaps < 2 ? warn : null, 52);
    tyreQuad(c, 460, 326, 260, 112, d, th);
    box(c, 730, 326, 250, 112, "POS / TOUR", (d.pos || "-") + " / " + (d.lap || 0), th, null, 40);
  } else {
    // rapport au centre
    rr(c, 330, 66, 340, 260, 14); c.fillStyle = th.panel; c.fill();
    text(c, gearTxt(d.gear), 500, 190, 240, th.gear, FONTS.cond, "center", "800");
    text(c, num(d.speed, 0) + " km/h", 500, 300, 34, th.text, f);
    box(c, 20, 66, 145, 80, "TC", num(d.tc), th, d.tcActive ? warn : null);
    box(c, 175, 66, 145, 80, "ABS", num(d.abs), th, d.absActive ? warn : null);
    box(c, 20, 156, 145, 80, "MAP", num(d.map), th);
    box(c, 175, 156, 145, 80, "BB", num(d.bb, 1), th, null, 36);
    box(c, 20, 246, 300, 80, "FUEL L / TOURS", num(d.fuel, 1) + " / " + num(d.fuelLaps, 1), th,
      d.fuelLaps !== null && d.fuelLaps < 2 ? warn : null, 38);
    deltaBar(c, 680, 66, 300, 80, d.delta, th);
    box(c, 680, 156, 300, 80, "DERNIER", fmtTime(d.last), th, null, 36);
    box(c, 680, 246, 300, 80, "MEILLEUR", fmtTime(d.best), th, "#c86bff", 36);
    tyreQuad(c, 20, 336, 300, 102, d, th);
    box(c, 330, 336, 340, 102, "TOUR EN COURS", fmtTime(d.cur), th, null, 44);
    box(c, 680, 336, 145, 102, "POS", String(d.pos || "-"), th, null, 48);
    box(c, 835, 336, 145, 102, "EAU", num(d.water, 0) + "°", th, d.water > 105 ? warn : null, 40);
  }
  if (d.limiter) { rr(c, 330, 66, 340, 40, 10); c.fillStyle = "#2f7bff"; c.fill(); text(c, "PIT LIMITER", 500, 87, 26, "#fff", f); }
}

/* ---------- famille Rallye moderne (Rally2 / Rally4) ---------- */
function drawRally(c, d, th, t) {
  const f = FONTS[th.font] || FONTS.mono;
  c.fillStyle = th.bg; c.fillRect(0, 0, W, H);
  drawLeds(c, d, 20, 10, W - 40, 26, 12, th.leds || "lr", "bar", t);
  // bargraphe regime segmente
  const segs = 50, fr = clamp(rpmFrac(d), 0, 1), max = d.maxRpm > 500 ? d.maxRpm : 8000;
  for (let i = 0; i < segs; i++) {
    const on = i / segs < fr, x = 20 + i * ((W - 40) / segs);
    const col = i / segs > 0.88 ? "#ff2a1a" : i / segs > 0.7 ? "#ffcc00" : th.accent;
    c.fillStyle = on ? col : "#161616"; c.fillRect(x + 1, 46, (W - 40) / segs - 3, 44);
  }
  for (let k = 0; k <= Math.floor(max / 1000); k++) {
    const x = 20 + (k * 1000 / max) * (W - 40);
    text(c, String(k), x, 102, 14, "#888", f, "center", "600");
  }
  // centre : rapport
  rr(c, 360, 118, 280, 230, 14); c.fillStyle = th.panel; c.fill();
  text(c, gearTxt(d.gear), 500, 238, 220, th.gear, FONTS.cond, "center", "800");
  // gauche : vitesse + chrono
  box(c, 20, 118, 325, 110, "KM/H", num(d.speed, 0), th, null, 80);
  box(c, 20, 238, 325, 110, "CHRONO", fmtTime(d.cur), th, null, 46);
  // droite : temperatures + fuel
  box(c, 655, 118, 160, 110, "EAU °C", num(d.water, 0), th, d.water > 105 ? "#ff3b30" : null, 50);
  box(c, 825, 118, 155, 110, "HUILE", num(d.oil, 0), th, null, 50);
  box(c, 655, 238, 160, 110, "FUEL L", num(d.fuel, 1), th, null, 44);
  box(c, 825, 238, 155, 110, "TURBO", d.turbo ? d.turbo.toFixed(2) : "--", th, null, 40);
  // bas
  tyreQuad(c, 20, 358, 325, 82, d, th, "PNEUS °C");
  rr(c, 360, 358, 280, 82, 10); c.fillStyle = th.panel; c.fill();
  const thr = clamp(d.throttle, 0, 1), brk = clamp(d.brake, 0, 1);
  c.fillStyle = "#21e05d"; c.fillRect(376, 372, 248 * thr, 22);
  c.fillStyle = "#ff3b30"; c.fillRect(376, 404, 248 * brk, 22);
  text(c, d.limiter ? "LIMITEUR" : d.lights ? "PHARES" : "", 500, 383, 18, "#fff", f);
  box(c, 655, 358, 325, 82, "DERNIER / MEILLEUR", fmtTime(d.last), th, null, 34);
}

/* ---------- famille LCD annees 90-2000 (monochrome 7 segments) ---------- */
const SEG = { "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
  "8": "abcdefg", "9": "abcdfg", "-": "g", "R": "efa", "N": "ceg", " ": "" };
function seg7(c, ch, x, y, w, h, on, off) {
  const t = w * 0.18, s = SEG[ch] !== undefined ? SEG[ch] : "";
  const P = {
    a: [x + t, y, w - 2 * t, t, 0], d: [x + t, y + h - t, w - 2 * t, t, 0], g: [x + t, y + h / 2 - t / 2, w - 2 * t, t, 0],
    f: [x, y + t, t, h / 2 - t * 1.5, 1], b: [x + w - t, y + t, t, h / 2 - t * 1.5, 1],
    e: [x, y + h / 2 + t / 2, t, h / 2 - t * 1.5, 1], c: [x + w - t, y + h / 2 + t / 2, t, h / 2 - t * 1.5, 1],
  };
  for (const k of "abcdefg") {
    const [px, py, pw, ph] = P[k]; c.fillStyle = s.includes(k) ? on : off;
    c.beginPath();
    if (pw > ph) { c.moveTo(px, py + ph / 2); c.lineTo(px + ph / 2, py); c.lineTo(px + pw - ph / 2, py); c.lineTo(px + pw, py + ph / 2); c.lineTo(px + pw - ph / 2, py + ph); c.lineTo(px + ph / 2, py + ph); }
    else { c.moveTo(px + pw / 2, py); c.lineTo(px + pw, py + pw / 2); c.lineTo(px + pw, py + ph - pw / 2); c.lineTo(px + pw / 2, py + ph); c.lineTo(px, py + ph - pw / 2); c.lineTo(px, py + pw / 2); }
    c.closePath(); c.fill();
  }
}
function segNum(c, str, x, y, w, h, on, off, gap = 0.28, digits = null) {
  str = String(str);
  if (digits) str = str.padStart(digits, " ");
  for (let i = 0; i < str.length; i++) seg7(c, str[i], x + i * w * (1 + gap), y, w, h, on, off);
}
function drawLCD(c, d, th, t) {
  const on = th.text, off = th.lcdOff;
  c.fillStyle = "#111"; c.fillRect(0, 0, W, H);
  // cadre + vitre retroeclairee
  rr(c, 10, 10, W - 20, H - 20, 18); c.fillStyle = "#1e1e1e"; c.fill();
  const g = c.createRadialGradient(W / 2, H / 2, 60, W / 2, H / 2, 600);
  g.addColorStop(0, th.backlight); g.addColorStop(1, th.bg);
  rr(c, 28, 28, W - 56, H - 56, 10); c.fillStyle = g; c.fill();
  // bargraphe RPM
  const segs = 40, fr = clamp(rpmFrac(d), 0, 1), max = d.maxRpm > 500 ? d.maxRpm : 8000;
  for (let i = 0; i < segs; i++) {
    const x = 50 + i * 22.5, hh = 18 + i * 1.3;
    c.fillStyle = (i / segs < fr) ? on : off;
    if (i / segs > 0.9 && i / segs < fr && Math.floor(t * 8) % 2) c.fillStyle = off;
    c.fillRect(x, 120 - hh, 17, hh);
  }
  c.font = "600 14px " + FONTS.mono; c.fillStyle = on; c.textAlign = "center";
  for (let k = 0; k <= Math.floor(max / 1000); k++) c.fillText(String(k), 50 + (k * 1000 / max) * 900, 138);
  text(c, "x1000 RPM", 940, 40, 13, on, FONTS.mono, "right", "600");
  // rapport
  seg7(c, gearTxt(d.gear), 420, 160, 120, 210, on, off);
  // vitesse
  text(c, "KM/H", 70, 165, 16, on, FONTS.mono, "left");
  segNum(c, Math.round(d.speed), 60, 180, 70, 120, on, off, 0.3, 3);
  // donnees droite
  const rows = [["EAU", d.water], ["HUILE", d.oil], ["FUEL", d.fuel]];
  rows.forEach(([l, v], i) => {
    const y = 160 + i * 75;
    text(c, l, 620, y + 28, 18, on, FONTS.mono, "left");
    segNum(c, v === null || v === undefined ? "---" : Math.round(v), 760, y, 36, 58, on, off, 0.3, 3);
  });
  // bas : chrono
  text(c, "TEMPS", 70, 345, 16, on, FONTS.mono, "left");
  text(c, fmtTime(d.cur), 70, 385, 40, on, FONTS.mono, "left", "700");
  if (d.limiter) text(c, "PIT", 600, 395, 30, on, FONTS.mono, "left");
  if (d.lights) text(c, "◐", 900, 395, 32, on, FONTS.mono, "left");
}

/* ---------- famille analogique (compteurs a aiguille) ---------- */
function gauge(c, cx, cy, r, val, max, step, th, opts) {
  const a0 = Math.PI * 0.75, a1 = Math.PI * 2.25, ang = v => a0 + (a1 - a0) * clamp(v / max, 0, 1.02);
  c.beginPath(); c.arc(cx, cy, r + 14, 0, Math.PI * 2); c.fillStyle = th.bezel; c.fill();
  c.beginPath(); c.arc(cx, cy, r + 4, 0, Math.PI * 2); c.fillStyle = "#000"; c.fill();
  c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = th.face; c.fill();
  if (opts.red) { c.beginPath(); c.arc(cx, cy, r - 12, ang(opts.red), a1); c.lineWidth = 14; c.strokeStyle = th.red; c.stroke(); }
  const fnt = FONTS[th.font] || FONTS.sans;
  for (let v = 0; v <= max + 1e-6; v += step / 2) {
    const a = ang(v), major = Math.abs(v / step - Math.round(v / step)) < 1e-6;
    const r1 = r - 4, r2 = r - (major ? 26 : 16);
    c.beginPath(); c.moveTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1); c.lineTo(cx + Math.cos(a) * r2, cy + Math.sin(a) * r2);
    c.lineWidth = major ? 4 : 2; c.strokeStyle = th.ink; c.stroke();
    if (major) text(c, String(Math.round(v / (opts.div || 1))), cx + Math.cos(a) * (r - 48), cy + Math.sin(a) * (r - 48), r * 0.15, th.ink, fnt);
  }
  text(c, opts.label, cx, cy + r * 0.38, r * 0.1, th.ink, fnt, "center", "600");
  if (opts.sub) text(c, opts.sub, cx, cy + r * 0.52, r * 0.085, th.ink, fnt, "center", "400");
  const a = ang(val);
  c.save(); c.shadowColor = "rgba(0,0,0,0.6)"; c.shadowBlur = 8;
  c.beginPath(); c.moveTo(cx - Math.cos(a) * 20, cy - Math.sin(a) * 20); c.lineTo(cx + Math.cos(a) * (r - 18), cy + Math.sin(a) * (r - 18));
  c.lineWidth = 6; c.strokeStyle = th.needle; c.lineCap = "round"; c.stroke(); c.restore();
  c.beginPath(); c.arc(cx, cy, 16, 0, Math.PI * 2); c.fillStyle = "#222"; c.fill();
}
function miniGauge(c, cx, cy, r, frac, label, th, warn) {
  const a0 = Math.PI * 1.15, a1 = Math.PI * 1.85, a = a0 + (a1 - a0) * clamp(frac, 0, 1);
  c.beginPath(); c.arc(cx, cy, r + 8, 0, Math.PI * 2); c.fillStyle = th.bezel; c.fill();
  c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = th.face; c.fill();
  c.beginPath(); c.arc(cx, cy, r - 10, a0, a1); c.lineWidth = 4; c.strokeStyle = th.ink; c.stroke();
  c.beginPath(); c.arc(cx, cy, r - 10, a0 + (a1 - a0) * 0.82, a1); c.lineWidth = 6; c.strokeStyle = th.red; c.stroke();
  text(c, label, cx, cy + r * 0.35, r * 0.24, th.ink, FONTS[th.font] || FONTS.sans, "center", "600");
  c.beginPath(); c.moveTo(cx, cy); c.lineTo(cx + Math.cos(a) * (r - 8), cy + Math.sin(a) * (r - 8));
  c.lineWidth = 4; c.strokeStyle = warn ? th.red : th.needle; c.stroke();
  c.beginPath(); c.arc(cx, cy, 7, 0, Math.PI * 2); c.fillStyle = "#222"; c.fill();
}
function lamp(c, x, y, on, col, label, th) {
  c.beginPath(); c.arc(x, y, 13, 0, Math.PI * 2); c.fillStyle = on ? col : "#202020";
  if (on) { c.shadowColor = col; c.shadowBlur = 20; } c.fill(); c.shadowBlur = 0;
  text(c, label, x, y + 26, 12, th.accent, FONTS.sans, "center", "600");
}
function drawAnalog(c, d, th, t) {
  const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "#161616"); g.addColorStop(1, "#050505");
  c.fillStyle = g; c.fillRect(0, 0, W, H);
  const tmax = th.tachMax || 8000, red = d.maxRpm > 500 ? Math.min(d.maxRpm * 0.95, tmax) : tmax * 0.85;
  gauge(c, 330, 228, 200, d.rpm, tmax, 1000, th, { red, label: "RPM", sub: "x1000", div: 1000 });
  const smax = th.speedMax || 220;
  gauge(c, 720, 250, 150, d.speed, smax, smax > 200 ? 40 : 20, th, { label: "km/h" });
  miniGauge(c, 70, 110, 52, ((d.water || 40) - 40) / 90, "°C", th, d.water > 105);
  miniGauge(c, 70, 250, 52, d.fuelCap ? d.fuel / d.fuelCap : 0, "FUEL", th, d.fuelCap && d.fuel / d.fuelCap < 0.1);
  miniGauge(c, 930, 100, 52, ((d.oil || d.water || 40) - 40) / 100, "OIL", th, false);
  // petit afficheur de rapport discret (aide sim)
  rr(c, 300, 370, 60, 46, 8); c.fillStyle = "#000"; c.fill();
  text(c, gearTxt(d.gear), 330, 395, 36, th.accent, FONTS.cond, "center", "800");
  lamp(c, 40, 400, d.lights, "#21e05d", "FEUX", th);
  lamp(c, 100, 400, d.limiter, "#ffb000", "LIM", th);
  lamp(c, 160, 400, rpmFrac(d) > 0.97 && Math.floor(t * 10) % 2 === 0, "#ff2a1a", "SHIFT", th);
  text(c, fmtTime(d.cur), 940, 420, 26, th.accent, FONTS.mono, "right", "600");
}

/* ---------- ecran d'attente ---------- */
function drawWaiting(c, t, info) {
  c.fillStyle = "#05070a"; c.fillRect(0, 0, W, H);
  const a = (Math.sin(t * 2) + 1) / 2;
  const lg = drawWaiting.logo || (drawWaiting.logo = Object.assign(new Image(), { src: "img/rsc_logo_w.png" }));   // logo RSC (RallySimCrew)
  if (lg.complete && lg.naturalWidth) { const h = 170, w = h * lg.naturalWidth / lg.naturalHeight; c.drawImage(lg, W / 2 - w / 2, 18, w, h); }
  else text(c, "RSC DASHBOARD", W / 2, 150, 64, "#ffffff", FONTS.cond, "center", "800");
  text(c, "En attente du jeu…", W / 2, 230, 30, `rgba(63,208,255,${0.4 + 0.6 * a})`, FONTS.sans, "center", "600");
  text(c, info || "AC · ACC · AC Rally · LMU · AMS2 · RaceRoom", W / 2, 290, 20, "#8899aa", FONTS.sans, "center", "400");
}

/* ---------- famille "bandes" (ecran plein shift-light, type Rally2 Hyundai) ----------
   Bandes verticales symetriques qui s'allument des bords vers le centre, rapport dans un carre,
   regime en chiffres dessous. theme.bands = couleurs des bords vers le centre. */
function drawBands(c, d, th, t) {
  const bands = th.bands || ["#dff3cf", "#dff3cf", "#fbf7c6", "#fbf7c6", "#f6b3ad"];
  const n = bands.length, f = rpmFrac(d);
  const start = th.start || 0.6, shift = d.shiftRpm && d.maxRpm ? clamp(d.shiftRpm / d.maxRpm, 0.85, 0.99) : (th.shift || 0.96);
  const flash = d.limiter ? Math.floor(t * 4) % 2 === 0 : f >= shift + 0.015 ? Math.floor(t * 10) % 2 === 0 : false;
  const blink = d.limiter || f >= shift + 0.015;
  const lit = blink ? (flash ? n : 0) : Math.round(clamp((f - start) / (shift - start), 0, 1) * n);
  c.fillStyle = th.bg || "#050505"; c.fillRect(0, 0, W, H);
  // largeur : bandes laterales egales, la derniere (centre) occupe le reste
  const side = (th.sideW || 0.12) * W, centerW = W - 2 * side * (n - 1);
  for (let i = 0; i < n; i++) {
    const on = i < lit;
    let col = on ? bands[i] : (th.off || "#0d0d0d");
    if (on && d.limiter) col = th.limiterCol || "#7fb4ff";
    c.fillStyle = col;
    if (i < n - 1) {
      c.fillRect(i * side, 0, side + 1, H);
      c.fillRect(W - (i + 1) * side - 1, 0, side + 1, H);
    } else c.fillRect((n - 1) * side, 0, centerW, H);
  }
  // separations fines entre bandes (pas de voile blanc : couleurs pleines)
  c.fillStyle = "rgba(0,0,0,0.55)";
  for (let i = 1; i < n; i++) { c.fillRect(i * side - 1, 0, 3, H); c.fillRect(W - i * side - 2, 0, 3, H); }
  // carre du rapport
  const bs = th.boxSize || 200, bx = W / 2 - bs / 2, by = (th.boxY || 70);
  c.fillStyle = th.box || "#b3261a"; c.fillRect(bx, by, bs, bs);
  c.strokeStyle = "rgba(0,0,0,0.35)"; c.lineWidth = 4; c.strokeRect(bx, by, bs, bs);
  c.save(); c.shadowColor = th.gear; c.shadowBlur = 14;
  text(c, gearTxt(d.gear), W / 2, by + bs / 2 + 8, bs * 0.86, th.gear || "#7ce000", FONTS.cond, "center", "800");
  c.restore();
  // regime en chiffres
  c.save(); c.shadowColor = "rgba(0,0,0,0.8)"; c.shadowBlur = 6;
  text(c, String(Math.round(d.rpm)), W / 2, by + bs + 62, th.rpmSize || 64, th.text || "#ffffff", FONTS.cond, "center", "800");
  c.restore();
}

/* ---------- famille "grille" (ecran GT3 a cases, type BMW M4 GT3) ----------
   Coordonnees prises sur l'ecran reel (760 x 445), mises a l'echelle ; barres de shift a droite. */
const fuelTrack = { start: null };
function drawGrid(c, d, th, t) {
  const SX = 940 / 760, SY = 450 / 445, X = x => (x - 20) * SX, Y = y => (y - 35) * SY;
  const f = FONTS.mono, br = th.border || "#9a9a9a", tx = th.text || "#e8e8e8";
  c.fillStyle = th.bg || "#2a2a2a"; c.fillRect(0, 0, W, H);
  const cell = (x1, y1, x2, y2, fill) => {
    const x = X(x1), y = Y(y1), w = X(x2) - x, h = Y(y2) - y;
    if (fill) { c.fillStyle = fill; c.fillRect(x, y, w, h); }
    c.strokeStyle = br; c.lineWidth = 2; c.strokeRect(x, y, w, h);
    return [x, y, w, h];
  };
  const lbl = (s, x, y, size = 19, col = tx) => text(c, s, X(x), Y(y), size, col, f, "center", "500");
  // pressions pneus
  cell(25, 40, 252, 228);
  lbl("TYRE PRESSURE", 138, 57);
  [[28, 73, 136, 148], [139, 73, 250, 148], [28, 150, 136, 225], [139, 150, 250, 225]].forEach((r, i) => {
    const tt = d.tyreT[i], col = tt === null || tt === undefined ? th.tyre : tt < 65 ? th.tyre : tt < 100 ? "#2fbf3a" : "#e02a1a";
    const [x, y, w, h] = cell(...r, col);
    const p = d.tyreP[i];
    text(c, p ? p.toFixed(p > 5 ? 1 : 2) : "-.--", x + w / 2, y + h / 2 + 2, 42, "#1d1d1d", f, "center", "500");
  });
  // rapport + vitesse
  lbl("GEAR", 395, 63, 20);
  c.save(); c.lineWidth = 3; c.strokeStyle = "#0a5a0a";
  text(c, gearTxt(d.gear), X(395), Y(138), 120, th.gear || "#22e022", f, "center", "700"); c.restore();
  text(c, num(d.speed, 0), X(392), Y(252), 92, "#d8d8d8", f, "center", "500");
  // tuiles ALS / MAP / TC / ABS
  const tile = (x1, x2, title, val, col, active) => {
    const [x, y, w] = cell(x1, 45, x2, 128, col);
    if (active) { c.fillStyle = "rgba(255,255,255,0.35)"; c.fillRect(x, y, w, Y(128) - y); }
    text(c, title, x + w / 2, Y(62), 20, "#fff", f, "center", "500");
    text(c, val, x + w / 2, Y(103), 50, "#fff", f, "center", "500");
  };
  const [ax, ay, aw] = cell(458, 45, 535, 75, "#4fd6df");
  text(c, "ALS", ax + aw / 2, ay + 18, 19, "#1d1d1d", f, "center", "500");
  cell(458, 75, 535, 128, "#e2e2e2");
  text(c, d.turbo ? d.turbo.toFixed(1) : "OFF", X(496), Y(103), 34, "#333", f, "center", "500");
  tile(538, 615, "MAP", num(d.map), "#e01a1a");
  tile(618, 697, "TC", num(d.tc), "#1a2ee0", d.tcActive && Math.floor(t * 8) % 2);
  tile(700, 778, "ABS", num(d.abs), "#38b038", d.absActive && Math.floor(t * 8) % 2);
  // PSL (limiteur stand)
  if (d.limiter) { cell(455, 140, 528, 183, "#e010e0"); text(c, "PSL", X(491), Y(163), 32, "#fff", f, "center", "500"); }
  // temps
  const boxT = (x1, y1, x2, y2, title, val, col) => {
    const [x, y, w, h] = cell(x1, y1, x2, y2);
    text(c, title, x + w / 2, y + 18, 19, tx, f, "center", "500");
    text(c, val, x + w / 2, y + h * 0.66, Math.min(44, h * 0.5), col || tx, f, "center", "500");
  };
  const t2 = s => { if (s === null || s === undefined || s <= 0) return "00:00:00";
    const m = Math.floor(s / 60), r = s - m * 60, cs = Math.min(99, Math.round((r % 1) * 100));
    return String(m).padStart(2, "0") + ":" + String(Math.floor(r)).padStart(2, "0") + ":" + String(cs).padStart(2, "0"); };
  const dl = d.delta;
  boxT(563, 143, 775, 220, "GAIN/LOSS", dl === null || dl === undefined ? "00:00" : (dl > 0 ? "+" : "-") + Math.abs(dl).toFixed(2).padStart(5, "0").replace(".", ":"),
    dl === null || dl === undefined ? null : dl > 0 ? "#ff5a4a" : "#4cff6a");
  boxT(560, 227, 770, 303, "LAST LAP", t2(d.last));
  boxT(557, 308, 765, 374, "BEST LAP", t2(d.best));
  // carburant
  if (fuelTrack.start === null || d.fuel > fuelTrack.start + 0.5) fuelTrack.start = d.fuel;
  boxT(25, 232, 187, 302, "LAP FUEL", d.fuelPerLap ? d.fuelPerLap.toFixed(2) : "-.---");
  boxT(25, 305, 187, 376, "FUEL USED", (fuelTrack.start - d.fuel).toFixed(1));
  // ligne du bas
  const avgT = d.tyreT.filter(v => v !== null && v !== undefined);
  boxT(25, 380, 187, 460, "TYRE", avgT.length ? Math.round(avgT.reduce((a, b) => a + b, 0) / avgT.length) + "°" : "DRY");
  const [ex, ey, ew, eh] = cell(192, 380, 400, 460);
  text(c, "EAU   : " + num(d.water, 0) + "°", ex + 14, ey + eh * 0.32, 24, tx, f, "left", "500");
  text(c, "HUILE : " + num(d.oil, 0) + "°", ex + 14, ey + eh * 0.72, 24, tx, f, "left", "500");
  boxT(404, 380, 518, 460, "BRKB", num(d.bb, 1));
  boxT(521, 380, 600, 460, "POS", String(d.pos || "-"));
  boxT(603, 380, 678, 460, "LAP", String(d.lap || 0));
  boxT(681, 380, 760, 460, "MIN", d.sessionLeft ? String(Math.floor(d.sessionLeft / 60)).padStart(2, "0") : "00");
  // barres de shift verticales (bord droit)
  const cols = ledColors(d, 5, "lr", t);
  for (let i = 0; i < 5; i++) {
    const y = 40 + i * 52, col = cols[i];
    c.fillStyle = col ? (th.shiftCol || "#ffffff") : "#3a3a3a";
    if (col && cols.every(Boolean)) c.fillStyle = col;
    if (col) { c.shadowColor = c.fillStyle; c.shadowBlur = 16; }
    rr(c, 962, y, 30, 12, 3); c.fill(); c.shadowBlur = 0;
  }
}

const FAMILIES = { gt3: drawGT3, rally: drawRally, lcd: drawLCD, analog: drawAnalog, bands: drawBands, grid: drawGrid };
window.RSIM = { W, H, FAMILIES, drawWaiting };

;

/* ======================= custom.js ======================= */
/* RSIM Dash - moteur des dashboards personnalises (crees dans l'editeur).
   Un dashboard = { id, name, bg, fonts:[], pages:[ { name, widgets:[...] } ] }
   Chaque widget : { id, type, x, y, w, h, ...proprietes }  (toile logique 1000 x 450) */
"use strict";
(function () {
  const W = 1000, H = 450;

  /* ---- polices proposees (Google Fonts, repli systeme si pas d'internet) ---- */
  /* d273 : polices en plus (chargees une par une : une police absente ne bloque pas les autres) + polices RSC (fichiers de l'appli) */
  const EXTRA_FONTS = ["Anton", "Oswald", "Montserrat", "Poppins", "Inter", "Lato", "Kanit", "Titillium Web", "Racing Sans One", "Black Ops One", "Bungee", "Archivo Black", "Saira", "Sarpanch",
    "Quantico", "Electrolize", "Aldrich", "Jura", "Play", "Righteous", "Staatliches", "Big Shoulders Display", "Changa", "Fjalla One", "Barlow", "Squada One", "Turret Road", "VT323",
    "Press Start 2P", "Major Mono Display", "Nova Mono", "Syncopate", "Bai Jamjuree", "Goldman", "Tomorrow", "Iceland", "Wallpoet", "Monoton", "Space Grotesk", "Sora", "Lexend", "Unbounded"];
  const FONT_BASE = ((document.currentScript && document.currentScript.src) || "").replace(/[^\/]*$/, "");
  const FONT_LIST = ["Roboto", "Roboto Mono", "Roboto Condensed", "Orbitron", "Rajdhani", "Oxanium", "Share Tech Mono",
    "Michroma", "Bebas Neue", "Exo 2", "Teko", "Saira Condensed", "Russo One", "Chakra Petch", "Audiowide",
    "Barlow Condensed", "JetBrains Mono", "Arial", "Georgia", "Courier New", "7 Segments", "7 Segments penchés", "Matrice LED",
    "RSC Titre", "RSC Texte"].concat(EXTRA_FONTS);
  const SYSTEM = ["Arial", "Georgia", "Courier New", "7 Segments", "7 Segments penchés", "Matrice LED", "RSC Titre", "RSC Texte"].concat(EXTRA_FONTS);
  /* polices numeriques dessinees (comme l'afficheur de rapport) : chiffres, - . : et quelques lettres */
  const DIGI = { "7 Segments": "seg", "7 Segments penchés": "segi", "Matrice LED": "dot" };
  const SG = { "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
    "-": "g", "_": "d", " ": "", "A": "abcefg", "B": "cdefg", "C": "adef", "D": "bcdeg", "E": "adefg", "F": "aefg", "G": "acdef", "H": "bcefg", "I": "ef",
    "J": "bcde", "L": "def", "N": "ceg", "O": "cdeg", "P": "abefg", "R": "eg", "S": "afgcd", "T": "defg", "U": "bcdef", "Y": "bcdfg", "°": "abfg" };
  function digiW(s, size, kind) { let n = 0; for (const ch of String(s)) n += ch === "." || ch === ":" ? 0.25 : 0.62; return n * size * (kind === "dot" ? 0.95 : 1); }
  function digi(c, s, x, y, size, color, align, glow, kind) {
    s = String(s).toUpperCase(); const tw = digiW(s, size, kind), h = size * 0.92, cw = size * 0.5, gap = size * 0.12;
    let px = align === "left" ? x : align === "right" ? x - tw : x - tw / 2; const top = y - h / 2;
    c.save(); c.fillStyle = color; if (glow) { c.shadowColor = color; c.shadowBlur = glow; }
    if (kind === "segi") { c.translate(x, y); c.transform(1, 0, -0.1, 1, 0, 0); c.translate(-x, -y); }
    const t = cw * 0.2;
    for (const ch of s) {
      if (ch === "." || ch === ":") { const r = t * 0.55, mx = px + size * 0.12;
        if (ch === ":") { c.beginPath(); c.arc(mx, top + h * 0.3, r, 0, 7); c.arc(mx, top + h * 0.7, r, 0, 7); c.fill(); }
        else { c.beginPath(); c.arc(mx, top + h - r, r, 0, 7); c.fill(); }
        px += size * 0.25; continue; }
      if (kind === "dot") {                                       // matrice 5x7
        const cs = Math.min(cw / 5, h / 7) * 1.18, ox = px, oy = top + (h - cs * 7) / 2;
        const rows = DOT7[ch] || (ch === " " ? null : DOT7["-"]);
        if (rows) for (let yy = 0; yy < 7; yy++) for (let xx = 0; xx < 5; xx++) {
          const on = rows[yy][xx] === "1"; c.globalAlpha = on ? 1 : 0.07; c.beginPath(); c.arc(ox + cs * (xx + 0.5), oy + cs * (yy + 0.5), cs * 0.38, 0, 7); c.fill(); }
        c.globalAlpha = 1; px += size * 0.62 * 0.95; continue; }
      const on = SG[ch] !== undefined ? SG[ch] : "", sx = px, sy = top, w = cw, hh = h;
      const P = { a: [sx + t, sy, w - 2 * t, t], d: [sx + t, sy + hh - t, w - 2 * t, t], g: [sx + t, sy + hh / 2 - t / 2, w - 2 * t, t],
        f: [sx, sy + t, t, hh / 2 - t * 1.5], b: [sx + w - t, sy + t, t, hh / 2 - t * 1.5], e: [sx, sy + hh / 2 + t / 2, t, hh / 2 - t * 1.5], c: [sx + w - t, sy + hh / 2 + t / 2, t, hh / 2 - t * 1.5] };
      for (const k of "abcdefg") { const [qx, qy, pw, ph] = P[k], lit = on.includes(k);
        c.globalAlpha = lit ? 1 : 0.07; c.shadowBlur = lit ? (glow || 0) : 0; c.beginPath();
        if (pw > ph) { c.moveTo(qx, qy + ph / 2); c.lineTo(qx + ph / 2, qy); c.lineTo(qx + pw - ph / 2, qy); c.lineTo(qx + pw, qy + ph / 2); c.lineTo(qx + pw - ph / 2, qy + ph); c.lineTo(qx + ph / 2, qy + ph); }
        else { c.moveTo(qx + pw / 2, qy); c.lineTo(qx + pw, qy + pw / 2); c.lineTo(qx + pw, qy + ph - pw / 2); c.lineTo(qx + pw / 2, qy + ph); c.lineTo(qx, qy + ph - pw / 2); c.lineTo(qx, qy + pw / 2); }
        c.closePath(); c.fill(); }
      c.globalAlpha = 1; px += cw + gap;
    }
    c.restore();
  }
  const DOT7 = { "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"], "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"], "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"], "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"], "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"], "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"], "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"], "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"], "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"], "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"] };
  function loadFonts() {
    if (document.getElementById("rsim-gfonts")) return;
    const fams = FONT_LIST.filter(f => !SYSTEM.includes(f)).map(f => "family=" + f.replace(/ /g, "+") + ":wght@400;700");
    const l = document.createElement("link"); l.id = "rsim-gfonts"; l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?" + fams.join("&") + "&display=swap";
    document.head.appendChild(l);
    EXTRA_FONTS.forEach(f => { const e = document.createElement("link"); e.rel = "stylesheet"; e.href = "https://fonts.googleapis.com/css2?family=" + f.replace(/ /g, "+") + "&display=swap"; document.head.appendChild(e); });
    const st = document.createElement("style");                    // polices RSC (logo / titres de l'appli)
    st.textContent = '@font-face{font-family:"RSC Titre";src:url("' + FONT_BASE + 'fonts/rsc/RSC-Titre.woff2") format("woff2");font-weight:100 900;font-display:swap}' +
      '@font-face{font-family:"RSC Texte";src:url("' + FONT_BASE + 'fonts/rsc/RSC-Texte.woff2") format("woff2");font-weight:100 900;font-display:swap}';
    document.head.appendChild(st);
  }
  const fontCss = (f, size, bold) => { const it = /^i:/.test(f || ""); if (it) f = f.slice(2);          // "i:Police" = italique (themes SimHub)
    return `${it ? "italic " : ""}${bold ? 700 : 400} ${size}px "${f || "Roboto"}", "Roboto", Arial, sans-serif`; };

  /* ---- telemetrie disponible pour les liaisons ---- */
  const FIELDS = [
    ["gear", "Rapport"], ["rpm", "Régime (tr/min)"], ["rpmPct", "Régime (% du max)"], ["maxRpm", "Régime max"],
    ["speed", "Vitesse km/h"], ["throttle", "Accélérateur (0-1)"], ["brake", "Frein (0-1)"], ["clutch", "Embrayage (0-1)"],
    ["fuel", "Carburant (L)"], ["fuelCap", "Capacité réservoir"], ["fuelPerLap", "Conso / tour"], ["fuelLaps", "Tours restants (fuel)"],
    ["tc", "TC"], ["abs", "ABS"], ["sct", "SCT (compteur des boutons)"], ["map", "Map moteur"], ["bb", "Répartition frein %"],
    ["water", "Temp. eau"], ["oil", "Temp. huile"], ["turbo", "Turbo (bar)"],
    ["lap", "Tour"], ["pos", "Position"], ["cur", "Tour en cours"], ["last", "Dernier tour"], ["best", "Meilleur tour"],
    ["delta", "Delta"], ["sessionLeft", "Temps session restant (s)"],
    ["tyreT.0", "Temp pneu AVG"], ["tyreT.1", "Temp pneu AVD"], ["tyreT.2", "Temp pneu ARG"], ["tyreT.3", "Temp pneu ARD"],
    ["tyreP.0", "Pression AVG"], ["tyreP.1", "Pression AVD"], ["tyreP.2", "Pression ARG"], ["tyreP.3", "Pression ARD"],
    ["brakeT.0", "Temp frein AVG"], ["brakeT.1", "Temp frein AVD"], ["brakeT.2", "Temp frein ARG"], ["brakeT.3", "Temp frein ARD"],
    ["tyreWear.0", "Usure AVG"], ["tyreWear.1", "Usure AVD"], ["tyreWear.2", "Usure ARG"], ["tyreWear.3", "Usure ARD"],
    ["limiter", "Limiteur stand (0/1)"], ["lights", "Phares (0/1)"], ["tcActive", "TC actif (0/1)"], ["absActive", "ABS actif (0/1)"],
    ["fps", "FPS du jeu"], ["fpsLow", "FPS 1 % bas"], ["ffbPct", "FFB %"], ["numCars", "Nombre de voitures"], ["lapsDone", "Tours faits"], ["sessionLabel", "Type de séance (FR)"], ["session", "Type de session"], ["airT", "Temp air"], ["roadT", "Temp piste"],
    ["flagYellow", "Drapeau jaune (0/1)"], ["flagBlue", "Drapeau bleu (0/1)"], ["fuelPerLap", "Conso / tour"], ["fuelLaps", "Tours d'essence"],
    ["inPit", "Aux stands (0/1)"], ["car", "Nom voiture"], ["game", "Jeu"], ["page", "N° page"],
  ];
  const ODO = { trip: 0, base: (() => { try { return +localStorage.getItem("rsimOdo") || 0; } catch (e) { return 0; } })(), at: 0, saved: 0, fuel0: null };
  function odoTick(d) { const n = performance.now(); if (ODO.at && d && d.connected !== false) { const dt = Math.min(0.5, (n - ODO.at) / 1000); ODO.trip += Math.max(0, +d.speed || 0) * dt / 3600; }
    ODO.at = n; if (d && ODO.fuel0 == null && d.fuel > 0) ODO.fuel0 = d.fuel;
    if (n - ODO.saved > 10000) { ODO.saved = n; try { localStorage.setItem("rsimOdo", String(ODO.base + ODO.trip)); } catch (e) {} } }
  function val(d, key) {
    if (!key) return null;
    if (key === "rpmPct") return d.maxRpm > 0 ? d.rpm / d.maxRpm * 100 : null;
    if (key === "page") return (d._page || 0) + 1;
    if (key === "gearS") { const g = +d.gear; return isNaN(g) ? "" : "S" + (g < 0 ? "R" : g === 0 ? "N" : g); }
    if (key === "gearM") { const g = +d.gear; return isNaN(g) ? "" : g < 0 ? "R" : g === 0 ? "N" : (d.gearMode || "M") + g; }
    if (key === "fuelFrac") return d.fuelCap > 0 && !isNaN(+d.fuel) ? d.fuel / d.fuelCap : null;
    if (key === "trip" || key === "odo" || key === "odoTxt" || key === "tripTxt" || key === "rangeKm") {      // compteur kilometrique (calcule avec la vitesse)
      const O = ODO; if (key === "trip") return O.trip; if (key === "odo") return O.base + O.trip;
      if (key === "odoTxt") return String(Math.floor(O.base + O.trip)).padStart(6, "0"); if (key === "tripTxt") return O.trip.toFixed(1).padStart(6, "0");
      const lpk = d.fuelPerLap > 0 && d.trackLen > 0 ? d.fuelPerLap / (d.trackLen / 1000) : (O.trip > 1 && O.fuel0 > d.fuel ? (O.fuel0 - d.fuel) / O.trip : 0.09);
      return d.fuel > 0 ? Math.round(d.fuel / lpk) : 0; }
    if (key === "sessionLabel") return d.sessionName || d.session || "";
    if (key === "sessionName") { const x = String(d.session || ""); return /qual/i.test(x) ? "CLASSEMENT · QUALIFICATIONS" : /prac|test|warm|essai/i.test(x) ? "CLASSEMENT · ESSAIS"
      : "CLASSEMENT · COURSE"; }
    if (key === "gapAhead" || key === "gapBehind") {              // ecart avec la voiture devant / derriere (classement)
      const b = d.board || [], i = b.findIndex(r => r.me); if (i < 0) return null;
      if (key === "gapAhead") return i > 0 && b[i].i != null && !b[i].il ? b[i].i : null;
      const r = b[i + 1]; return r && r.i != null && !r.il ? r.i : null;
    }
    if (key.includes(".")) { const [k, i] = key.split("."); return d[k] ? d[k][isNaN(+i) ? i : +i] : null; }
    const v = d[key];
    return typeof v === "boolean" ? (v ? 1 : 0) : v;
  }
  const isNil = v => v === null || v === undefined || (typeof v === "number" && isNaN(v));

  /* ---- formats d'affichage ---- */
  function fmt(v, w) {
    const f = w.format || "num";
    if (f === "text") return isNil(v) ? "" : String(v);
    if (f === "gear") return isNil(v) ? "-" : v < 0 ? "R" : v === 0 ? "N" : String(v);
    if (isNil(v)) return w.empty !== undefined ? w.empty : "--";
    if (f === "time" || f === "time2") {
      if (v <= 0) return f === "time" ? "-:--.---" : "--:--:--";
      const m = Math.floor(v / 60), r = v - m * 60;
      if (f === "time2") return String(m).padStart(2, "0") + ":" + String(Math.floor(r)).padStart(2, "0") + ":" + String(Math.min(99, Math.round((r % 1) * 100))).padStart(2, "0");
      return m + ":" + (r < 10 ? "0" : "") + r.toFixed(3);
    }
    if (f === "clock") { v = Math.max(0, Math.floor(v)); const h = Math.floor(v / 3600), m = Math.floor(v % 3600 / 60), s = v % 60;
      return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(s).padStart(2, "0"); }
    if (f === "delta") return (v > 0 ? "+" : v < 0 ? "-" : "") + Math.abs(v).toFixed(w.decimals ?? 2);
    if (f === "pct") v = v * 100;
    if (f === "onoff") return v ? (w.onText || "ON") : (w.offText || "OFF");
    return Number(v).toFixed(w.decimals ?? 0);
  }

  /* ---- regles : [{field?, op, v, color, bg, blink}] -> premiere qui matche ---- */
  function test(a, op, b) {
    if (isNil(a)) return op === "nil";
    switch (op) { case ">": return a > b; case ">=": return a >= b; case "<": return a < b; case "<=": return a <= b;
      case "==": return a == b; case "!=": return a != b; default: return false; }
  }
  function rule(w, d, v, t) {
    for (const r of w.rules || []) {
      const a = r.field ? val(d, r.field) : v;
      if (test(a, r.op, +r.v)) {
        if (r.blink && Math.floor(t * 6) % 2) return { blinkOff: true, ...r };
        return r;
      }
    }
    return null;
  }
  function visible(w, d) {
    if (!w.showIf || !w.showIf.field) return true;
    return test(val(d, w.showIf.field), w.showIf.op || "==", +w.showIf.v);
  }

  /* ---- primitives ---- */
  function rrect(c, x, y, w, h, r) {
    r = Math.max(0, Math.min(r || 0, w / 2, h / 2));
    c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath();
  }
  /* motif fibre de carbone (serge 2x2), cree une fois */
  let CARB = null;
  function carbonPat(c) {
    if (CARB === null) { try { const o = document.createElement("canvas"); o.width = o.height = 12; const x = o.getContext("2d");
      for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { const v = (i + j) % 2, g = v ? x.createLinearGradient(i * 6, 0, i * 6 + 6, 0) : x.createLinearGradient(0, j * 6, 0, j * 6 + 6);
        g.addColorStop(0, v ? "#0c0d0f" : "#16181c"); g.addColorStop(0.5, v ? "#2a2d33" : "#33373e"); g.addColorStop(1, v ? "#0c0d0f" : "#16181c"); x.fillStyle = g; x.fillRect(i * 6, j * 6, 6, 6); }
      CARB = o; } catch (e) { CARB = false; } }
    return CARB ? c.createPattern(CARB, "repeat") : null;
  }
  function frame(c, w, bg) {
    if (bg) { rrect(c, w.x, w.y, w.w, w.h, w.radius); c.fillStyle = bg; c.fill(); }
    if (w.border && w.borderW) { rrect(c, w.x, w.y, w.w, w.h, w.radius); c.lineWidth = w.borderW; c.strokeStyle = w.border; c.stroke(); }
  }
  function txt(c, s, x, y, font, size, color, align, bold, glow) {
    if (DIGI[font]) {                     // chiffres (et rapport N / R / P) en afficheur ; les titres en lettres restent lisibles
      if (/^[\d\s.:°-]*$/.test(String(s)) || /^[NRP]$/i.test(String(s))) { c.textAlign = align || "center"; return digi(c, s, x, y, size, color, align || "center", glow, DIGI[font]); }
      font = "Roboto Condensed"; bold = true;
    }
    c.font = fontCss(font, size, bold); c.fillStyle = color; c.textAlign = align || "center"; c.textBaseline = "middle";
    if (glow) { c.shadowColor = color; c.shadowBlur = glow; }
    c.fillText(s, x, y); c.shadowBlur = 0;
  }
  function alignX(w) { return w.align === "left" ? w.x + (w.pad ?? 10) : w.align === "right" ? w.x + w.w - (w.pad ?? 10) : w.x + w.w / 2; }

  function ledColors(d, w, t) {
    const n = w.count || 15, f = d.maxRpm > 0 ? d.rpm / d.maxRpm : 0;
    const start = w.start ?? 0.72, shift = w.shift ?? 0.965;
    const cols = [w.c1 || "#00e13c", w.c2 || "#ffd000", w.c3 || "#ff1a0d"], flashC = w.flash || "#2f7bff";
    if (d.limiter && w.limiterBlink !== false) return Array.from({ length: n }, (_, i) => (Math.floor(t * 4) + i) % 2 ? flashC : null);
    if (f >= shift + 0.01) return Array(n).fill(Math.floor(t * 10) % 2 ? flashC : null);
    const lit = Math.max(0, Math.min(1, (f - start) / (shift - start)));
    const out = Array(n).fill(null), z = (i, m) => cols[i < m * 0.4 ? 0 : i < m * 0.75 ? 1 : 2];
    if (w.mode === "center") { const half = Math.ceil(n / 2), on = Math.round(lit * half);
      for (let i = 0; i < on; i++) { out[i] = out[n - 1 - i] = z(i, half); } }
    else if (w.mode === "rl") { const on = Math.round(lit * n); for (let i = 0; i < on; i++) out[n - 1 - i] = z(i, n); }
    else { const on = Math.round(lit * n); for (let i = 0; i < on; i++) out[i] = z(i, n); }
    return out;
  }

  /* ---- rendu des widgets ---- */
  const roadCol = col => !col || /^#(e8edf2|7a828d)$/i.test(col) ? "#3a4049" : col;   // trace en gris fonce (anciens blanc / gris clair -> gris fonce)   // route en gris (l'ancien blanc par defaut devient gris)
  const R = {
    rect(c, w, d, t) { const r = rule(w, d, null, t); frame(c, w, r && r.bg ? r.bg : w.bg); },
    shape(c, w, d, t) {                   /* formes libres : rectangle arrondi, cercle, triangle, hexagone, losange, parallelogramme, chevron, fleche, etoile, ligne */
      const r = rule(w, d, null, t); if (r && r.blinkOff) return;
      const x = w.x, y = w.y, W_ = w.w, H_ = w.h, k = w.shape || "round", pts = a => { c.beginPath(); a.forEach(([u, v], i) => i ? c.lineTo(x + u * W_, y + v * H_) : c.moveTo(x + u * W_, y + v * H_)); c.closePath(); };
      const sk = Math.max(0, Math.min(0.45, (+w.skew || 25) / 100));
      if (k === "rect") { c.beginPath(); c.rect(x, y, W_, H_); }
      else if (k === "round") rrect(c, x, y, W_, H_, Math.min(+w.radius || 0, W_ / 2, H_ / 2));
      else if (k === "ellipse") { c.beginPath(); c.ellipse(x + W_ / 2, y + H_ / 2, W_ / 2, H_ / 2, 0, 0, Math.PI * 2); }
      else if (k === "triangle") pts([[0.5, 0], [1, 1], [0, 1]]);
      else if (k === "triangleR") pts([[0, 0], [1, 1], [0, 1]]);
      else if (k === "diamond") pts([[0.5, 0], [1, 0.5], [0.5, 1], [0, 0.5]]);
      else if (k === "hexagon") pts([[0.25, 0], [0.75, 0], [1, 0.5], [0.75, 1], [0.25, 1], [0, 0.5]]);
      else if (k === "octagon") pts([[0.3, 0], [0.7, 0], [1, 0.3], [1, 0.7], [0.7, 1], [0.3, 1], [0, 0.7], [0, 0.3]]);
      else if (k === "parallelogram") pts([[sk, 0], [1, 0], [1 - sk, 1], [0, 1]]);
      else if (k === "aero") { const u = Math.min(0.45, (+w.cut || 18) / W_), v = Math.min(0.45, (+w.cut || 18) / H_);     /* panneau course : coins coupes en biais */
        pts([[u, 0], [1, 0], [1, 1 - v], [1 - u, 1], [0, 1], [0, v]]); }
      else if (k === "trapeze") pts([[sk, 0], [1 - sk, 0], [1, 1], [0, 1]]);
      else if (k === "chevron") pts([[0, 0], [1 - sk, 0], [1, 0.5], [1 - sk, 1], [0, 1], [sk, 0.5]]);
      else if (k === "arrow") pts([[0, 0.3], [0.6, 0.3], [0.6, 0], [1, 0.5], [0.6, 1], [0.6, 0.7], [0, 0.7]]);
      else if (k === "star") { const a = []; for (let i = 0; i < 10; i++) { const ang = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? 0.2 : 0.5; a.push([0.5 + rr * Math.cos(ang), 0.5 + rr * Math.sin(ang) * (1 / 0.95)]); } pts(a); }
      else if (k === "checker" || k === "flag" || k === "wheel" || k === "flame") { R.symbol(c, w, k, (r && r.bg) || w.bg || "#fff"); return; }
      else if (k === "line") { c.beginPath(); c.moveTo(x, y + H_ / 2); c.lineTo(x + W_, y + H_ / 2); c.lineWidth = Math.max(1, +w.borderW || H_); c.lineCap = w.radius ? "round" : "butt";
        c.strokeStyle = (r && r.bg) || w.bg || "#fff"; c.stroke(); return; }
      let fill = (r && r.bg) || w.bg;
      if (fill && w.bg2) { const g = w.gradDir === "h" ? c.createLinearGradient(x, 0, x + W_, 0) : c.createLinearGradient(0, y, 0, y + H_); g.addColorStop(0, fill); g.addColorStop(1, w.bg2); fill = g; }
      if (fill && fill !== "transparent" && w.fill !== false) { if (w.glow) { c.shadowColor = w.bg; c.shadowBlur = +w.glow; } c.fillStyle = fill; c.fill(); c.shadowBlur = 0; }
      if (w.carbon) { const pat = carbonPat(c); if (pat) { c.save(); c.clip(); c.globalAlpha *= Math.max(0.1, Math.min(1, +w.carbon || 0.55)); c.fillStyle = pat; c.fillRect(x, y, W_, H_); c.restore(); } }   /* fibre de carbone */
      if (w.border && +w.borderW) { c.lineWidth = +w.borderW; c.strokeStyle = w.border; c.lineJoin = "round"; c.stroke(); }
    },

    label(c, w, d, t) {
      const r = rule(w, d, null, t); frame(c, w, r && r.bg ? r.bg : w.bg);
      if (r && r.blinkOff) return;
      txt(c, (w.field && val(d, w.field)) || w.text || "", alignX(w), w.y + w.h / 2, w.font, w.size || 20, (r && r.color) || w.color || "#fff", w.align, w.bold, w.glow);
    },

    value(c, w, d, t) {
      let v = val(d, w.field);
      if (w.counter && (isNil(v) || v === 0) && window.RSIMC && RSIMC.ctr) v = RSIMC.ctr.get(w.counter, w.cstart ?? 1);   // jeu muet : compteur tenu par les boutons +/-
      const r = rule(w, d, v, t);
      frame(c, w, r && r.bg ? r.bg : w.bg);
      const hasLabel = !!w.label, ly = w.y + (w.labelSize || 14) * 0.9 + 4;
      if (hasLabel) txt(c, w.label, w.labelAlign === "center" ? w.x + w.w / 2 : w.x + (w.pad ?? 10), ly, w.labelFont || w.font,
        w.labelSize || 14, w.labelColor || "#aaa", w.labelAlign === "center" ? "center" : "left", true);
      if (r && r.blinkOff) return;
      const s = (w.prefix || "") + fmt(v, w) + (w.suffix || "");
      const cy = hasLabel ? w.y + (w.h + (w.labelSize || 14)) / 2 + 2 : w.y + w.h / 2;
      let sz = w.size || 40;
      if (w.fit) { c.font = fontCss(w.font, sz, w.bold !== false); while (sz > 10 && c.measureText(s).width > w.w * 0.92) { sz -= 2; c.font = fontCss(w.font, sz, w.bold !== false); } }   // police large : on reduit
      txt(c, s, alignX(w), cy + (w.dyf || 0) * sz, w.font, sz, (r && r.color) || w.color || "#fff", w.align, w.bold !== false, w.glow);
    },

    pacenotes(c, w, d, t) {       // Mode Rally : prochaines notes du copilote (frame.pn) avec la distance qui reste
      frame(c, w, w.bg || "#0c0e11");
      const pn = d.pn, f = w.font || "Rajdhani", n = Math.max(1, Math.min(4, w.count || 3));
      if (!pn || !pn.next || !pn.next.length) { txt(c, pn ? "Pas de notes pour cette spéciale" : "Notes : Mode Rally", w.x + w.w / 2, w.y + w.h / 2, f, Math.round(w.h * 0.12), "#8a8f96", "center", true); return; }
      const rows = pn.next.slice(0, n), rh = w.h / n, pad = w.h * 0.03;
      rows.forEach((r_, i) => {
        const y = w.y + i * rh, first = i === 0, near = first && r_.in < (w.warn || 80);
        c.fillStyle = first ? (near ? (w.hot || "#e10600") : (w.accent || "#1f5bff")) : "rgba(255,255,255,0.06)";
        c.fillRect(w.x + pad, y + pad, w.w - 2 * pad, rh - 2 * pad);
        const lab = String(r_.t).toUpperCase(), base = Math.round(rh * (first ? 0.5 : 0.4)), dsz = Math.round(base * 0.75);
        const dst = Math.max(0, r_.in) + " m";
        c.font = "700 " + dsz + "px " + f; const dw = c.measureText(dst).width;
        let sz = base; c.font = "700 " + sz + "px " + f;                 // la note retrecit pour ne jamais toucher la distance
        const room = w.w * 0.9 - dw - w.w * 0.04;
        while (sz > 12 && c.measureText(lab).width > room) { sz -= 2; c.font = "700 " + sz + "px " + f; }
        txt(c, lab, w.x + w.w * 0.05, y + rh / 2, f, sz, first ? "#fff" : (w.color || "#d8d8d8"), "left", true);
        txt(c, dst, w.x + w.w * 0.95, y + rh / 2, f, dsz, first ? "#fff" : "#9aa3ad", "right", true);
        if (first && pn.len) { const k = Math.max(0, Math.min(1, 1 - r_.in / 250)); c.fillStyle = "rgba(255,255,255,0.85)"; c.fillRect(w.x + pad, y + rh - pad - 5, (w.w - 2 * pad) * k, 5); }
      });
    },

    board(c, w, d, t) {           // classement (frame.board) centre sur le joueur
      frame(c, w, w.bg || "#0c0e11");
      const rows = d.board || [], f = w.font || "Rajdhani", rh = w.rowH || 46, head = rh * 0.8;
      const x0 = w.x + 12, W2 = w.w - 24;
      if (!rows.length) {
        txt(c, w.empty || "Classement non disponible dans ce jeu", w.x + w.w / 2, w.y + w.h / 2 - 20, f, 30, "#9aa3ad", "center", true);
        if (d.pos) txt(c, "POSITION  P" + d.pos + (d.numCars ? " / " + d.numCars : ""), w.x + w.w / 2, w.y + w.h / 2 + 30, f, 40, "#fff", "center", true);
        return;
      }
      const n = Math.max(1, Math.floor((w.h - head - 10) / rh)), me = rows.findIndex(r => r.me);
      let s = w.mode === "top" ? 0 : Math.max(0, Math.min(rows.length - n, (me < 0 ? 0 : me) - Math.floor(n / 2)));
      const narrow = w.w < 700;                                   // petit tableau : pas de colonne "dernier tour"
      const cols = narrow ? { p: x0, n: x0 + W2 * 0.11, c: x0 + W2 * 0.55, g: x0 + W2 * 0.8, l: null }
                          : { p: x0, n: x0 + W2 * 0.09, c: x0 + W2 * 0.52, g: x0 + W2 * 0.79, l: x0 + W2 };
      const hy = w.y + head / 2 + 4, hs = rh * 0.42;
      txt(c, "P", cols.p, hy, f, hs, "#9aa3ad", "left", true); txt(c, "PILOTE", cols.n, hy, f, hs, "#9aa3ad", "left", true);
      txt(c, "CLASSE", cols.c, hy, f, hs, "#9aa3ad", "left", true); txt(c, w.gap === "int" ? "INTERV." : "ÉCART", cols.g, hy, f, hs, "#9aa3ad", "left", true);
      if (cols.l) txt(c, "DERNIER", cols.l, hy, f, hs, "#9aa3ad", "right", true);
      const CC = { hypercar: "#e10600", lmh: "#e10600", lmdh: "#e10600", lmp2: "#1f6bff", lmp3: "#8a2be2", lmgt3: "#16a34a", gt3: "#16a34a", gte: "#ff8c00", lmgte: "#ff8c00", gt4: "#a855f7" };
      const mb = String(w.meBg || ""), mm = /^#([0-9a-f]{6})$/i.exec(mb), meDark = mm && (0.299 * parseInt(mm[1].slice(0, 2), 16) + 0.587 * parseInt(mm[1].slice(2, 4), 16) + 0.114 * parseInt(mm[1].slice(4), 16)) / 255 > 0.6;
      const MT = meDark ? "#000" : "#fff";
      const lapT = v => { if (!(v > 0)) return "-:--.---"; const m = Math.floor(v / 60), r = v - m * 60; return m + ":" + (r < 10 ? "0" : "") + r.toFixed(3); };
      const quali = !/race|course/i.test(d.session || "race");          // qualif / essais : ecart au meilleur tour, colonne MEILLEUR
      for (let k = 0; k < n && s + k < rows.length; k++) {
        const r = rows[s + k], y = w.y + head + 6 + k * rh, cy = y + rh / 2, fs = rh * 0.52;
        if (r.me) { rrect(c, w.x + 4, y + 2, w.w - 8, rh - 4, 8); c.fillStyle = w.meBg || "rgba(255,90,20,.85)"; c.fill(); }
        else if (k % 2) { c.fillStyle = "rgba(255,255,255,.04)"; c.fillRect(w.x + 4, y + 2, w.w - 8, rh - 4); }
        txt(c, String(r.p || "-"), cols.p, cy, f, fs, r.me ? MT : "#fff", "left", true);
        let nm = String(r.n || "?"); c.font = fontCss(f, fs, true);
        while (nm.length > 3 && c.measureText(nm).width > cols.c - cols.n - 12) nm = nm.slice(0, -1);
        txt(c, nm + (r.pit ? "" : ""), cols.n, cy, f, fs, r.me ? MT : "#fff", "left", true);
        if (r.pit) { const pw = fs * 1.6; rrect(c, cols.c - pw - 10, cy - fs * 0.45, pw, fs * 0.9, 4); c.fillStyle = "#2f7bff"; c.fill(); txt(c, "PIT", cols.c - pw / 2 - 10, cy, f, fs * 0.6, "#fff", "center", true); }
        if (r.c) { const col = CC[String(r.c).toLowerCase().replace(/[^a-z0-9]/g, "")] || "#555b63", cw = W2 * (narrow ? 0.2 : 0.22);
          rrect(c, cols.c, cy - fs * 0.45, cw, fs * 0.9, 5); c.fillStyle = col; c.fill();
          let cn = String(r.c); c.font = fontCss(f, fs * 0.62, true); while (cn.length > 2 && c.measureText(cn).width > cw - 8) cn = cn.slice(0, -1);
          txt(c, cn, cols.c + cw / 2, cy, f, fs * 0.62, "#fff", "center", true); }
        let g;
        if (w.gap === "int") g = r.p === 1 ? "—" : r.il > 0 ? "+" + r.il + " T" : r.i != null ? "+" + r.i.toFixed(1) : "";
        else if (quali) { const b0 = rows.reduce((m, x) => x.b > 0 && (!m || x.b < m) ? x.b : m, 0); g = !(r.b > 0) ? "—" : r.b === b0 ? "MEILLEUR" : "+" + (r.b - b0).toFixed(3); }
        else g = r.p === 1 ? "LEADER" : r.gl > 0 ? "+" + r.gl + " T" : r.g != null ? "+" + r.g.toFixed(1) : (r.l != null ? r.l + " T" : "");
        txt(c, g, cols.g, cy, f, fs, r.me ? MT : "#ffd400", "left", true);
        if (cols.l) txt(c, lapT(quali ? r.b : r.last), cols.l, cy, f, fs * 0.9, r.me ? MT : quali ? "#c77dff" : "#cfd6de", "right", true);
      }
    },

    radar(c, w, d, t) {           // vue du dessus autour de ta voiture. Formes (radarStyle) : classic, round, box, spotter, rear
      const sty = w.radarStyle || "classic", round = sty === "round", rear = sty === "rear";
      const hexA = (h, a) => { const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(h || ""); return m ? "rgba(" + parseInt(m[1], 16) + "," + parseInt(m[2], 16) + "," + parseInt(m[3], 16) + "," + a + ")" : "rgba(255,255,255," + a + ")"; };
      const bgc = w.transparent ? null : (w.bg || "#0c0e11");          // « Fond transparent » : seuls les voitures et les lignes restent
      frame(c, w, round ? null : bgc);
      const f = w.font || "Rajdhani", rows = d.board || [], me = rows.find(r => r.me) || {};
      const mx = d.posX != null ? d.posX : me.x, mz = d.posZ != null ? d.posZ : me.z;
      const R = RSIMC._rd || (RSIMC._rd = { x: null, z: null, h: 0 });
      if (mx == null || mz == null) { txt(c, "Radar non disponible dans ce jeu", w.x + w.w / 2, w.y + w.h / 2, f, 30, "#9aa3ad", "center", true); return; }
      let hd = d.heading;                                       // cap : donne par le jeu, sinon deduit du deplacement
      if (R.x != null) { const dx = mx - R.x, dz = mz - R.z; if (dx * dx + dz * dz > 0.25) { R.h = Math.atan2(dx, dz); R.x = mx; R.z = mz; } } else { R.x = mx; R.z = mz; }
      if (hd == null) hd = R.h;
      const span = w.span || 60, rr = Math.min(w.w, w.h) / 2 - 6, cx = w.x + w.w / 2;
      const cy = round ? w.y + w.h / 2 : rear ? w.y + w.h * 0.14 : w.y + w.h * 0.42, k = round ? (2 * rr) / span : Math.min(w.w, w.h) / span;
      const la = w.lineAlpha != null ? +w.lineAlpha : (w.transparent ? 0.22 : 0.08), lc = hexA(w.lineColor, la), lw = +w.lineW > 0 ? +w.lineW : 2;
      const step = +w.ringStep > 0 ? +w.ringStep : 10, nr = w.ringCount != null ? Math.max(0, Math.min(12, Math.round(+w.ringCount))) : 3;
      c.save();
      if (round) { c.beginPath(); c.arc(cx, cy, rr, 0, 7); if (bgc) { c.fillStyle = bgc; c.fill(); } c.clip(); }
      else { c.beginPath(); c.rect(w.x, w.y, w.w, w.h); c.clip(); }
      c.strokeStyle = lc; c.lineWidth = lw;
      if (w.rings !== false) {                                  // lignes de distance : cercles (classic, round), demi-cercles (rear) ou grille (box)
        if (sty === "box") { c.beginPath(); for (let i = -12; i <= 12; i++) { const gx = cx + i * step * k, gy = cy + i * step * k; c.moveTo(gx, w.y); c.lineTo(gx, w.y + w.h); c.moveTo(w.x, gy); c.lineTo(w.x + w.w, gy); } c.stroke(); }
        else for (let i = 1; i <= nr; i++) { c.beginPath(); c.arc(cx, cy, i * step * k, rear ? 0 : 0, rear ? Math.PI : 7); c.stroke(); }
      }
      if (w.cross !== false) { c.beginPath();
        if (rear) { c.moveTo(cx, cy); c.lineTo(cx, w.y + w.h - 10); c.moveTo(w.x + 10, cy); c.lineTo(w.x + w.w - 10, cy); }
        else { c.moveTo(cx, w.y + 10); c.lineTo(cx, w.y + w.h - 10); c.moveTo(w.x + 10, cy); c.lineTo(w.x + w.w - 10, cy); }
        c.stroke(); }
      const cs = Math.cos(hd), sn = Math.sin(hd), cw = 2.0 * k, ch = 4.6 * k;
      let left = 0, right = 0;
      const shp = (kind, px, py, W, H, fill, ol) => {           // formes de voiture : rect, pill, arrow, circle, diamond
        c.save(); c.translate(px, py); c.beginPath();
        if (kind === "arrow") { c.moveTo(0, -H / 2); c.lineTo(W * 0.62, H / 2); c.lineTo(0, H * 0.22); c.lineTo(-W * 0.62, H / 2); c.closePath(); }
        else if (kind === "circle") c.arc(0, 0, W * 0.65, 0, 7);
        else if (kind === "diamond") { c.moveTo(0, -H / 2); c.lineTo(W * 0.7, 0); c.lineTo(0, H / 2); c.lineTo(-W * 0.7, 0); c.closePath(); }
        else if (kind === "pill") rrect(c, -W / 2, -H / 2, W, H, W / 2);
        else rrect(c, -W / 2, -H / 2, W, H, W * 0.3);
        c.fillStyle = fill; c.fill(); c.lineWidth = 3; c.lineJoin = "round"; c.strokeStyle = ol; c.stroke(); c.restore();
      };
      const draw = (src, kind, sz, px, py, fill, ol) => {         // image PNG / logo perso si il y en a une, sinon la forme choisie
        if (src && RSIMC.drawImg && RSIMC.drawImg(c, src, px - cw * sz / 2, py - ch * sz / 2, cw * sz, ch * sz, "contain")) return;
        shp(kind || "rect", px, py, cw * sz, ch * sz, fill, ol);
      };
      const meSrc = w.meSrc || w.carSrc, meShape = w.meShape || (["pill", "arrow", "circle", "diamond"].includes(w.carShape) ? w.carShape : "rect");   // anciens reglages d05/d06 repris
      const mSz = +w.meSize > 0 ? +w.meSize : (+w.carSize > 0 ? +w.carSize : 1), oSz = +w.oppSize > 0 ? +w.oppSize : 1;
      const nearD = +w.nearDist > 0 ? +w.nearDist : 8, midD = +w.midDist > 0 ? +w.midDist : 18, mode = w.oppColorMode || "distance";
      const clsCol = s => { let h = 0; for (const ch1 of String(s || "")) h = (h * 31 + ch1.charCodeAt(0)) % 360; return "hsl(" + h + ",70%,55%)"; };
      for (const r of rows) {
        if (r.me || r.x == null || r.z == null) continue;
        const dx = r.x - mx, dz = r.z - mz, fwd = dx * sn + dz * cs, lat = dx * cs - dz * sn;    // devant (+) / a droite (+)
        if (round) { if (Math.hypot(fwd, lat) > span / 2) continue; }
        else if (rear) { if (fwd > span * 0.12 || fwd < -span * 0.9 || Math.abs(lat) > span * 0.5) continue; }
        else if (Math.abs(fwd) > span * 0.55 || Math.abs(lat) > span * 0.5) continue;
        if (Math.abs(fwd) < 5.5 && Math.abs(lat) < 6) { if (lat < 0) left = 1; else right = 1; }
        const dist = Math.hypot(fwd, lat);
        const col = mode === "single" ? (w.oppFarColor || "#d1d5db") : mode === "class" ? clsCol(r.c) : mode === "fb" ? (fwd > 0 ? (w.oppAheadColor || "#4da3ff") : (w.oppBehindColor || "#ff9f43"))
          : dist < nearD ? (w.oppNearColor || "#ff3b30") : dist < midD ? (w.oppMidColor || "#ffb000") : (w.oppFarColor || "#d1d5db");
        draw(w.oppSrc, w.oppShape, oSz, cx + lat * k, cy - fwd * k, col, w.oppOutlineColor || "#000");
        if (r.p && w.showNum !== false) txt(c, String(r.p), cx + lat * k, cy - fwd * k, f, cw * 0.9 * oSz, w.numColor || "#000", "center", true);
      }
      draw(meSrc, meShape, mSz, cx, cy, w.meColor || w.acc || "#ff5a14", w.meOutlineColor || "#fff");      // TA voiture
      c.restore();
      if (round && la > 0) { c.beginPath(); c.arc(cx, cy, rr, 0, 7); c.strokeStyle = hexA(w.lineColor, Math.min(1, la * 2.5)); c.lineWidth = lw + 1; c.stroke(); }
      if (w.bars !== false) {                                    // barres d'alerte : voiture a gauche / a droite
        const bw = w.w * (sty === "spotter" ? 0.07 : 0.035), bc = hexA(w.barColor || "#ff3b30", 0.85);
        if (left) { c.fillStyle = bc; if (sty === "spotter") { c.shadowColor = bc; c.shadowBlur = 24; } c.fillRect(w.x + 8, w.y + 8, bw, w.h - 16); c.shadowBlur = 0; }
        if (right) { c.fillStyle = bc; if (sty === "spotter") { c.shadowColor = bc; c.shadowBlur = 24; } c.fillRect(w.x + w.w - 8 - bw, w.y + 8, bw, w.h - 16); c.shadowBlur = 0; }
      }
      if (!w.transparent && sty !== "spotter") txt(c, "↑ devant", cx, w.y + 26, f, 24, "#9aa3ad", "center", true);
    },

    gps(c, w, d, t) {             // GPS : speciale ou circuit, vue 3D suivie (defaut), 2D suivie ou entiere
      const alt = RSIMC.gpsAlt && RSIMC.gpsAlt[w.id || w.x + "," + w.y];     // un appui sur la carte : bascule vue 2D eloignee <-> vue reglee
      const view = alt ? ((w.view || "3d") === "full" ? "3d" : "full") : (w.view || "3d");
      if (view !== "3d") return R.stagemap(c, Object.assign({}, w, { _gps: true, mode: view === "full" ? "full" : "gps", range: (+w.range || 300) / (+w.zoom || 1) }), d, t);
      frame(c, w, w.transparent ? "" : (w.bg || "#0c0e11"));   // d01 : fond transparent possible
      const f = w.font || "Rajdhani", G = RSIMC._gps || (RSIMC._gps = { key: "", pts: null, at: 0, busy: false, i: 0 });
      const key = (d.game || "") + "|" + (d.track || "");
      const setPts = (pts, stage, name) => { G.pts = pts; G.stage = stage; G.name = name || ""; G.i = 0; G.cum = [0];
        for (let i = 1; i < pts.length; i++) G.cum.push(G.cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])); };
      if (d.preview && d.pts && key !== G.key) { G.key = key; setPts(d.pts, !!d.rally, ""); G.full = true; }    // apercu des reglages : trace fourni
      if (d.track && key !== G.key && !G.busy) {
        try { const c0 = JSON.parse(localStorage.getItem("gps:" + key) || "null"); if (c0 && c0.pts) { G.key = key; setPts(c0.pts, c0.stage, c0.name); } } catch (e) { }
      }
      if (d.track && !d.preview && !G.busy && (key !== G.key || !G.pts || !G.full) && (!G.at || performance.now() - G.at > (G.pts ? 20000 : 4000))) {
        G.busy = true; G.at = performance.now();
        fetch("api/trackmap?game=" + encodeURIComponent(d.game || "") + "&track=" + encodeURIComponent(d.track)).then(r => r.json()).then(j => {
          if (key !== G.key) { G.key = key; G.pts = null; G.full = false; }
          const pts = (j.pts || []).filter(Boolean);
          if (pts.length > 20) { setPts(pts, !!j.stage, j.name); G.full = !!j.stage || j.done >= 0.97;
            if (G.full) try { localStorage.setItem("gps:" + key, JSON.stringify({ pts, stage: !!j.stage, name: j.name })); } catch (e) { } }
        }).catch(() => { }).finally(() => { G.busy = false; });
      }
      const meRow = d.posX == null ? (d.board || []).find(r => r.me && r.x != null) : null;       // AMS2 & co : position dans le classement
      const pts = G.key === key ? G.pts : null, rx0 = meRow ? meRow.x : d.posX, rz0 = meRow ? meRow.z : d.posZ;
      // lissage : la telemetrie arrive par a-coups, la carte glisse en douceur (sauf grand saut = restart)
      if (rx0 != null) { const now = performance.now(), dt = Math.min(0.1, ((now - (G.tl || now)) / 1000)) || 0.016; G.tl = now;
        if (G.sx == null || Math.hypot(rx0 - G.sx, rz0 - G.sz) > 40) { G.sx = rx0; G.sz = rz0; }
        else { const a = 1 - Math.exp(-dt * 12); G.sx += (rx0 - G.sx) * a; G.sz += (rz0 - G.sz) * a; } }
      const x = rx0 == null ? null : G.sx, z = rx0 == null ? null : G.sz;
      if (!pts || pts.length < 2 || x == null) { if (w.noInfo) return; txt(c, !d.track ? "En attente du jeu" : pts ? "Position de la voiture indisponible" : "Tracé en chargement… (ou roule : il s'enregistre)",
        w.x + w.w / 2, w.y + w.h / 2, f, Math.min(28, w.h * 0.06), "#9aa3ad", "center", true); return; }
      const n = pts.length, loop = !G.stage, at = i => pts[loop ? ((i % n) + n) % n : Math.max(0, Math.min(n - 1, i))];
      let bi = G.i, bd = 1e18;
      const scan = (a, b) => { for (let i = a; i < b; i++) { const q = at(i), dd = (q[0] - x) ** 2 + (q[1] - z) ** 2; if (dd < bd) { bd = dd; bi = ((i % n) + n) % n; } } };
      scan(G.i - 30, G.i + 80); if (bd > 40 * 40) scan(0, n); G.i = bi;
      const FL = RSIMC.mirZ(d.game, G.stage, w.mirror) ? -1 : 1;          // meme sens que les cartes 2D (AC : x, z tels quels)
      const a = at(bi - 4), b = at(bi + 8), hx1 = b[0] - a[0], hy1 = FL * (b[1] - a[1]), hl1 = Math.hypot(hx1, hy1) || 1;
      if (G.hx == null || G.hkey !== key) { G.hx = hx1 / hl1; G.hy = hy1 / hl1; G.hkey = key; }
      else { G.hx += (hx1 / hl1 - G.hx) * 0.12; G.hy += (hy1 / hl1 - G.hy) * 0.12; }             // le cap tourne en douceur
      const hl = Math.hypot(G.hx, G.hy) || 1, hx = G.hx / hl, hy = G.hy / hl;
      const rx = -hy, ry = hx;                                            // droite a l'ecran (y vers le bas)
      const zoom = +w.zoom || 1, F = w.h * 1.1, pit = Math.min(1.2, Math.max(0.25, 0.62 * (+w.tilt || 1))), cp = Math.cos(pit), sp = Math.sin(pit);
      const B = 60 / zoom, Hc = 70 / zoom, cy0 = w.y + w.h * 0.38, hor = cy0 - F * Math.tan(pit);   // camera derriere et au-dessus, inclinee vers le bas
      const proj = q => { const dx = q[0] - x, dy = FL * (q[1] - z), fw = dx * hx + dy * hy, la = dx * rx + dy * ry;
        const zc = (fw + B) * cp + Hc * sp, yc = Hc * cp - (fw + B) * sp;
        return zc < 3 ? null : [w.x + w.w / 2 + la * F / zc, cy0 + yc * F / zc, zc]; };
      c.save(); c.beginPath(); c.rect(w.x, w.y, w.w, w.h); c.clip();
      if (hor > w.y && !w.lineOnly && !w.transparent) { const sky = c.createLinearGradient(0, w.y, 0, hor + w.h * 0.08); sky.addColorStop(0, w.sky || "#141a22"); sky.addColorStop(1, w.bg || "#0c0e11");
        c.fillStyle = sky; c.fillRect(w.x, w.y, w.w, hor - w.y + w.h * 0.08); }
      const step = Math.max(1, Math.round(n / ((G.cum[G.cum.length - 1] || 1) / 5)));           // ~un point tous les 5 m
      const ahead = +w.range || 300, RW = +w.roadW || 8, idx = [];
      let dist = 0;
      for (let i = bi - 10; dist < ahead && (loop || i <= n - 1) && i < bi + n; i += step) {
        if (i > bi) dist += Math.hypot(at(i)[0] - at(i - step)[0], at(i)[1] - at(i - step)[1]);
        idx.push(i);
      }
      const ribbon = (list, wd, col) => {              // route = bande pleine (bords projetes en perspective)
        const L = [], Rr = [];
        for (const i of list) { const p = at(i), p0 = at(i - step), p1 = at(i + step), tx = p1[0] - p0[0], tz = p1[1] - p0[1], tl = Math.hypot(tx, tz) || 1;
          const nx = -tz / tl * wd / 2, nz = tx / tl * wd / 2, l = proj([p[0] + nx, p[1] + nz]), r = proj([p[0] - nx, p[1] - nz]);
          if (l && r) { L.push(l); Rr.push(r); } }
        if (L.length < 2) return;
        c.beginPath(); c.moveTo(L[0][0], L[0][1]); for (const q of L) c.lineTo(q[0], q[1]); for (let k = Rr.length - 1; k >= 0; k--) c.lineTo(Rr[k][0], Rr[k][1]);
        c.closePath(); c.fillStyle = col; c.fill(); };
      const past = idx.filter(i => i <= bi), fut = idx.filter(i => i >= bi);
      if (w.lineOnly) {                                                   // overlay : juste un trait fin, aucun fond
        const pl = (list, col, lw) => { c.beginPath(); let on = false;
          for (const i of list) { const q = proj(at(i)); if (!q) { on = false; continue; } if (!on) { c.moveTo(q[0], q[1]); on = true; } else c.lineTo(q[0], q[1]); }
          c.lineWidth = lw; c.strokeStyle = col; c.lineCap = c.lineJoin = "round"; c.stroke(); };
        const LW = +w.lineW || 4;
        if (w.shadow) pl(idx, "rgba(0,0,0,.55)", LW + 4);
        pl(fut, w.color || "#fff", LW); if (past.length > 1) pl(past, w.acc || "#e10600", LW);
      } else {
      ribbon(idx, RW, roadCol(w.color));                                                              // un seul trace gris fonce
      if (w.line) ribbon(fut.slice(0, Math.max(2, Math.round(fut.length * 0.35))), RW * 0.16, w.acc || "#ff5a14");   // trait optionnel
      }
      if (G.stage) { const e = proj(pts[n - 1]); if (e) { const s2 = Math.max(6, 260 / e[2]); c.fillStyle = "#fff"; c.fillRect(e[0] - s2, e[1] - s2 * 2, s2 * 2, s2 * 2);
        c.fillStyle = "#000"; c.fillRect(e[0] - s2, e[1] - s2 * 2, s2, s2); c.fillRect(e[0], e[1] - s2, s2, s2); } }
      const me = proj([x, z]);
      if (me) { const s2 = w.h * 0.035; c.translate(me[0], me[1]);
        if (!(RSIMC.carMark && RSIMC.carMark(c, w, s2 * 1.7, 0))) { c.beginPath(); c.moveTo(0, -s2 * 1.3); c.lineTo(s2, s2 * 0.8); c.lineTo(0, s2 * 0.35); c.lineTo(-s2, s2 * 0.8); c.closePath();
        c.fillStyle = w.arrow || "#e10600"; c.fill(); } }                                   // fleche rouge simple
      c.restore();
      const total = G.cum[n - 1] || 0, done = G.cum[bi] || 0, fs = Math.max(16, Math.min(34, w.h * 0.06));
      if (w.noInfo) return;                                               // overlay : juste le trace
      c.fillStyle = "rgba(0,0,0,.55)"; c.fillRect(w.x, w.y + w.h - fs * 1.7, w.w, fs * 1.7);
      if (G.stage) { txt(c, ((total - done) / 1000).toFixed(2) + " km", w.x + 14, w.y + w.h - fs * 0.85, f, fs, "#fff", "left", true);
        txt(c, Math.round(done / (total || 1) * 100) + " %", w.x + w.w - 14, w.y + w.h - fs * 0.85, f, fs, "#ffb000", "right", true); }
      else txt(c, (d.lapPct != null ? Math.round(d.lapPct * 100) : Math.round(done / (total || 1) * 100)) + " % du tour", w.x + w.w - 14, w.y + w.h - fs * 0.85, f, fs, "#ffb000", "right", true);
      if (w.showName !== false && (G.name || d.track)) txt(c, G.name || d.track, w.x + 14, w.y + fs * 0.8, f, fs * 0.7, "#9aa3ad", "left", true);
    },

    stagemap(c, w, d, t) {        // speciale de rallye facon GPS : vrai trace (AC Rally), la route defile au fur et a mesure
      if (!w._gps && RSIMC.gpsAlt && RSIMC.gpsAlt[w.id || w.x + "," + w.y]) w = Object.assign({}, w, { mode: w.mode === "full" ? "gps" : "full" });
      frame(c, w, w.transparent ? "" : (w.bg || "#0c0e11"));   // d01 : fond transparent possible
      const f = w.font || "Rajdhani", SR = RSIMC._sr || (RSIMC._sr = { key: "", pts: null, cum: null, at: 0, busy: false, i: 0 });
      const key = (d.game || "") + "|" + (d.track || "");
      SR.set = SR.set || (j => { SR.pts = j.pts; SR.name = j.name; SR.cum = [0]; SR.i = 0;
        for (let i = 1; i < j.pts.length; i++) SR.cum.push(SR.cum[i - 1] + Math.hypot(j.pts[i][0] - j.pts[i - 1][0], j.pts[i][1] - j.pts[i - 1][1])); });
      if (d.preview && d.pts && key !== SR.key) { SR.key = SR.chk = key; SR.stg = !!d.rally; SR.set({ pts: d.pts, name: "" }); }
      if (d.track && key !== SR.key && !SR.busy) {
        try { const c0 = JSON.parse(localStorage.getItem("sr:" + key) || "null"); if (c0 && c0.pts) { SR.key = key; SR.set(c0); } } catch (e) { }
      }
      SR.set = SR.set || (j => { SR.pts = j.pts; SR.name = j.name; SR.cum = [0]; SR.i = 0;
        for (let i = 1; i < j.pts.length; i++) SR.cum.push(SR.cum[i - 1] + Math.hypot(j.pts[i][0] - j.pts[i - 1][0], j.pts[i][1] - j.pts[i - 1][1])); });
      if (d.track && !d.preview && !SR.busy && (key !== SR.key || !SR.pts || SR.chk !== key) && (!SR.at || performance.now() - SR.at > 4000)) {   // re-verifie une fois apres le cache
        SR.busy = true; SR.at = performance.now();
        fetch("api/trackmap?game=" + encodeURIComponent(d.game || "") + "&track=" + encodeURIComponent(d.track)).then(r => r.json()).then(j => {
          SR.key = key; if (!j.pending) SR.chk = key;
          SR.stg = !!j.stage;
          if (j.stage && j.pts) { SR.set(j); try { localStorage.setItem("sr:" + key, JSON.stringify({ pts: j.pts, name: j.name })); } catch (e) { } }
          else { const p2 = (j.pts || []).filter(Boolean); if (p2.length > 20) SR.set({ pts: p2, name: "" }); else SR.pts = null; }
        }).catch(() => { }).finally(() => { SR.busy = false; });
      }
      const meR = d.posX == null ? (d.board || []).find(r => r.me && r.x != null) : null;
      const pts = SR.key === key ? SR.pts : null, x = meR ? meR.x : d.posX, z = meR ? meR.z : d.posZ;
      if (!pts || pts.length < 2) { if (w.noInfo) return; txt(c, d.track ? "Tracé de la spéciale en chargement…" : "Lance une spéciale", w.x + w.w / 2, w.y + w.h / 2, f, Math.min(28, w.h * 0.08), "#9aa3ad", "center", true); return; }
      // position sur le trace : recherche autour du dernier point (rapide), tout le trace si on a saute
      let bi = SR.i, bd = 1e18;
      const scan = (a, b) => { for (let i = Math.max(0, a); i < Math.min(pts.length, b); i++) { const q = pts[i], dd = (q[0] - x) ** 2 + (q[1] - z) ** 2; if (dd < bd) { bd = dd; bi = i; } } };
      if (x != null) { scan(SR.i - 30, SR.i + 80); if (bd > 40 * 40) scan(0, pts.length); SR.i = bi; }
      const total = SR.cum[SR.cum.length - 1], done = SR.cum[bi] || 0, gps = (w.mode || "gps") === "gps";
      const MZ = RSIMC.mirZ(d.game, SR.stg !== false, w.mirror), P = q => [q[0], MZ ? -q[1] : q[1]];          // AC Rally : x, z tels quels = carte dans le bon sens (gauche a gauche, cf. calage satellite ACR Daily)
      let cs = 1, sn = 0, k, ox, oy, cx0, cy0;
      if (gps && x != null) {
        const a = P(pts[Math.max(0, bi - 3)]), b = P(pts[Math.min(pts.length - 1, bi + 6)]);
        const ang = -Math.PI / 2 - Math.atan2(b[1] - a[1], b[0] - a[0]);       // la route devant pointe vers le haut
        cs = Math.cos(ang); sn = Math.sin(ang);
        k = Math.min(w.w, w.h) / (+w.range || 300);
        const me = P([x, z]); cx0 = me[0]; cy0 = me[1]; ox = w.x + w.w / 2; oy = w.y + w.h * 0.68;
      } else {
        const tp = pts.map(P), xs = tp.map(p => p[0]), ys = tp.map(p => p[1]), m = 30;
        const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
        k = Math.min((w.w - 2 * m) / ((x1 - x0) || 1), (w.h - 2 * m) / ((y1 - y0) || 1)); cx0 = (x0 + x1) / 2; cy0 = (y0 + y1) / 2; ox = w.x + w.w / 2; oy = w.y + w.h / 2;
      }
      const S = q => { const p = P(q), dx = p[0] - cx0, dy = p[1] - cy0; return [ox + (dx * cs - dy * sn) * k, oy + (dx * sn + dy * cs) * k]; };
      c.save(); c.beginPath(); c.rect(w.x, w.y, w.w, w.h); c.clip();
      c.lineCap = c.lineJoin = "round";
      const road = (a, b, lw, col) => { c.beginPath(); c.lineWidth = lw; c.strokeStyle = col; let on = false;
        for (let i = a; i <= b; i++) { const s2 = S(pts[i]); if (!on) { c.moveTo(s2[0], s2[1]); on = true; } else c.lineTo(s2[0], s2[1]); } c.stroke(); };
      const RW = w.lineOnly ? (+w.lineW || 4) : gps ? Math.max(10, k * (+w.roadW || 9)) : (w.trackW || 10);
      if (w.lineOnly) { if (w.shadow) road(0, pts.length - 1, RW + 4, "rgba(0,0,0,.55)"); road(0, pts.length - 1, RW, w.color || "#fff"); if (bi > 0) road(0, bi, RW, w.acc || "#e10600"); }
      else road(0, pts.length - 1, RW, roadCol(w.color));                         // un seul trace gris fonce
      if (gps && w.line && !w.lineOnly) road(bi, Math.min(pts.length - 1, bi + 60), RW * 0.35, w.acc || "#ff5a14");   // trait optionnel
      const st = S(pts[0]), en = S(pts[pts.length - 1]);
      c.fillStyle = "#21e05d"; c.beginPath(); c.arc(st[0], st[1], 8, 0, 7); c.fill();
      c.fillStyle = "#fff"; c.fillRect(en[0] - 9, en[1] - 9, 18, 18); c.fillStyle = "#000"; c.fillRect(en[0] - 9, en[1] - 9, 9, 9); c.fillRect(en[0], en[1], 9, 9);
      if (x != null) {                                                          // la voiture
        const me = S([x, z]), nx = S(pts[Math.min(pts.length - 1, bi + 6)]), pv = S(pts[Math.max(0, bi - 2)]);
        c.translate(me[0], me[1]);
        if (!gps) c.rotate(Math.atan2(nx[1] - pv[1], nx[0] - pv[0]) + Math.PI / 2);          // vue entiere : fleche dans le sens de la route
        if (!(RSIMC.carMark && RSIMC.carMark(c, w, 18, 0))) { c.beginPath(); c.moveTo(0, -18); c.lineTo(12, 14); c.lineTo(0, 7); c.lineTo(-12, 14); c.closePath();
        c.fillStyle = w.arrow || "#e10600"; c.fill(); }
      }
      c.restore();
      const left = Math.max(0, total - done), fs = Math.max(16, Math.min(34, w.h * 0.075));
      if (w.noInfo) return;
      c.fillStyle = "rgba(0,0,0,.6)"; c.fillRect(w.x, w.y + w.h - fs * 1.7, w.w, fs * 1.7);
      txt(c, (left / 1000).toFixed(2) + " km", w.x + 14, w.y + w.h - fs * 0.85, f, fs, "#fff", "left", true);
      txt(c, Math.round(done / (total || 1) * 100) + " %", w.x + w.w - 14, w.y + w.h - fs * 0.85, f, fs, "#ffb000", "right", true);
      if (w.showName !== false && SR.name) txt(c, SR.name, w.x + w.w / 2, w.y + fs * 0.8, f, fs * 0.7, "#9aa3ad", "center", true);
    },

    trackmap(c, w, d, t) {        // circuit : contour appris en roulant + toutes les voitures
      frame(c, w, w.transparent ? "" : (w.bg || "#0c0e11"));   // d01 : fond transparent possible
      const TM = RSIMC._tm || (RSIMC._tm = { key: "", pts: null, at: 0, busy: false });
      const key = (d.game || "") + "|" + (d.track || "");
      if (d.track && key !== TM.key && !TM.busy) {           // circuit deja enregistre sur l'appareil : affiche tout de suite
        try { const c0 = JSON.parse(localStorage.getItem("tm:" + key) || "null"); if (c0) { TM.key = key; TM.pts = c0.pts; TM.done = c0.done; TM.stage = !!c0.stage; TM.at = 0; } } catch (e) { }
      }
      if (d.track && !TM.busy && (key !== TM.key || (!(TM.done >= 0.97) && performance.now() - TM.at > 15000) || !TM.at)) {
        TM.busy = true; TM.at = performance.now();
        fetch("api/trackmap?game=" + encodeURIComponent(d.game || "") + "&track=" + encodeURIComponent(d.track))
          .then(r => r.json()).then(j => { TM.key = key; TM.pts = j.pts; TM.done = j.done; TM.stage = !!j.stage;
            if (j.done >= 0.97) try { localStorage.setItem("tm:" + key, JSON.stringify(j)); } catch (e) { } })
          .catch(() => { }).finally(() => { TM.busy = false; });
      }
      const pts = TM.key === key && TM.pts ? TM.pts : [], cars = (d.board || []).filter(r => r.x != null && r.z != null);
      if (!cars.length && d.posX != null && d.posZ != null) cars.push({ x: d.posX, z: d.posZ, me: true, p: d.pos });
      const all = pts.filter(Boolean).concat(cars.map(r => [r.x, r.z]));
      const f = w.font || "Rajdhani";
      if (all.length < 2) { if (!w.noInfo) txt(c, "Roule un tour : le circuit se dessine tout seul", w.x + w.w / 2, w.y + w.h / 2, f, 28, "#9aa3ad", "center", true); return; }
      const rot = (w.rot || 0) * Math.PI / 180, cs = Math.cos(rot), sn = Math.sin(rot);
      const P = q => { const x = q[0], y = TM.stage ? q[1] : -q[1]; return [x * cs - y * sn, x * sn + y * cs]; };
      const tp = all.map(P), xs = tp.map(p => p[0]), ys = tp.map(p => p[1]);
      const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), m = 40;
      const k = Math.min((w.w - 2 * m) / ((x1 - x0) || 1), (w.h - 2 * m) / ((y1 - y0) || 1));
      const ox = w.x + (w.w - (x1 - x0) * k) / 2, oy = w.y + (w.h - (y1 - y0) * k) / 2;
      const S = q => { const p = P(q); return [ox + (p[0] - x0) * k, oy + (p[1] - y0) * k]; };
      // contour : segments entre points voisins connus
      c.lineCap = c.lineJoin = "round";
      for (const [lw, col] of [[w.trackW || 16, w.lineOut || "#2a2f36"], [(w.trackW || 16) * (+w.inK || 0.45), w.lineIn || "#4b5563"]]) {
        c.beginPath(); c.lineWidth = lw; c.strokeStyle = col; let on = false;
        for (let i = 0; i <= pts.length - (TM.stage ? 1 : 0); i++) {      // speciale : depart -> arrivee, pas de boucle
          const q = pts[i % pts.length]; if (!q) { on = false; continue; }
          const s2 = S(q); if (!on) { c.moveTo(s2[0], s2[1]); on = true; } else c.lineTo(s2[0], s2[1]);
        }
        c.stroke();
      }
      if (TM.stage && pts.length > 1) { const e = S(pts[pts.length - 1]); c.fillStyle = "#21e05d"; c.beginPath(); c.arc(...S(pts[0]), 9, 0, 7); c.fill();
        c.fillStyle = "#fff"; c.beginPath(); c.arc(e[0], e[1], 9, 0, 7); c.fill(); }
      else if (pts[0]) { const a = S(pts[0]), b = S(pts[3] || pts[1] || pts[0]), ang = Math.atan2(b[1] - a[1], b[0] - a[0]) + Math.PI / 2;   // ligne d'arrivee
        c.strokeStyle = "#fff"; c.lineWidth = 5; c.beginPath(); c.moveTo(a[0] - Math.cos(ang) * 16, a[1] - Math.sin(ang) * 16); c.lineTo(a[0] + Math.cos(ang) * 16, a[1] + Math.sin(ang) * 16); c.stroke(); }
      if (TM.done !== undefined && TM.done < 0.97 && !w.noInfo) txt(c, "Circuit appris à " + Math.round(TM.done * 100) + " %", w.x + 16, w.y + 24, f, 20, "#9aa3ad", "left", true);
      const CC = { hypercar: "#e10600", lmh: "#e10600", lmdh: "#e10600", lmp2: "#1f6bff", lmp3: "#8a2be2", lmgt3: "#16a34a", gt3: "#16a34a", gte: "#ff8c00", lmgte: "#ff8c00", gt4: "#a855f7" };
      cars.sort((a, b) => (a.me ? 1 : 0) - (b.me ? 1 : 0));
      for (const r of cars) {
        const [sx, sy] = S([r.x, r.z]), rad = r.me ? (w.dot || 13) * 1.5 : (w.dot || 13);
        if (r.me && w.carShape && w.carShape !== "default" && RSIMC.carMark && pts.length > 5) {          // d01 : curseur voiture au choix (fleche, forme, PNG) tourne dans le sens de la piste
          let bi = 0, bd = 1e18; for (let i = 0; i < pts.length; i++) { const q = pts[i]; if (!q) continue; const dd = (q[0] - r.x) ** 2 + (q[1] - r.z) ** 2; if (dd < bd) { bd = dd; bi = i; } }
          const q0 = pts[bi], q1 = pts[(bi + 4) % pts.length] || q0, a0 = S(q0), a1 = S(q1);
          c.save(); c.translate(sx, sy); const ok = RSIMC.carMark(c, w, rad * 1.7, Math.atan2(a1[1] - a0[1], a1[0] - a0[0]) + Math.PI / 2); c.restore(); if (ok) continue;
        }
        c.beginPath(); c.arc(sx, sy, rad, 0, 7);
        c.fillStyle = r.me ? (w.meColor || "#ff5a14") : (CC[String(r.c || "").toLowerCase().replace(/[^a-z0-9]/g, "")] || "#d1d5db"); c.fill();
        c.lineWidth = r.me ? 4 : 2; c.strokeStyle = r.me ? "#fff" : "#000"; c.stroke();
        if (r.p) txt(c, String(r.p), sx, sy + 1, f, rad * 1.15, r.me ? "#fff" : "#000", "center", true);
      }
    },

    gear(c, w, d, t) {
      const r = rule(w, d, val(d, "rpmPct"), t); frame(c, w, r && r.bg ? r.bg : w.bg);
      if (r && r.blinkOff) return;
      txt(c, fmt(d.gear, { format: "gear" }), w.x + w.w / 2, w.y + w.h / 2 + (w.size || w.h * 0.8) * (0.04 + (w.dyf || 0)), w.font || "Roboto Condensed",
        w.size || w.h * 0.85, (r && r.color) || w.color || "#fff", "center", w.bold !== false, w.glow);
    },

    bar(c, w, d, t) {
      const v = val(d, w.field), r = rule(w, d, v, t);
      const min = +w.min || 0, max = w.maxField ? (val(d, w.maxField) || 1) : (+w.max || 1);
      const f = isNil(v) ? 0 : Math.max(0, Math.min(1, (v - min) / (max - min)));
      frame(c, w, w.bg || "#1a1a1a");
      const col = (r && r.color) || w.color || "#00e13c", vert = w.orient === "v";
      const segs = +w.segments || 0;
      if (segs > 0) {
        for (let i = 0; i < segs; i++) {
          const on = (i + 0.5) / segs <= f, gap = w.gap ?? 2;
          c.fillStyle = on ? (w.zones && (i / segs) >= (w.zone2 ?? 2) ? w.zoneColor2 : w.zones && (i / segs) >= (w.zone1 ?? 2) ? w.zoneColor1 : col) : (w.offColor || "#222");
          if (vert) { const sh = w.h / segs; c.fillRect(w.x, w.y + w.h - (i + 1) * sh + gap / 2, w.w, sh - gap); }
          else { const sw = w.w / segs; c.fillRect(w.x + i * sw + gap / 2, w.y, sw - gap, w.h); }
        }
      } else {
        c.fillStyle = col;
        if (vert) c.fillRect(w.x, w.y + w.h * (1 - f), w.w, w.h * f); else c.fillRect(w.x, w.y, w.w * f, w.h);
      }
    },

    leds(c, w, d, t) {
      frame(c, w, w.bg);
      const cols = ledColors(d, w, t), n = cols.length, vert = w.orient === "v";
      const step = (vert ? w.h : w.w) / n;
      for (let i = 0; i < n; i++) {
        const col = cols[i], cx = vert ? w.x + w.w / 2 : w.x + step * i + step / 2, cy = vert ? w.y + step * i + step / 2 : w.y + w.h / 2;
        c.fillStyle = col || w.offColor || "#1c1c1c";
        if (col && w.glow !== 0) { c.shadowColor = col; c.shadowBlur = w.glow || 16; }
        const sz = step * (w.size ?? 0.8), thick = vert ? w.w : w.h;
        if (w.shape === "bar") { if (vert) c.fillRect(w.x, cy - sz / 2, w.w, sz); else rrect(c, cx - sz / 2, w.y, sz, w.h, 3), c.fill(); }
        else { c.beginPath(); c.arc(cx, cy, Math.min(sz, thick) / 2, 0, Math.PI * 2); c.fill(); }
        c.shadowBlur = 0;
      }
    },

    gauge(c, w, d, t) {
      const v = val(d, w.field), min = +w.min || 0, max = w.maxField ? (val(d, w.maxField) || 1) : (+w.max || 100);
      const cx = w.x + w.w / 2, cy = w.y + w.h / 2, rad = Math.min(w.w, w.h) / 2 - 4;
      const a0 = Math.PI * 0.75, a1 = Math.PI * 2.25, ang = x => a0 + (a1 - a0) * Math.max(0, Math.min(1.02, (x - min) / (max - min)));
      c.beginPath(); c.arc(cx, cy, rad, 0, Math.PI * 2); c.fillStyle = w.face || "#0b0b0b"; c.fill();
      if (w.border) { c.lineWidth = w.borderW || 6; c.strokeStyle = w.border; c.stroke(); }
      if (w.redFrom) { c.beginPath(); c.arc(cx, cy, rad - 12, ang(+w.redFrom), a1); c.lineWidth = 10; c.strokeStyle = w.red || "#e8231b"; c.stroke(); }
      const step = +w.step || (max - min) / 10;
      for (let x = min; x <= max + 1e-6; x += step / 2) {
        const a = ang(x), major = Math.abs((x - min) / step - Math.round((x - min) / step)) < 1e-6, r2 = rad - (major ? 20 : 12);
        c.beginPath(); c.moveTo(cx + Math.cos(a) * (rad - 3), cy + Math.sin(a) * (rad - 3)); c.lineTo(cx + Math.cos(a) * r2, cy + Math.sin(a) * r2);
        c.lineWidth = major ? 3 : 1.5; c.strokeStyle = w.ink || "#eee"; c.stroke();
        if (major) txt(c, String(Math.round(x / (+w.div || 1))), cx + Math.cos(a) * (rad - 38), cy + Math.sin(a) * (rad - 38), w.font, rad * 0.14, w.ink || "#eee", "center", true);
      }
      if (w.label) txt(c, w.label, cx, cy + rad * 0.4, w.font, rad * 0.11, w.ink || "#eee", "center", false);
      const a = ang(isNil(v) ? min : v);
      c.beginPath(); c.moveTo(cx, cy); c.lineTo(cx + Math.cos(a) * (rad - 14), cy + Math.sin(a) * (rad - 14));
      c.lineWidth = 5; c.lineCap = "round"; c.strokeStyle = w.needle || "#ff5a1f"; c.stroke();
      c.beginPath(); c.arc(cx, cy, rad * 0.08, 0, Math.PI * 2); c.fillStyle = "#222"; c.fill();
    },

    tyres(c, w, d, t) {
      frame(c, w, w.bg);
      const g = w.gap ?? 6, cw = (w.w - g) / 2, ch = (w.h - g) / 2, src = w.show || "temp";
      for (let i = 0; i < 4; i++) {
        const x = w.x + (i % 2) * (cw + g), y = w.y + Math.floor(i / 2) * (ch + g);
        const tt = d.tyreT ? d.tyreT[i] : null, tp = d.tyreP ? d.tyreP[i] : null;
        const col = isNil(tt) ? (w.cold || "#2f7bff") : tt < (w.coldMax ?? 65) ? (w.cold || "#2f7bff") : tt < (w.okMax ?? 95) ? (w.ok || "#00c83c") : tt < (w.hotMax ?? 105) ? (w.warm || "#ffb000") : (w.hot || "#ff1a0d");
        rrect(c, x, y, cw, ch, w.radius ?? 6); c.fillStyle = col; c.fill();
        const s = src === "pressure" ? (isNil(tp) ? "-.--" : tp.toFixed(tp > 5 ? 1 : 2)) : (isNil(tt) ? "--" : Math.round(tt) + "°");
        txt(c, s, x + cw / 2, y + ch / 2, w.font, w.size || ch * 0.5, w.color || "#000", "center", true);
      }
    },

    button(c, w, d, t) {
      const pressed = w._pressed && t - w._pressed < 0.2;
      frame(c, w, pressed ? (w.pressBg || "#fff") : (w.bg || "#333"));
      txt(c, w.text || "BTN", w.x + w.w / 2, w.y + w.h / 2, w.font, w.size || 22, pressed ? (w.pressColor || "#000") : (w.color || "#fff"), "center", true);
    },
  };

  /* types + valeurs par defaut (utilise par l'editeur) */
  const DEFAULTS = {
    label: { w: 160, h: 40, text: "TEXTE", font: "Roboto", size: 22, color: "#ffffff", align: "center", bold: true },
    value: { w: 200, h: 80, field: "speed", format: "num", decimals: 0, label: "VITESSE", labelSize: 14, labelColor: "#aaaaaa",
      font: "Roboto Mono", size: 44, color: "#ffffff", bg: "#141414", radius: 8, align: "right", bold: true },
    trackmap: { w: 900, h: 600, font: "Rajdhani", bg: "#0c0e11", radius: 12, dot: 13, trackW: 16, rot: 0 },
    gps: { w: 900, h: 860, font: "Rajdhani", bg: "#0c0e11", radius: 12, view: "3d", zoom: 1, range: 300, tilt: 1, roadW: 8, color: "#7a828d", doneColor: "#3a4049", line: false },
    stagemap: { w: 700, h: 700, font: "Rajdhani", bg: "#0c0e11", radius: 12, mode: "gps", range: 300, roadW: 9, color: "#7a828d", acc: "#ff5a14", doneColor: "#3a4049", trackW: 10, line: false },
    board: { w: 900, h: 600, font: "Rajdhani", rowH: 46, bg: "#0c0e11", radius: 12, mode: "around", gap: "leader" },
    pacenotes: { w: 900, h: 420, font: "Rajdhani", bg: "#0c0e11", radius: 12, count: 3, accent: "#1f5bff", hot: "#e10600", warn: 80 },
    gear: { w: 180, h: 220, font: "Roboto Condensed", bold: true, color: "#ffffff", bg: "#141414", radius: 10,
      rules: [{ op: ">=", v: 96, color: "#ff1a0d" }] },
    bar: { w: 400, h: 30, field: "rpm", maxField: "maxRpm", min: 0, color: "#00e13c", bg: "#1a1a1a", segments: 30, gap: 3,
      zones: true, zone1: 0.7, zoneColor1: "#ffd000", zone2: 0.9, zoneColor2: "#ff1a0d" },
    leds: { w: 600, h: 34, count: 15, mode: "lr", shape: "dot", start: 0.72, shift: 0.965 },
    gauge: { w: 300, h: 300, field: "rpm", min: 0, max: 9000, step: 1000, minor: 2, div: 1000, redFrom: 7500, lowZone: 0, label: "x1000 RPM",
      style: "classic", sweep: 270, turn: 0, face: "#0b0b0b", face2: "", ink: "#eeeeee", tick: "#eeeeee", font: "Roboto", bold: true, numSize: 1, numbers: true, ticks: true, labels: "",
      needle: "#ff5a1f", needleStyle: "tapered", needleLen: 0.88, needleW: 1, hub: "#1a1a1a", hubSize: 0.09, bezel: "black", bezelColor: "#c01010", bezelW: 0.08,
      red: "#e8231b", arcColor: "#22262e", arcW: 0.07, digital: false, decimals: 0, unit: "", glass: false, night: true, backlight: false, blColor: "#ff8a1a" },
    tyres: { w: 200, h: 120, show: "temp", font: "Roboto Mono", color: "#000000", coldMax: 65, okMax: 95, hotMax: 105 },
    button: { w: 140, h: 70, text: "START", font: "Roboto", size: 24, color: "#ffffff", bg: "#b3261a", radius: 10, border: "#ffffff", borderW: 2,
      action: "key:S" },
    rect: { w: 200, h: 100, bg: "#222222", radius: 8, border: "#888888", borderW: 0 },
    pncards: { w: 520, h: 170, count: 3, style: "auto", layout: "auto", warn: 80, bg: "" },
    stagebar: { w: 70, h: 600, color: "#E10600", track: "rgba(255,255,255,.15)", bg: "rgba(8,10,14,.75)", radius: 12, pct: true, ticks: true },
    dashref: { w: 500, h: 225, fit: "contain", transparent: false, page: 0 },
    rpmcurve: { w: 760, h: 440, segments: 34, c1: "#2f8f2f", c2: "#c8b21e", c3: "#c8141e", font: "7 Segments", max: 8000, maxField: "maxRpm" },
    steer: { w: 240, h: 40, style: "slider", mark: "#E10600" },
    pedrow: { w: 540, h: 230, font: "Roboto" },
    tbox: { w: 130, h: 70, title: "STAGE TIME", field: "cur", format: "time", font: "7 Segments", border: "#cfd3d8", gapColor: "#0b0d10", bg: "#0b0d10" },
    deltabar: { w: 540, h: 80, range: 2, font: "7 Segments" },
    glow: { w: 120, h: 120, color: "#ff2a40", alpha: 0.9, core: 0.25 },
    hexdial: { w: 300, h: 300, ringColor: "#8f92ab", ringW: 0.04, fill1: "#8c2142", fill2: "#1d0c18", hex: true, hexSize: 0.2, hexColor: "rgba(10,4,10,.75)", text: "S", textColor: "#ff2d55", textSize: 0.55, font: "Exo 2", sub: "Sport", subColor: "#e9e9f2", subSize: 0.17, icon: "", field: "" },
    roadglow: { w: 660, h: 160, color: "#d2742a", bg: "#0c0c0d", radius: 6, horizon: 0.4, border: "#1b1e23", borderW: 2 },
    clock: { w: 220, h: 90, font: "Rajdhani", color: "#ffffff", bg: "rgba(10,12,16,.85)", radius: 8, seconds: false, fmt: "24h", size: 0, align: "center", bold: true, blinkColon: false, backlight: false, blColor: "#ff8a1a" },
    pedals: { w: 420, h: 150, bg: "rgba(10,12,16,.85)", radius: 8, mode: "both", secs: 6, lineW: 3, throttleColor: "#21e05d", brakeColor: "#E10600", clutch: false },
    flagsig: { w: 360, h: 70, font: "Rajdhani", radius: 8, blink: true, always: false },
    shape: { w: 200, h: 120, shape: "round", bg: "#e10600", bg2: "", gradDir: "v", fill: true, border: "#ffffff", borderW: 0, radius: 16, skew: 25, glow: 0 },
  };

  function draw(c, d, dash, pageIdx, t) {
    const page = (dash.pages || [])[pageIdx] || (dash.pages || [])[0] || { widgets: [] };
    c.fillStyle = page.bg || dash.bg || "#000"; c.fillRect(0, 0, dash.w || W, dash.h || H);
    d._page = pageIdx; odoTick(d);
    for (const w of page.widgets) {
      if (!visible(w, d)) continue;
      drawWidget(c, w, d, t);
    }
  }
  /* rotation d'un element (w.rot en degres, autour de son centre) : point ecran -> repere de l'element */
  function local(w, x, y) {
    const a = -(+w.rot || 0) * Math.PI / 180; if (!a) return [x, y];
    const cx = w.x + w.w / 2, cy = w.y + w.h / 2, dx = x - cx, dy = y - cy;
    return [cx + dx * Math.cos(a) - dy * Math.sin(a), cy + dx * Math.sin(a) + dy * Math.cos(a)];
  }
  function inside(w, x, y) { const [lx, ly] = local(w, x, y); return lx >= w.x && lx <= w.x + w.w && ly >= w.y && ly <= w.y + w.h; }
  function hit(dash, pageIdx, x, y) {
    const page = (dash.pages || [])[pageIdx] || { widgets: [] };
    for (let i = page.widgets.length - 1; i >= 0; i--) {
      const w = page.widgets[i];
      if ((w.type === "button" || w.type === "switch" || w.type === "knob" || w.type === "dial" || w.type === "laptimer" || w.type === "pad" || w.type === "stick" || w.type === "rscbtn" || w.type === "rscdpad" || w.type === "rscpadbtn" || ((w.type === "lamp" || w.type === "rscvoyant") && (w.key || w.act))) && inside(w, x, y)) return w;
    }
    return null;
  }
  function drawWidget(c, w, d, t) {
    const fn = R[w.type]; if (!fn) return;
    c.save(); if (w.opacity !== undefined && w.opacity !== "") c.globalAlpha = +w.opacity;
    const r = +w.rot || 0;
    if (r) { const cx = w.x + w.w / 2, cy = w.y + w.h / 2; c.translate(cx, cy); c.rotate(r * Math.PI / 180); c.translate(-cx, -cy); }
    try { fn(c, w, d, t); } catch (e) { }
    c.restore();
  }
  /* sens de la carte : AC / ACC / AC Rally / AC EVO -> x, z tels quels ; autres jeux (circuits) -> z inverse. w.mirror inverse en plus (reglage par jeu) */
  const mirZ = (game, stage, flip) => ((/assetto|^ac\b/i.test(game || "") || stage) ? false : true) !== !!flip;
  window.RSIMC = { loadDash: id => RSIMC_loadDash(id), mirZ, W, H, FONT_LIST, FIELDS, DEFAULTS, draw, hit, val, fmt, loadFonts, drawWidget, local, inside,
    R, H_: { rrect, frame, txt, alignX, rule, test, visible, ledColors, fontCss, isNil, carbon: carbonPat,
      digi, digiW, DIGI, digiOK: s => [...String(s).toUpperCase()].every(ch => ch in SG || ch === "." || ch === ":") } };
})();

;

/* ======================= widgets.js ======================= */
/* RSIM Dash - widgets supplementaires (style "button box" / SimDashboard) + catalogue.
   Charge APRES custom.js. Ajoute : panel (fonds/cadres), lamp (voyants), gear7, arcbar, image,
   switch (interrupteurs / killswitch) et des styles pour button (demarrage moteur, rond, image). */
"use strict";
(function () {
  const { R, H_, val, fmt, DEFAULTS } = RSIMC;
  const { rrect, frame, txt, rule, test, ledColors, isNil } = H_;

  /* ---------------- images (fichiers importes dans le dash, en base64) ---------------- */
  const IMG = {};
  function img(src) {
    if (!src) return null;
    if (/^img\/(logos|sd)\//.test(src) && window.RSIMOFF && RSIMOFF.imgURL) { const u = RSIMOFF.imgURL(src); if (!u) return null; src = u; }   /* hors ligne : copie du telephone */
    if (!IMG[src]) { const i = new Image(); i.src = src; IMG[src] = i; }
    return IMG[src].complete && IMG[src].naturalWidth ? IMG[src] : null;
  }
  setTimeout(() => { if (window.RSIMC) RSIMC.drawImg = drawImg; }, 0);       // pour rsim_plus.js (logo du chrono boitier)
  function drawImg(c, src, x, y, w, h, fit) {
    const i = img(src); if (!i) return false;
    if (fit === "stretch") { c.drawImage(i, x, y, w, h); return true; }
    const s = fit === "cover" ? Math.max(w / i.naturalWidth, h / i.naturalHeight) : Math.min(w / i.naturalWidth, h / i.naturalHeight);
    const iw = i.naturalWidth * s, ih = i.naturalHeight * s;
    c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip();
    c.drawImage(i, x + (w - iw) / 2, y + (h - ih) / 2, iw, ih); c.restore();
    return true;
  }

  /* ---------------- motifs (carbone, grille d'ecran) ---------------- */
  const PAT = {};
  function pattern(c, kind, col) {
    const key = kind + col;
    if (PAT[key]) return PAT[key];
    const o = document.createElement("canvas"), g = o.getContext("2d");
    const base = col || "#141414";
    if (kind === "carbon" || kind === "carbon2") {
      const s = kind === "carbon" ? 8 : 5; o.width = o.height = s * 4;
      g.fillStyle = "#050505"; g.fillRect(0, 0, o.width, o.height);
      for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) {
        const hor = (i + j) % 2 === 0, x = i * s, y = j * s;
        const gr = hor ? g.createLinearGradient(x, y, x, y + s) : g.createLinearGradient(x, y, x + s, y);
        gr.addColorStop(0, "#1b1b1b"); gr.addColorStop(0.5, hor ? "#2c2c2c" : "#232323"); gr.addColorStop(1, "#0e0e0e");
        g.fillStyle = gr; g.fillRect(x + 0.5, y + 0.5, s - 1, s - 1);
      }
    } else if (kind === "carbonDiag") {
      o.width = o.height = 16; g.fillStyle = "#0a0a0a"; g.fillRect(0, 0, 16, 16);
      g.strokeStyle = "#262626"; g.lineWidth = 3;
      for (let k = -16; k < 32; k += 8) { g.beginPath(); g.moveTo(k, 0); g.lineTo(k + 16, 16); g.stroke(); }
      g.strokeStyle = "#151515"; g.lineWidth = 1;
      for (let k = -16; k < 32; k += 8) { g.beginPath(); g.moveTo(k + 16, 0); g.lineTo(k, 16); g.stroke(); }
    } else if (kind === "grid") {
      o.width = o.height = 6; g.fillStyle = base; g.fillRect(0, 0, 6, 6);
      g.fillStyle = "rgba(255,255,255,0.05)"; g.fillRect(0, 0, 6, 1); g.fillRect(0, 0, 1, 6);
    } else if (kind === "brushed") {
      o.width = 400; o.height = 60; g.fillStyle = "#7d8084"; g.fillRect(0, 0, 400, 60);
      for (let i = 0; i < 900; i++) { const v = Math.random() > .5 ? 255 : 0; g.fillStyle = `rgba(${v},${v},${v},${0.03 + Math.random() * 0.05})`;
        g.fillRect(0, Math.random() * 60, 400, 1); }
    }
    return (PAT[key] = c.createPattern(o, "repeat"));
  }

  /* ---------------- panel : fonds et cadres ---------------- */
  R.panel = (c, w, d, t) => {
    const st = w.style || "carbon";
    c.save(); rrect(c, w.x, w.y, w.w, w.h, w.radius || 0); c.clip();
    if (["carbon", "carbon2", "carbonDiag", "grid", "brushed"].includes(st)) { c.fillStyle = pattern(c, st, w.color); c.fillRect(w.x, w.y, w.w, w.h);
      if (st === "brushed") { const g = c.createLinearGradient(w.x, w.y, w.x + w.w, w.y + w.h); g.addColorStop(0, "rgba(255,255,255,0.18)"); g.addColorStop(0.45, "rgba(0,0,0,0.12)"); g.addColorStop(0.6, "rgba(255,255,255,0.10)"); g.addColorStop(1, "rgba(0,0,0,0.25)"); c.fillStyle = g; c.fillRect(w.x, w.y, w.w, w.h); } }
    else if (st === "gradient") { const g = c.createLinearGradient(w.x, w.y, w.x, w.y + w.h); g.addColorStop(0, w.color || "#1d2430"); g.addColorStop(1, w.color2 || "#05070a"); c.fillStyle = g; c.fillRect(w.x, w.y, w.w, w.h); }
    else if (st === "image") { c.fillStyle = w.color || "#000"; c.fillRect(w.x, w.y, w.w, w.h); drawImg(c, w.src, w.x, w.y, w.w, w.h, w.fit || "cover"); }
    else if (st === "display") { // cadre d'ecran course (lunette + vis)
      c.fillStyle = pattern(c, "carbon2"); c.fillRect(w.x, w.y, w.w, w.h);
      const m = Math.min(w.w, w.h) * 0.07;
      rrect(c, w.x + m, w.y + m * 0.8, w.w - 2 * m, w.h - 1.6 * m, m * 0.6); c.fillStyle = "#000"; c.fill();
      c.lineWidth = 3; c.strokeStyle = "#3a3a3a"; c.stroke();
      c.fillStyle = pattern(c, "grid", w.color || "#07090b"); rrect(c, w.x + m + 4, w.y + m * 0.8 + 4, w.w - 2 * m - 8, w.h - 1.6 * m - 8, m * 0.5); c.fill();
      for (const sx of [w.x + m * 0.5, w.x + w.w - m * 0.5]) for (let k = 1; k <= 3; k++) {
        c.beginPath(); c.arc(sx, w.y + w.h * k / 4, m * 0.14, 0, Math.PI * 2); c.fillStyle = "#777"; c.fill(); }
    } else if (st === "lcd") { // compteur demi-lune retroeclaire
      c.fillStyle = "#0b0b0b"; c.fillRect(w.x, w.y, w.w, w.h);
      const m = Math.min(w.w, w.h) * 0.06;
      c.beginPath(); c.moveTo(w.x + m, w.y + w.h - m); c.lineTo(w.x + m, w.y + w.h * 0.45);
      c.quadraticCurveTo(w.x + m, w.y + m, w.x + w.w / 2, w.y + m); c.quadraticCurveTo(w.x + w.w - m, w.y + m, w.x + w.w - m, w.y + w.h * 0.45);
      c.lineTo(w.x + w.w - m, w.y + w.h - m); c.closePath();
      const g = c.createRadialGradient(w.x + w.w / 2, w.y + w.h * 0.6, 10, w.x + w.w / 2, w.y + w.h * 0.6, w.w * 0.6);
      g.addColorStop(0, w.color || "#9fd8e6"); g.addColorStop(1, w.color2 || "#3e7c8c");
      c.fillStyle = g; c.fill(); c.lineWidth = m * 0.5; c.strokeStyle = "#222"; c.stroke();
    } else { c.fillStyle = w.color || "#111"; c.fillRect(w.x, w.y, w.w, w.h); }
    c.restore();
    if (w.screws) { const m = w.screws === true ? 22 : w.screws; for (const [sx, sy] of [[w.x + m, w.y + m], [w.x + w.w - m, w.y + m], [w.x + m, w.y + w.h - m], [w.x + w.w - m, w.y + w.h - m]]) screw(c, sx, sy, 9); }
    if (w.border && w.borderW) { rrect(c, w.x, w.y, w.w, w.h, w.radius || 0); c.lineWidth = w.borderW; c.strokeStyle = w.border; c.stroke(); }
  };

  /* ---------------- voyants ---------------- */
  function lampOn(w, d) {
    if (w.always || (w._down && (w.key || w.act))) return true;                       // d01 : voyant « toujours allume » (logo, bouton) / allume pendant l'appui
    if (!w.field && w.icon === "lights") return !!(d.lights || (+d.lightsStage || 0) >= 1);        // icone de phares sans donnee : suit les phares du jeu
    if (!w.field && w.icon === "highbeam") return (+d.lightsStage || 0) >= 2;
    if (!w.field) return false;
    return test(val(d, w.field), w.op || "==", w.v === undefined || w.v === "" ? 1 : +w.v);
  }
  const ICONS = {
    abs(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.07;
      c.beginPath(); c.arc(x, y, s * 0.3, 0, Math.PI * 2); c.stroke();
      for (const sg of [-1, 1]) { c.beginPath(); c.arc(x, y, s * 0.42, sg > 0 ? -0.6 : Math.PI - 0.6, sg > 0 ? 0.6 : Math.PI + 0.6); c.stroke(); }
      txt(c, "ABS", x, y + 1, "Roboto", s * 0.2, col, "center", true); },
    tc(c, x, y, s, col) { c.fillStyle = col; c.strokeStyle = col; c.lineWidth = s * 0.06;
      rrect(c, x - s * 0.25, y - s * 0.32, s * 0.5, s * 0.22, s * 0.06); c.fill();
      c.fillRect(x - s * 0.3, y - s * 0.12, s * 0.6, s * 0.06);
      for (const o of [-0.15, 0.15]) { c.beginPath(); c.moveTo(x + o * s - s * 0.1, y + s * 0.05);
        c.bezierCurveTo(x + o * s + s * 0.1, y + s * 0.15, x + o * s - s * 0.15, y + s * 0.25, x + o * s + s * 0.05, y + s * 0.38); c.stroke(); } },
    fuel(c, x, y, s, col) { c.fillStyle = col; c.strokeStyle = col; c.lineWidth = s * 0.06;
      rrect(c, x - s * 0.25, y - s * 0.32, s * 0.32, s * 0.62, s * 0.04); c.fill();
      c.fillStyle = "rgba(0,0,0,0.6)"; c.fillRect(x - s * 0.2, y - s * 0.26, s * 0.22, s * 0.14);
      c.beginPath(); c.moveTo(x + s * 0.07, y - s * 0.1); c.lineTo(x + s * 0.2, y - s * 0.1); c.lineTo(x + s * 0.2, y + s * 0.18);
      c.quadraticCurveTo(x + s * 0.27, y + s * 0.25, x + s * 0.3, y + s * 0.15); c.lineTo(x + s * 0.3, y - s * 0.15); c.lineTo(x + s * 0.2, y - s * 0.28); c.stroke(); },
    lights(c, x, y, s, col) { c.fillStyle = col; c.strokeStyle = col; c.lineWidth = s * 0.06;
      c.beginPath(); c.arc(x - s * 0.05, y, s * 0.22, Math.PI / 2, -Math.PI / 2); c.closePath(); c.fill();
      for (let k = -1; k <= 1; k++) { c.beginPath(); c.moveTo(x + s * 0.08, y + k * s * 0.14); c.lineTo(x + s * 0.36, y + k * s * 0.14); c.stroke(); } },
    engine(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.07; c.lineJoin = "round";
      c.beginPath(); c.moveTo(x - s * 0.32, y - s * 0.05); c.lineTo(x - s * 0.22, y - s * 0.05); c.lineTo(x - s * 0.22, y - s * 0.18);
      c.lineTo(x + s * 0.12, y - s * 0.18); c.lineTo(x + s * 0.2, y - s * 0.08); c.lineTo(x + s * 0.32, y - s * 0.08); c.lineTo(x + s * 0.32, y + s * 0.18);
      c.lineTo(x - s * 0.12, y + s * 0.18); c.lineTo(x - s * 0.22, y + s * 0.08); c.lineTo(x - s * 0.32, y + s * 0.08); c.closePath(); c.stroke();
      c.beginPath(); c.moveTo(x - s * 0.08, y - s * 0.18); c.lineTo(x - s * 0.08, y - s * 0.28); c.moveTo(x - s * 0.16, y - s * 0.28); c.lineTo(x, y - s * 0.28); c.stroke(); },
    water(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06;
      c.beginPath(); c.moveTo(x, y - s * 0.32); c.lineTo(x, y + s * 0.08); c.stroke(); c.beginPath(); c.arc(x, y + s * 0.12, s * 0.07, 0, Math.PI * 2); c.fill();
      for (const k of [0.24, 0.36]) { c.beginPath(); for (let i = -4; i <= 4; i++) { const px = x + i * s * 0.08, py = y + k * s + (i % 2 ? s * 0.03 : -s * 0.03); i === -4 ? c.moveTo(px, py) : c.lineTo(px, py); } c.stroke(); } },
    pit(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.06; rrect(c, x - s * 0.36, y - s * 0.22, s * 0.72, s * 0.44, s * 0.08); c.stroke();
      txt(c, "PIT", x, y + 1, "Roboto", s * 0.24, col, "center", true); },
    flag(c, x, y, s, col) { c.fillStyle = col; c.fillRect(x - s * 0.25, y - s * 0.3, s * 0.06, s * 0.62);
      c.beginPath(); c.moveTo(x - s * 0.19, y - s * 0.3); c.quadraticCurveTo(x, y - s * 0.38, x + s * 0.3, y - s * 0.28); c.lineTo(x + s * 0.3, y + s * 0.02);
      c.quadraticCurveTo(x, y - s * 0.06, x - s * 0.19, y + s * 0.02); c.closePath(); c.fill(); },
  };
  R.lamp = (c, w, d, t) => {
    const on = lampOn(w, d) && !(w.blink && Math.floor(t * 4) % 2);
    frame(c, w, w.bg);
    const col = on ? (w.onColor || "#ffd400") : (w.offColor || "#2a2a2a");
    const s = Math.min(w.w, w.h), cx = w.x + w.w / 2, cy = w.y + w.h / 2;
    if (on && w.glow !== 0) { c.shadowColor = col; c.shadowBlur = w.glow || 14; }
    if (w.icon === "text") txt(c, w.text || "ON", cx, cy, w.font, w.size || s * 0.4, col, "center", true);
    else if (w.icon === "dot") { c.beginPath(); c.arc(cx, cy, s * 0.4, 0, Math.PI * 2); c.fillStyle = col; c.fill(); }
    else (ICONS[w.icon] || ICONS.abs)(c, cx, cy, s, col);
    c.shadowBlur = 0;
  };

  /* ---------------- rapport 7 segments ---------------- */
  const SEG = { "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc", "7": "abc",
    "8": "abcdefg", "9": "abcdfg", "-": "g", "R": "efa", "N": "ceg" };
  function seg7(c, ch, x, y, w, h, on, off, glow) {
    const t = w * 0.2, s = SEG[ch] || "";
    const P = { a: [x + t, y, w - 2 * t, t], d: [x + t, y + h - t, w - 2 * t, t], g: [x + t, y + h / 2 - t / 2, w - 2 * t, t],
      f: [x, y + t, t, h / 2 - t * 1.5], b: [x + w - t, y + t, t, h / 2 - t * 1.5], e: [x, y + h / 2 + t / 2, t, h / 2 - t * 1.5], c: [x + w - t, y + h / 2 + t / 2, t, h / 2 - t * 1.5] };
    for (const k of "abcdefg") {
      const [px, py, pw, ph] = P[k], lit = s.includes(k);
      c.fillStyle = lit ? on : off; if (lit && glow) { c.shadowColor = on; c.shadowBlur = glow; }
      c.beginPath();
      if (pw > ph) { c.moveTo(px, py + ph / 2); c.lineTo(px + ph / 2, py); c.lineTo(px + pw - ph / 2, py); c.lineTo(px + pw, py + ph / 2); c.lineTo(px + pw - ph / 2, py + ph); c.lineTo(px + ph / 2, py + ph); }
      else { c.moveTo(px + pw / 2, py); c.lineTo(px + pw, py + pw / 2); c.lineTo(px + pw, py + ph - pw / 2); c.lineTo(px + pw / 2, py + ph); c.lineTo(px, py + ph - pw / 2); c.lineTo(px, py + pw / 2); }
      c.closePath(); c.fill(); c.shadowBlur = 0;
    }
  }
  R.gear7 = (c, w, d, t) => {
    const r = rule(w, d, val(d, "rpmPct"), t);
    frame(c, w, (r && r.bg) || w.bg);
    const p = Math.min(w.w, w.h) * 0.1, gw = Math.min(w.w - 2 * p, (w.h - 2 * p) * 0.55);
    seg7(c, fmt(d.gear, { format: "gear" }), w.x + (w.w - gw) / 2, w.y + p, gw, w.h - 2 * p,
      (r && !r.blinkOff && r.color) || w.color || "#ff2a1a", w.offColor || "rgba(255,255,255,0.06)", w.glow ?? 12);
  };

  /* ---------------- barre de regime en arc ---------------- */
  R.arcbar = (c, w, d, t) => {
    frame(c, w, w.bg);
    const v = val(d, w.field || "rpm"), max = w.maxField ? (val(d, w.maxField) || 1) : (+w.max || 1), min = +w.min || 0;
    const f = isNil(v) ? 0 : Math.max(0, Math.min(1, (v - min) / (max - min)));
    const n = +w.segments || 40, cx = w.x + w.w / 2, cy = w.y + w.h * 0.92, r = Math.min(w.w / 2, w.h * 0.9) - 6, th = +w.thickness || r * 0.18;
    const a0 = Math.PI * (w.from ?? 1), a1 = Math.PI * (w.to ?? 2);
    for (let i = 0; i < n; i++) {
      const p = i / n, a = a0 + (a1 - a0) * p, a2 = a0 + (a1 - a0) * (i + 0.75) / n, on = (i + 0.5) / n <= f;
      c.beginPath(); c.arc(cx, cy, r, a, a2); c.arc(cx, cy, r - th, a2, a, true); c.closePath();
      c.fillStyle = on ? (p >= (w.zone2 ?? 0.9) ? (w.zoneColor2 || "#ff1a0d") : p >= (w.zone1 ?? 0.7) ? (w.zoneColor1 || "#ffd000") : (w.color || "#3f8bff")) : (w.offColor || "#2a2a2a");
      c.fill();
    }
  };

  /* ---------------- regime en courbe (bas-gauche -> virage -> droite), segments en degrade ---------------- */
  const mixC = (a, b, k) => { const h = q => [parseInt(q.slice(1, 3), 16), parseInt(q.slice(3, 5), 16), parseInt(q.slice(5, 7), 16)], A = h(a), B = h(b);
    return "rgb(" + A.map((v, i) => Math.round(v + (B[i] - v) * k)).join(",") + ")"; };
  const grad3 = (w, p) => { const c1 = w.c1 || "#2f8f2f", c2 = w.c2 || "#c8b21e", c3 = w.c3 || "#c8141e"; return p < 0.5 ? mixC(c1, c2, p * 2) : mixC(c2, c3, (p - 0.5) * 2); };
  R.rpmcurve = (c, w, d, t) => {
    frame(c, w, w.bg);
    const v = val(d, w.field || "rpm"), max = w.maxField ? (val(d, w.maxField) || +w.max || 8000) : (+w.max || 8000);
    const f = isNil(v) ? 0 : Math.max(0, Math.min(1, v / max)), n = +w.segments || 34, th = +w.thick || w.w * 0.11;
    const R0 = Math.min(+w.radius || w.h * 0.5, w.h - th * 0.4, w.w * 0.45);                 /* rayon du virage (bord interieur) */
    const fsN = +w.numSize || th * 0.42, ox = w.x + th + (w.numbers !== false && !w.numInside ? w.w * 0.05 : 0), bot = w.y + w.h - (w.numbers !== false && !w.numInside ? fsN * 0.8 : 0), topY = w.y + (w.numbers !== false ? w.h * 0.14 : 0) + th;
    const cx = ox + R0 + 0, cy = topY + R0;                                                  /* centre du virage */
    const L1 = Math.max(0, bot - cy), A = Math.PI / 2 * (R0 + th / 2), unitW = w.numbers !== false && w.unit !== false ? (+w.numSize || th * 0.42) * 3.6 : 6, L2 = Math.max(0, w.x + w.w - cx - unitW), tot = L1 + A + L2;
    const at = (s, off) => {          /* point sur la ligne mediane decalee de off (vers l'exterieur > 0) ; s = distance depuis le bas */
      const rm = R0 + th / 2 + off;
      if (s <= L1) return [cx - rm, bot - s, -1, 0];
      if (s <= L1 + A) { const a = Math.PI + (s - L1) / A * Math.PI / 2; return [cx + Math.cos(a) * rm, cy + Math.sin(a) * rm, Math.cos(a), Math.sin(a)]; }
      return [cx + (s - L1 - A), cy - rm, 0, -1]; };
    for (let i = 0; i < n; i++) {
      const s0 = tot * i / n, s1 = tot * (i + 1 - (w.gap ?? 0.22)) / n, on = (i + 0.5) / n <= f, p = i / (n - 1);
      const a0 = at(s0, -th / 2), a1 = at(s0, th / 2), b0 = at(s1, -th / 2), b1 = at(s1, th / 2);
      c.beginPath(); c.moveTo(a0[0], a0[1]); c.lineTo(a1[0], a1[1]); c.lineTo(b1[0], b1[1]); c.lineTo(b0[0], b0[1]); c.closePath();
      c.fillStyle = on ? grad3(w, p) : (w.offColor || "rgba(255,255,255,0.07)"); c.fill();
    }
    if (w.scale !== false) {                                    /* ligne d'echelle + reperes, cote interieur */
      c.save(); c.strokeStyle = w.scaleColor || "#ffffff"; c.fillStyle = w.scaleColor || "#ffffff"; c.lineWidth = Math.max(2, th * 0.06); c.beginPath();
      for (let k = 0; k <= 60; k++) { const q = at(tot * k / 60, -th / 2 - th * 0.14); k ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1]); } c.stroke();
      const nb = Math.round(max / 1000);
      for (let k = 0; k <= nb; k++) { const q = at(tot * k * 1000 / max, -th / 2 - th * 0.14), s2 = th * 0.055;
        c.beginPath(); c.moveTo(q[0] - q[2] * 0, q[1]); c.lineTo(q[0] - q[2] * s2 * 2 + q[3] * s2, q[1] - q[3] * s2 * 2 - q[2] * s2); c.lineTo(q[0] - q[2] * s2 * 2 - q[3] * s2, q[1] - q[3] * s2 * 2 + q[2] * s2); c.closePath(); c.fill(); }
      c.restore();
    }
    if (w.numbers !== false) { const nb = Math.round(max / 1000), fs = +w.numSize || th * 0.42;
      for (let k = w.numInside ? 1 : 0; k <= nb; k++) { const q = at(tot * k * 1000 / max, w.numInside ? -th / 2 - th * 0.14 - fs * 1.0 : th / 2 + fs * 0.9); txt(c, String(k), q[0], q[1], w.font || "7 Segments", fs, w.numColor || "#d8d8d8", "center", false); }
      if (w.unit !== false) { const q = at(tot, w.numInside ? -th / 2 - th * 0.14 - fs * 1.0 : th / 2 + fs * 0.9); txt(c, "x 1000", w.x + w.w - 4, q[1], w.font || "7 Segments", fs * 0.85, w.numColor || "#d8d8d8", "right", false); } }
  };
  /* ---------------- direction : curseur (slider) ou volant ---------------- */
  R.steer = (c, w, d, t) => {
    frame(c, w, w.bg);
    const s = Math.max(-1, Math.min(1, +val(d, "steer") || 0));
    if (w.style === "wheel") { const cx = w.x + w.w / 2, cy = w.y + w.h / 2, r = Math.min(w.w, w.h) / 2 - 4;
      c.save(); c.translate(cx, cy); c.rotate(s * (+w.lock || 450) * Math.PI / 180 / 2);
      c.lineWidth = r * 0.22; c.strokeStyle = w.color || "#e8e8e8"; c.beginPath(); c.arc(0, 0, r * 0.86, 0, Math.PI * 2); c.stroke();
      c.fillStyle = w.color || "#e8e8e8"; c.beginPath(); c.moveTo(-r * 0.8, -r * 0.05); c.quadraticCurveTo(0, r * 0.2, r * 0.8, -r * 0.05); c.lineTo(r * 0.2, r * 0.25); c.lineTo(r * 0.12, r * 0.86); c.lineTo(-r * 0.12, r * 0.86); c.lineTo(-r * 0.2, r * 0.25); c.closePath(); c.fill();
      c.fillStyle = w.mark || "#E10600"; c.fillRect(-r * 0.05, -r * 0.97, r * 0.1, r * 0.24); c.restore(); return; }
    const bw = Math.max(2, w.h * 0.08);
    c.fillStyle = w.track || "#ffffff"; c.fillRect(w.x, w.y, w.w, w.h); c.lineWidth = bw; c.strokeStyle = w.border || "#000"; c.strokeRect(w.x + bw / 2, w.y + bw / 2, w.w - bw, w.h - bw);
    const mw = w.w * (+w.markW || 0.09), mx = w.x + (w.w - mw) / 2 + s * (w.w - mw) / 2;
    c.fillStyle = w.mark || "#E10600"; c.fillRect(mx, w.y + bw, mw, w.h - bw * 2);
  };
  /* ---------------- lignes pedales (Steering / Throttle / Brake / Clutch) ---------------- */
  R.pedrow = (c, w, d, t) => {
    frame(c, w, w.bg);
    const rows = [["Steering", "steer", "#ffb000", true], ["Throttle", "throttle", w.throttleColor || "#4cf03c"], ["Brake", "brake", w.brakeColor || "#ff3b30"], ["Clutch", "clutch", w.clutchColor || "#3f7bff"]];
    const n = rows.length, gap = w.h * 0.03, rh = (w.h - gap * (n - 1)) / n, bw = w.w * (w.pct !== false ? 0.62 : 1);
    rows.forEach(([lab, f, col, ctr], i) => { const y = w.y + i * (rh + gap), v = +val(d, f) || 0;
      c.fillStyle = w.rowBg || "#2b2b2b"; c.fillRect(w.x, y, bw, rh);
      if (ctr) { c.fillStyle = col; c.fillRect(w.x + bw / 2 + v * bw / 2 - rh * 0.08, y, rh * 0.16, rh); }
      else { c.fillStyle = col; c.fillRect(w.x, y, bw * Math.max(0, Math.min(1, v)), rh); }
      txt(c, lab, w.x + bw / 2, y + rh / 2, w.font || "Roboto", rh * 0.55, !ctr && v > 0.5 ? "#1a2a1a" : (w.labelColor || "#8a8f96"), "center", true);
      if (w.pct !== false) txt(c, (ctr ? (v < 0 ? "L " : v > 0 ? "R " : "") + Math.round(Math.abs(v) * 100) : Math.round(v * 100)) + " %", w.x + w.w - 4, y + rh / 2, w.font || "Roboto", rh * 0.6, w.color || "#9aa0a6", "right", false); });
  };
  /* ---------------- case a titre dans le cadre (facon ecran de course) ---------------- */
  R.tbox = (c, w, d, t) => {
    const fs = Math.min(w.h * 0.17, 18), col = w.border || "#cfd3d8", lw = +w.borderW || 2, r = +w.radius || 8;
    if (w.bg) { rrect(c, w.x, w.y, w.w, w.h, r); c.fillStyle = w.bg; c.fill(); }
    c.save(); c.font = (w.bold !== false ? "700 " : "") + fs + "px " + (w.titleFont || "Rajdhani"); const tw = w.title ? c.measureText(w.title).width + fs * 0.8 : 0; c.restore();
    c.save(); rrect(c, w.x, w.y, w.w, w.h, r); c.lineWidth = lw; c.strokeStyle = col; c.stroke();
    if (tw) { c.clearRect && null; c.fillStyle = w.gapColor || w.bg || "#000"; c.fillRect(w.x + (w.w - tw) / 2, w.y - lw, tw, lw * 2 + 1); }
    c.restore();
    if (w.title) txt(c, w.title, w.x + w.w / 2, w.y + 1, w.titleFont || "Rajdhani", fs, w.titleColor || col, "center", true);
    if (w.field) { const v = val(d, w.field); txt(c, isNil(v) ? (w.empty || "-") : fmt(v, w) + (w.suffix || ""), w.x + w.w / 2, w.y + w.h * 0.56, w.font || "7 Segments", +w.size || w.h * 0.5, w.color || "#ffffff", "center", false); }
    else if (w.text) txt(c, w.text, w.x + w.w / 2, w.y + w.h * 0.56, w.font || "7 Segments", +w.size || w.h * 0.5, w.color || "#ffffff", "center", false);
  };
  /* ---------------- progression de la speciale (verticale, logo de la marque comme curseur) ---------------- */
  /* notes du copilote en cartes (1, 2 ou 3), dans un des styles de Pacenotes (ou celui choisi dans Pacenotes) */
  const PNSAMPLE = { d: 250, len: 1800, next: [{ t: "droite 3 se referme", in: 62 }, { t: "épingle gauche", in: 325 }, { t: "attention sur crête", in: 540 }] };
  R.pncards = (c, w, d, t) => {
    frame(c, w, w.bg);
    const P = window.RSIM && RSIM.PNCARD; if (!P) return;
    const pn = d.pn && d.pn.next && d.pn.next.length ? d.pn : (!d.connected || d.preview || w._edit ? PNSAMPLE : null);
    if (!pn) return;
    const th = P.THS.includes(w.style) ? w.style : P.theme(), n = Math.max(1, Math.min(3, +w.count || 3)), rows = pn.next.slice(0, n);
    const col = w.layout === "col" || (w.layout !== "row" && w.h > w.w * 1.1), gap = 10, warn = +w.warn || 80;
    const ws = rows.map(r => P.cardW(c, r, th)), H0 = 150;
    const tw = col ? Math.max(...ws) : ws.reduce((a, b) => a + b, 0) + gap * (rows.length - 1), th0 = col ? H0 * rows.length + gap * (rows.length - 1) : H0;
    const k = Math.min(w.w / tw, w.h / th0);
    let x = w.x + (w.w - tw * k) / 2, y = w.y + (w.h - th0 * k) / 2;
    rows.forEach((r, i) => {
      c.save(); c.translate(col ? w.x + (w.w - ws[i] * k) / 2 : x, y); c.scale(k, k);
      if (i && w.dim !== false) c.globalAlpha *= 0.75;
      P.card(c, r, th, i === 0, i === 0 && r.in < warn, t); c.restore();
      if (col) y += (H0 + gap) * k; else x += (ws[i] + gap) * k;
    });
  };
  R.stagebar = (c, w, d, t) => {
    const p = Math.max(0, Math.min(1, +val(d, w.field || "lapPct") || 0)), rw = Math.min(w.w * 0.32, 18), cx = w.x + w.w / 2;
    const top = w.y + (w.pct !== false ? 44 : 10), bot = w.y + w.h - 10, H_ = bot - top;
    if (w.bg) { rrect(c, w.x, w.y, w.w, w.h, w.radius ?? 10); c.fillStyle = w.bg; c.fill(); }
    rrect(c, cx - rw / 2, top, rw, H_, rw / 2); c.fillStyle = w.track || "rgba(255,255,255,.15)"; c.fill();
    if (p > 0) { rrect(c, cx - rw / 2, bot - H_ * p, rw, H_ * p, rw / 2); c.fillStyle = w.color || "#E10600"; c.fill(); }
    if (w.ticks !== false) { c.fillStyle = w.tickColor || "rgba(255,255,255,.55)"; for (let i = 1; i < 10; i++) { const y = bot - H_ * i / 10; c.fillRect(cx - rw / 2 - (i % 5 ? 4 : 9), y - 1, i % 5 ? 4 : 9, 2); } }
    const cy = bot - H_ * p, cs = Math.min(w.w * 0.95, 64);
    if (w.logo && drawImg(c, w.logo, cx - cs / 2, cy - cs / 2, cs, cs, "contain")) {}
    else { c.beginPath(); c.arc(cx, cy, cs * 0.28, 0, Math.PI * 2); c.fillStyle = w.cursor || w.color || "#E10600"; c.fill(); c.lineWidth = 3; c.strokeStyle = w.text || "#fff"; c.stroke(); }
    if (w.pct !== false) txt(c, Math.round(p * 100) + "%", cx, w.y + 22, w.font || "Rajdhani", 26, w.text || "#fff", "center", true);
  };

  /* ---------------- barre de delta (centre = 0) ---------------- */
  R.deltabar = (c, w, d, t) => {
    frame(c, w, w.bg);
    const v = val(d, "delta"), rg = +w.range || 2, bh = w.h * 0.42, y = w.y + (w.text !== false ? 0 : (w.h - bh) / 2), mid = w.x + w.w / 2;
    c.fillStyle = w.track || "#141a3a"; c.fillRect(w.x, y, w.w, bh);
    if (!isNil(v)) { const k = Math.max(-1, Math.min(1, v / rg)); c.fillStyle = v <= 0 ? (w.good || "#21e05d") : (w.bad || "#ff3b30"); c.fillRect(Math.min(mid, mid + k * w.w / 2), y, Math.abs(k) * w.w / 2, bh); }
    c.fillStyle = w.tick || "#ffffff"; c.fillRect(mid - 1, y - bh * 0.2, 2, bh * 1.2);
    if (w.text !== false) { const tw = w.w * 0.22; c.fillStyle = w.track || "#141a3a"; c.fillRect(mid - tw / 2, y + bh + 2, tw, w.h - bh - 2);
      txt(c, isNil(v) ? "0.00" : Math.abs(v).toFixed(2), mid, y + bh + 2 + (w.h - bh - 2) / 2, w.font || "7 Segments", (w.h - bh) * 0.75, "#ffffff", "center", false); }
  };

  /* ---------------- un dash entier comme element (deplacable / redimensionnable) ---------------- */
  const DASHC = {}, DASHP = {};
  RSIMC_loadDash = id => {                     /* charge un dash perso (api/dashboard) une seule fois */
    if (DASHC[id]) return Promise.resolve(DASHC[id]);
    if (!DASHP[id]) DASHP[id] = fetch("api/dashboard?id=" + encodeURIComponent(id)).then(r => r.json()).then(j => (j && j.pages ? (DASHC[id] = j) : null)).catch(() => null);
    return DASHP[id];
  };
  let DEPTH = 0;
  R.dashref = (c, w, d, t) => {
    if (w.bg) frame(c, w, w.bg);
    let dw = 1000, dh = 450, run = null;
    if (w.family && w.family !== "custom" && window.RSIM && RSIM.FAMILIES && RSIM.FAMILIES[w.family]) {      /* chaque famille a sa propre toile (1000x450, 1600x900...) */
      const asp = (RSIM.ASPECT && RSIM.ASPECT[w.family]) || [1000, 450]; dw = asp[0]; dh = asp[1];
      run = () => RSIM.FAMILIES[w.family](c, d, w.theme || {}, t); }
    else if (w.dash) { const D = DASHC[w.dash]; if (!D) RSIMC_loadDash(w.dash);
      else if (DEPTH < 2) { dw = D.w || 1000; dh = D.h || 450; const D2 = w.transparent ? Object.assign({}, D, { bg: "rgba(0,0,0,0)", pages: D.pages.map(p => Object.assign({}, p, { bg: p.bg ? "rgba(0,0,0,0)" : p.bg })) }) : D;
        run = () => { DEPTH++; try { draw(c, d, D2, +w.page || 0, t); } finally { DEPTH--; } }; } }
    if (!run) { c.save(); c.strokeStyle = "#555"; c.setLineDash([8, 6]); c.strokeRect(w.x, w.y, w.w, w.h); c.restore();
      txt(c, w.name || "Dash", w.x + w.w / 2, w.y + w.h / 2, "Roboto", Math.min(28, w.h * 0.12), "#888", "center", true); return; }
    const kx = w.w / dw, ky = w.h / dh, k = Math.min(kx, ky), st = w.fit === "stretch";
    c.save(); c.beginPath(); c.rect(w.x, w.y, w.w, w.h); c.clip();
    if (st) { c.translate(w.x, w.y); c.scale(kx, ky); } else { c.translate(w.x + (w.w - dw * k) / 2, w.y + (w.h - dh * k) / 2); c.scale(k, k); }
    try { run(); } catch (e) {}
    c.restore();
  };

  /* ---------------- image ---------------- */
  R.image = (c, w, d, t) => {
    const r = rule(w, d, null, t); if (r && r.blinkOff) return;
    if (!drawImg(c, w.src, w.x, w.y, w.w, w.h, w.fit || "contain")) {
      c.strokeStyle = "#555"; c.setLineDash([6, 4]); c.strokeRect(w.x, w.y, w.w, w.h); c.setLineDash([]);
      txt(c, "IMAGE", w.x + w.w / 2, w.y + w.h / 2, "Roboto", 16, "#777", "center", true);
    }
  };


  /* ---------------- materiel realiste (dessin procedural) ---------------- */
  function hex2rgb(h) { h = (h || "#888").replace("#", ""); if (h.length === 3) h = h.split("").map(x => x + x).join("");
    const n = parseInt(h.slice(0, 6), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function shade(h, f) { if (!/^#/.test(h || "")) return h; const [r, g, b] = hex2rgb(h);
    const m = v => Math.round(f >= 0 ? v + (255 - v) * f : v * (1 + f)); return `rgb(${m(r)},${m(g)},${m(b)})`; }
  function rgba(h, a) { const [r, g, b] = hex2rgb(h); return `rgba(${r},${g},${b},${a})`; }
  function screw(c, x, y, r) {
    const g = c.createRadialGradient(x - r * 0.3, y - r * 0.3, r * 0.1, x, y, r); g.addColorStop(0, "#e8e8e8"); g.addColorStop(0.6, "#8a8a8a"); g.addColorStop(1, "#3a3a3a");
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = g; c.fill();
    c.strokeStyle = "#2a2a2a"; c.lineWidth = r * 0.25; c.beginPath(); c.moveTo(x - r * 0.55, y - r * 0.2); c.lineTo(x + r * 0.55, y + r * 0.2); c.stroke();
  }
  function plate(c, label, cx, y, w, font, size) { // plaque alu gravee
    const h = size * 1.5, x = cx - w / 2;
    const g = c.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, "#d4d6d9"); g.addColorStop(0.5, "#a9acb0"); g.addColorStop(1, "#8c8f93");
    c.save(); c.shadowColor = "rgba(0,0,0,0.6)"; c.shadowBlur = 4; c.shadowOffsetY = 2; rrect(c, x, y, w, h, 4); c.fillStyle = g; c.fill(); c.restore();
    c.fillStyle = pattern(c, "brushed"); c.globalAlpha = 0.35; rrect(c, x, y, w, h, 4); c.fill(); c.globalAlpha = 1;
    txt(c, label, cx, y + h / 2 + 1, font || "Rajdhani", size, "rgba(255,255,255,0.5)", "center", true);
    txt(c, label, cx, y + h / 2, font || "Rajdhani", size, "#1a1c1f", "center", true);
  }
  function hexNut(c, cx, cy, r) {
    c.beginPath(); for (let i = 0; i < 6; i++) { const a = Math.PI / 6 + i * Math.PI / 3; c.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); } c.closePath();
    const g = c.createLinearGradient(cx - r, cy - r, cx + r, cy + r); g.addColorStop(0, "#f4f4f4"); g.addColorStop(0.45, "#9a9a9a"); g.addColorStop(0.55, "#c8c8c8"); g.addColorStop(1, "#4a4a4a");
    c.save(); c.shadowColor = "rgba(0,0,0,0.7)"; c.shadowBlur = 8; c.shadowOffsetY = 4; c.fillStyle = g; c.fill(); c.restore();
    c.lineWidth = 1.5; c.strokeStyle = "#3a3a3a"; c.stroke();
    const g2 = c.createRadialGradient(cx, cy, r * 0.1, cx, cy, r * 0.6); g2.addColorStop(0, "#d0d0d0"); g2.addColorStop(1, "#5a5a5a");
    c.beginPath(); c.arc(cx, cy, r * 0.6, 0, Math.PI * 2); c.fillStyle = g2; c.fill();
  }
  function ledLit(w, d, pressed) { return pressed || (w.ledField ? lampOn({ field: w.ledField, op: w.ledOp, v: w.ledV }, d) : false); }

  // bouton poussoir rond industriel (bague moletee + capuchon bombe)
  function drawPush(c, w, d, pressed) {
    const cx = w.x + w.w / 2, bh = w.plate ? w.h - (w.size || 24) * 1.9 : w.h, cy = w.y + bh / 2, r = Math.min(w.w, bh) / 2 - 3;
    const col = w.cap || w.border || "#d01818", lit = ledLit(w, d, pressed) && w.led !== false;
    c.save(); c.shadowColor = "rgba(0,0,0,0.75)"; c.shadowBlur = r * 0.25; c.shadowOffsetY = r * 0.1;
    const gb = c.createLinearGradient(cx, cy - r, cx, cy + r); gb.addColorStop(0, "#5a5d61"); gb.addColorStop(0.5, "#1c1d1f"); gb.addColorStop(1, "#3a3c40");
    c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = gb; c.fill(); c.restore();
    c.strokeStyle = "rgba(255,255,255,0.10)"; c.lineWidth = 1.2;            // moletage
    for (let i = 0; i < 72; i++) { const a = i * Math.PI / 36; c.beginPath(); c.moveTo(cx + Math.cos(a) * r * 0.86, cy + Math.sin(a) * r * 0.86); c.lineTo(cx + Math.cos(a) * r * 0.98, cy + Math.sin(a) * r * 0.98); c.stroke(); }
    const gc = c.createLinearGradient(cx, cy - r * 0.86, cx, cy + r * 0.86); gc.addColorStop(0, "#e6e8ea"); gc.addColorStop(0.5, "#6e7176"); gc.addColorStop(1, "#c9ccd0");
    c.beginPath(); c.arc(cx, cy, r * 0.84, 0, Math.PI * 2); c.fillStyle = gc; c.fill();      // bague chromee
    c.beginPath(); c.arc(cx, cy, r * 0.74, 0, Math.PI * 2); c.fillStyle = "#050505"; c.fill(); // puits
    if (lit) { c.save(); c.shadowColor = col; c.shadowBlur = r * 0.6; c.beginPath(); c.arc(cx, cy, r * 0.72, 0, Math.PI * 2); c.strokeStyle = shade(col, 0.4); c.lineWidth = r * 0.05; c.stroke(); c.restore(); }
    const k = pressed ? 0.66 : 0.70, oy = pressed ? r * 0.03 : -r * 0.02, cr = r * k;
    const g = c.createRadialGradient(cx - cr * 0.35, cy + oy - cr * 0.45, cr * 0.05, cx, cy + oy, cr);
    g.addColorStop(0, shade(col, lit ? 0.75 : 0.45)); g.addColorStop(0.55, lit ? shade(col, 0.15) : col); g.addColorStop(1, shade(col, -0.55));
    c.beginPath(); c.arc(cx, cy + oy, cr, 0, Math.PI * 2); c.fillStyle = g; c.fill();
    c.lineWidth = 1.5; c.strokeStyle = shade(col, -0.7); c.stroke();
    const gs = c.createLinearGradient(0, cy + oy - cr, 0, cy + oy); gs.addColorStop(0, `rgba(255,255,255,${pressed ? 0.25 : 0.55})`); gs.addColorStop(1, "rgba(255,255,255,0)");
    c.beginPath(); c.ellipse(cx, cy + oy - cr * 0.45, cr * 0.68, cr * 0.42, 0, 0, Math.PI * 2); c.fillStyle = gs; c.fill();   // reflet
    const lab = w.plate ? (w.icon || "") : (w.text || "");
    if (lab) { const sz = w.capSize || Math.min(cr * 0.5, (cr * 1.6) / Math.max(1, lab.length * 0.55));
      txt(c, lab, cx, cy + oy + 1.5, w.font || "Rajdhani", sz, "rgba(0,0,0,0.45)", "center", true);
      txt(c, lab, cx, cy + oy, w.font || "Rajdhani", sz, w.color || "#fff", "center", true); }
    if (w.plate && w.text) plate(c, w.text, cx, w.y + bh + 6, Math.min(w.w, Math.max(r * 2, w.text.length * (w.size || 24) * 0.62 + 20)), w.font, w.size || 24);
  }
  // touche carree type keycap de button box (bande LED en haut)
  function drawCap(c, w, d, pressed) {
    const col = w.cap || w.border || "#a1161a", lit = ledLit(w, d, pressed), dy = pressed ? 4 : 0, rad = Math.min(w.w, w.h) * 0.12;
    c.save(); c.shadowColor = "rgba(0,0,0,0.8)"; c.shadowBlur = 14; c.shadowOffsetY = 6;
    rrect(c, w.x, w.y, w.w, w.h, rad); c.fillStyle = "#08090a"; c.fill(); c.restore();          // logement
    rrect(c, w.x, w.y, w.w, w.h, rad); c.lineWidth = 2; c.strokeStyle = "#2e3034"; c.stroke();
    const m = Math.min(w.w, w.h) * 0.07, x = w.x + m, y = w.y + m + dy, ww = w.w - 2 * m, hh = w.h - 2 * m - 4;
    const gs = c.createLinearGradient(0, y, 0, y + hh); gs.addColorStop(0, "#4a4d52"); gs.addColorStop(1, "#141517");
    rrect(c, x, y, ww, hh, rad * 0.8); c.fillStyle = gs; c.fill();                                  // flancs
    const t = Math.min(ww, hh) * 0.08, fx = x + t, fy = y + t * 0.6, fw = ww - 2 * t, fh = hh - t * 1.8;
    const gf = c.createLinearGradient(0, fy, 0, fy + fh); gf.addColorStop(0, w.tint === false ? (pressed ? "#26282b" : "#34373b") : shade(col, pressed ? -0.72 : -0.62)); gf.addColorStop(1, w.tint === false ? "#1d1f22" : shade(col, -0.85));
    rrect(c, fx, fy, fw, fh, rad * 0.6); c.fillStyle = gf; c.fill();                                // face
    const gl = c.createLinearGradient(0, fy, 0, fy + fh * 0.5); gl.addColorStop(0, "rgba(255,255,255,0.10)"); gl.addColorStop(1, "rgba(255,255,255,0)");
    rrect(c, fx, fy, fw, fh * 0.5, rad * 0.6); c.fillStyle = gl; c.fill();
    const lh = Math.max(5, fh * 0.07);                                                             // bande LED
    c.save(); if (lit) { c.shadowColor = col; c.shadowBlur = 16; }
    rrect(c, fx + fw * 0.12, fy + fh * 0.1, fw * 0.76, lh, lh / 2); c.fillStyle = lit ? shade(col, 0.35) : shade(col, -0.6); c.fill(); c.restore();
    const lab = w.text || "", sz = Math.min(w.size || 999, fh * 0.44, fw * 0.92 / Math.max(1, lab.length * 0.52));
    txt(c, lab, fx + fw / 2, fy + fh * 0.58, w.font || "Rajdhani", sz, lit ? "#fff" : (w.color || "#e8e8e8"), "center", true);
  }

  /* ---------------- boutons stylises ---------------- */
  const baseButton = R.button;
  function chromeRing(c, cx, cy, r) {
    const g = c.createLinearGradient(cx, cy - r, cx, cy + r); g.addColorStop(0, "#f2f2f2"); g.addColorStop(0.5, "#7a7a7a"); g.addColorStop(1, "#d9d9d9");
    c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = g; c.fill();
  }
  R.button = (c, w, d, t) => {
    const pressed = (w._down) || (w._pressed && t - w._pressed < 0.2);
    const st = w.style || "plain", cx = w.x + w.w / 2, cy = w.y + w.h / 2, r = Math.min(w.w, w.h) / 2 - 2;
    if (st === "start") {
      chromeRing(c, cx, cy, r);
      const g = c.createRadialGradient(cx - r * 0.2, cy - r * 0.3, r * 0.1, cx, cy, r * 0.85);
      g.addColorStop(0, pressed ? "#b01010" : "#ff4a3a"); g.addColorStop(1, pressed ? "#5a0505" : "#a40d0d");
      c.beginPath(); c.arc(cx, cy, r * 0.84, 0, Math.PI * 2); c.fillStyle = g; c.fill();
      const ledOn = pressed || (w.ledField && lampOn({ field: w.ledField, op: w.ledOp, v: w.ledV }, d));
      c.fillStyle = ledOn ? "#3dff5a" : "#174d20"; if (ledOn) { c.shadowColor = "#3dff5a"; c.shadowBlur = 10; }
      rrect(c, cx - r * 0.18, cy - r * 0.5, r * 0.36, r * 0.09, 3); c.fill(); c.shadowBlur = 0;
      txt(c, w.text1 || "ENGINE", cx, cy - r * 0.18, w.font || "Roboto", r * 0.2, "#fff", "center", true);
      txt(c, w.text || "START", cx, cy + r * 0.05, w.font || "Roboto", r * 0.26, "#fff", "center", true);
      c.fillStyle = "#fff"; c.fillRect(cx - r * 0.42, cy + r * 0.2, r * 0.84, 2);
      txt(c, w.text2 || "STOP", cx, cy + r * 0.36, w.font || "Roboto", r * 0.17, "#fff", "center", true);
    } else if (st === "round") {
      chromeRing(c, cx, cy, r);
      const g = c.createRadialGradient(cx - r * 0.25, cy - r * 0.3, r * 0.05, cx, cy, r * 0.8);
      g.addColorStop(0, pressed ? "#cfcfcf" : "#ffffff"); g.addColorStop(1, pressed ? "#8a8a8a" : "#bdbdbd");
      c.beginPath(); c.arc(cx, cy, r * 0.78, 0, Math.PI * 2); c.fillStyle = g; c.fill();
      if (w.text) txt(c, w.text, cx, cy, w.font, w.size || r * 0.35, w.color || "#222", "center", true);
    } else if (st === "pill") {
      rrect(c, w.x, w.y, w.w, w.h, Math.min(w.w, w.h) / 2.4); c.fillStyle = pressed ? (w.pressBg || "#fff") : (w.bg || "#151a22"); c.fill();
      c.lineWidth = w.borderW || 5; c.strokeStyle = w.border || "#a1161a"; c.stroke();
      txt(c, w.text || "Text", cx, cy, w.font, w.size || 24, pressed ? (w.pressColor || "#000") : (w.color || "#fff"), "center", true);
    } else if (st === "push") { drawPush(c, w, d, pressed);
    } else if (st === "cap") { drawCap(c, w, d, pressed);
    } else if (st === "shift") { drawShift(c, w, d, pressed);
    } else if (st === "image") {
      c.save(); if (pressed) { c.translate(cx, cy); c.scale(0.94, 0.94); c.translate(-cx, -cy); }
      if (!drawImg(c, w.src, w.x, w.y, w.w, w.h, "contain")) baseButton(c, w, d, t);
      else if (w.text) txt(c, w.text, cx, cy, w.font || "Roboto", w.size || Math.min(w.w, w.h) * 0.2, w.color || "#ffffff", "center", true);
      c.restore();
    } else baseButton(c, w, d, t);
  };

  /* ---------------- interrupteurs (etat ON/OFF) ---------------- */
  function switchState(w, d) {
    if (w.stateField) return test(val(d, w.stateField), w.stateOp || "==", w.stateV === undefined || w.stateV === "" ? 1 : +w.stateV);
    return !!w._on;
  }
  R.switch = (c, w, d, t) => {
    const on = switchState(w, d), st = w.style || "rocker", cx = w.x + w.w / 2, cy = w.y + w.h / 2;
    const glowC = w.color || "#ff5a14";
    const bh = w.plate ? w.h - (w.size || 16) * 2 : w.h;
    if (st === "image") {   // photo d'un vrai interrupteur : allume = halo de couleur + plus lumineux, eteint = un peu sombre
      c.save();
      if (on) { c.shadowColor = glowC; c.shadowBlur = Math.min(w.w, w.h) * 0.25; }
      else c.globalAlpha = w.offAlpha ?? 0.82;
      if (!drawImg(c, on && w.srcOn ? w.srcOn : w.src, w.x, w.y, w.w, bh, "contain")) { c.restore(); c.strokeStyle = "#555"; c.strokeRect(w.x, w.y, w.w, bh); return; }
      if (on && w.glow !== false) { c.shadowBlur = 0; c.globalCompositeOperation = "lighter"; c.globalAlpha = 0.18; drawImg(c, w.src, w.x, w.y, w.w, bh, "contain"); }
      c.restore();
      if (w.plate && w.text) txt(c, w.text, cx, w.y + bh + (w.size || 16), w.font || "Roboto", w.size || 16, w.color2 || "#ffffff", "center", true);
      return;
    }
    if (st === "rocker") { // interrupteur a bascule lumineux (type Carling)
      c.save(); c.shadowColor = "rgba(0,0,0,0.8)"; c.shadowBlur = 12; c.shadowOffsetY = 5;
      rrect(c, w.x, w.y, w.w, bh, 10); const gb = c.createLinearGradient(0, w.y, 0, w.y + bh); gb.addColorStop(0, "#3a3c40"); gb.addColorStop(1, "#111214");
      c.fillStyle = gb; c.fill(); c.restore();
      const m = Math.min(w.w, bh) * 0.11, x = w.x + m, y = w.y + m, ww = w.w - 2 * m, hh = bh - 2 * m;
      rrect(c, x - 2, y - 2, ww + 4, hh + 4, 6); c.fillStyle = "#020202"; c.fill();
      const g = c.createLinearGradient(0, y, 0, y + hh);   // bascule : moitie haute enfoncee si ON
      if (on) { g.addColorStop(0, "#0d0d0e"); g.addColorStop(0.48, "#2a2b2e"); g.addColorStop(0.52, "#45474b"); g.addColorStop(1, "#1a1b1d"); }
      else { g.addColorStop(0, "#1a1b1d"); g.addColorStop(0.48, "#45474b"); g.addColorStop(0.52, "#2a2b2e"); g.addColorStop(1, "#0d0d0e"); }
      rrect(c, x, y, ww, hh, 5); c.fillStyle = g; c.fill();
      const lx = x + ww * 0.2, lw = ww * 0.6, ly = y + hh * 0.12, lh = hh * 0.3;   // fenetre lumineuse
      c.save(); if (on) { c.shadowColor = glowC; c.shadowBlur = 20; }
      const gl = c.createLinearGradient(0, ly, 0, ly + lh); gl.addColorStop(0, on ? shade(glowC, 0.6) : shade(glowC, -0.55)); gl.addColorStop(1, on ? glowC : shade(glowC, -0.8));
      rrect(c, lx, ly, lw, lh, 3); c.fillStyle = gl; c.fill(); c.restore();
      c.strokeStyle = "#8a8d92"; c.lineWidth = 2.5; c.beginPath(); c.arc(cx, y + hh * 0.75, Math.min(ww, hh) * 0.08, 0, Math.PI * 2); c.stroke();
    } else if (st === "roundLed" || st === "round") {
      const r = Math.min(w.w, w.h) / 2 - 2;
      c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = "#050505"; c.fill();
      const g = c.createRadialGradient(cx - r * 0.2, cy - r * 0.25, r * 0.1, cx, cy, r * 0.8); g.addColorStop(0, "#3a3a3a"); g.addColorStop(1, "#0e0e0e");
      c.beginPath(); c.arc(cx, cy, r * 0.82, 0, Math.PI * 2); c.fillStyle = g; c.fill();
      if (st === "roundLed") { c.beginPath(); c.arc(cx, cy - r * 0.2, r * 0.1, 0, Math.PI * 2); c.fillStyle = on ? glowC : "#3a1a10";
        if (on) { c.shadowColor = glowC; c.shadowBlur = 14; } c.fill(); c.shadowBlur = 0; }
      else if (on) { c.beginPath(); c.arc(cx, cy, r * 0.9, 0, Math.PI * 2); c.lineWidth = 4; c.strokeStyle = glowC; c.shadowColor = glowC; c.shadowBlur = 12; c.stroke(); c.shadowBlur = 0; }
    } else if (st === "square") {
      rrect(c, w.x, w.y, w.w, w.h, 10); c.fillStyle = "#050505"; c.fill();
      const m = Math.min(w.w, w.h) * 0.1;
      const g = c.createLinearGradient(0, w.y, 0, w.y + w.h); g.addColorStop(0, "#2c2c2c"); g.addColorStop(1, "#0b0b0b");
      rrect(c, w.x + m, w.y + m, w.w - 2 * m, w.h - 2 * m, 8); c.fillStyle = g; c.fill();
      if (on) { c.lineWidth = 4; c.strokeStyle = glowC; c.shadowColor = glowC; c.shadowBlur = 12; c.stroke(); c.shadowBlur = 0; }
    } else if (st === "kill" || st === "toggle") { // levier metal (+ capot de securite pour "kill")
      const bw = Math.min(w.w, bh * 0.55), pcy = w.y + bh * 0.5;
      if (st === "kill") {   // embase du capot
        c.save(); c.shadowColor = "rgba(0,0,0,0.8)"; c.shadowBlur = 10; c.shadowOffsetY = 4;
        rrect(c, cx - bw * 0.48, w.y + bh * 0.08, bw * 0.96, bh * 0.86, 8); c.fillStyle = "#161719"; c.fill(); c.restore();
        screw(c, cx, w.y + bh * 0.88, bw * 0.06);
      }
      if (st === "toggle") { const gp = c.createRadialGradient(cx, pcy, bw * 0.2, cx, pcy, bw * 0.48); gp.addColorStop(0, "#1a1b1d"); gp.addColorStop(1, "#050506");
        c.save(); c.shadowColor = "rgba(0,0,0,0.6)"; c.shadowBlur = 6; c.shadowOffsetY = 3; c.beginPath(); c.arc(cx, pcy, bw * 0.46, 0, Math.PI * 2); c.fillStyle = gp; c.fill(); c.restore();
        txt(c, "ON", cx, w.y + bh * 0.08, "Rajdhani", bw * 0.16, on ? "#fff" : "#2a2a2a", "center", true);
        txt(c, "OFF", cx, w.y + bh * 0.95, "Rajdhani", bw * 0.16, on ? "#2a2a2a" : "#fff", "center", true); }
      hexNut(c, cx, pcy, bw * 0.3);
      const dir = on ? -1 : 1, len = bh * 0.3, tipY = pcy + dir * len;
      c.save(); c.shadowColor = "rgba(0,0,0,0.6)"; c.shadowBlur = 8; c.shadowOffsetX = 4; c.shadowOffsetY = 6;  // ombre du levier
      c.beginPath(); c.moveTo(cx - bw * 0.07, pcy); c.lineTo(cx - bw * 0.045, tipY); c.lineTo(cx + bw * 0.045, tipY); c.lineTo(cx + bw * 0.07, pcy); c.closePath();
      const gl = c.createLinearGradient(cx - bw * 0.08, 0, cx + bw * 0.08, 0); gl.addColorStop(0, "#6a6a6a"); gl.addColorStop(0.4, "#ffffff"); gl.addColorStop(1, "#5a5a5a");
      c.fillStyle = gl; c.fill(); c.restore();
      const gt = c.createRadialGradient(cx - bw * 0.03, tipY - bw * 0.03, 1, cx, tipY, bw * 0.09); gt.addColorStop(0, "#fff"); gt.addColorStop(1, on && st === "toggle" ? glowC : "#8a8a8a");
      c.beginPath(); c.arc(cx, tipY, bw * 0.085, 0, Math.PI * 2); c.fillStyle = gt; c.fill();
      if (st === "kill") {
        const capC = w.capColor || "rgba(200,20,20,0.75)", hy = w.y + bh * 0.06;
        c.fillStyle = "#b8bbbf"; rrect(c, cx - bw * 0.44, hy - 4, bw * 0.88, 10, 3); c.fill();   // charniere
        if (on) {   // capot releve (vu en raccourci)
          rrect(c, cx - bw * 0.44, hy - bh * 0.05, bw * 0.88, bh * 0.1, 6); c.fillStyle = capC; c.fill();
          c.strokeStyle = "rgba(255,255,255,0.45)"; c.lineWidth = 2; c.stroke();
        } else {
          rrect(c, cx - bw * 0.44, hy + 4, bw * 0.88, bh * 0.84, 12); c.fillStyle = capC; c.fill();
          c.strokeStyle = "rgba(255,255,255,0.35)"; c.lineWidth = 2; c.stroke();
          const gr = c.createLinearGradient(cx - bw * 0.44, 0, cx + bw * 0.44, 0); gr.addColorStop(0, "rgba(255,255,255,0.35)"); gr.addColorStop(0.25, "rgba(255,255,255,0.05)"); gr.addColorStop(0.8, "rgba(255,255,255,0)"); gr.addColorStop(1, "rgba(255,255,255,0.2)");
          rrect(c, cx - bw * 0.44, hy + 4, bw * 0.88, bh * 0.84, 12); c.fillStyle = gr; c.fill();
        }
      }
    }
    if (w.plate && w.text) { plate(c, w.text, cx, w.y + bh + 8, Math.max(w.w, w.text.length * (w.size || 16) * 0.62 + 16), w.font, w.size || 16); return; }
    if (w.text) txt(c, w.text, cx, w.y + w.h + (w.size || 16) * 0.8, w.font, w.size || 16, w.labelColor || "#ddd", "center", true);
  };

  /* ---------------- LEDs : styles supplementaires ---------------- */
  const baseLeds = R.leds;
  R.leds = (c, w, d, t) => {
    if (w.shape !== "glass" && w.shape !== "rect") return baseLeds(c, w, d, t);
    frame(c, w, w.bg);
    const cols = ledColors(d, w, t), n = cols.length, vert = w.orient === "v", step = (vert ? w.h : w.w) / n;
    for (let i = 0; i < n; i++) {
      const col = cols[i], cx = vert ? w.x + w.w / 2 : w.x + step * i + step / 2, cy = vert ? w.y + step * i + step / 2 : w.y + w.h / 2;
      if (w.shape === "rect") {
        const sz = step * (w.size ?? 0.86); c.fillStyle = col || w.offColor || "#2a2a2a";
        if (col && w.glow !== 0) { c.shadowColor = col; c.shadowBlur = w.glow || 12; }
        if (vert) c.fillRect(w.x, cy - sz / 2, w.w, sz); else c.fillRect(cx - sz / 2, w.y, sz, w.h); c.shadowBlur = 0;
      } else { // LED "verre" avec reflet
        const r = Math.min(step, vert ? w.w : w.h) * 0.42;
        c.beginPath(); c.arc(cx, cy, r * 1.15, 0, Math.PI * 2); c.fillStyle = "#0a0a0a"; c.fill();
        const base = col || w.offColor || "#3a3a3a";
        const g = c.createRadialGradient(cx - r * 0.3, cy - r * 0.35, r * 0.1, cx, cy, r);
        g.addColorStop(0, col ? "#ffffff" : "#8a8a8a"); g.addColorStop(0.35, base); g.addColorStop(1, col ? base : "#1a1a1a");
        if (col && w.glow !== 0) { c.shadowColor = col; c.shadowBlur = w.glow || 16; }
        c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.shadowBlur = 0;
      }
    }
  };

  /* ================= PACK REALISTE : matieres, afficheurs, voyants, boutons, deco ================= */
  function seeded(n) { let x = n || 1; return () => (x = (x * 16807) % 2147483647) / 2147483647; }
  const PAT2 = {};
  function pattern2(c, kind) {                       // matieres haute definition (tuiles generees une fois)
    if (PAT2[kind]) return PAT2[kind];
    const o = document.createElement("canvas"), g = o.getContext("2d"), rnd = seeded(kind.length * 977);
    if (kind === "twill" || kind === "kevlar") {     // carbone serge 2x2 : meches qui alternent en diagonale
      const s = 10, n = 8; o.width = o.height = s * n;
      const K = kind === "kevlar" ? ["#4a3a08", "#c9a227", "#e8c84a", "#7a5f10"] : ["#060606", "#2e2e2e", "#3d3d3d", "#0b0b0b"];
      g.fillStyle = K[0]; g.fillRect(0, 0, o.width, o.height);
      for (let r = 0; r < n; r++) for (let q = 0; q < n; q++) {
        const hor = ((q + r) % 4) < 2, x = q * s, y = r * s;
        const gr = hor ? g.createLinearGradient(x, y, x, y + s) : g.createLinearGradient(x, y, x + s, y);
        gr.addColorStop(0, K[3]); gr.addColorStop(0.35, hor ? K[2] : K[1]); gr.addColorStop(0.65, hor ? K[1] : K[2]); gr.addColorStop(1, K[0]);
        g.fillStyle = gr; g.fillRect(x + 0.4, y + 0.4, s - 0.8, s - 0.8);
        g.strokeStyle = kind === "kevlar" ? "rgba(255,240,180,0.10)" : "rgba(255,255,255,0.05)"; g.lineWidth = 0.6;      // fibres
        for (let k = 1; k < 4; k++) { g.beginPath(); if (hor) { g.moveTo(x, y + k * s / 4); g.lineTo(x + s, y + k * s / 4); } else { g.moveTo(x + k * s / 4, y); g.lineTo(x + k * s / 4, y + s); } g.stroke(); }
      }
    } else if (kind === "forged") {                  // carbone forge : eclats aleatoires
      o.width = o.height = 220; g.fillStyle = "#0a0a0a"; g.fillRect(0, 0, 220, 220);
      for (let i = 0; i < 420; i++) {
        const x = rnd() * 220, y = rnd() * 220, l = 8 + rnd() * 26, a = rnd() * Math.PI, wd = 3 + rnd() * 9, v = 18 + rnd() * 50;
        g.save(); g.translate(x, y); g.rotate(a); const gr = g.createLinearGradient(0, -wd, 0, wd);
        gr.addColorStop(0, `rgb(${v * 0.6},${v * 0.6},${v * 0.6})`); gr.addColorStop(0.5, `rgb(${v},${v},${v})`); gr.addColorStop(1, `rgb(${v * 0.4},${v * 0.4},${v * 0.4})`);
        g.fillStyle = gr; g.beginPath(); g.moveTo(-l, 0); g.lineTo(-l * 0.3, -wd); g.lineTo(l * 0.6, -wd * 0.6); g.lineTo(l, wd * 0.3); g.lineTo(-l * 0.2, wd); g.closePath(); g.fill(); g.restore();
      }
    } else if (kind === "alcantara") {               // suedine : grain fin
      o.width = o.height = 96; g.fillStyle = "#1b1c1f"; g.fillRect(0, 0, 96, 96);
      for (let i = 0; i < 3500; i++) { const v = rnd() > 0.5 ? 255 : 0; g.fillStyle = `rgba(${v},${v},${v},${0.02 + rnd() * 0.05})`; g.fillRect(rnd() * 96, rnd() * 96, 1 + rnd(), 1 + rnd()); }
    } else if (kind === "tread") {                   // tole larmee alu
      o.width = o.height = 48; g.fillStyle = "#8d9196"; g.fillRect(0, 0, 48, 48);
      const bump = (x, y, a) => { g.save(); g.translate(x, y); g.rotate(a); const gr = g.createLinearGradient(0, -3, 0, 3); gr.addColorStop(0, "#e2e5e8"); gr.addColorStop(1, "#55585c");
        g.fillStyle = gr; g.beginPath(); g.ellipse(0, 0, 9, 2.6, 0, 0, Math.PI * 2); g.fill(); g.restore(); };
      bump(12, 12, Math.PI / 4); bump(36, 36, Math.PI / 4); bump(36, 12, -Math.PI / 4); bump(12, 36, -Math.PI / 4);
    }
    return (PAT2[kind] = c.createPattern(o, "repeat"));
  }
  function clearcoat(c, x, y, w, h, k) {             // vernis brillant : reflet diagonal + vignettage
    const g = c.createLinearGradient(x, y, x + w, y + h); g.addColorStop(0, `rgba(255,255,255,${0.10 * k})`); g.addColorStop(0.35, "rgba(255,255,255,0)");
    g.addColorStop(0.5, `rgba(255,255,255,${0.07 * k})`); g.addColorStop(0.62, "rgba(255,255,255,0)"); g.addColorStop(1, `rgba(0,0,0,${0.25 * k})`);
    c.fillStyle = g; c.fillRect(x, y, w, h);
    const v = c.createRadialGradient(x + w / 2, y + h / 2, Math.min(w, h) * 0.3, x + w / 2, y + h / 2, Math.max(w, h) * 0.75);
    v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, `rgba(0,0,0,${0.45 * k})`); c.fillStyle = v; c.fillRect(x, y, w, h);
  }
  const basePanel = R.panel;
  R.panel = (c, w, d, t) => {
    const st = w.style;
    if (["twill", "kevlar", "forged", "alcantara", "tread"].includes(st)) {
      c.save(); rrect(c, w.x, w.y, w.w, w.h, w.radius || 0); c.clip();
      c.fillStyle = pattern2(c, st); c.fillRect(w.x, w.y, w.w, w.h);
      if (st !== "alcantara") clearcoat(c, w.x, w.y, w.w, w.h, st === "tread" ? 0.6 : 1); else clearcoat(c, w.x, w.y, w.w, w.h, 0.35);
      c.restore();
      if (w.border && w.borderW) { rrect(c, w.x, w.y, w.w, w.h, w.radius || 0); c.lineWidth = w.borderW; c.strokeStyle = w.border; c.stroke(); }
      if (w.screws) { const m = w.screws === true ? 22 : w.screws; for (const [sx, sy] of [[w.x + m, w.y + m], [w.x + w.w - m, w.y + m], [w.x + m, w.y + w.h - m], [w.x + w.w - m, w.y + w.h - m]]) screw(c, sx, sy, 9); }
      return;
    }
    if (st === "glass") {                            // reflet de vitre (a poser PAR-DESSUS l'ecran)
      c.save(); rrect(c, w.x, w.y, w.w, w.h, w.radius || 0); c.clip();
      const g = c.createLinearGradient(w.x, w.y, w.x + w.w * 0.6, w.y + w.h); g.addColorStop(0, "rgba(255,255,255,0.16)"); g.addColorStop(0.38, "rgba(255,255,255,0.03)");
      g.addColorStop(0.4, "rgba(255,255,255,0)"); g.addColorStop(1, "rgba(255,255,255,0)"); c.fillStyle = g; c.fillRect(w.x, w.y, w.w, w.h);
      c.beginPath(); c.moveTo(w.x, w.y); c.lineTo(w.x + w.w * 0.55, w.y); c.lineTo(w.x + w.w * 0.25, w.y + w.h * 0.55); c.lineTo(w.x, w.y + w.h * 0.55); c.closePath();
      c.fillStyle = "rgba(255,255,255,0.05)"; c.fill(); c.restore(); return;
    }
    if (st === "bezel") {                            // lunette (cadre seul) caoutchouc + alu
      const m = w.thick || Math.min(w.w, w.h) * 0.05;
      c.save(); c.beginPath(); rrect(c, w.x, w.y, w.w, w.h, w.radius || 18); rrect(c, w.x + m, w.y + m, w.w - 2 * m, w.h - 2 * m, Math.max(4, (w.radius || 18) - m * 0.6));
      const g = c.createLinearGradient(0, w.y, 0, w.y + w.h); g.addColorStop(0, "#4a4d52"); g.addColorStop(0.08, "#1a1b1e"); g.addColorStop(0.92, "#0c0d0f"); g.addColorStop(1, "#2a2c30");
      c.fillStyle = g; c.fill("evenodd"); c.restore();
      rrect(c, w.x + m, w.y + m, w.w - 2 * m, w.h - 2 * m, Math.max(4, (w.radius || 18) - m * 0.6)); c.lineWidth = 2; c.strokeStyle = "rgba(255,255,255,0.12)"; c.stroke();
      if (w.screws !== false) for (const [sx, sy] of [[w.x + m / 2, w.y + m / 2], [w.x + w.w - m / 2, w.y + m / 2], [w.x + m / 2, w.y + w.h - m / 2], [w.x + w.w - m / 2, w.y + w.h - m / 2]]) screw(c, sx, sy, Math.max(4, m * 0.28));
      return;
    }
    basePanel(c, w, d, t);
  };

  /* ---- rapport : afficheurs realistes (LED, LCD retroeclaire, VFD, ambre, matrice de points) ---- */
  const DOT = { "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"], "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"], "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"], "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"], "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"], "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"], "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"], "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"] };
  const GSTY = { led: { on: "#ff2a1a", off: "rgba(255,40,20,0.07)", bg: "#070707", glow: 14 }, lcd: { on: "#141c10", off: "rgba(20,28,16,0.10)", bg: "lcd", glow: 0 },
    vfd: { on: "#5ff6ff", off: "rgba(95,246,255,0.07)", bg: "#031417", glow: 16 }, amber: { on: "#ffb020", off: "rgba(255,176,32,0.07)", bg: "#0b0700", glow: 14 },
    white: { on: "#f4f6f8", off: "rgba(255,255,255,0.05)", bg: "#050505", glow: 8 }, green: { on: "#39ff6a", off: "rgba(57,255,106,0.06)", bg: "#020a04", glow: 14 } };
  const baseGear7 = R.gear7;
  R.gear7 = (c, w, d, t) => {
    const S = GSTY[w.look] || null;
    if (!S && w.look !== "dot") return baseGear7(c, w, d, t);
    const own = k => w[k] && w[k] !== DEFAULTS.gear7[k] ? w[k] : null;                    // couleur choisie a la main, sinon celle de l'afficheur
    const r = rule(w, d, val(d, "rpmPct"), t), on = (r && !r.blinkOff && r.color) || own("color") || (S || GSTY.led).on;
    const bg = (S || GSTY.led).bg;
    c.save(); rrect(c, w.x, w.y, w.w, w.h, w.radius ?? 8); c.clip();
    if (bg === "lcd") { const g = c.createLinearGradient(0, w.y, 0, w.y + w.h); g.addColorStop(0, "#b9c79a"); g.addColorStop(1, "#8ea06f"); c.fillStyle = g; }
    else c.fillStyle = own("bg") || bg;
    c.fillRect(w.x, w.y, w.w, w.h);
    if (bg === "lcd") { c.fillStyle = "rgba(255,255,255,0.18)"; c.fillRect(w.x, w.y, w.w, w.h * 0.08); }
    const ch = fmt(d.gear, { format: "gear" });
    if (w.look === "dot") {                          // matrice 5x7 de LEDs rondes
      const p = Math.min(w.w, w.h) * 0.08, cs = Math.min((w.w - 2 * p) / 5, (w.h - 2 * p) / 7), ox = w.x + (w.w - cs * 5) / 2, oy = w.y + (w.h - cs * 7) / 2;
      const M = DOT[ch] || DOT["-"], col = w.color || "#ff2a1a";
      for (let yy = 0; yy < 7; yy++) for (let xx = 0; xx < 5; xx++) { const lit = M[yy][xx] === "1";
        c.beginPath(); c.arc(ox + cs * (xx + 0.5), oy + cs * (yy + 0.5), cs * 0.38, 0, Math.PI * 2);
        if (lit) { c.shadowColor = col; c.shadowBlur = cs * 0.8; c.fillStyle = col; } else { c.shadowBlur = 0; c.fillStyle = "rgba(255,255,255,0.05)"; }
        c.fill(); }
      c.shadowBlur = 0;
    } else {
      const p = Math.min(w.w, w.h) * 0.1, gw = Math.min(w.w - 2 * p, (w.h - 2 * p) * 0.55);
      c.save(); c.translate(w.x + w.w / 2, w.y + w.h / 2); c.transform(1, 0, -0.08, 1, 0, 0); c.translate(-(w.x + w.w / 2), -(w.y + w.h / 2));   // segments penches comme en vrai
      seg7(c, ch, w.x + (w.w - gw) / 2, w.y + p, gw, w.h - 2 * p, on, (S && S.off) || "rgba(255,255,255,0.06)", w.glow ?? S.glow);
      c.restore();
    }
    const gl = c.createLinearGradient(w.x, w.y, w.x, w.y + w.h * 0.5); gl.addColorStop(0, "rgba(255,255,255,0.10)"); gl.addColorStop(1, "rgba(255,255,255,0)");
    c.fillStyle = gl; c.fillRect(w.x, w.y, w.w, w.h * 0.5);                                           // reflet de vitre
    c.restore();
    rrect(c, w.x, w.y, w.w, w.h, w.radius ?? 8); c.lineWidth = Math.max(2, Math.min(w.w, w.h) * 0.02); c.strokeStyle = "#2a2c30"; c.stroke();
  };

  /* ---- voyants realistes (pictogrammes facon tableau de bord) ---- */
  Object.assign(ICONS, {
    battery(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06; rrect(c, x - s * 0.32, y - s * 0.18, s * 0.64, s * 0.4, s * 0.04); c.stroke();
      c.fillRect(x - s * 0.24, y - s * 0.26, s * 0.1, s * 0.08); c.fillRect(x + s * 0.14, y - s * 0.26, s * 0.1, s * 0.08);
      c.fillRect(x - s * 0.24, y - s * 0.01, s * 0.12, s * 0.04); c.fillRect(x + s * 0.12, y - s * 0.01, s * 0.12, s * 0.04); c.fillRect(x + s * 0.16, y - s * 0.05, s * 0.04, s * 0.12); },
    oil(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06; c.lineJoin = "round";
      c.beginPath(); c.moveTo(x - s * 0.36, y - s * 0.02); c.lineTo(x - s * 0.2, y - s * 0.02); c.lineTo(x - s * 0.12, y - s * 0.12); c.lineTo(x + s * 0.06, y - s * 0.12);
      c.lineTo(x + s * 0.34, y - s * 0.2); c.lineTo(x + s * 0.1, y + s * 0.14); c.lineTo(x - s * 0.2, y + s * 0.14); c.closePath(); c.stroke();
      c.beginPath(); c.arc(x + s * 0.36, y + s * 0.02, s * 0.04, 0, Math.PI * 2); c.fill(); },
    handbrake(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.06; c.beginPath(); c.arc(x, y, s * 0.24, 0, Math.PI * 2); c.stroke();
      for (const sg of [-1, 1]) { c.beginPath(); c.arc(x, y, s * 0.36, sg > 0 ? -0.7 : Math.PI - 0.7, sg > 0 ? 0.7 : Math.PI + 0.7); c.stroke(); }
      txt(c, "P", x, y + 1, "Roboto", s * 0.28, col, "center", true); },
    temp(c, x, y, s, col) { c.strokeStyle = col; c.fillStyle = col; c.lineWidth = s * 0.06;
      c.beginPath(); c.moveTo(x, y - s * 0.32); c.lineTo(x, y + s * 0.08); c.stroke(); c.beginPath(); c.arc(x, y + s * 0.14, s * 0.08, 0, Math.PI * 2); c.fill();
      for (const k of [-0.22, -0.12, -0.02]) { c.beginPath(); c.moveTo(x, y + k * s); c.lineTo(x + s * 0.12, y + k * s); c.stroke(); } },
    tpms(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.06; c.beginPath(); c.moveTo(x - s * 0.26, y + s * 0.28); c.lineTo(x - s * 0.3, y - s * 0.05);
      c.quadraticCurveTo(x - s * 0.3, y - s * 0.3, x, y - s * 0.3); c.quadraticCurveTo(x + s * 0.3, y - s * 0.3, x + s * 0.3, y - s * 0.05); c.lineTo(x + s * 0.26, y + s * 0.28); c.stroke();
      c.beginPath(); c.moveTo(x - s * 0.32, y + s * 0.28); c.lineTo(x + s * 0.32, y + s * 0.28); c.stroke(); txt(c, "!", x, y, "Roboto", s * 0.3, col, "center", true); },
    highbeam(c, x, y, s, col) { c.fillStyle = col; c.strokeStyle = col; c.lineWidth = s * 0.06;
      c.beginPath(); c.arc(x + s * 0.08, y, s * 0.22, -Math.PI / 2, Math.PI / 2); c.closePath(); c.fill();
      for (let k = -1.5; k <= 1.5; k++) { c.beginPath(); c.moveTo(x - s * 0.36, y + k * s * 0.11); c.lineTo(x - s * 0.06, y + k * s * 0.11); c.stroke(); } },
    blinkL(c, x, y, s, col) { c.fillStyle = col; c.beginPath(); c.moveTo(x - s * 0.36, y); c.lineTo(x - s * 0.06, y - s * 0.28); c.lineTo(x - s * 0.06, y - s * 0.12);
      c.lineTo(x + s * 0.32, y - s * 0.12); c.lineTo(x + s * 0.32, y + s * 0.12); c.lineTo(x - s * 0.06, y + s * 0.12); c.lineTo(x - s * 0.06, y + s * 0.28); c.closePath(); c.fill(); },
    blinkR(c, x, y, s, col) { c.save(); c.translate(2 * x, 0); c.scale(-1, 1); ICONS.blinkL(c, x, y, s, col); c.restore(); },
    drs(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.06; rrect(c, x - s * 0.38, y - s * 0.2, s * 0.76, s * 0.4, s * 0.06); c.stroke(); txt(c, "DRS", x, y + 1, "Roboto", s * 0.24, col, "center", true); },
    warning(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.07; c.lineJoin = "round"; c.beginPath(); c.moveTo(x, y - s * 0.32); c.lineTo(x + s * 0.34, y + s * 0.28); c.lineTo(x - s * 0.34, y + s * 0.28); c.closePath(); c.stroke();
      txt(c, "!", x, y + s * 0.06, "Roboto", s * 0.32, col, "center", true); },
    esp(c, x, y, s, col) { c.fillStyle = col; c.strokeStyle = col; c.lineWidth = s * 0.05; rrect(c, x - s * 0.2, y - s * 0.3, s * 0.4, s * 0.32, s * 0.08); c.fill();
      c.fillStyle = "rgba(0,0,0,0.7)"; c.fillRect(x - s * 0.13, y - s * 0.24, s * 0.26, s * 0.1);
      for (const o of [-0.13, 0.13]) { c.beginPath(); c.moveTo(x + o * s - s * 0.08, y + s * 0.08); c.bezierCurveTo(x + o * s + s * 0.08, y + s * 0.16, x + o * s - s * 0.12, y + s * 0.24, x + o * s + s * 0.04, y + s * 0.36); c.stroke(); } },
    neutral(c, x, y, s, col) { txt(c, "N", x, y + 1, "Roboto", s * 0.6, col, "center", true); },
    shift(c, x, y, s, col) { c.fillStyle = col; c.beginPath(); c.moveTo(x, y - s * 0.34); c.lineTo(x + s * 0.3, y); c.lineTo(x + s * 0.12, y); c.lineTo(x + s * 0.12, y + s * 0.3);
      c.lineTo(x - s * 0.12, y + s * 0.3); c.lineTo(x - s * 0.12, y); c.lineTo(x - s * 0.3, y); c.closePath(); c.fill(); },
    brakeT(c, x, y, s, col) { c.strokeStyle = col; c.lineWidth = s * 0.06; c.beginPath(); c.arc(x, y, s * 0.22, 0, Math.PI * 2); c.stroke();
      for (const sg of [-1, 1]) { c.beginPath(); c.arc(x, y, s * 0.34, sg > 0 ? -0.7 : Math.PI - 0.7, sg > 0 ? 0.7 : Math.PI + 0.7); c.stroke(); }
      c.beginPath(); c.moveTo(x, y - s * 0.13); c.lineTo(x, y + s * 0.04); c.stroke(); c.beginPath(); c.arc(x, y + s * 0.1, s * 0.04, 0, Math.PI * 2); c.fillStyle = col; c.fill(); },
  });
  const baseLamp = R.lamp;
  R.lamp = (c, w, d, t) => {
    if (!w.lens && !w.bare) return baseLamp(c, w, d, t);
    const on = lampOn(w, d) && !(w.blink && Math.floor(t * 4) % 2), col = w.onColor || "#ffb000";
    const s = Math.min(w.w, w.h), cx = w.x + w.w / 2, cy = w.y + w.h / 2, r = s / 2 - 2;
    if (w.bare) { if (on) { c.shadowColor = col; c.shadowBlur = r * 0.5; }                  // voyant de combine : seulement le pictogramme (fantome quand il est eteint)
      (ICONS[w.icon] || ICONS.warning)(c, cx, cy, s * 0.95, on ? col : (w.offColor || "#26292d")); c.shadowBlur = 0; return; }
    const gb = c.createLinearGradient(cx, cy - r, cx, cy + r); gb.addColorStop(0, "#55585d"); gb.addColorStop(0.5, "#141517"); gb.addColorStop(1, "#3c3f43");
    c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = gb; c.fill();                                 // bague
    const gg = c.createRadialGradient(cx, cy, r * 0.1, cx, cy, r * 0.84); gg.addColorStop(0, on ? rgba(col, 0.35) : "#121314"); gg.addColorStop(1, on ? rgba(col, 0.08) : "#050506");
    c.beginPath(); c.arc(cx, cy, r * 0.84, 0, Math.PI * 2); c.fillStyle = gg; c.fill();                          // verre fume
    if (on) { c.shadowColor = col; c.shadowBlur = r * 0.6; }
    (ICONS[w.icon] || ICONS.warning)(c, cx, cy, s * 0.82, on ? col : shade(col, -0.78));                           // pictogramme (fantome eteint)
    c.shadowBlur = 0;
    const gs = c.createLinearGradient(0, cy - r * 0.84, 0, cy); gs.addColorStop(0, "rgba(255,255,255,0.22)"); gs.addColorStop(1, "rgba(255,255,255,0)");
    c.beginPath(); c.ellipse(cx, cy - r * 0.4, r * 0.62, r * 0.36, 0, 0, Math.PI * 2); c.fillStyle = gs; c.fill();   // reflet
  };

  /* ---- selecteur rotatif (molette TC / ABS / MAP) : affiche la position de la donnee ---- */
  /* d312 : molette a rouleau (pouce haut / bas) facon volant de rallye : haut = +1, bas = -1 */
  function roller(c, w, d, t) {
    const x = w.x, y = w.y, W = w.w, H = w.h, loc = RSIMC.ctr ? RSIMC.ctr.get(w.var || w.id, 0) : 0;
    if (w._rv == null) w._rv = loc; w._rv += (loc - w._rv) * 0.25;                         // le rouleau tourne quand la valeur change
    const im = roller.img || (roller.img = Object.assign(new Image(), { src: "rsc/rouleau.webp" }));   /* photo du rouleau : 4 images qui bouclent */
    if (im.complete && im.naturalWidth) { const fw = im.naturalWidth / 4, i = ((Math.floor(w._rv * 2) % 4) + 4) % 4;
      c.drawImage(im, i * fw, 0, fw, im.naturalHeight, x, y, W, H);
      if (w._flash && performance.now() - w._flash.t < 220) { c.save(); c.fillStyle = "rgba(255,255,255,0.10)"; c.fillRect(x + W * 0.2, w._flash.up ? y + H * 0.12 : y + H / 2, W * 0.6, H * 0.38); c.restore(); }
      return; }
    const r = Math.min(W * 0.2, 14);
    c.save(); c.fillStyle = "#050506"; c.strokeStyle = "rgba(255,255,255,0.08)"; c.lineWidth = 2;
    c.beginPath(); if (c.roundRect) c.roundRect(x, y, W, H, r); else c.rect(x, y, W, H); c.fill(); c.stroke();   // logement
    const ix = x + W * 0.14, iw = W * 0.72, iy = y + H * 0.06, ih = H * 0.88;
    c.beginPath(); if (c.roundRect) c.roundRect(ix, iy, iw, ih, r * 0.6); else c.rect(ix, iy, iw, ih); c.clip();
    const g = c.createLinearGradient(ix, 0, ix + iw, 0); g.addColorStop(0, "#08090a"); g.addColorStop(0.45, "#3a3d42"); g.addColorStop(0.55, "#2e3135"); g.addColorStop(1, "#08090a");
    c.fillStyle = g; c.fillRect(ix, iy, iw, ih);
    const sp = Math.max(6, ih / 14), off = ((w._rv * sp * 2.3) % sp + sp) % sp;            // stries horizontales (vues en perspective sur le cylindre)
    for (let yy = iy - sp + off; yy < iy + ih + sp; yy += sp) { const k = (yy - iy) / ih, f = Math.sin(Math.max(0, Math.min(1, k)) * Math.PI);
      c.fillStyle = "rgba(0,0,0," + (0.75 * f) + ")"; c.fillRect(ix, yy, iw, Math.max(1.5, sp * 0.32 * f));
      c.fillStyle = "rgba(255,255,255," + (0.10 * f) + ")"; c.fillRect(ix, yy + sp * 0.34 * f, iw, 1); }
    const sh = c.createLinearGradient(0, iy, 0, iy + ih); sh.addColorStop(0, "rgba(0,0,0,0.85)"); sh.addColorStop(0.22, "rgba(0,0,0,0)"); sh.addColorStop(0.78, "rgba(0,0,0,0)"); sh.addColorStop(1, "rgba(0,0,0,0.85)");
    c.fillStyle = sh; c.fillRect(ix, iy, iw, ih); c.restore();
    if (w._flash && performance.now() - w._flash.t < 220) { c.save(); c.fillStyle = "rgba(255,255,255,0.12)"; const up = w._flash.up; c.fillRect(x, up ? y : y + H / 2, W, H / 2); c.restore(); }
  }
  R.dial = (c, w, d, t) => {
    if (w.roller) return roller(c, w, d, t);
    const cx = w.x + w.w / 2, bh = w.plate ? w.h - (w.size || 18) * 1.9 : w.h, cy = w.y + bh / 2, R0 = Math.min(w.w, bh) / 2 - 4;
    const gv = val(d, w.field || "tc"), loc = RSIMC.ctr ? RSIMC.ctr.get(w.var || w.id, null) : null;
    const v = (isNil(gv) || (w._setAt && performance.now() - w._setAt < 1500)) && loc !== null ? loc : gv;   // touche : la molette tourne tout de suite (puis suit le jeu)
    const n = Math.max(2, (+w.max || 12) - (+w.min || 0) + 1), a0 = Math.PI * 0.75, a1 = Math.PI * 2.25;
    const p = isNil(v) ? 0 : Math.max(0, Math.min(1, (v - (+w.min || 0)) / (n - 1)));
    c.lineWidth = 2; c.strokeStyle = "#cfd2d6";
    for (let i = 0; i < n; i++) { const a = a0 + (a1 - a0) * i / (n - 1), on = Math.round(p * (n - 1)) === i;
      c.beginPath(); c.moveTo(cx + Math.cos(a) * R0 * 0.82, cy + Math.sin(a) * R0 * 0.82); c.lineTo(cx + Math.cos(a) * R0 * 0.92, cy + Math.sin(a) * R0 * 0.92); c.stroke();
      if (n <= 13) txt(c, String((+w.min || 0) + i), cx + Math.cos(a) * R0 * 1.0, cy + Math.sin(a) * R0 * 1.0, "Rajdhani", R0 * 0.14, on ? (w.color || "#ffb000") : "#9a9da2", "center", true); }
    const r = R0 * 0.66;
    c.save(); c.shadowColor = "rgba(0,0,0,0.8)"; c.shadowBlur = r * 0.35; c.shadowOffsetY = r * 0.12;
    const g = c.createLinearGradient(cx, cy - r, cx, cy + r); g.addColorStop(0, "#3c3f44"); g.addColorStop(1, "#0b0c0d");
    c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.restore();
    c.strokeStyle = "rgba(255,255,255,0.09)"; c.lineWidth = 1.2;
    for (let i = 0; i < 48; i++) { const a = i * Math.PI / 24; c.beginPath(); c.moveTo(cx + Math.cos(a) * r * 0.86, cy + Math.sin(a) * r * 0.86); c.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); c.stroke(); }
    const gt = c.createRadialGradient(cx - r * 0.25, cy - r * 0.3, r * 0.05, cx, cy, r * 0.8); gt.addColorStop(0, "#5a5d62"); gt.addColorStop(1, "#16171a");
    c.beginPath(); c.arc(cx, cy, r * 0.8, 0, Math.PI * 2); c.fillStyle = gt; c.fill();
    const a = a0 + (a1 - a0) * p; c.lineCap = "round"; c.lineWidth = r * 0.12; c.strokeStyle = w.color || "#ffb000";
    c.shadowColor = w.color || "#ffb000"; c.shadowBlur = 6;
    c.beginPath(); c.moveTo(cx + Math.cos(a) * r * 0.25, cy + Math.sin(a) * r * 0.25); c.lineTo(cx + Math.cos(a) * r * 0.74, cy + Math.sin(a) * r * 0.74); c.stroke();
    c.shadowBlur = 0; c.lineCap = "butt";
    if (w.plate && w.text) plate(c, w.text, cx, w.y + bh + 4, Math.max(R0 * 1.4, w.text.length * (w.size || 18) * 0.62 + 16), w.font, w.size || 18);
  };

  /* ---- deco : plaque de numero, drapeau a damier, bandes racing, logo RSIM ---- */
  R.badge = (c, w, d, t) => {
    const st = w.style || "number", cx = w.x + w.w / 2, cy = w.y + w.h / 2;
    if (st === "number") {
      const r = Math.min(w.w, w.h) / 2 - 2; c.save(); c.shadowColor = "rgba(0,0,0,0.6)"; c.shadowBlur = 8;
      if (w.shape === "rect") { rrect(c, w.x, w.y, w.w, w.h, 10); } else { c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); }
      c.fillStyle = w.bg || "#f4f4f4"; c.fill(); c.restore();
      c.lineWidth = Math.max(3, r * 0.06); c.strokeStyle = w.border || "#e10600"; c.stroke();
      const n = w.field ? String(val(d, w.field) ?? "") : (w.text || "7");
      txt(c, n, cx, cy + 2, w.font || "Russo One", w.size || r * 1.05, w.color || "#111", "center", true);
    } else if (st === "checker") {
      const n = +w.count || 8, cs = w.w / n, rows = Math.max(1, Math.round(w.h / cs));
      c.save(); c.beginPath(); c.rect(w.x, w.y, w.w, w.h); c.clip();
      for (let i = 0; i < n; i++) for (let j = 0; j < rows; j++) { c.fillStyle = (i + j) % 2 ? "#111" : "#f2f2f2";
        c.fillRect(w.x + i * cs, w.y + j * (w.h / rows) + Math.sin((i * cs) / w.w * Math.PI * 2 + t * 2) * (w.wave ? 4 : 0), cs + 0.5, w.h / rows + 0.5); }
      c.restore();
    } else if (st === "stripes") {
      const cols = [w.color || "#e10600", w.color2 || "#f2f2f2", w.color || "#e10600"], k = w.w / 7;
      c.save(); c.beginPath(); c.rect(w.x, w.y, w.w, w.h); c.clip(); c.transform(1, 0, -0.35, 1, w.h * 0.175, 0);
      [[0, 2], [2.5, 2], [5, 2]].forEach(([o, ww], i) => { c.fillStyle = cols[i]; c.fillRect(w.x + o * k, w.y, ww * k, w.h); }); c.restore();
    } else if (st === "rsim") {
      c.save(); c.transform(1, 0, -0.18, 1, w.h * 0.09, 0); c.fillStyle = "#e10600"; c.fillRect(w.x, w.y, w.w * 0.36, w.h); c.restore();
      txt(c, "RSIM", w.x + w.w * 0.18, cy + 1, "Russo One", w.h * 0.55, "#fff", "center", true);
      txt(c, w.text || "DASH", w.x + w.w * 0.68, cy + 1, "Russo One", w.h * 0.5, w.color || "#f2f2f2", "center", true);
    }
  };
  const ICON_LIST = ["abs", "tc", "esp", "fuel", "lights", "highbeam", "engine", "water", "temp", "oil", "battery", "handbrake", "brakeT", "tpms", "pit", "drs", "warning", "neutral", "shift", "blinkL", "blinkR", "flag"];
  RSIMC.ICON_LIST = ICON_LIST; RSIMC.ICONS = ICONS; RSIMC.lampOn = lampOn;      // d01 : pictos / voyants extensibles par rsim_plus.js

  /* ---------------- valeurs par defaut ---------------- */
  Object.assign(DEFAULTS, {
    panel: { w: 1000, h: 450, x: 0, y: 0, style: "carbon" },
    lamp: { w: 90, h: 90, icon: "abs", field: "absActive", op: "==", v: 1, onColor: "#ffd400", offColor: "#2a2a2a" },
    gear7: { w: 160, h: 220, color: "#ff2a1a", bg: "#0a0a0a", radius: 8 },
    arcbar: { w: 420, h: 220, field: "rpm", maxField: "maxRpm", segments: 40, color: "#3f8bff", zone1: 0.7, zone2: 0.9 },
    image: { w: 200, h: 120, fit: "contain" },
    radar: { w: 600, h: 600, transparent: false, span: 60, radarStyle: "classic", rings: true, cross: true, ringStep: 10, ringCount: 3, lineColor: "#ffffff", lineAlpha: 0.1, lineW: 2,
      meShape: "rect", meSize: 1, meColor: "#ff5a14", meOutlineColor: "#ffffff", oppShape: "rect", oppSize: 1, oppColorMode: "distance", oppNearColor: "#ff3b30", oppMidColor: "#ffb000",
      oppFarColor: "#d1d5db", oppAheadColor: "#4da3ff", oppBehindColor: "#ff9f43", oppOutlineColor: "#000000", nearDist: 8, midDist: 18, showNum: true, numColor: "#000000", bars: true, barColor: "#ff3b30" },
    dial: { w: 170, h: 200, field: "tc", min: 0, max: 11, color: "#ffb000", plate: true, text: "TC", size: 18 },
    badge: { w: 140, h: 140, style: "number", text: "7" },
    switch: { w: 90, h: 150, style: "rocker", color: "#ff5a14", act: "key", key: "L", when: "press", vibrate: true },
  });
  Object.assign(DEFAULTS.button, { style: "plain", act: "key", key: "S", when: "press", vibrate: true });

  /* ---------------- catalogue (categories facon SimDashboard) ---------------- */
  /* styles predefinis (l'editeur les applique quand on change « Style ») */
  RSIMC.GAUGE_STYLES = {
    classic: { face: "#0b0b0b", face2: "", ink: "#eeeeee", tick: "#eeeeee", needle: "#ff5a1f", needleStyle: "tapered", hub: "#1a1a1a", bezel: "black", font: "Roboto", red: "#e8231b" },
    modern: { face: "#0d0f13", face2: "#1a1d24", ink: "#e8ecf2", tick: "#5b616c", needle: "#00d2ff", needleStyle: "line", hub: "#0d0f13", bezel: "none", font: "Rajdhani", arcColor: "#22262e", digital: true, red: "#ff2a3a" },
    vintage: { face: "#efe6cf", face2: "#fbf5e6", ink: "#1b1b1b", tick: "#1b1b1b", needle: "#c4161c", needleStyle: "vintage", hub: "#1b1b1b", bezel: "chrome", font: "Georgia", bold: false, red: "#b3121a" },
    sport: { face: "#101114", face2: "", ink: "#ffffff", tick: "#ffffff", needle: "#ff2a00", needleStyle: "baton", hub: "#000000", bezel: "black", font: "Saira Condensed", red: "#ff2a00" },
    "3d": { face: "#08090b", face2: "#2a2e36", ink: "#f2f2f2", tick: "#f2f2f2", needle: "#ff3b1a", needleStyle: "tapered", hub: "#202020", bezel: "chrome", font: "Michroma", red: "#d81b1b" },
    minimal: { face: "#ffffff", face2: "", ink: "#111111", tick: "#111111", needle: "#111111", needleStyle: "line", hub: "#111111", bezel: "none", font: "Barlow Condensed", red: "#e10600" },
  };
  const CAT = [
    ["Fond", "🖼", [
      ["Carbone 1", "panel", { style: "carbon" }], ["Carbone 2 (fin)", "panel", { style: "carbon2" }], ["Carbone diagonal", "panel", { style: "carbonDiag" }],
      ["Écran course (cadre + vis)", "panel", { style: "display" }], ["Compteur LCD demi-lune", "panel", { style: "lcd", w: 700, h: 300, x: 150, y: 120 }],
      ["Dégradé", "panel", { style: "gradient", color: "#1d2430", color2: "#05070a" }], ["Grille d'écran", "panel", { style: "grid", color: "#0a0c0f" }],
      ["Couleur unie", "panel", { style: "solid", color: "#101418" }], ["Image perso (fichier)", "panel", { style: "image" }],
      ["Carbone réaliste (sergé 2×2 verni)", "panel", { style: "twill" }], ["Carbone forgé", "panel", { style: "forged" }],
      ["Kevlar / aramide", "panel", { style: "kevlar" }], ["Alcantara", "panel", { style: "alcantara" }], ["Tôle larmée alu", "panel", { style: "tread" }],
      ["Lunette d'écran (cadre + vis)", "panel", { style: "bezel", radius: 22 }], ["Reflet de vitre (à mettre devant)", "panel", { style: "glass" }],
      ["Cadre / case", "rect", {}],
    ]],
    ["Formes", "◆", [
      ["Panneau course (coins coupés)", "shape", { shape: "aero", w: 320, h: 110, bg: "#101215", cut: 18 }], ["Panneau carbone", "shape", { shape: "aero", w: 320, h: 110, bg: "#0b0c0e", carbon: 0.7, cut: 18 }],
      ["Rectangle arrondi", "shape", { shape: "round" }], ["Rectangle", "shape", { shape: "rect" }], ["Cercle / ovale", "shape", { shape: "ellipse", w: 150, h: 150 }],
      ["Triangle", "shape", { shape: "triangle", w: 150, h: 130 }], ["Triangle rectangle", "shape", { shape: "triangleR", w: 150, h: 130 }], ["Losange", "shape", { shape: "diamond", w: 140, h: 140 }],
      ["Hexagone", "shape", { shape: "hexagon", w: 170, h: 150 }], ["Octogone", "shape", { shape: "octagon", w: 150, h: 150 }],
      ["Parallélogramme (bandeau penché)", "shape", { shape: "parallelogram", w: 300, h: 70 }], ["Trapèze", "shape", { shape: "trapeze", w: 260, h: 90 }],
      ["Chevron", "shape", { shape: "chevron", w: 160, h: 100 }], ["Flèche", "shape", { shape: "arrow", w: 200, h: 100 }], ["Étoile", "shape", { shape: "star", w: 150, h: 150, bg: "#ffd000" }],
      ["Ligne / trait", "shape", { shape: "line", w: 300, h: 12, bg: "#ffffff" }], ["Contour seul", "shape", { shape: "round", fill: false, borderW: 4, border: "#e10600" }],
      ["Dégradé", "shape", { shape: "round", bg: "#e10600", bg2: "#400000" }],
      ["Damier", "shape", { shape: "checker", w: 240, h: 60, bg: "#ffffff", bg2: "#111111", count: 8 }], ["Drapeau", "shape", { shape: "flag", w: 160, h: 140, bg: "#E10600" }],
      ["Roue / jante", "shape", { shape: "wheel", w: 140, h: 140, bg: "#c8ccd2", bg2: "#111111" }], ["Flammes", "shape", { shape: "flame", w: 120, h: 160, bg: "#E10600", bg2: "#ffd000" }],
      ["Chiffres 7 segments", "value", { field: "speed", font: "7 Segments", label: "KM/H", color: "#ff2a1a" }],
      ["Chiffres 7 segments penchés", "value", { field: "rpm", font: "7 Segments penchés", label: "RPM", color: "#39ff6a" }],
      ["Chiffres matrice LED", "value", { field: "fuel", font: "Matrice LED", decimals: 1, label: "FUEL", color: "#ffb020" }],
    ]],
    ["Boîte de vitesse", "⚙", [
      ["Rapport (texte)", "gear", {}], ["Rapport 7 segments", "gear7", {}],
      ["Rapport LED rouge (réaliste)", "gear7", { look: "led" }], ["Rapport LCD rétroéclairé", "gear7", { look: "lcd" }], ["Rapport VFD bleu", "gear7", { look: "vfd" }],
      ["Rapport ambre", "gear7", { look: "amber" }], ["Rapport blanc", "gear7", { look: "white" }], ["Rapport matrice de LEDs", "gear7", { look: "dot", color: "#ff2a1a" }],
      ["Rapport type MoTeC (chiffre)", "gear", { font: "Orbitron", color: "#ffffff" }],
      ["LEDs rondes", "leds", { shape: "dot" }], ["LEDs verre (authentique)", "leds", { shape: "glass", h: 46 }], ["LEDs rectangles", "leds", { shape: "rect", h: 24, count: 10 }],
      ["LEDs F1 (fines)", "leds", { shape: "dot", count: 20, h: 18, mode: "lr" }], ["LEDs bords → centre", "leds", { shape: "glass", mode: "center", h: 46 }],
      ["Régime : barre segmentée", "bar", {}], ["Régime : barre pleine", "bar", { segments: 0, h: 30 }], ["Régime : arc", "arcbar", {}],
      ["Régime : compteur noir", "gauge", {}], ["Régime : compteur fond jaune", "gauge", { face: "#f2c400", ink: "#111111", needle: "#d10f0f" }],
      ["Régime : compteur fond blanc", "gauge", { face: "#f3f3f3", ink: "#111111", needle: "#d10f0f" }], ["Régime (chiffres)", "value", { field: "rpm", label: "RPM" }],
      ["Shift light (case)", "lamp", { icon: "dot", field: "rpmPct", op: ">=", v: 96, onColor: "#ff1a0d", blink: true }],
    ]],
    ["Roues", "◍", [
      ["Pneus : température", "tyres", { show: "temp" }], ["Pneus : pression", "tyres", { show: "pressure" }],
      ["Temp. frein AVG", "value", { field: "brakeT.0", label: "FREIN AVG", suffix: "°" }], ["Usure pneu AVG", "value", { field: "tyreWear.0", format: "pct", label: "USURE AVG", suffix: "%" }],
    ]],
    ["Carburant", "⛽", [
      ["Carburant (L)", "value", { field: "fuel", decimals: 1, label: "FUEL L" }], ["Tours restants", "value", { field: "fuelLaps", decimals: 1, label: "TOURS" }],
      ["Conso / tour", "value", { field: "fuelPerLap", decimals: 2, label: "L / TOUR" }],
      ["Jauge carburant", "bar", { field: "fuel", maxField: "fuelCap", segments: 10, zones: false, color: "#ffb000" }],
      ["Alerte carburant", "lamp", { icon: "fuel", field: "fuelLaps", op: "<", v: 2, onColor: "#ffd400", blink: true }],
    ]],
    ["Moteur", "🔧", [
      ["Température eau", "value", { field: "water", label: "EAU °C", rules: [{ op: ">", v: 105, color: "#ff3b30", blink: true }] }],
      ["Température eau (compteur)", "gauge", { field: "water", min: 40, max: 140, step: 20, div: 1, redFrom: 115, label: "EAU °C", w: 200, h: 200 }],
      ["Température huile", "value", { field: "oil", label: "HUILE °C" }], ["Turbo", "value", { field: "turbo", decimals: 2, label: "TURBO bar" }],
      ["Voyant moteur (eau chaude)", "lamp", { icon: "water", field: "water", op: ">", v: 105, onColor: "#ff3b30" }],
    ]],
    ["Véhicule", "🚗", [
      ["Voyant ABS", "lamp", { icon: "abs", field: "absActive" }], ["Voyant TC", "lamp", { icon: "tc", field: "tcActive" }],
      ["Voyant phares", "lamp", { icon: "lights", field: "lights", onColor: "#3dff5a" }], ["Voyant limiteur (PIT)", "lamp", { icon: "pit", field: "limiter", onColor: "#2f7bff", blink: true }],
      ["Voyant moteur", "lamp", { icon: "engine", field: "water", op: ">", v: 110, onColor: "#ffb000" }],
      ["Voyant texte (ON)", "lamp", { icon: "text", text: "PSL", field: "limiter", onColor: "#e010e0" }],
      ["Réglage TC", "value", { field: "tc", label: "TC" }], ["Réglage ABS", "value", { field: "abs", label: "ABS" }], ["Map moteur", "value", { field: "map", label: "MAP" }],
      ["Répartition frein", "value", { field: "bb", decimals: 1, label: "BB" }], ["Vitesse", "value", { field: "speed", label: "KM/H" }],
      ["Image perso (logo, sticker…)", "image", {}],
    ]],
    ["Voyants", "🚨", [
      ["ABS", "lamp", { lens: true, icon: "abs", field: "absActive", onColor: "#ffb000" }], ["Antipatinage (TC)", "lamp", { lens: true, icon: "tc", field: "tcActive", onColor: "#ffb000" }],
      ["ESP / contrôle de stabilité", "lamp", { lens: true, icon: "esp", field: "tcActive", onColor: "#ffb000" }],
      ["Réserve d'essence", "lamp", { lens: true, icon: "fuel", field: "fuelLaps", op: "<", v: 2, onColor: "#ffb000" }],
      ["Feux de croisement", "lamp", { lens: true, icon: "lights", field: "lights", onColor: "#2fe35a" }], ["Pleins phares", "lamp", { lens: true, icon: "highbeam", field: "lightsStage", op: ">=", v: 2, onColor: "#2f7bff" }],
      ["Clignotant gauche", "lamp", { lens: true, icon: "blinkL", field: "blinkL", onColor: "#2fe35a" }], ["Clignotant droit", "lamp", { lens: true, icon: "blinkR", field: "blinkR", onColor: "#2fe35a" }],
      ["Moteur (check engine)", "lamp", { lens: true, icon: "engine", field: "water", op: ">", v: 112, onColor: "#ffb000" }],
      ["Température d'eau", "lamp", { lens: true, icon: "temp", field: "water", op: ">", v: 105, onColor: "#ff2a1a", blink: true }],
      ["Pression d'huile", "lamp", { lens: true, icon: "oil", field: "rpm", op: "<", v: 300, onColor: "#ff2a1a" }],
      ["Batterie / alternateur", "lamp", { lens: true, icon: "battery", field: "rpm", op: "<", v: 300, onColor: "#ff2a1a" }],
      ["Frein à main", "lamp", { lens: true, icon: "handbrake", field: "handbrake", op: ">", v: 0.5, onColor: "#ff2a1a" }],
      ["Freins chauds", "lamp", { lens: true, icon: "brakeT", field: "brakeT.0", op: ">", v: 700, onColor: "#ff2a1a" }],
      ["Pression pneus (TPMS)", "lamp", { lens: true, icon: "tpms", field: "puncture.0", op: "==", v: 1, onColor: "#ffb000" }],
      ["Limiteur stands", "lamp", { lens: true, icon: "pit", field: "limiter", onColor: "#2f7bff", blink: true }], ["DRS", "lamp", { lens: true, icon: "drs", field: "drs", onColor: "#2fe35a" }],
      ["Alerte générale", "lamp", { lens: true, icon: "warning", field: "flag", op: "==", v: 1, onColor: "#ffb000" }],
      ["Point mort (N)", "lamp", { lens: true, icon: "neutral", field: "gear", op: "==", v: 0, onColor: "#2fe35a" }],
      ["Passe le rapport ↑", "lamp", { lens: true, icon: "shift", field: "rpmPct", op: ">=", v: 95, onColor: "#ff2a1a", blink: true }],
    ]],
    ["Logos & déco", "🏷", [
      ["Ton image / logo (galerie ou fichier)", "image", {}],
      ["Plaque de numéro (rond)", "badge", { style: "number", text: "7" }], ["Plaque de numéro (carré)", "badge", { style: "number", shape: "rect", text: "27", w: 180, h: 130 }],
      ["Numéro = ta position", "badge", { style: "number", field: "pos", border: "#ffd400" }],
      ["Drapeau à damier", "badge", { style: "checker", w: 260, h: 80, count: 10 }], ["Damier qui flotte", "badge", { style: "checker", w: 260, h: 80, count: 10, wave: true }],
      ["Bandes racing", "badge", { style: "stripes", w: 220, h: 120 }], ["Logo RSIM", "badge", { style: "rsim", w: 260, h: 70, text: "DASH" }],
    ]],
    ["Temps", "⏱", [
      ["Tour en cours", "value", { field: "cur", format: "time", label: "TOUR" }], ["Dernier tour", "value", { field: "last", format: "time", label: "DERNIER" }],
      ["Meilleur tour", "value", { field: "best", format: "time", label: "MEILLEUR", color: "#c86bff" }],
      ["Delta", "value", { field: "delta", format: "delta", decimals: 2, label: "DELTA", rules: [{ op: "<", v: 0, color: "#00e13c" }, { op: ">", v: 0, color: "#ff3b30" }] }],
      ["Temps session restant", "value", { field: "sessionLeft", format: "clock", label: "SESSION" }],
    ]],
    ["Rallye", "🗺", [
      ["Pacenotes (prochaines notes)", "pacenotes", {}],
      ["Notes du copilote · 1 note (style Pacenotes)", "pncards", { count: 1, w: 200, h: 170 }], ["Notes du copilote · 2 notes", "pncards", { count: 2, w: 360, h: 170 }],
      ["Notes du copilote · 3 notes", "pncards", { count: 3, w: 520, h: 170 }], ["Notes du copilote · 3 en colonne", "pncards", { count: 3, layout: "col", w: 220, h: 500 }],
      ["Distance dans la spéciale", "value", { field: "pn.d", label: "SPÉCIALE (m)" }],
      ["Apprendre les notes (copilote du jeu)", "button", { style: "plain", text: "APPRENDRE NOTES", act: "pn_learn", w: 260 }],
    ]],
    ["Session", "🏁", [
      ["Nom de la voiture", "value", { field: "car", format: "text", label: "", size: 28, align: "center", w: 400, h: 50 }],
      ["Position", "value", { field: "pos", label: "POS" }], ["Tour n°", "value", { field: "lap", label: "TOUR" }], ["N° de page", "value", { field: "page", label: "PAGE" }],
      ["Texte libre", "label", {}],
    ]],
    ["Button Box", "🎛", [
      ["Démarrer / arrêter le moteur", "button", { style: "start", w: 150, h: 150, key: "S" }],
      ["Poussoir industriel rouge", "button", { style: "push", cap: "#d01818", text: "", w: 130, h: 130 }], ["Poussoir vert", "button", { style: "push", cap: "#18a83a", text: "", w: 130, h: 130 }],
      ["Poussoir jaune", "button", { style: "push", cap: "#f2c200", text: "", w: 130, h: 130, color: "#111" }], ["Poussoir bleu", "button", { style: "push", cap: "#1f5fe0", text: "", w: 130, h: 130 }],
      ["Poussoir avec plaque gravée", "button", { style: "push", cap: "#d01818", plate: true, text: "PIT", w: 150, h: 190, size: 22 }],
      ["Touche button box (LED rouge)", "button", { style: "cap", cap: "#d01818", text: "IGN", w: 140, h: 120 }], ["Touche button box (LED bleue)", "button", { style: "cap", cap: "#1f6bff", text: "LIGHT", w: 140, h: 120 }],
      ["Touche button box (LED verte)", "button", { style: "cap", cap: "#18c43e", text: "WIPER", w: 140, h: 120 }],
      ["Molette TC (sélecteur rotatif)", "dial", { field: "tc", text: "TC" }], ["Molette ABS", "dial", { field: "abs", text: "ABS" }], ["Molette MAP moteur", "dial", { field: "map", text: "MAP", max: 8 }],
      ["Bouton simple", "button", { style: "plain", text: "BTN" }], ["Bouton arrondi (texte)", "button", { style: "pill", text: "Text", w: 150, h: 100 }],
      ["Bouton rond chromé", "button", { style: "round", text: "", w: 110, h: 110 }], ["Bouton image perso", "button", { style: "image", w: 140, h: 140 }],
      ["Interrupteur à bascule (lumineux)", "switch", { style: "rocker" }], ["Interrupteur rond LED", "switch", { style: "roundLed", w: 110, h: 110 }],
      ["Interrupteur rond", "switch", { style: "round", w: 110, h: 110 }], ["Interrupteur carré", "switch", { style: "square", w: 110, h: 110 }],
      ["Killswitch rouge", "switch", { style: "kill", capColor: "rgba(200,20,20,0.75)", w: 90, h: 170 }],
      ["Killswitch bleu", "switch", { style: "kill", capColor: "rgba(30,70,220,0.75)", w: 90, h: 170 }],
      ["Interrupteur à levier métal", "switch", { style: "toggle", w: 120, h: 170 }],
      ["Page suivante", "button", { style: "plain", text: "PAGE ▶", act: "page_next" }], ["Dashboard suivant", "button", { style: "plain", text: "DASH ▶", act: "dash_next" }],
    ]],
    ["Éléments course", "🏎", [
      ["Régime en courbe (vert → rouge)", "rpmcurve", {}], ["Régime en courbe (jaune → orange)", "rpmcurve", { c1: "#fff200", c2: "#ffa000", c3: "#ff5a00", segments: 60, gap: 0.35, numInside: true, unit: false }],
      ["Régime en courbe (blanc → orange)", "rpmcurve", { c1: "#ffffff", c2: "#ffb347", c3: "#ff7a00", segments: 70, gap: 0.3, numInside: true, unit: false }],
      ["Direction : curseur", "steer", {}], ["Direction : volant", "steer", { style: "wheel", w: 90, h: 90 }],
      ["Pédales : lignes Steering / Throttle / Brake / Clutch", "pedrow", {}],
      ["Case à titre (chrono)", "tbox", {}], ["Case à titre (régime)", "tbox", { title: "RPM", field: "rpm", format: "", w: 280, h: 110 }],
      ["Barre de delta", "deltabar", {}], ["Progression de la spéciale (verticale)", "stagebar", {}],
      ["Barre verticale : frein", "bar", { field: "brake", max: 1, orient: "v", segments: 0, zones: false, color: "#d01818", w: 50, h: 300 }],
      ["Barre verticale : accélérateur", "bar", { field: "throttle", max: 1, orient: "v", segments: 0, zones: false, color: "#20e020", w: 50, h: 300 }],
      ["Barre verticale : embrayage", "bar", { field: "clutch", max: 1, orient: "v", segments: 0, zones: false, color: "#1a3ad0", w: 50, h: 300 }],
    ]],
    ["Overlay RSIM", "🧩", [
      ["Heure réelle", "clock", {}], ["Heure avec secondes", "clock", { seconds: true }],
      ["Pédales : courbe + jauges", "pedals", {}], ["Pédales : courbe seule", "pedals", { mode: "curve" }], ["Pédales : jauges seules", "pedals", { mode: "bars", w: 160, h: 160, clutch: true }],
      ["Signalisation (drapeaux)", "flagsig", {}],
      ["Rapport seul (RSIM)", "gear", { w: 140, h: 170, bg: "rgba(10,12,16,.85)", color: "#ffffff", radius: 8, border: "#E10600", borderW: 3 }],
      ["Delta (RSIM)", "value", { w: 260, h: 90, field: "delta", format: "delta", decimals: 2, label: "DELTA", labelColor: "#E10600", bg: "rgba(10,12,16,.85)", font: "Rajdhani", align: "center", rules: [{ op: "<", v: 0, color: "#21e05d" }, { op: ">", v: 0, color: "#ff3b30" }] }],
    ]],
    ["Compteurs à aiguille", "⏲", (() => { const S = n => Object.assign({ style: n }, (RSIMC.GAUGE_STYLES || {})[n] || {});
      const sp = { field: "speed", min: 0, max: 300, step: 30, minor: 3, div: 1, redFrom: "", label: "km/h" };
      const fu = { field: "fuel", maxField: "fuelCap", min: 0, max: 100, step: 0, minor: 1, div: 1, redFrom: "", lowZone: 0.12, sweep: 100, labels: "E,½,F", label: "ESSENCE", w: 200, h: 200 };
      const wt = { field: "water", min: 50, max: 130, step: 20, div: 1, redFrom: 115, sweep: 100, labels: "C,,H", label: "EAU", w: 200, h: 200 };
      return [
        ["Régime · moderne (arc lumineux)", "gauge", Object.assign(S("modern"), { label: "RPM", div: 1000 })],
        ["Régime · vintage crème", "gauge", S("vintage")], ["Régime · vintage noir et or", "gauge", Object.assign(S("vintage"), { face: "#121212", face2: "#262626", ink: "#f1e3c0", tick: "#f1e3c0", needle: "#f1e3c0", bezel: "gold" })],
        ["Régime · sport (aiguille bâton)", "gauge", S("sport")], ["Régime · sport carbone rouge", "gauge", Object.assign(S("sport"), { bezel: "color", bezelColor: "#c00000" })],
        ["Régime · 3D chrome", "gauge", S("3d")], ["Régime · 3D lunette rouge", "gauge", Object.assign(S("3d"), { bezel: "color", bezelColor: "#b00000" })],
        ["Régime · minimal blanc", "gauge", S("minimal")],
        ["Régime · rétroéclairé (s'allume avec les phares)", "gauge", Object.assign(S("vintage"), { face: "#0e0e0e", face2: "#1d1d1d", ink: "#d9d9d9", tick: "#d9d9d9", needle: "#ff6a00", bezel: "chrome", backlight: true, blColor: "#ff8a1a" })],
        ["Vitesse · moderne", "gauge", Object.assign(S("modern"), sp, { digital: true })], ["Vitesse · vintage", "gauge", Object.assign(S("vintage"), sp, { max: 240, step: 20, minor: 2 })],
        ["Vitesse · sport", "gauge", Object.assign(S("sport"), sp)], ["Vitesse · 3D chrome", "gauge", Object.assign(S("3d"), sp)],
        ["Vitesse · rétroéclairée verte (phares)", "gauge", Object.assign(S("3d"), sp, { backlight: true, blColor: "#39ff6a" })],
        ["Essence · vintage", "gauge", Object.assign(S("vintage"), fu)], ["Essence · moderne", "gauge", Object.assign(S("modern"), fu, { sweep: 200, labels: "E,,F", digital: true, unit: " L" })],
        ["Essence · 3D", "gauge", Object.assign(S("3d"), fu)], ["Essence · rétroéclairée (phares)", "gauge", Object.assign(S("vintage"), fu, { face: "#0e0e0e", ink: "#d9d9d9", tick: "#d9d9d9", needle: "#ff6a00", backlight: true })],
        ["Température eau · vintage", "gauge", Object.assign(S("vintage"), wt)], ["Température eau · moderne", "gauge", Object.assign(S("modern"), wt, { sweep: 220, labels: "", digital: true, unit: "°" })],
        ["Température eau · 3D", "gauge", Object.assign(S("3d"), wt, { labels: "50,90,130" })],
        ["Température huile · vintage", "gauge", Object.assign(S("vintage"), wt, { field: "oil", min: 50, max: 150, redFrom: 130, labels: "50,100,150", label: "HUILE" })],
        ["Turbo · moderne", "gauge", Object.assign(S("modern"), { field: "turbo", min: -1, max: 2, step: 0.5, div: 1, redFrom: 1.6, label: "TURBO", digital: true, decimals: 2, unit: " bar", w: 240, h: 240 })],
      ]; })()],
    ["Heure", "🕐", [
      ["Heure · texte simple", "clock", { bg: "", label: "", w: 220, h: 80 }], ["Heure · texte avec secondes", "clock", { bg: "", label: "", seconds: true, w: 280, h: 80 }],
      ["Heure · 12 h (AM / PM)", "clock", { bg: "", label: "", fmt: "12h", w: 300, h: 80 }],
      ["Heure · afficheur 7 segments", "clock", { bg: "", label: "", font: "7 Segments", color: "#ff3b1a", w: 240, h: 90 }],
      ["Heure · deux-points qui clignotent", "clock", { bg: "", label: "", blinkColon: true, font: "Orbitron", w: 240, h: 80 }],
      ["Heure · rétroéclairée (phares)", "clock", { bg: "", label: "", font: "Michroma", color: "#bbbbbb", backlight: true, blColor: "#ff8a1a", w: 260, h: 80 }],
      ["Heure dans un cadre", "clock", {}],
    ]],
    ["Cartes", "🗺", [
      ["GPS 3D (spéciale ou circuit)", "gps", { view: "3d", w: 900, h: 700 }],
      ["GPS de spéciale (la route défile)", "stagemap", { mode: "gps", w: 700, h: 700 }],
      ["Spéciale entière + ta position", "stagemap", { mode: "full", w: 700, h: 700 }],
      ["Carte du circuit + toutes les voitures", "trackmap", { w: 900, h: 600 }],
      ["Radar classique (transparent)", "radar", { w: 600, h: 600, transparent: true, lineAlpha: 0.3 }],
      ["Radar rond (transparent)", "radar", { w: 520, h: 520, transparent: true, radarStyle: "round", lineAlpha: 0.3 }],
      ["Radar grille (transparent)", "radar", { w: 600, h: 600, transparent: true, radarStyle: "box", lineAlpha: 0.25 }],
      ["Radar spotter : alertes côté (transparent)", "radar", { w: 420, h: 600, transparent: true, radarStyle: "spotter", rings: false, cross: false, span: 40 }],
      ["Radar arrière : demi-cercle (transparent)", "radar", { w: 600, h: 380, transparent: true, radarStyle: "rear", lineAlpha: 0.3 }],
      ["Radar avec fond (voitures autour)", "radar", { w: 600, h: 600 }],
    ]],
  ];
  RSIMC.CATALOG = CAT;
  /* tous les dashs (comme dans « Mes dashs ») : a poser comme un element */
  try {
    fetch("cars.json", { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => {
      if (!j || !Array.isArray(j.profiles) || CAT.some(c => c[0] === "Dashboards")) return;
      const L = j.profiles.filter(p => p.cat !== "Multi-pages" && !/^▤/.test(p.name || "") && p.id !== "custom:__live" && p.cat !== "Button box" && !/^custom:(bb|bbg)_/.test(p.id || ""));
      const it = L.map(p => [(p.family === "simhub" ? "SimHub · " + (p.game ? p.game + " · " : "") : p.cat ? p.cat + " · " : "") + p.name, "dashref", p.family === "custom" || /^custom:/.test(p.id || "")
        ? { dash: String(p.id).replace(/^custom:/, ""), name: p.name }
        : ((a) => ({ family: p.family, theme: p.theme || {}, name: p.name, w: 500, h: Math.round(500 * a[1] / a[0]) }))((window.RSIM && RSIM.ASPECT && RSIM.ASPECT[p.family]) || [1000, 450])]);
      CAT.splice(1, 0, ["Dashboards", "📟", it]);
      if (window.RSIMC_onCat) window.RSIMC_onCat();
    }).catch(() => {});
  } catch (e) {}
  /* logos automobiles, marques / sponsors, stickers (images gardees sur le PC seulement : web/img/logos/index.json) */
  try {
    fetch("img/logos/index.json", { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => {
      if (!j || CAT.some(c => c[0] === "Logos auto")) return;
      const sz = (o, m) => { const k = Math.min(1, m / Math.max(o.w || m, o.h || m)); return { w: Math.round((o.w || m) * k), h: Math.round((o.h || m) * k) }; };
      const at = CAT.findIndex(c => c[0] === "Logos & déco") + 1 || CAT.length, add = [];
      if ((j.cars || []).length) add.push(["Logos auto", "🚘", j.cars.map(o => [o.name, "image", Object.assign({ src: "img/logos/" + o.file, fit: "contain" }, sz(o, 220))])]);
      if ((j.sponsors || []).length) add.push(["Marques & sponsors", "🏷", [].concat(...j.sponsors.map(o => [[o.name, "image", { src: "img/logos/" + o.file, fit: "contain", w: 200, h: 200 }],
        ...(o.variants || []).map(v => [o.name + (v === "_blanc" ? " (blanc)" : " (noir)"), "image", { src: "img/logos/" + o.file.replace(".svg", v + ".svg"), fit: "contain", w: 200, h: 200 }])]))]);
      if ((j.stickers || []).length) add.push(["Stickers", "🏁", j.stickers.map(o => [o.name, "image", { src: "img/logos/" + o.file, fit: "contain", w: 320, h: 110 }])]);
      if ((j.mine || []).length) add.push(["Mes logos", "⭐", j.mine.map(o => [o.name, "image", { src: "img/logos/" + o.file, fit: "contain", w: 220, h: 220 }])]);   // d269 : logos ajoutes par glisser-deposer
      CAT.splice(at, 0, ...add);
      if (window.RSIMC_onCat) window.RSIMC_onCat();
    }).catch(() => {});
  } catch (e) {}
  /* boutons / fonds en photo (images gardees sur le PC seulement : web/img/sd/index.json) */
  try {
    fetch("img/sd/index.json", { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => {
      if (!j || !Array.isArray(j.items) || CAT.some(c => c[0] === "Boutons réels") || CAT.some(c => c[0] === "Boutons photo")) return;   // d264 : remplaces par les boutons photo
      const it = j.items.map(o => [o.name, o.kind === "bg" ? "image" : o.kind === "switch" ? "switch" : "button",
        o.kind === "bg" ? { src: "img/sd/" + o.file, w: 1000, h: 450, fit: "cover" }
          : o.kind === "switch" ? { style: "image", src: "img/sd/" + o.file, w: o.w || 120, h: o.h || 200, color: o.glow || "#ff5a14", label: "" }
          : { style: "image", src: "img/sd/" + o.file, w: o.w || 150, h: o.h || 120, text: "" }]);
      CAT.splice(CAT.findIndex(c => c[0] === "Button Box") + 1, 0, ["Boutons réels", "🔘", it]);
      if (window.RSIMC_onCat) window.RSIMC_onCat();
    }).catch(() => {});
  } catch (e) {}

  /* ---------------- appui sur un bouton / interrupteur -> actions a envoyer au PC ----------------
     phase : "down" (doigt pose) ou "up" (doigt leve). Retourne la liste des actions. */
  const combo = (w, sfx = "") => [w["mod1" + sfx], w["mod2" + sfx], w["key" + sfx]].filter(Boolean).join("+");
  /* ---------------- compteurs locaux (reglages que le jeu n'envoie pas : TC, ABS, essuie-glace...) ---------------- */
  let CTR = {}; try { CTR = JSON.parse(localStorage.getItem("rsimCounters") || "{}"); } catch (e) { }
  // tenus par le PC (partages entre tous les ecrans : box sur la tablette, dash sur le telephone) ; copie locale en secours
  let SYNC_AT = 0;
  RSIMC.ctr = {
    get: (k, dflt) => (CTR[k] === undefined ? dflt : CTR[k]),
    set: (k, v) => { CTR[k] = v; SYNC_AT = performance.now(); try { localStorage.setItem("rsimCounters", JSON.stringify(CTR)); } catch (e) { } },
    sync: remote => { if (!remote || performance.now() - SYNC_AT < 600) return; let ch = false;
      for (const k in remote) if (CTR[k] !== remote[k]) { CTR[k] = remote[k]; ch = true; }
      if (ch) try { localStorage.setItem("rsimCounters", JSON.stringify(CTR)); } catch (e) { } },
  };

  /* ---------------- symboles (formes) : damier, drapeau, roue, flammes ---------------- */
  R.symbol = (c, w, k, col) => {
    const x = w.x, y = w.y, W_ = w.w, H_ = w.h, col2 = w.bg2 || "#111111";
    c.save();
    if (k === "checker") { const n = Math.max(2, +w.count || 8), cs = W_ / n, rows = Math.max(1, Math.round(H_ / cs));
      for (let i = 0; i < n; i++) for (let j = 0; j < rows; j++) { c.fillStyle = (i + j) % 2 ? col2 : col; c.fillRect(x + i * cs, y + j * (H_ / rows), cs + 0.5, H_ / rows + 0.5); } }
    else if (k === "flag") { const pw = Math.max(3, W_ * 0.06); c.fillStyle = "#bbbbbb"; c.fillRect(x, y, pw, H_);
      c.beginPath(); c.moveTo(x + pw, y + H_ * 0.04);
      for (let i = 0; i <= 20; i++) { const u = i / 20; c.lineTo(x + pw + u * (W_ - pw), y + H_ * 0.04 + Math.sin(u * Math.PI * 2) * H_ * 0.04); }
      for (let i = 20; i >= 0; i--) { const u = i / 20; c.lineTo(x + pw + u * (W_ - pw), y + H_ * 0.6 + Math.sin(u * Math.PI * 2) * H_ * 0.04); }
      c.closePath(); c.fillStyle = col; c.fill(); }
    else if (k === "wheel") { const cx = x + W_ / 2, cy = y + H_ / 2, R0 = Math.min(W_, H_) / 2;
      c.beginPath(); c.arc(cx, cy, R0, 0, Math.PI * 2); c.fillStyle = col2; c.fill();
      c.beginPath(); c.arc(cx, cy, R0 * 0.68, 0, Math.PI * 2); c.fillStyle = col; c.fill();
      c.beginPath(); c.arc(cx, cy, R0 * 0.56, 0, Math.PI * 2); c.fillStyle = col2; c.fill();
      c.strokeStyle = col; c.lineWidth = R0 * 0.1; c.lineCap = "round";
      for (let i = 0; i < 5; i++) { const a = -Math.PI / 2 + i * Math.PI * 2 / 5; c.beginPath(); c.moveTo(cx, cy); c.lineTo(cx + Math.cos(a) * R0 * 0.6, cy + Math.sin(a) * R0 * 0.6); c.stroke(); }
      c.beginPath(); c.arc(cx, cy, R0 * 0.14, 0, Math.PI * 2); c.fillStyle = col; c.fill(); }
    else if (k === "flame") { const P_ = (u, v) => [x + u * W_, y + v * H_];
      const fl = (sc, cl) => { c.beginPath(); let p = P_(0.5, 1 - 0.98 * sc); c.moveTo(p[0], p[1]);
        const q = [[0.78, 0.35, 0.95, 0.62, 0.82, 0.85], [0.72, 1, 0.28, 1, 0.18, 0.85], [0.05, 0.62, 0.3, 0.45, 0.35, 0.2]];
        q.forEach(a => { const b = a.map((v, i) => i % 2 ? 1 - (1 - v) * sc : 0.5 + (v - 0.5) * sc); c.bezierCurveTo(...P_(b[0], b[1]), ...P_(b[2], b[3]), ...P_(b[4], b[5])); });
        c.quadraticCurveTo(...P_(0.42, 1 - 0.75 * sc), ...P_(0.5, 1 - 0.98 * sc)); c.fillStyle = cl; c.fill(); };
      fl(1, col); fl(0.62, w.bg2 || "#ffd000"); }
    c.restore();
  };
  /* ---------------- nid d'abeille, halo, cadran rond decoratif (combines modernes) ---------------- */
  function hexMesh(c, cx, cy, r, size, stroke, lw) {             // grille d'hexagones (cellule = size de large)
    c.save(); c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.clip();
    const rh = size / 2, dy = Math.sqrt(3) * rh, nc = Math.ceil(r / (1.5 * rh)) + 1, nr = Math.ceil(r / dy) + 1;
    c.strokeStyle = stroke; c.lineWidth = lw; c.beginPath();
    for (let col = -nc; col <= nc; col++) for (let row = -nr; row <= nr; row++) {
      const x = cx + col * 1.5 * rh, y = cy + row * dy + (Math.abs(col) % 2 ? dy / 2 : 0);
      for (let k = 0; k <= 6; k++) { const a = Math.PI / 3 * k, px = x + Math.cos(a) * rh * 0.9, py = y + Math.sin(a) * rh * 0.9; k ? c.lineTo(px, py) : c.moveTo(px, py); } }
    c.stroke(); c.restore();
  }
  R.glow = (c, w) => { const cx = w.x + w.w / 2, cy = w.y + w.h / 2, r = Math.max(w.w, w.h) / 2;          // halo lumineux
    c.save(); c.translate(cx, cy); c.scale(w.w / 2 / r, w.h / 2 / r); const g = c.createRadialGradient(0, 0, 0, 0, 0, r);
    g.addColorStop(0, rgba(w.color || "#ff2a40", +w.alpha || 0.9)); g.addColorStop(+w.core || 0.25, rgba(w.color || "#ff2a40", (+w.alpha || 0.9) * 0.55)); g.addColorStop(1, rgba(w.color || "#ff2a40", 0));
    c.fillStyle = g; c.beginPath(); c.arc(0, 0, r, 0, Math.PI * 2); c.fill(); c.restore(); };
  R.hexdial = (c, w, d, t) => {                                   // cadran rond : contour, fond degrade + nid d'abeille, grande lettre / valeur, sous-titre, icone
    const cx = w.x + w.w / 2, cy = w.y + w.h / 2, R0 = Math.min(w.w, w.h) / 2 - 2, rw = R0 * (+w.ringW || 0.04), ri = R0 - rw * 1.6;
    const g = c.createRadialGradient(cx, cy - ri * 0.15, ri * 0.05, cx, cy, ri); g.addColorStop(0, w.fill1 || "#8c2142"); g.addColorStop(1, w.fill2 || "#1d0c18");
    c.beginPath(); c.arc(cx, cy, ri, 0, Math.PI * 2); c.fillStyle = g; c.fill();
    if (w.hex !== false) hexMesh(c, cx, cy, ri, ri * (+w.hexSize || 0.2), w.hexColor || "rgba(10,4,10,.75)", Math.max(1, ri * 0.018));
    c.beginPath(); c.arc(cx, cy, R0 - rw / 2, 0, Math.PI * 2); c.lineWidth = rw; c.strokeStyle = w.ringColor || "#8f92ab"; c.stroke();
    const night = lightsOn(d) && w.night !== false, gl = night ? R0 * 0.05 : 0;
    const big = w.field ? (() => { const v = val(d, w.field); return isNil(v) ? "" : typeof v === "number" ? v.toFixed(+w.decimals || 0) : String(v); })() : (w.text || "");
    if (big) txt(c, big, cx, cy + R0 * (+w.textY || -0.08), w.font || "Exo 2", R0 * (+w.textSize || 0.55), w.textColor || "#ff2d55", "center", w.bold !== false, gl);
    if (w.sub) txt(c, w.sub, cx, cy + R0 * (+w.subY || 0.45), w.subFont || w.font || "Exo 2", R0 * (+w.subSize || 0.17), w.subColor || "#e9e9f2", "center", false, gl);
    if (w.icon === "service") { const s = R0 * 0.22, x = cx + R0 * 0.02, y = cy - R0 * 0.32; c.strokeStyle = w.iconColor || "#e9e9f2"; c.lineWidth = Math.max(1.5, s * 0.09);
      c.beginPath(); c.arc(x - s * 0.35, y - s * 0.2, s * 0.42, 0, Math.PI * 2); c.stroke(); c.beginPath(); c.moveTo(x - s * 0.35, y - s * 0.45); c.lineTo(x - s * 0.35, y - s * 0.2); c.lineTo(x - s * 0.18, y - s * 0.1); c.stroke();
      c.strokeRect(x + s * 0.02, y - s * 0.05, s * 0.62, s * 0.55); c.beginPath(); c.moveTo(x + s * 0.02, y + s * 0.1); c.lineTo(x + s * 0.64, y + s * 0.1); c.stroke();
      txt(c, "7", x + s * 0.33, y + s * 0.3, "Exo 2", s * 0.32, w.iconColor || "#e9e9f2", "center", true); }
    else if (w.icon && ICONS[w.icon]) ICONS[w.icon](c, cx, cy - R0 * 0.3, R0 * 0.4, w.iconColor || "#e9e9f2");
  };

  /* ---------------- cadran a aiguille personnalisable (moderne, vintage, sport, 3D...) ---------------- */
  const gLegacy = R.gauge;
  const lightsOn = d => !!(d && (d.lights || (+d.lightsStage || 0) >= 1));
  const GBEZ = { black: ["#3a3a3a", "#050505", "#262626"], chrome: ["#fbfbfb", "#7b7f86", "#e9ebee", "#4b4f55"], gold: ["#fff1a8", "#a77b1c", "#f5d778", "#6b4b0c"] };
  function gShade(col, k) { const m = /^#([0-9a-f]{6})$/i.exec(col || ""); if (!m) return col || "#888";
    const n = parseInt(m[1], 16), f = v => Math.max(0, Math.min(255, Math.round(k >= 0 ? v + (255 - v) * k : v * (1 + k))));
    return "#" + [n >> 16, (n >> 8) & 255, n & 255].map(v => f(v).toString(16).padStart(2, "0")).join(""); }
  R.gauge = (c, w, d, t) => {
    if (!w.style) { if (!(lightsOn(d) && w.night !== false)) return gLegacy(c, w, d, t);       // anciens cadrans : rendu d'origine
      c.save(); c.shadowColor = w.ink || "#eeeeee"; c.shadowBlur = Math.min(w.w, w.h) * 0.025; gLegacy(c, w, d, t); c.restore(); return; }   // + lueur avec les phares
    const st = w.style, is3d = st === "3d", modern = st === "modern";
    const min = +w.min || 0, max = w.maxField ? (+val(d, w.maxField) || +w.max || 100) : (+w.max || 100), v = val(d, w.field);
    const sw = Math.max(30, Math.min(330, +w.sweep || 270)) * Math.PI / 180, a0 = Math.PI / 2 + (Math.PI * 2 - sw) / 2 + (+w.turn || 0) * Math.PI / 180, a1 = a0 + sw;
    const R0 = Math.min(w.w, w.h) / 2 - 3, cx = w.x + w.w / 2, cy = w.y + w.h / 2;
    const bz = w.bezel || "none", bw = bz === "none" ? 0 : R0 * (+w.bezelW || 0.08), rad = R0 - bw;
    const night = lightsOn(d) && w.night !== false;                  // phares allumes : tout cadran a aiguille est retroeclaire
    const lit = w.backlight && night, ink = lit ? (w.blColor || "#ff8a1a") : (w.ink || "#eeeeee"), tick = lit ? (w.blColor || "#ff8a1a") : (w.tick || w.ink || "#eeeeee");
    const glow = night ? rad * (lit ? 0.07 : 0.05) : 0, fr = x => Math.max(-0.02, Math.min(1.02, (x - min) / ((max - min) || 1))), ang = x => w.reverse ? a1 - sw * fr(x) : a0 + sw * fr(x);
    c.save();
    /* lunette */
    if (bw > 0) { const cols = bz === "color" ? [gShade(w.bezelColor || "#c01010", 0.45), gShade(w.bezelColor || "#c01010", -0.35), w.bezelColor || "#c01010", gShade(w.bezelColor || "#c01010", -0.6)] : GBEZ[bz] || GBEZ.black;
      const g = c.createLinearGradient(cx - R0, cy - R0, cx + R0, cy + R0); cols.forEach((col, i) => g.addColorStop(i / (cols.length - 1), col));
      c.beginPath(); c.arc(cx, cy, R0, 0, Math.PI * 2); c.fillStyle = g; c.fill();
      if (is3d) { c.beginPath(); c.arc(cx, cy, rad + bw * 0.25, 0, Math.PI * 2); c.lineWidth = bw * 0.35; c.strokeStyle = "rgba(0,0,0,.35)"; c.stroke(); } }
    /* fond */
    const noFace = !w.face || w.face === "transparent";
    c.beginPath(); c.arc(cx, cy, rad, 0, Math.PI * 2);
    if (noFace) { /* fond transparent : seulement les graduations */ }
    else if (w.face2 || is3d) { const g = c.createRadialGradient(cx, cy - rad * 0.25, rad * 0.05, cx, cy, rad); g.addColorStop(0, w.face2 || gShade(w.face || "#111111", 0.18)); g.addColorStop(1, w.face || "#0b0b0b"); c.fillStyle = g; }
    else c.fillStyle = w.face || "#0b0b0b";
    if (noFace) {} else if (st === "sport") { c.fill(); try { const p = H_.carbon && H_.carbon(c); if (p) { c.fillStyle = p; c.globalAlpha = 0.55; c.fill(); c.globalAlpha = 1; } } catch (e) {} } else c.fill();
    if (is3d && !noFace) { const g = c.createRadialGradient(cx, cy, rad * 0.75, cx, cy, rad); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,.55)"); c.fillStyle = g; c.fill(); }
    /* habillage facon combine moderne : centre en nid d'abeille, bande pointillee, anneau exterieur */
    if (+w.hexR > 0) { const hr = rad * +w.hexR; c.beginPath(); c.arc(cx, cy, hr, 0, Math.PI * 2); c.fillStyle = w.hexBg || "#0d0f1a"; c.fill(); hexMesh(c, cx, cy, hr, rad * (+w.hexSize || 0.11), w.hexColor || "#2b2e3e", Math.max(1, rad * 0.006)); }
    if (+w.bandR2 > 0) { const r1 = rad * (+w.bandR1 || 0.6), r2 = rad * +w.bandR2, ex = (+w.bandExt || 0) * Math.PI / 180;
      c.save(); c.beginPath(); c.arc(cx, cy, r2, a0 - ex, a1 + ex); c.arc(cx, cy, r1, a1 + ex, a0 - ex, true); c.closePath(); c.fillStyle = w.bandColor || "#121524"; c.fill(); c.clip();
      const st2 = Math.max(3, rad * 0.016); c.fillStyle = w.bandDot || "#2b2e40";
      for (let yy = cy - r2; yy < cy + r2; yy += st2) for (let xx = cx - r2 + ((yy / st2) % 2 ? st2 / 2 : 0); xx < cx + r2; xx += st2) c.fillRect(xx, yy, st2 * 0.42, st2 * 0.42);
      c.restore(); }
    if (w.ring2) { const ex = (+w.ring2Ext || 0) * Math.PI / 180; c.beginPath(); c.arc(cx, cy, rad * (+w.ring2R || 1.06), a0 - ex, a1 + ex); c.lineWidth = rad * (+w.ring2W || 0.03); c.lineCap = "butt"; c.strokeStyle = w.ring2Color || "#a8aab9"; c.stroke(); }
    if (+w.tickBandW > 0) { const tr = rad * (+w.tickR || 0.97); c.beginPath(); c.arc(cx, cy, tr - rad * +w.tickBandW / 2, a0 - 0.02, a1 + 0.02); c.lineWidth = rad * +w.tickBandW; c.lineCap = "butt"; c.strokeStyle = w.tickBand || "#1b1d2b"; c.stroke(); }
    /* arc moderne (piste + progression) */
    const arcW = rad * (+w.arcW || 0.07), arcR = rad * 0.9;
    if (modern) { c.beginPath(); c.arc(cx, cy, arcR, a0, a1); c.lineWidth = arcW; c.lineCap = "round"; c.strokeStyle = w.arcColor || "#26292f"; c.stroke();
      if (!isNil(v)) { c.beginPath(); c.arc(cx, cy, arcR, a0, Math.max(a0 + 0.001, ang(v))); c.strokeStyle = w.needle || "#ff5a1f"; c.shadowColor = w.needle || "#ff5a1f"; c.shadowBlur = rad * 0.08; c.stroke(); c.shadowBlur = 0; } }
    /* anneau fin le long de l'echelle */
    if (w.ring) { const ex = (+w.ringExt || 0) * Math.PI / 180, rt = w.ringTo !== "" && w.ringTo != null ? ang(+w.ringTo) : (w.reverse ? a0 : a1);
      const ra = w.reverse ? a1 + ex : a0 - ex, rb = w.reverse ? rt - ex : rt + ex;
      c.beginPath(); c.arc(cx, cy, rad * (+w.ringR || 1), Math.min(ra, rb), Math.max(ra, rb)); c.lineWidth = Math.max(1.5, rad * (+w.ringW || 0.014)); c.lineCap = "butt";
      if (glow) { c.shadowColor = w.ringColor || tick; c.shadowBlur = glow; } c.strokeStyle = lit ? tick : (w.ringColor || tick); c.stroke(); c.shadowBlur = 0; }
    /* zone rouge */
    if (w.redStyle === "ladder" && w.redFrom !== "" && w.redFrom != null) {        // bloc rouge + echelle de tirets (facon compte-tours allemand)
      const top = w.ringTo !== "" && w.ringTo != null ? +w.ringTo : max, rTo = w.redTo !== "" && w.redTo != null ? +w.redTo : +w.redFrom + (top - +w.redFrom) * 0.4;
      const ra0 = ang(+w.redFrom), rb0 = ang(rTo), zr = rad * (+w.zoneR || 0.875), zw = rad * (+w.zoneW || 0.09);
      c.beginPath(); c.arc(cx, cy, zr, Math.min(ra0, rb0), Math.max(ra0, rb0)); c.lineWidth = zw; c.lineCap = "butt"; c.strokeStyle = w.red || "#e8231b"; c.stroke();
      c.beginPath(); c.arc(cx, cy, zr - zw * 0.25, Math.min(ra0, rb0), Math.max(ra0, rb0)); c.lineWidth = zw * 0.45; c.strokeStyle = gShade(w.red || "#e8231b", 0.18); c.stroke();
      const n = Math.max(3, Math.round((top - +w.redFrom) / ((max - min) / 90)));
      for (let i = 0; i <= n; i++) { const x = +w.redFrom + (top - +w.redFrom) * i / n; if (x < rTo - 1e-6 && i) continue; const a = ang(x);
        for (const [q1, q2] of [[0.79, 0.835], [0.86, 0.905]]) { c.beginPath(); c.moveTo(cx + Math.cos(a) * rad * q1, cy + Math.sin(a) * rad * q1); c.lineTo(cx + Math.cos(a) * rad * q2, cy + Math.sin(a) * rad * q2);
          c.lineWidth = rad * 0.018; c.lineCap = "round"; c.strokeStyle = tick; c.stroke(); } } }
    else if (w.redZone !== false && w.redFrom !== "" && w.redFrom != null && +w.redFrom < max) { const ra0 = ang(+w.redFrom), rb0 = ang(w.redTo !== "" && w.redTo != null ? +w.redTo : max); c.beginPath(); c.arc(cx, cy, modern ? arcR : rad * (+w.zoneR || 0.89), Math.min(ra0, rb0), Math.max(ra0, rb0)); c.lineWidth = modern ? arcW : rad * (+w.zoneW || 0.06); c.lineCap = "butt"; c.strokeStyle = w.red || "#e8231b"; c.stroke(); }
    if (+w.lowZone > 0) { const la = ang(min), lb = ang(min + (max - min) * Math.min(1, +w.lowZone)); c.beginPath(); c.arc(cx, cy, modern ? arcR : rad * (+w.zoneR || 0.89), Math.min(la, lb), Math.max(la, lb)); c.lineWidth = modern ? arcW : rad * (+w.zoneW || 0.06); c.lineCap = "butt"; c.strokeStyle = w.lowColor || w.red || "#e8231b"; c.stroke(); }
    /* graduations + chiffres */
    const step = +w.step || (max - min) / 10, sub = Math.max(1, Math.round(+w.minor || 2)), labs = String(w.labels || "").trim() ? String(w.labels).split(",") : null;
    const numR = rad * (+w.numR || (modern ? 0.66 : 0.7)), tOut = modern ? arcR - arcW * 0.9 : rad * (+w.tickR || 0.97), TL = +w.tickL || 0.12;
    if (glow) { c.shadowColor = ink; c.shadowBlur = glow; }
    const nMaj = Math.max(1, Math.round((max - min) / step));
    const nL = labs ? Math.max(1, labs.length - 1) : nMaj, maxLen = labs ? Math.max(...labs.map(x => x.trim().length).filter(n => n <= 3), 1) : String(Math.round(Math.max(Math.abs(max), Math.abs(min)) / (+w.div || 1))).length;
    const nsz = Math.min(rad * 0.15, numR * sw / nL * 0.8 / (0.58 * maxLen)) * (+w.numSize || 1);       // chiffres plus petits quand ils sont nombreux
    for (let i = 0; i <= nMaj * sub; i++) {
      const x = min + (max - min) * i / (nMaj * sub), a = ang(x), mj = i % sub === 0, md = !mj && w.midTick && sub % 2 === 0 && i % (sub / 2) === 0;
      if (w.ringTo !== "" && w.ringTo != null && x > +w.ringTo + 1e-6) continue;
      if (w.tickFrom !== "" && w.tickFrom != null && x < +w.tickFrom - 1e-6) continue;
      if (w.tickTo !== "" && w.tickTo != null && x > +w.tickTo + 1e-6) continue;
      const L = rad * (mj ? TL : md ? TL * 0.62 : TL * (+w.minorL || 0.5));
      if (w.ticks !== false) {
        const inRed = w.tickRed && w.redFrom !== "" && w.redFrom != null && x >= +w.redFrom - 1e-6, inCold = w.coldTo !== "" && w.coldTo != null && x >= (+w.coldFrom || min) - 1e-6 && x <= +w.coldTo + 1e-6;
        const tc = inRed ? (w.red || "#e8231b") : inCold ? (w.coldColor || "#8fd3ff") : (mj ? tick : (w.minorColor || tick));
        c.beginPath(); c.moveTo(cx + Math.cos(a) * tOut, cy + Math.sin(a) * tOut); c.lineTo(cx + Math.cos(a) * (tOut - L), cy + Math.sin(a) * (tOut - L));
        c.lineWidth = rad * (mj ? (w.tickBlock ? TL : 0.022) : md ? 0.017 : 0.01) * (+w.tickW || 1); c.lineCap = "butt"; c.strokeStyle = tc; c.stroke(); }
    }
    if (w.numbers !== false) {
      const ntx = (str, x0, y0, sz, col) => { const v0 = parseFloat(str), red = w.numRed && w.redFrom !== "" && w.redFrom != null && !isNaN(v0) && v0 * (+w.div || 1) >= +w.redFrom - 1e-6;
        if (!w.numItalic) return txt(c, str, x0, y0, w.font, sz, red ? (w.numRedColor || w.red || "#ff3355") : col, "center", w.bold !== false, glow);
        c.save(); c.translate(x0, y0); c.transform(1, 0, -0.2, 1, 0, 0); txt(c, str, 0, 0, w.font, sz, red ? (w.numRedColor || w.red || "#ff3355") : col, "center", w.bold !== false, glow); c.restore(); };
      const dash = (a, s) => { if (!w.numDash) return; const ww = (String(s).length * 0.3 + 0.35) * nsz, r1 = numR - ww, r2 = r1 - rad * 0.045;   // tiret apres le chiffre (« -60- »)
        c.beginPath(); c.moveTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1); c.lineTo(cx + Math.cos(a) * r2, cy + Math.sin(a) * r2); c.lineWidth = rad * 0.016; c.strokeStyle = tick; c.stroke(); };
      if (labs) labs.forEach((s, i) => { s = s.trim(); if (!s) return; const a = ang(min + (max - min) * (labs.length > 1 ? i / (labs.length - 1) : 0.5)), big = s.length > 3;
        ntx(s, cx + Math.cos(a) * (big ? numR + nsz * 0.2 : numR), cy + Math.sin(a) * (big ? numR + nsz * 0.2 : numR), big ? nsz * 0.55 : nsz, ink); if (!big) dash(a, s); });
      else for (let i = 0; i <= nMaj; i++) { const x = min + step * i; if (x > max + 1e-6) break; const a = ang(x);
        const s = String(+(x / (+w.div || 1)).toFixed(Math.abs(x / (+w.div || 1)) < 10 && (x / (+w.div || 1)) % 1 ? 1 : 0));
        ntx(s, cx + Math.cos(a) * numR, cy + Math.sin(a) * numR, nsz, ink); dash(a, s); }
    }
    c.shadowBlur = 0;
    /* titre + valeur numerique */
    const below = rad * 0.38;
    if (w.label) txt(c, w.label, cx, cy + (w.digital ? below + rad * 0.22 : below), w.labelFont || w.font, rad * 0.11 * (+w.labelSize || 1), w.labelColor || ink, "center", false, glow);
    if (w.digital && !isNil(v)) txt(c, (+v).toFixed(+w.decimals || 0) + (w.unit || ""), cx, cy + below, w.digiFont || w.font, rad * 0.2, w.digiColor || ink, "center", true, glow);
    /* aiguille */
    const ns = w.needleStyle || "tapered";
    if (ns !== "none") {
      const a = ang(isNil(v) ? min : v), L = rad * (+w.needleLen || 0.88), nw = rad * 0.03 * (+w.needleW || 1), col = w.needle || "#ff5a1f", S0 = rad * (+w.needleStart || 0);
      c.save(); c.translate(cx, cy); c.rotate(a);
      if (is3d || w.shadow) { c.shadowColor = "rgba(0,0,0,.6)"; c.shadowBlur = rad * 0.05; c.shadowOffsetX = rad * 0.025; c.shadowOffsetY = rad * 0.035; }
      else if (lit) { c.shadowColor = col; c.shadowBlur = rad * 0.06; }
      c.fillStyle = col; c.strokeStyle = col; c.lineCap = "round"; c.beginPath();
      if (ns === "bar") { c.moveTo(S0, -nw * 0.6); c.lineTo(L, -nw); c.lineTo(L, nw); c.lineTo(S0, nw * 0.6); c.closePath(); c.fill(); }    // barre (s'elargit vers l'exterieur)
      else if (ns === "wedge") { c.moveTo(S0, -nw * 1.1); c.lineTo(L, -nw * 0.22); c.lineTo(L, nw * 0.22); c.lineTo(S0, nw * 1.1); c.closePath(); c.fill();    // pleine, avec rainure sombre
        c.shadowBlur = 0; c.shadowOffsetX = c.shadowOffsetY = 0; c.beginPath(); c.moveTo(S0, 0); c.lineTo(S0 + (L - S0) * 0.5, 0); c.lineWidth = Math.max(1, nw * 0.35); c.strokeStyle = w.needleFill || "#141414"; c.stroke(); }
      else if (ns === "hollow") { c.moveTo(S0, -nw); c.lineTo(L, -nw * 0.15); c.lineTo(L, nw * 0.15); c.lineTo(S0, nw); c.closePath();   // aiguille creuse : contour clair, centre sombre
        c.fillStyle = w.needleFill || "#141414"; c.fill(); c.shadowBlur = 0; c.shadowOffsetX = c.shadowOffsetY = 0; c.lineWidth = Math.max(1.2, nw * 0.45); c.lineJoin = "miter"; c.strokeStyle = col; c.stroke(); }
      else if (ns === "line") { c.moveTo(-rad * 0.15, 0); c.lineTo(L, 0); c.lineWidth = nw * 1.2; c.stroke(); }
      else if (ns === "arrow") { c.moveTo(-rad * 0.12, 0); c.lineTo(L - nw * 5, 0); c.lineWidth = nw; c.stroke(); c.beginPath(); c.moveTo(L, 0); c.lineTo(L - nw * 6, -nw * 2.2); c.lineTo(L - nw * 6, nw * 2.2); c.closePath(); c.fill(); }
      else if (ns === "baton") { c.moveTo(-rad * 0.18, -nw * 1.4); c.lineTo(L * 0.82, -nw * 1.4); c.lineTo(L, 0); c.lineTo(L * 0.82, nw * 1.4); c.lineTo(-rad * 0.18, nw * 1.4); c.closePath(); c.fill();
        c.shadowBlur = 0; c.fillStyle = w.needleTip || "#ffffff"; c.fillRect(L * 0.62, -nw * 0.6, L * 0.25, nw * 1.2); }
      else if (ns === "vintage") { c.moveTo(-rad * 0.28, 0); c.lineTo(L, 0); c.lineWidth = nw * 0.7; c.stroke(); c.beginPath(); c.arc(-rad * 0.24, 0, nw * 2.4, 0, Math.PI * 2); c.fill();
        c.beginPath(); c.moveTo(L * 0.55, 0); c.lineTo(L * 0.66, -nw * 1.6); c.lineTo(L * 0.77, 0); c.lineTo(L * 0.66, nw * 1.6); c.closePath(); c.fill(); }
      else { c.moveTo(-rad * 0.16, -nw * 1.5); c.lineTo(L, -nw * 0.3); c.lineTo(L, nw * 0.3); c.lineTo(-rad * 0.16, nw * 1.5); c.closePath(); c.fill(); }
      c.restore();
      const hr = rad * (w.hubSize === 0 ? 0 : (+w.hubSize || 0.09));
      if (hr > 0) { c.beginPath(); c.arc(cx, cy, hr, 0, Math.PI * 2);
      if (is3d) { const g = c.createRadialGradient(cx - hr * 0.35, cy - hr * 0.35, hr * 0.1, cx, cy, hr); g.addColorStop(0, "#9a9a9a"); g.addColorStop(1, w.hub || "#1a1a1a"); c.fillStyle = g; }
      else c.fillStyle = w.hub || "#1a1a1a";
      c.fill(); }
    }
    /* verre bombe (3D) */
    if (is3d || w.glass) { c.save(); c.beginPath(); c.arc(cx, cy, rad, 0, Math.PI * 2); c.clip();
      const g = c.createLinearGradient(cx, cy - rad, cx, cy + rad * 0.1); g.addColorStop(0, "rgba(255,255,255,.28)"); g.addColorStop(1, "rgba(255,255,255,0)");
      c.beginPath(); c.ellipse(cx - rad * 0.12, cy - rad * 0.42, rad * 0.95, rad * 0.62, -0.25, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.restore(); }
    c.restore();
  };
  /* ecran central facon combine : route stylisee lumineuse (horizon, bords, barre) */
  R.roadglow = (c, w, d, t) => {
    const x = w.x, y = w.y, W_ = w.w, H_ = w.h, P = (u, v) => [x + u * W_, y + v * H_], col = w.color || "#d2742a";
    c.save(); rrect(c, x, y, W_, H_, w.radius ?? 6); c.clip();
    const bg = c.createLinearGradient(0, y, 0, y + H_); bg.addColorStop(0, w.bg || "#0c0c0d"); bg.addColorStop(1, "#070708"); c.fillStyle = bg; c.fillRect(x, y, W_, H_);
    const hz = +w.horizon || 0.4, pl = hz - 0.03;
    const glow = c.createLinearGradient(0, y + H_ * (hz - 0.2), 0, y + H_ * (hz + 0.03)); glow.addColorStop(0, "rgba(0,0,0,0)"); glow.addColorStop(1, rgba(col, 0.32));
    c.fillStyle = glow; c.beginPath(); c.moveTo(...P(0.03, hz - 0.2)); c.lineTo(...P(0.97, hz - 0.2)); c.lineTo(...P(0.97, hz + 0.01)); c.lineTo(...P(0.63, hz + 0.01)); c.lineTo(...P(0.6, pl));
    c.lineTo(...P(0.4, pl)); c.lineTo(...P(0.37, hz + 0.01)); c.lineTo(...P(0.03, hz + 0.01)); c.closePath(); c.fill();
    const rd = c.createLinearGradient(0, y + H_ * hz, 0, y + H_ * 0.78); rd.addColorStop(0, rgba(col, 0.2)); rd.addColorStop(1, rgba(col, 0.04));       // chaussee
    c.fillStyle = rd; c.beginPath(); c.moveTo(...P(0.375, hz + 0.01)); c.lineTo(...P(0.625, hz + 0.01)); c.lineTo(...P(0.86, 0.76)); c.lineTo(...P(0.15, 0.76)); c.closePath(); c.fill();
    c.lineCap = "round"; c.shadowColor = col; c.shadowBlur = H_ * 0.06;
    const ln = (a, b, lw, cc) => { c.beginPath(); c.moveTo(...a); c.lineTo(...b); c.lineWidth = lw; c.strokeStyle = cc; c.stroke(); };
    ln(P(0.4, pl), P(0.6, pl), H_ * 0.016, rgba(col, 0.7));                                                   // horizon
    ln(P(0.375, hz + 0.01), P(0.15, 0.74), H_ * 0.026, rgba(col, 0.5)); ln(P(0.625, hz + 0.01), P(0.86, 0.74), H_ * 0.026, rgba(col, 0.5));   // bords
    c.shadowBlur = 0; ln(P(0.33, hz + 0.02), P(0.05, 0.66), H_ * 0.012, "rgba(120,120,125,.25)"); ln(P(0.67, hz + 0.02), P(0.95, 0.66), H_ * 0.012, "rgba(120,120,125,.25)");
    const bb = c.createLinearGradient(0, y + H_ * 0.73, 0, y + H_ * 0.82); bb.addColorStop(0, rgba(col, 0.6)); bb.addColorStop(1, rgba(col, 0));        // barre du bas
    c.fillStyle = bb; c.shadowColor = col; c.shadowBlur = H_ * 0.05; c.beginPath(); c.moveTo(...P(0.21, 0.79)); c.quadraticCurveTo(...P(0.5, 0.72), ...P(0.8, 0.79)); c.lineTo(...P(0.77, 0.81));
    c.quadraticCurveTo(...P(0.5, 0.76), ...P(0.24, 0.81)); c.closePath(); c.fill(); c.shadowBlur = 0;
    c.restore();
    if (w.border && w.borderW) { rrect(c, x, y, W_, H_, w.radius ?? 6); c.lineWidth = w.borderW; c.strokeStyle = w.border; c.stroke(); }
  };
  /* heure reelle */
  R.clock = (c, w, d, t) => {
    frame(c, w, w.bg);
    const n = new Date(), p2 = v => String(v).padStart(2, "0"), h12 = w.fmt === "12h", hh = h12 ? (n.getHours() % 12 || 12) : n.getHours();
    let s2 = (h12 ? String(hh) : p2(hh)) + ":" + p2(n.getMinutes()) + (w.seconds ? ":" + p2(n.getSeconds()) : "");
    if (w.blinkColon && n.getMilliseconds() >= 500) s2 = s2.replace(/:/g, " ");
    if (h12 && w.ampm !== false) s2 += n.getHours() < 12 ? " AM" : " PM";
    const lit = w.backlight && lightsOn(d), col = lit ? (w.blColor || "#ff8a1a") : (w.color || "#fff"), gl = lit ? Math.max(6, w.h * 0.12) : (+w.glow || 0);
    const lab = w.label === undefined ? "HEURE" : w.label, ls = lab ? Math.min(w.h * 0.22, 18) : 0;
    if (lab) txt(c, lab, w.x + w.w / 2, w.y + ls * 0.9, w.font || "Rajdhani", ls, w.labelColor || "#E10600", "center", true);
    const al = w.align || "center", x = al === "left" ? w.x + 6 : al === "right" ? w.x + w.w - 6 : w.x + w.w / 2;
    const sz = w.size ? +w.size : Math.min((w.h - ls) * 0.7, w.w / (s2.length * 0.62));
    txt(c, s2, x, w.y + ls + (w.h - ls) / 2, w.font || "Rajdhani", sz, col, al, w.bold !== false, gl);
  };
  /* pedales : courbe frein / accelerateur sur les dernieres secondes + jauges */
  R.pedals = (c, w, d, t) => {
    frame(c, w, w.bg);
    const H0 = RSIMC._ped || (RSIMC._ped = { th: [], br: [], cl: [], at: 0 }), secs = +w.secs || 6, N = 120;
    if (t - H0.at > secs / N) { H0.at = t; H0.th.push(+d.throttle || 0); H0.br.push(+d.brake || 0); H0.cl.push(+d.clutch || 0);
      if (H0.th.length > N) { H0.th.shift(); H0.br.shift(); H0.cl.shift(); } }
    const bars = w.mode !== "curve", curve = w.mode !== "bars", bw = bars ? Math.min(w.w * 0.3, w.h * 0.5) : 0, pad = 8;
    const gx = w.x + pad, gy = w.y + pad, gw = w.w - bw - pad * (bars ? 3 : 2), gh = w.h - pad * 2;
    if (curve && gw > 20) {
      c.save(); c.strokeStyle = "rgba(255,255,255,.12)"; c.lineWidth = 1;
      for (let i = 1; i < 4; i++) { c.beginPath(); c.moveTo(gx, gy + gh * i / 4); c.lineTo(gx + gw, gy + gh * i / 4); c.stroke(); }
      const ln = (a, col) => { if (a.length < 2) return; c.beginPath(); a.forEach((v, i) => { const px = gx + gw * i / (N - 1) + gw * (N - a.length) / (N - 1), py = gy + gh * (1 - Math.max(0, Math.min(1, v)));
        i ? c.lineTo(px, py) : c.moveTo(px, py); }); c.strokeStyle = col; c.lineWidth = +w.lineW || 3; c.lineJoin = "round"; c.stroke(); };
      if (w.clutch) ln(H0.cl, w.clutchColor || "#1f8bff");
      ln(H0.th, w.throttleColor || "#21e05d"); ln(H0.br, w.brakeColor || "#E10600"); c.restore();
    }
    if (bars) { const list = [[d.clutch, w.clutchColor || "#1f8bff", w.clutch], [d.brake, w.brakeColor || "#E10600", 1], [d.throttle, w.throttleColor || "#21e05d", 1]].filter(q => q[2]);
      const bx0 = w.x + w.w - bw - pad, one = bw / list.length;
      list.forEach(([v, col], i) => { const bx = bx0 + i * one + 3, bwi = one - 6, vv = Math.max(0, Math.min(1, +v || 0));
        c.fillStyle = "rgba(255,255,255,.1)"; c.fillRect(bx, gy, bwi, gh); c.fillStyle = col; c.fillRect(bx, gy + gh * (1 - vv), bwi, gh * vv); }); }
  };
  /* signalisation : drapeau en cours */
  R.flagsig = (c, w, d, t) => {
    const f = d.flagBlue ? ["BLEU", "#1f6bff", "#fff"] : d.flagYellow ? ["JAUNE", "#ffd000", "#111"] : d.flagGreen ? ["VERT", "#21e05d", "#111"] : null;
    if (!f) { if (w.always) { frame(c, w, w.bg || "rgba(10,12,16,.7)"); txt(c, "—", w.x + w.w / 2, w.y + w.h / 2, w.font || "Rajdhani", w.h * 0.4, "#666", "center", true); } return; }
    if (f[0] !== "VERT" && Math.floor(t * 2) % 2 && w.blink !== false) { frame(c, w, "rgba(10,12,16,.7)"); }
    else frame(c, w, f[1]);
    txt(c, "DRAPEAU " + f[0], w.x + w.w / 2, w.y + w.h / 2, w.font || "Rajdhani", Math.min(w.h * 0.45, w.w / 10), f[2], "center", true);
  };

  /* ---------------- molette cliquable (positions qui tournent a chaque appui) ---------------- */
  R.knob = (c, w, d, t) => {
    const pos = w.positions || ["0", "1", "2", "3"], n = pos.length, cur = RSIMC.ctr.get(w.var || w.id, 0) % n;
    const cap = w.text ? Math.min(30, w.h * 0.14) : 0, size = Math.min(w.w, w.h - cap * 1.4), cx = w.x + w.w / 2, cy = w.y + size / 2, R0 = size / 2;
    const a0 = -Math.PI * 0.5 - Math.PI * 0.62, a1 = -Math.PI * 0.5 + Math.PI * 0.62, ang = i => a0 + (a1 - a0) * i / Math.max(1, n - 1);
    // platine
    c.beginPath(); c.arc(cx, cy, R0, 0, Math.PI * 2); c.fillStyle = "#0b0c0e"; c.fill(); c.lineWidth = 2; c.strokeStyle = "#33363b"; c.stroke();
    pos.forEach((lab, i) => { const a = ang(i), on = i === cur;
      c.save(); if (on) { c.shadowColor = w.color || "#ff5a14"; c.shadowBlur = 14; }
      txt(c, lab, cx + Math.cos(a) * R0 * 0.8, cy + Math.sin(a) * R0 * 0.8, w.font || "Rajdhani", R0 * 0.2, on ? (w.color || "#ff7a2a") : "#8a8d92", "center", true); c.restore();
      c.strokeStyle = on ? (w.color || "#ff7a2a") : "#55585e"; c.lineWidth = 3; c.beginPath(); c.moveTo(cx + Math.cos(a) * R0 * 0.62, cy + Math.sin(a) * R0 * 0.62); c.lineTo(cx + Math.cos(a) * R0 * 0.68, cy + Math.sin(a) * R0 * 0.68); c.stroke(); });
    // bouton strie
    const pressed = w._down || (w._pressed && t - w._pressed < 0.15), rk = R0 * (pressed ? 0.5 : 0.53);
    c.save(); c.shadowColor = "rgba(0,0,0,.8)"; c.shadowBlur = 14; c.shadowOffsetY = 5;
    const g = c.createRadialGradient(cx - rk * 0.3, cy - rk * 0.35, rk * 0.1, cx, cy, rk);
    g.addColorStop(0, "#5c5f65"); g.addColorStop(0.7, "#24262a"); g.addColorStop(1, "#0d0e10");
    c.beginPath(); c.arc(cx, cy, rk, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.restore();
    c.strokeStyle = "rgba(255,255,255,.08)"; c.lineWidth = 2;
    for (let i = 0; i < 28; i++) { const a = i / 28 * Math.PI * 2; c.beginPath(); c.moveTo(cx + Math.cos(a) * rk * 0.86, cy + Math.sin(a) * rk * 0.86); c.lineTo(cx + Math.cos(a) * rk, cy + Math.sin(a) * rk); c.stroke(); }
    const a = ang(cur); c.strokeStyle = w.color || "#ff7a2a"; c.lineWidth = Math.max(4, rk * 0.12); c.lineCap = "round";
    c.beginPath(); c.moveTo(cx + Math.cos(a) * rk * 0.25, cy + Math.sin(a) * rk * 0.25); c.lineTo(cx + Math.cos(a) * rk * 0.8, cy + Math.sin(a) * rk * 0.8); c.stroke();
    if (w.text) txt(c, w.text, cx, w.y + w.h - cap * 0.55, w.font || "Rajdhani", cap, w.labelColor || "#e6e6e6", "center", true);
  };

  /* ---------------- pave tactile : glisser = fleches, toucher = Entree (menus du jeu) ---------------- */
  R.pad = (c, w, d, t) => {
    rrect(c, w.x, w.y, w.w, w.h, 26); c.fillStyle = "#0c0d10"; c.fill(); c.lineWidth = 3; c.strokeStyle = "#2c2f35"; c.stroke();
    c.save(); rrect(c, w.x, w.y, w.w, w.h, 26); c.clip();
    c.strokeStyle = "rgba(255,255,255,.035)"; c.lineWidth = 1;
    for (let x = w.x; x < w.x + w.w; x += 28) { c.beginPath(); c.moveTo(x, w.y); c.lineTo(x, w.y + w.h); c.stroke(); }
    for (let y = w.y; y < w.y + w.h; y += 28) { c.beginPath(); c.moveTo(w.x, y); c.lineTo(w.x + w.w, y); c.stroke(); }
    const cx = w.x + w.w / 2, cy = w.y + w.h / 2, fl = w._flash && t - w._flash.t < 0.25 ? w._flash.dir : null;
    const arrow = (dir, x, y, ang) => { c.save(); c.translate(x, y); c.rotate(ang); c.beginPath(); c.moveTo(0, -26); c.lineTo(22, 10); c.lineTo(-22, 10); c.closePath();
      c.fillStyle = fl === dir ? (w.color || "#ff5a14") : "#3a3d44"; if (fl === dir) { c.shadowColor = w.color || "#ff5a14"; c.shadowBlur = 20; } c.fill(); c.restore(); };
    arrow("UP", cx, w.y + 50, 0); arrow("DOWN", cx, w.y + w.h - 50, Math.PI); arrow("LEFT", w.x + 50, cy, -Math.PI / 2); arrow("RIGHT", w.x + w.w - 50, cy, Math.PI / 2);
    const tapOn = fl === "TAP";
    c.beginPath(); c.arc(cx, cy, 62, 0, Math.PI * 2); c.fillStyle = tapOn ? (w.color || "#ff5a14") : "#16181c"; c.fill(); c.lineWidth = 3; c.strokeStyle = "#3a3d44"; c.stroke();
    txt(c, w.tapLabel || "OK", cx, cy, w.font || "Rajdhani", 40, tapOn ? "#000" : "#c9ccd2", "center", true);
    if (w.text) txt(c, w.text, w.x + 26, w.y + 30, w.font || "Rajdhani", 22, "#6b6f78", "left", true);
    c.restore();
  };

  /* ---------------- joystick : glisser le pouce = touches de direction maintenues (8 directions) ---------------- */
  R.stick = (c, w, d, t) => {
    const cx = w.x + w.w / 2, cy = w.y + w.h / 2, R0 = Math.min(w.w, w.h) / 2 - 6, kr = R0 * 0.38;
    const g0 = c.createRadialGradient(cx, cy, R0 * 0.2, cx, cy, R0); g0.addColorStop(0, "#15171b"); g0.addColorStop(1, "#08090b");
    c.beginPath(); c.arc(cx, cy, R0, 0, Math.PI * 2); c.fillStyle = g0; c.fill(); c.lineWidth = 4; c.strokeStyle = "#2c2f35"; c.stroke();
    c.beginPath(); c.arc(cx, cy, R0 * 0.62, 0, Math.PI * 2); c.lineWidth = 2; c.strokeStyle = "rgba(255,255,255,.05)"; c.stroke();
    const on = w._dirs || {}, col = w.color || "#ff5a14";
    [["UP", 0, -1], ["DOWN", 0, 1], ["LEFT", -1, 0], ["RIGHT", 1, 0]].forEach(([k, dx, dy]) => {
      const x = cx + dx * R0 * 0.83, y = cy + dy * R0 * 0.83, a = Math.atan2(dy, dx);
      c.save(); c.translate(x, y); c.rotate(a + Math.PI / 2); c.beginPath(); c.moveTo(0, -16); c.lineTo(14, 8); c.lineTo(-14, 8); c.closePath();
      c.fillStyle = on[k] ? col : "#3a3d44"; if (on[k]) { c.shadowColor = col; c.shadowBlur = 16; } c.fill(); c.restore();
      if (w.labels && w.labels[k]) txt(c, w.labels[k], cx + dx * R0 * 0.62, cy + dy * R0 * 0.62, w.font || "Rajdhani", 24, on[k] ? col : "#6b6f78", "center", true);
    });
    const kx = cx + (w._kx || 0) * R0 * 0.62, ky = cy + (w._ky || 0) * R0 * 0.62;
    c.save(); c.shadowColor = "rgba(0,0,0,.8)"; c.shadowBlur = 18; c.shadowOffsetY = 6;
    const g = c.createRadialGradient(kx - kr * 0.3, ky - kr * 0.35, kr * 0.1, kx, ky, kr);
    g.addColorStop(0, "#6a6d74"); g.addColorStop(0.6, "#2a2c31"); g.addColorStop(1, "#101113");
    c.beginPath(); c.arc(kx, ky, kr, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.restore();
    c.beginPath(); c.arc(kx, ky, kr * 0.72, 0, Math.PI * 2); c.lineWidth = 2; c.strokeStyle = "rgba(255,255,255,.08)"; c.stroke();
    if (w.text) txt(c, w.text, cx, w.y - 14, w.font || "Rajdhani", 26, "#e6e6e6", "center", true);
  };

  /* ---------------- pommeau de boite (N / R bien reperables) ---------------- */
  function drawShift(c, w, d, pressed) {
    const cap = w.sub ? Math.min(28, w.h * 0.13) : 0, size = Math.min(w.w, w.h - cap * 1.5), cx = w.x + w.w / 2, cy = w.y + size / 2, r = size / 2 - 2;
    chromeRing(c, cx, cy, r);
    const k = pressed ? 0.8 : 0.84, g = c.createRadialGradient(cx - r * 0.3, cy - r * 0.35, r * 0.05, cx, cy, r * k);
    g.addColorStop(0, pressed ? "#3a3a3a" : "#4b4d52"); g.addColorStop(0.65, "#18191b"); g.addColorStop(1, "#050505");
    c.beginPath(); c.arc(cx, cy, r * k, 0, Math.PI * 2); c.fillStyle = g; c.fill();
    const col = w.color || "#fff";
    c.save(); c.shadowColor = col; c.shadowBlur = pressed ? 22 : 8;
    txt(c, w.text || "N", cx, cy + r * 0.04, w.font || "Rajdhani", r * 0.95, col, "center", true); c.restore();
    if (w.sub) txt(c, w.sub, cx, w.y + w.h - cap * 0.55, w.font || "Rajdhani", cap, w.labelColor || "#e6e6e6", "center", true);
  }

  RSIMC.pressActions = (w, phase, d) => {
    if (phase === "down") w._coverSkip = !!(RSIMC.coverOpening && RSIMC.coverOpening(w));     // d306 : ouverture du capot = pas de touche
    if (w._coverSkip) { if (phase !== "down") w._coverSkip = false; return []; }
    const out = pressActions0(w, phase, d);
    if (phase === "down" && Array.isArray(w.also)) out.push(...w.also);     // actions en plus (ex : etat du clignotant tenu par RSIM)
    if (phase === "down" && w.step && w.step.var) {             // + / - d'un compteur (tenu par le PC)
      const s = w.step, st = s.start ?? 1, lo = s.min ?? -1e9, hi = s.max ?? 1e9, dd = +s.d || 0;
      let nv = RSIMC.ctr.get(s.var, st) + dd;                   /* d311 : « boucle » : apres le max on revient au min (ex ACR : 1, 2, 3, 1) */
      if (s.wrap) nv = nv > hi ? lo : nv < lo ? hi : nv; else nv = Math.max(lo, Math.min(hi, nv));
      RSIMC.ctr.set(s.var, nv);
      out.push("ctr:" + s.var + ":" + (dd >= 0 ? "+" : "") + dd + ":" + lo + ":" + hi + ":" + st + (s.wrap ? ":wrap" : ""));
    }
    return out;
  };
  const pressActions0 = (w, phase, d) => {
    if (w.type === "knob") {                                    // molette : position suivante + touche du jeu
      if (phase !== "down") return [];
      const n = (w.positions || ["0", "1", "2", "3"]).length, k = w.var || w.id;
      RSIMC.ctr.set(k, (RSIMC.ctr.get(k, 0) + 1) % n); w._pressed = performance.now() / 1000;
      return (combo(w) ? ["key:" + combo(w)] : []).concat(["ctr:" + k + ":cycle:" + n]);   // Ctrl/Maj/Alt + touche comme les boutons
    }
    if (w.type === "laptimer") {                                // chrono boitier : ▲ ▼ = ecran precedent / suivant (seul le boitier bouge, pas les pages du dash)
      if (phase !== "down" || !w._tapL) return [];                //   ■ = sur le classement : ▲ ▼ montent / descendent dans la liste ; ailleurs : 1er ecran
      const [lx, ly] = w._tapL, z = (w._zones || []).find(q => lx >= q.x && lx <= q.x + q.w && ly >= q.y && ly <= q.y + q.h);
      if (!z) return [];
      const k = w.var || w.id || "lt", n = Math.max(1, Math.min(10, String(w.screens || "speed,cur,delta,laps,race,fuel,gaps,board,track,tyres").split(/[\s,;]+/).filter(Boolean).length)), cur = RSIMC.ctr.get(k, 0);
      w._hit = z.b; w._hitAt = performance.now() / 1000;
      if (z.b === "ok") { if (w._kind === "board") w._nav = !w._nav; else { w._nav = false; RSIMC.ctr.set(k, 0); } }
      else if (w._nav && w._kind === "board") w._off = Math.max(0, (w._off || 0) + (z.b === "down" ? 1 : -1));
      else { w._nav = false; RSIMC.ctr.set(k, (((cur + (z.b === "down" ? 1 : -1)) % n) + n) % n); }
      const ky = combo(w, z.b === "up" ? "Up" : z.b === "down" ? "Down" : "");
      return ky ? ["key:" + ky] : [];
    }
    if (w.type === "dial") {                                    // molette cran par cran : toucher a droite = +1, a gauche = -1
      if (phase !== "down") return [];
      const lo = +w.min || 0, hi = w.max === undefined || w.max === "" ? 12 : +w.max, k = w.var || w.id, up = (w._tapSide || 1) > 0;
      const gv = val(d || {}, w.field || "tc"), cur = !isNil(gv) && !(w._setAt && performance.now() - w._setAt < 1500) ? +gv : RSIMC.ctr.get(k, lo);
      let nv = cur + (up ? 1 : -1); nv = w.wrap ? (nv > hi ? lo : nv < lo ? hi : nv) : Math.max(lo, Math.min(hi, nv));   /* d312 : boucle (ACR 1-2-3-1) */
      RSIMC.ctr.set(k, nv); w._setAt = performance.now(); w._flash = { t: performance.now(), up };
      const ky = up ? (combo(w, "Plus") || combo(w)) : combo(w, "Minus");
      const out = ky ? ["key:" + ky] : [];
      if (/^(abs|tc|sct|map)$/.test(w.var || "")) out.push("ctr:" + w.var + ":set:" + nv);   // les cases ABS / TC du dash suivent
      return out;
    }
    const act = w.act || (w.action ? (w.action.startsWith("key:") ? "key" : w.action) : "key");
    if (!w.act && w.action && w.action.startsWith("key:") && !w.key) w.key = w.action.slice(4);
    if (w.type === "switch") {
      if (phase !== "down") return [];
      const cur = switchState(w, d), next = !cur;
      if (!w.stateField) w._on = next;
      if (act !== "key") return [act];
      const k = (!next && w.altOff && combo(w, "Off")) ? combo(w, "Off") : combo(w);
      return k ? ["key:" + k] : [];
    }
    if (act !== "key") return phase === "down" ? [act] : [];
    const k = combo(w); if (!k) return [];
    const when = w.when || "press";
    if (when === "hold") return [(phase === "down" ? "keydown:" : "keyup:") + k];
    if (when === "timed") return phase === "down" ? ["keyhold:" + k + ":" + Math.max(1, Math.min(10, +w.holdSec || 2))] : [];   // 1 appui = touche maintenue X s (tenu par le PC)
    if (when === "release") return phase === "up" ? ["key:" + k] : [];
    return phase === "down" ? ["key:" + k] : [];
  };
  RSIMC.switchState = switchState;
})();

;

/* ======================= dash169.js ======================= */
/* RSIM - dashboards 16:9 (toile logique 1600 x 900).
   Dispositions inspirees des vrais ecrans de course (afficheurs GT3 d'origine, loggers, volants
   de proto, ecrans larges, rallye), sans logos. Utilise les aides de dash.js
   (rr, text, FONTS, ledColors, fmtTime, gearTxt, num, clamp, rpmFrac, seg7, segNum). */
"use strict";
(function () {
  const W = 1600, H = 900;
  const F = FONTS;
  const has = v => v !== null && v !== undefined && !isNaN(v);
  const dCol = (d, good = "#21e05d", bad = "#ff3b30") => !has(d.delta) ? "#ffffff" : d.delta <= 0 ? good : bad;
  const dTxt = d => has(d.delta) ? (d.delta > 0 ? "+" : d.delta < 0 ? "-" : "") + Math.abs(d.delta).toFixed(2) : "--.--";
  const fuelLow = d => has(d.fuelLaps) && d.fuelLaps < 2;
  const blink = (t, hz = 4) => Math.floor(t * hz) % 2 === 0;

  function cell(c, x, y, w, h, o = {}) {
    if (o.bg) { rr(c, x, y, w, h, o.r ?? 0); c.fillStyle = o.bg; c.fill(); }
    if (o.border) { rr(c, x, y, w, h, o.r ?? 0); c.lineWidth = o.bw || 2; c.strokeStyle = o.border; c.stroke(); }
    if (o.head) { c.save(); rr(c, x, y, w, h, o.r ?? 0); c.clip(); c.fillStyle = o.head; c.fillRect(x, y, w, o.hh || 34); c.restore(); }
    if (o.label) text(c, o.label, o.lc === "c" ? x + w / 2 : x + 14, y + (o.hh || 34) / 2 + 1, o.ls || 22, o.lcol || "#9aa3ad", o.font || F.sans, o.lc === "c" ? "center" : "left", "700");
    if (o.value !== undefined) {
      const top = o.label ? (o.hh || 34) : 0;
      text(c, o.value, o.va === "l" ? x + 16 : o.va === "r" ? x + w - 16 : x + w / 2, y + top + (h - top) / 2 + 3, o.vs || 54, o.vcol || "#fff", o.vf || F.cond, o.va === "l" ? "left" : o.va === "r" ? "right" : "center", o.vw || "700");
    }
  }
  function ledRow(c, d, x, y, w, n, t, o = {}) {
    const cols = ledColors(d, n, o.mode || "lr", t), gap = w / n, r = o.r || Math.min(gap * 0.34, 22);
    for (let i = 0; i < n; i++) {
      const cx = x + gap * i + gap / 2, col = cols[i];
      c.beginPath(); c.arc(cx, y, r + 3, 0, Math.PI * 2); c.fillStyle = "#0a0a0a"; c.fill();
      const base = col || o.off || "#202326";
      const g = c.createRadialGradient(cx - r * 0.3, y - r * 0.35, 1, cx, y, r);
      g.addColorStop(0, col ? "#ffffff" : "#454a50"); g.addColorStop(0.35, base); g.addColorStop(1, col ? base : "#121416");
      if (col) { c.shadowColor = col; c.shadowBlur = 22; }
      c.beginPath(); c.arc(cx, y, r, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.shadowBlur = 0;
    }
  }
  function ledBars(c, d, x, y, w, h, n, t, o = {}) {
    const cols = ledColors(d, n, o.mode || "lr", t), gap = w / n;
    for (let i = 0; i < n; i++) {
      const col = cols[i]; c.fillStyle = col || "#1b1d20";
      if (col) { c.shadowColor = col; c.shadowBlur = 16; }
      rr(c, x + gap * i + 4, y, gap - 8, h, 4); c.fill(); c.shadowBlur = 0;
    }
  }
  function alarm(c, x, y, r, on, col, lbl) {
    c.beginPath(); c.arc(x, y, r + 3, 0, Math.PI * 2); c.fillStyle = "#050505"; c.fill();
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = on ? col : "#1d2024";
    if (on) { c.shadowColor = col; c.shadowBlur = 20; } c.fill(); c.shadowBlur = 0;
    if (lbl) text(c, lbl, x, y + 1, r * 0.7, on ? "#000" : "#4a5056", F.sans, "center", "800");
  }
  function tyres4(c, x, y, w, h, d, o = {}) {
    const g = 8, cw = (w - g) / 2, ch = (h - g) / 2;
    for (let i = 0; i < 4; i++) {
      const tx = x + (i % 2) * (cw + g), ty = y + Math.floor(i / 2) * (ch + g), tt = d.tyreT ? d.tyreT[i] : null, tp = d.tyreP ? d.tyreP[i] : null;
      rr(c, tx, ty, cw, ch, o.r ?? 6); c.fillStyle = tempCol(tt, 65, 95, 105); c.fill();
      text(c, has(tt) ? Math.round(tt) + "°" : "--", tx + cw / 2, ty + ch * (o.press ? 0.36 : 0.52), Math.min(ch * 0.5, 40), "#000", F.cond, "center", "800");
      if (o.press) text(c, has(tp) ? tp.toFixed(tp > 5 ? 1 : 2) : "-.--", tx + cw / 2, ty + ch * 0.74, Math.min(ch * 0.3, 24), "#000", F.mono, "center", "700");
    }
  }
  function deltaBar(c, x, y, w, h, d, o = {}) {
    rr(c, x, y, w, h, h / 2); c.fillStyle = o.bg || "#15181c"; c.fill();
    if (!has(d.delta)) return;
    const v = clamp(d.delta, -1, 1), mid = x + w / 2, bw = (w / 2 - 4) * Math.abs(v);
    c.fillStyle = dCol(d); rr(c, v < 0 ? mid - bw : mid, y + 3, bw, h - 6, (h - 6) / 2); c.fill();
    c.fillStyle = "#fff"; c.fillRect(mid - 1.5, y - 4, 3, h + 8);
  }
  function rpmArc(c, d, cx, cy, r, th, a0, a1, segs, o = {}) {
    const max = d.maxRpm > 500 ? d.maxRpm : 8000, f = clamp(d.rpm / max, 0, 1);
    for (let i = 0; i < segs; i++) {
      const p = i / segs, a = a0 + (a1 - a0) * p, b = a0 + (a1 - a0) * (i + 0.78) / segs, on = (i + 0.5) / segs <= f;
      c.beginPath(); c.arc(cx, cy, r, a, b); c.arc(cx, cy, r - th, b, a, true); c.closePath();
      c.fillStyle = on ? (p > 0.9 ? (o.c3 || "#ff2a1a") : p > 0.72 ? (o.c2 || "#ffd000") : (o.c1 || "#ffffff")) : (o.off || "#24272c");
      if (on && o.glow) { c.shadowColor = c.fillStyle; c.shadowBlur = o.glow; } c.fill(); c.shadowBlur = 0;
    }
    if (o.scale) for (let k = 0; k <= Math.floor(max / 1000); k++) {
      const a = a0 + (a1 - a0) * (k * 1000 / max);
      text(c, String(k), cx + Math.cos(a) * (r - th - 34), cy + Math.sin(a) * (r - th - 34), o.ss || 30, o.sc || "#c8ced4", F.cond, "center", "700");
    }
  }

  /* ===================== 1. GT3 OEM (afficheur d'origine GT3) ===================== */
  function gt3oem(c, d, th, t) {
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    ledRow(c, d, 330, 40, 940, 10, t);
    // LEDs laterales : alarmes a gauche, regime a droite
    const al = [[d.tcActive, "#ff8c00"], [d.absActive, "#ffd400"], [d.limiter, "#2f7bff"], [fuelLow(d), "#ff2a1a"], [d.water > 105, "#ff2a1a"]];
    al.forEach(([on, col], i) => alarm(c, 34, 220 + i * 120, 18, !!on, col));
    const sc = ledColors(d, 5, "lr", t);
    for (let i = 0; i < 5; i++) alarm(c, W - 34, 700 - i * 120, 18, !!sc[i], sc[i] || "#000");
    const B = "#4a4f55", L = th.label || "#9aa3ad";
    cell(c, 80, 90, 420, 150, { border: B, label: "SPEED", lcol: L, value: num(d.speed, 0), vs: 96 });
    cell(c, 80, 255, 420, 300, { border: B, label: "DELTA", lcol: L });
    text(c, dTxt(d), 290, 400, 110, dCol(d), F.cond, "center", "800");
    deltaBar(c, 110, 490, 360, 26, d);
    cell(c, 560, 90, 480, 465, { border: B });
    text(c, gearTxt(d.gear), 800, 315, 400, d.limiter ? (blink(t) ? "#2f7bff" : "#fff") : (th.gear || "#fff"), F.cond, "center", "800");
    cell(c, 1100, 90, 420, 150, { border: B, label: "LAP / POS", lcol: L, value: (d.lap || 0) + "  P" + (d.pos || "-"), vs: 72 });
    const g4 = [["TC", d.tc, d.tcActive, "#1a3fd0"], ["ABS", d.abs, d.absActive, "#d09000"], ["MAP", d.map, false], ["BB", has(d.bb) ? d.bb.toFixed(1) : "--", false]];
    g4.forEach(([l, v, act, ac], i) => {
      const x = 1100 + (i % 2) * 215, y = 255 + Math.floor(i / 2) * 152;
      cell(c, x, y, 205, 142, { border: B, bg: act ? ac : null, label: l, lcol: act ? "#fff" : L, value: num(v, 0) === "--" && l !== "BB" ? "--" : (l === "BB" ? v : num(v)), vs: 72 });
    });
    [["CURRENT", fmtTime(d.cur), "#fff"], ["LAST", fmtTime(d.last), "#fff"], ["BEST", fmtTime(d.best), "#c86bff"]].forEach(([l, v, col], i) =>
      cell(c, 80 + i * 485, 575, 470, 135, { border: B, label: l, lcol: L, value: v, vs: 68, vcol: col, vf: F.cond }));
    cell(c, 80, 730, 250, 140, { border: B, label: "FUEL L", lcol: L, value: num(d.fuel, 1), vs: 62 });
    cell(c, 345, 730, 250, 140, { border: B, bg: fuelLow(d) && blink(t) ? "#7a0d08" : null, label: "LAPS", lcol: L, value: num(d.fuelLaps, 1), vs: 62 });
    cell(c, 610, 730, 250, 140, { border: B, label: "L / LAP", lcol: L, value: d.fuelPerLap ? d.fuelPerLap.toFixed(2) : "-.--", vs: 62 });
    cell(c, 875, 730, 250, 140, { border: B, label: "WATER", lcol: L, value: num(d.water, 0) + "°", vs: 62, vcol: d.water > 105 ? "#ff3b30" : "#fff" });
    cell(c, 1140, 730, 380, 140, { border: B });
    tyres4(c, 1150, 740, 360, 120, d);
  }

  /* ===================== 2. Logger arc (style dash logger compact) ===================== */
  function loggerArc(c, d, th, t) {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "#22252b"); g.addColorStop(1, "#111316");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    ledRow(c, d, 400, 38, 800, 10, t, { r: 20 });
    rpmArc(c, d, 800, 640, 560, 70, Math.PI * 1.12, Math.PI * 1.88, 48, { scale: true, c1: th.accent || "#3fa9ff", glow: 10, ss: 34 });
    text(c, gearTxt(d.gear), 800, 470, 330, "#fff", F.cond, "center", "800");
    text(c, num(d.speed, 0), 800, 650, 70, "#fff", F.cond, "center", "700");
    text(c, "km/h", 800, 700, 26, "#9aa3ad", F.sans, "center", "600");
    const lb = th.label || "#ffd400";
    [[d.water > 105, "#ff3b30", "H₂O"], [d.absActive, "#ffd400", "ABS"], [d.tcActive, "#ff8c00", "TC"], [d.limiter, "#2f7bff", "PIT"]].forEach(([on, col, l], i) =>
      alarm(c, 60, 240 + i * 110, 34, !!on, col, l));
    [[fuelLow(d), "#ff3b30", "FUEL"], [d.lights, "#21e05d", "LGT"], [has(d.delta) && d.delta < 0, "#21e05d", "Δ-"], [has(d.delta) && d.delta > 0, "#ff3b30", "Δ+"]].forEach(([on, col, l], i) =>
      alarm(c, W - 60, 240 + i * 110, 34, !!on, col, l));
    const bx = [["LAP TIME", fmtTime(d.cur)], ["BEST", fmtTime(d.best)], ["FUEL", num(d.fuel, 1) + " L"], ["WATER", num(d.water, 0) + "°C"]];
    bx.forEach(([l, v], i) => cell(c, 70 + i * 370, 740, 350, 135, { bg: "#0b0c0e", border: "#e8e8e8", bw: 3, r: 14, label: l, lcol: lb, lc: "c", ls: 24, value: v, vs: 60 }));
  }

  /* ===================== 3. Volant proto (ecran de volant) ===================== */
  function protoWheel(c, d, th, t) {
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    ledBars(c, d, 250, 18, 1100, 46, 10, t);
    [[d.tcActive, "#ff8c00"], [d.absActive, "#ffd400"], [d.limiter, "#2f7bff"]].forEach(([on, col], i) => alarm(c, 50, 120 + i * 90, 24, !!on, col));
    [[fuelLow(d), "#ff2a1a"], [d.water > 105, "#ff2a1a"], [has(d.delta) && d.delta < 0, "#21e05d"]].forEach(([on, col], i) => alarm(c, W - 50, 120 + i * 90, 24, !!on, col));
    text(c, Math.round(d.rpm), 800, 120, 64, rpmFrac(d) > 0.95 ? "#ff2a1a" : "#c8ced4", F.cond, "center", "700");
    text(c, gearTxt(d.gear), 800, 430, 420, "#fff", F.cond, "center", "800");
    // colonne gauche
    rr(c, 110, 90, 470, 230, 12); c.fillStyle = has(d.delta) ? (d.delta <= 0 ? "#0d7a2c" : "#9a120a") : "#1a1d21"; c.fill();
    text(c, "DELTA", 345, 128, 28, "#ffffffcc", F.sans, "center", "800");
    text(c, dTxt(d), 345, 235, 130, "#fff", F.cond, "center", "800");
    cell(c, 110, 340, 470, 160, { bg: "#141619", r: 12, label: "LAP", lcol: "#9aa3ad", value: fmtTime(d.cur), vs: 76 });
    cell(c, 110, 520, 470, 160, { bg: "#141619", r: 12, label: "LAST", lcol: "#9aa3ad", value: fmtTime(d.last), vs: 76 });
    cell(c, 1020, 90, 470, 230, { bg: "#141619", r: 12, label: "SPEED", lcol: "#9aa3ad", value: num(d.speed, 0), vs: 140 });
    cell(c, 1020, 340, 470, 160, { bg: "#141619", r: 12, label: "FUEL L / LAPS", lcol: "#9aa3ad", value: num(d.fuel, 1) + " / " + num(d.fuelLaps, 1), vs: 66, vcol: fuelLow(d) ? "#ff3b30" : "#fff" });
    cell(c, 1020, 520, 470, 160, { bg: "#141619", r: 12, label: "BEST", lcol: "#9aa3ad", value: fmtTime(d.best), vs: 76, vcol: "#c86bff" });
    // tuiles de couleur en bas (reglages)
    const tiles = [["TC", num(d.tc), "#1f4fff", "#fff", d.tcActive], ["BB", has(d.bb) ? d.bb.toFixed(1) : "--", "#8a2be2", "#fff"], ["MAP", num(d.map), "#ff7a00", "#000"], ["ABS", num(d.abs), "#ffd400", "#000", d.absActive]];
    tiles.forEach(([l, v, bg, fg, act], i) => {
      const x = 110 + i * 350;
      const flash = act && blink(t, 8), tf = flash ? "#000" : fg;
      rr(c, x, 715, 330, 160, 14); c.fillStyle = flash ? "#ffffff" : bg; c.fill();
      text(c, l, x + 165, 752, 30, tf, F.sans, "center", "800");
      text(c, v, x + 165, 825, 84, tf, F.cond, "center", "800");
    });
  }

  /* ===================== 4. Ecran large (tableaux de voies) ===================== */
  function wideLogger(c, d, th, t) {
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    const max = d.maxRpm > 500 ? d.maxRpm : 8000, f = clamp(d.rpm / max, 0, 1), n = 60;
    for (let i = 0; i < n; i++) {
      const p = i / n, on = (i + 0.5) / n <= f, x = 60 + i * (1480 / n), hh = 40 + p * 70;
      c.fillStyle = on ? (p > 0.9 ? "#ff2a1a" : p > 0.75 ? "#ffd000" : "#21e05d") : "#16181b";
      if (p > 0.9 && on && blink(t, 10) && f > 0.97) c.fillStyle = "#2f7bff";
      c.fillRect(x, 150 - hh, 1480 / n - 6, hh);
    }
    for (let k = 0; k <= Math.floor(max / 1000); k++) text(c, String(k), 60 + (k * 1000 / max) * 1480, 178, 26, "#8b939c", F.mono, "center", "700");
    const am = th.accent || "#ffb000";
    const rows = [["WATER", num(d.water, 0) + " °C", d.water > 105], ["OIL", num(d.oil, 0) + " °C"], ["FUEL", num(d.fuel, 1) + " L", fuelLow(d)], ["FUEL/LAP", d.fuelPerLap ? d.fuelPerLap.toFixed(2) : "-.--"],
      ["BRAKE BAL", has(d.bb) ? d.bb.toFixed(1) + " %" : "--"], ["TC / ABS", num(d.tc) + " / " + num(d.abs)]];
    rows.forEach(([l, v, warn], i) => {
      const y = 215 + i * 92;
      c.fillStyle = warn && blink(t) ? "#5a0a06" : (i % 2 ? "#0b0c0e" : "#111316"); c.fillRect(60, y, 500, 86);
      text(c, l, 80, y + 44, 28, am, F.mono, "left", "700"); text(c, v, 540, y + 44, 48, "#fff", F.mono, "right", "700");
    });
    cell(c, 610, 215, 380, 455, { border: "#3a3f45", bw: 3 });
    text(c, gearTxt(d.gear), 800, 420, 360, "#fff", F.cond, "center", "800");
    text(c, num(d.speed, 0) + " km/h", 800, 625, 52, "#c8ced4", F.cond, "center", "700");
    const tr = [["LAP", String(d.lap || 0)], ["CURRENT", fmtTime(d.cur)], ["LAST", fmtTime(d.last)], ["BEST", fmtTime(d.best)], ["DELTA", dTxt(d)], ["POSITION", "P" + (d.pos || "-")]];
    tr.forEach(([l, v], i) => {
      const y = 215 + i * 92;
      c.fillStyle = i % 2 ? "#0b0c0e" : "#111316"; c.fillRect(1040, y, 500, 86);
      text(c, l, 1060, y + 44, 28, am, F.mono, "left", "700");
      text(c, v, 1520, y + 44, 48, l === "DELTA" ? dCol(d) : l === "BEST" ? "#c86bff" : "#fff", F.mono, "right", "700");
    });
    // barre d'etat
    const st = d.limiter ? ["PIT LIMITER", "#2f7bff"] : fuelLow(d) ? ["LOW FUEL", "#ff2a1a"] : d.water > 105 ? ["WATER TEMP", "#ff2a1a"] : null;
    if (st) { c.fillStyle = blink(t, 3) ? st[1] : "#000"; c.fillRect(610, 700, 380, 70); text(c, st[0], 800, 736, 40, "#fff", F.sans, "center", "800"); }
    tyres4(c, 60, 785, 500, 100, d, { press: true });
    deltaBar(c, 1040, 800, 500, 34, d);
  }

  /* ===================== 5. Rallye moderne (Rally1/Rally2) ===================== */
  function rallyModern(c, d, th, t) {
    const g = c.createRadialGradient(800, 450, 100, 800, 450, 900); g.addColorStop(0, "#14161a"); g.addColorStop(1, "#020203");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    const max = d.maxRpm > 500 ? d.maxRpm : 8000, f = clamp(d.rpm / max, 0, 1), n = 40, acc = th.accent || "#ff7a00";
    for (let i = 0; i < n; i++) {
      const p = i / n, on = (i + 0.5) / n <= f, x = 70 + i * 36.5;
      c.beginPath(); c.moveTo(x + 14, 40); c.lineTo(x + 34, 40); c.lineTo(x + 20, 150); c.lineTo(x, 150); c.closePath();
      c.fillStyle = on ? (p > 0.88 ? "#ff1a0d" : p > 0.7 ? acc : "#f2f2f2") : "#1c1e22";
      if (on && f > 0.97 && blink(t, 10)) c.fillStyle = "#2f7bff";
      c.fill();
    }
    text(c, "STAGE", 800, 178, 22, "#8b939c", F.sans, "center", "800");
    text(c, fmtTime(d.cur), 800, 238, 70, "#fff", F.mono, "center", "700");
    text(c, gearTxt(d.gear), 800, 520, 420, acc, F.cond, "center", "800");
    text(c, num(d.speed, 0), 330, 470, 190, "#fff", F.cond, "center", "800");
    text(c, "KM/H", 330, 580, 30, "#8b939c", F.sans, "center", "800");
    const rv = [["WATER", num(d.water, 0) + "°", d.water > 105], ["OIL", num(d.oil, 0) + "°"], ["BOOST", has(d.turbo) ? d.turbo.toFixed(2) : "--"]];
    rv.forEach(([l, v, w], i) => { text(c, l, 1160, 340 + i * 105, 26, "#8b939c", F.sans, "left", "800");
      text(c, v, 1480, 340 + i * 105, 64, w && blink(t) ? "#ff3b30" : "#fff", F.cond, "right", "800"); });
    // pedales (bord gauche/droit)
    const pb = (x, v, col) => { rr(c, x, 260, 34, 520, 8); c.fillStyle = "#1a1c20"; c.fill(); const h = 520 * clamp(v || 0, 0, 1); rr(c, x, 780 - h, 34, h, 8); c.fillStyle = col; c.fill(); };
    pb(40, d.brake, "#ff3b30"); pb(W - 74, d.throttle, "#21e05d");
    tyres4(c, 140, 700, 380, 170, d);
    cell(c, 560, 720, 480, 150, { bg: "#0d0f12", r: 12, label: "LAST STAGE", lcol: "#8b939c", value: fmtTime(d.last), vs: 66 });
    cell(c, 1080, 720, 380, 150, { bg: d.limiter ? "#2f7bff" : "#0d0f12", r: 12, label: d.limiter ? "LIMITER" : "FUEL L", lcol: "#cfd5da", value: d.limiter ? "PIT" : num(d.fuel, 1), vs: 66 });
  }

  /* ===================== 6. Monoplace (volant formule) ===================== */
  function formula(c, d, th, t) {
    c.fillStyle = "#050505"; c.fillRect(0, 0, W, H);
    rr(c, 20, 90, W - 40, H - 110, 40); c.fillStyle = "#000"; c.fill(); c.lineWidth = 6; c.strokeStyle = "#1d1f23"; c.stroke();
    // 15 LEDs : 5 vertes, 5 rouges, 5 bleues
    const max = d.maxRpm > 500 ? d.maxRpm : 8000, f = clamp(d.rpm / max, 0, 1), lit = Math.round(clamp((f - 0.75) / 0.22, 0, 1) * 15);
    const all = f > 0.975;
    for (let i = 0; i < 15; i++) {
      const col = i < 5 ? "#21e05d" : i < 10 ? "#ff2a1a" : "#2f7bff", on = all ? blink(t, 10) : i < lit, x = 240 + i * 80;
      c.beginPath(); c.arc(x, 48, 24, 0, Math.PI * 2); c.fillStyle = on ? (all ? "#2f7bff" : col) : "#191b1e";
      if (on) { c.shadowColor = c.fillStyle; c.shadowBlur = 20; } c.fill(); c.shadowBlur = 0;
    }
    rr(c, 600, 130, 400, 440, 20); c.lineWidth = 5; c.strokeStyle = "#e8e8e8"; c.stroke();
    text(c, gearTxt(d.gear), 800, 365, 400, "#fff", F.cond, "center", "800");
    const card = (x, y, l, v, col) => { rr(c, x, y, 470, 205, 18); c.fillStyle = "#121417"; c.fill();
      text(c, l, x + 24, y + 36, 28, "#8b939c", F.sans, "left", "800"); text(c, v, x + 446, y + 130, 96, col || "#fff", F.cond, "right", "800"); };
    card(90, 130, "DELTA", dTxt(d), dCol(d)); card(90, 365, "LAP", fmtTime(d.cur));
    card(1040, 130, "SPEED", num(d.speed, 0)); card(1040, 365, "POS / LAP", "P" + (d.pos || "-") + " · " + (d.lap || 0));
    const tiles = [["MAP", num(d.map), "#ff7a00"], ["BB", has(d.bb) ? d.bb.toFixed(1) : "--", "#21c55d"], ["TC", num(d.tc), "#1f4fff"], ["FUEL", num(d.fuel, 1), "#ffd400"], ["LAST", fmtTime(d.last), "#9a9a9a"]];
    tiles.forEach(([l, v, col], i) => { const x = 90 + i * 270, w = i === 4 ? 340 : 250;
      rr(c, x, 610, w, 230, 18); c.fillStyle = col; c.fill(); text(c, l, x + w / 2, 650, 30, "#000", F.sans, "center", "800");
      text(c, v, x + w / 2, 750, i === 4 ? 70 : 96, "#000", F.cond, "center", "800"); });
  }

  /* ===================== 7. Endurance nuit (faible luminosite) ===================== */
  function enduranceNight(c, d, th, t) {
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    const A = th.accent || "#ff5a1f", dim = "#6e2a14", lab = "#8a4a32";
    c.globalAlpha = 0.85;
    ledBars(c, d, 300, 24, 1000, 28, 12, t, { mode: "center" });
    c.globalAlpha = 1;
    text(c, "DELTA", 800, 105, 26, lab, F.sans, "center", "800");
    text(c, dTxt(d), 800, 195, 130, has(d.delta) ? (d.delta <= 0 ? "#3fbf5a" : "#d8402a") : A, F.cond, "center", "800");
    text(c, gearTxt(d.gear), 800, 520, 330, A, F.cond, "center", "800");
    text(c, num(d.speed, 0), 800, 700, 60, dim === "" ? A : "#c0583a", F.cond, "center", "700");
    const col = (x, items) => items.forEach(([l, v, w], i) => { text(c, l, x, 300 + i * 150, 26, lab, F.sans, "left", "800");
      text(c, v, x, 365 + i * 150, 76, w && blink(t, 2) ? "#ff2a1a" : A, F.cond, "left", "800"); });
    col(90, [["FUEL L", num(d.fuel, 1)], ["LAPS LEFT", num(d.fuelLaps, 1), fuelLow(d)], ["L / LAP", d.fuelPerLap ? d.fuelPerLap.toFixed(2) : "-.--"]]);
    col(1130, [["LAST", fmtTime(d.last)], ["BEST", fmtTime(d.best)], ["SESSION", fmtClock(d.sessionLeft)]]);
    c.globalAlpha = 0.9; tyres4(c, 90, 760, 300, 120, d); c.globalAlpha = 1;
    [["TC", num(d.tc)], ["ABS", num(d.abs)], ["BB", has(d.bb) ? d.bb.toFixed(1) : "--"], ["MAP", num(d.map)]].forEach(([l, v], i) => {
      const x = 470 + i * 270; rr(c, x, 770, 250, 110, 10); c.lineWidth = 2; c.strokeStyle = dim; c.stroke();
      text(c, l, x + 20, 800, 24, lab, F.sans, "left", "800"); text(c, v, x + 230, 840, 56, A, F.cond, "right", "800"); });
    if (d.limiter) { text(c, "PIT LIMITER", 800, 760, 34, blink(t) ? "#3a7bff" : "#000", F.sans, "center", "800"); }
  }

  /* ===================== 8. Combine numerique (voiture de route) ===================== */
  function roadCluster(c, d, th, t) {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "#0a1424"); g.addColorStop(1, "#02050a");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    const acc = th.accent || "#35c8ff";
    const dial = (cx, val, max, step, lbl, red, div) => {
      const r = 285, a0 = Math.PI * 0.75, a1 = Math.PI * 2.25, f = clamp((val || 0) / max, 0, 1);
      c.beginPath(); c.arc(cx, 470, r, a0, a1); c.lineWidth = 16; c.strokeStyle = "#16233a"; c.stroke();
      if (red) { c.beginPath(); c.arc(cx, 470, r, a0 + (a1 - a0) * red / max, a1); c.strokeStyle = "#6a1010"; c.stroke(); }
      const gg = c.createLinearGradient(cx - r, 0, cx + r, 0); gg.addColorStop(0, acc); gg.addColorStop(1, f > 0.9 && red ? "#ff3b30" : "#9ff0ff");
      c.beginPath(); c.arc(cx, 470, r, a0, a0 + (a1 - a0) * f); c.lineWidth = 16; c.strokeStyle = gg; c.shadowColor = acc; c.shadowBlur = 24; c.stroke(); c.shadowBlur = 0;
      for (let v = 0; v <= max + 1e-6; v += step) { const a = a0 + (a1 - a0) * v / max;
        text(c, String(Math.round(v / div)), cx + Math.cos(a) * (r - 60), 470 + Math.sin(a) * (r - 60), 34, "#b9c7d8", F.sans, "center", "600"); }
      const a = a0 + (a1 - a0) * f; c.beginPath(); c.moveTo(cx + Math.cos(a) * (r - 110), 470 + Math.sin(a) * (r - 110)); c.lineTo(cx + Math.cos(a) * (r + 6), 470 + Math.sin(a) * (r + 6));
      c.lineWidth = 7; c.lineCap = "round"; c.strokeStyle = "#ff5a3a"; c.stroke();
      text(c, lbl, cx, 640, 28, "#7f93ab", F.sans, "center", "600");
    };
    const max = d.maxRpm > 500 ? Math.ceil(d.maxRpm / 1000) * 1000 : 8000;
    dial(355, d.rpm, max, 1000, "x1000 tr/min", (d.maxRpm || max) * 0.9, 1000);
    dial(1245, d.speed, 300, 30, "km/h", 0, 1);
    text(c, Math.round(d.speed || 0), 1245, 470, 120, "#fff", F.sans, "center", "300");
    text(c, gearTxt(d.gear), 355, 470, 160, "#fff", F.sans, "center", "300");
    rr(c, 670, 180, 260, 580, 26); c.fillStyle = "rgba(20,40,70,0.55)"; c.fill(); c.lineWidth = 2; c.strokeStyle = "#1f3a60"; c.stroke();
    text(c, fmtTime(d.cur), 800, 240, 40, "#fff", F.sans, "center", "400");
    text(c, "BEST " + fmtTime(d.best), 800, 288, 22, "#8fb3d9", F.sans, "center", "400");
    const fb = d.fuelCap ? clamp(d.fuel / d.fuelCap, 0, 1) : 0;
    text(c, "⛽", 700, 380, 30, fuelLow(d) ? "#ffb000" : "#8fb3d9", F.sans, "left", "400");
    rr(c, 745, 368, 165, 24, 12); c.fillStyle = "#13233a"; c.fill(); rr(c, 745, 368, 165 * fb, 24, 12); c.fillStyle = fuelLow(d) ? "#ffb000" : acc; c.fill();
    text(c, num(d.fuel, 0) + " L", 800, 430, 34, "#fff", F.sans, "center", "400");
    text(c, "EAU " + num(d.water, 0) + "°C", 800, 500, 30, d.water > 105 ? "#ff3b30" : "#fff", F.sans, "center", "400");
    text(c, "P" + (d.pos || "-") + " · TOUR " + (d.lap || 0), 800, 570, 26, "#8fb3d9", F.sans, "center", "400");
    deltaBar(c, 690, 640, 220, 22, d, { bg: "#13233a" });
    text(c, dTxt(d), 800, 710, 40, dCol(d, "#3fe08a", "#ff6a4a"), F.sans, "center", "600");
    // voyants
    [[d.absActive, "#ffb000", "ABS"], [d.tcActive, "#ffb000", "TC"], [d.lights, "#3fe08a", "FEUX"], [d.limiter, "#35c8ff", "PIT"]].forEach(([on, col, l], i) =>
      text(c, l, 560 + i * 160, 850, 38, on ? col : "#1c2a3e", F.sans, "center", "800"));
  }

  /* ===================== 9. Retro fluorescent (afficheur VFD annees 80-90) ===================== */
  function retroVFD(c, d, th, t) {
    c.fillStyle = "#030806"; c.fillRect(0, 0, W, H);
    const on = th.accent || "#38ffd0", off = "rgba(56,255,208,0.07)";
    c.shadowColor = on; c.shadowBlur = 0;
    const max = d.maxRpm > 500 ? d.maxRpm : 8000, f = clamp(d.rpm / max, 0, 1), n = 36;
    for (let i = 0; i < n; i++) {
      const p = i / n, lit = (i + 0.5) / n <= f, x = 90 + i * 39, h = 40 + Math.pow(p, 1.4) * 170;
      c.fillStyle = lit ? (p > 0.86 ? "#ff4a3a" : on) : off;
      if (lit) { c.shadowColor = c.fillStyle; c.shadowBlur = 14; } c.fillRect(x, 260 - h, 30, h); c.shadowBlur = 0;
    }
    for (let k = 0; k <= Math.floor(max / 1000); k++) text(c, String(k), 105 + (k * 1000 / max) * n * 39, 292, 28, on, F.mono, "center", "700");
    text(c, "x1000 RPM", 1510, 60, 22, on, F.mono, "right", "700");
    c.shadowColor = on; c.shadowBlur = 12;
    segNum(c, String(Math.round(d.speed || 0)), 110, 380, 120, 230, on, off, 0.28, 3);
    text(c, "km/h", 600, 610, 34, on, F.mono, "left", "700");
    seg7(c, gearTxt(d.gear), 760, 360, 170, 300, on, off);
    const rows = [["WATER", Math.round(d.water || 0)], ["OIL", Math.round(d.oil || d.water || 0)], ["FUEL", Math.round(d.fuel || 0)]];
    rows.forEach(([l, v], i) => { const y = 350 + i * 110; text(c, l, 1030, y + 40, 30, on, F.mono, "left", "700");
      segNum(c, String(v), 1270, y, 52, 84, (l === "WATER" && d.water > 105) ? "#ff4a3a" : on, off, 0.3, 3); });
    c.shadowBlur = 8;
    text(c, "LAP " + fmtTime(d.cur), 110, 760, 56, on, F.mono, "left", "700");
    text(c, "BEST " + fmtTime(d.best), 110, 840, 40, on, F.mono, "left", "700");
    if (d.limiter) text(c, "PIT", 1300, 800, 70, blink(t) ? on : off, F.mono, "left", "800");
    c.shadowBlur = 0;
  }

  const FAM = { gt3oem, loggerArc, protoWheel, wideLogger, rallyModern, formula, enduranceNight, roadCluster, retroVFD };
  Object.assign(RSIM.FAMILIES, FAM);
  RSIM.H169 = { W, H, cell, ledRow, ledBars, alarm, tyres4, deltaBar, rpmArc, dCol, dTxt, fuelLow, blink, has };
  RSIM.ASPECT = Object.fromEntries(Object.keys(FAM).map(k => [k, [W, H]]));
})();

;

/* ======================= dash169b.js ======================= */
/* RSIM - dashboards 16:9, serie 2 (toile 1600 x 900). Charge apres dash169.js. */
"use strict";
(function () {
  const { W, H, cell, ledRow, ledBars, alarm, tyres4, deltaBar, rpmArc, dCol, dTxt, fuelLow, blink, has } = RSIM.H169;
  const F = FONTS;

  /* ---------- Minimal : rapport geant + barre de shift ---------- */
  function minimal(c, d, th, t) {
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    const f = clamp(rpmFrac(d), 0, 1), cols = ledColors(d, 1, "lr", t);
    rr(c, 80, 60, 1440, 40, 20); c.fillStyle = "#121212"; c.fill();
    rr(c, 80, 60, 1440 * f, 40, 20); c.fillStyle = f > 0.96 ? (blink(t, 10) ? "#2f7bff" : "#ff1a0d") : f > 0.85 ? "#ff1a0d" : f > 0.7 ? "#ffd000" : "#21e05d"; c.fill();
    text(c, gearTxt(d.gear), 800, 500, 640, th.gear || "#fff", F.cond, "center", "800");
    text(c, num(d.speed, 0), 800, 840, 70, "#6d747c", F.cond, "center", "700");
  }

  /* ---------- Coach delta : tout sur le delta ---------- */
  function coachDelta(c, d, th, t) {
    const good = has(d.delta) && d.delta <= 0;
    const g = c.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, has(d.delta) ? (good ? "#03240f" : "#2a0705") : "#0b0d10"); g.addColorStop(1, "#000");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    text(c, "DELTA vs MEILLEUR", 800, 90, 34, "#8b939c", F.sans, "center", "800");
    text(c, dTxt(d), 800, 330, 300, dCol(d), F.cond, "center", "800");
    deltaBar(c, 200, 520, 1200, 50, d);
    text(c, "−1.0", 200, 600, 26, "#21e05d", F.mono, "center", "700"); text(c, "+1.0", 1400, 600, 26, "#ff3b30", F.mono, "center", "700");
    cell(c, 120, 680, 430, 170, { bg: "#0f1114", r: 14, label: "TOUR", value: fmtTime(d.cur), vs: 72 });
    cell(c, 585, 680, 430, 170, { bg: "#0f1114", r: 14, label: "MEILLEUR", value: fmtTime(d.best), vs: 72, vcol: "#c86bff" });
    cell(c, 1050, 680, 430, 170, { bg: "#0f1114", r: 14, label: "RAPPORT · KM/H", value: gearTxt(d.gear) + " · " + num(d.speed, 0), vs: 72 });
  }

  /* ---------- Drift neon ---------- */
  function driftNeon(c, d, th, t) {
    c.fillStyle = "#07020c"; c.fillRect(0, 0, W, H);
    for (let i = 0; i < 18; i++) { c.strokeStyle = "rgba(255,0,180,0.06)"; c.beginPath(); c.moveTo(0, 500 + i * 26); c.lineTo(W, 500 + i * 26); c.stroke(); }
    const pk = th.accent || "#ff2bd6", cy = "#2bf3ff";
    rpmArc(c, d, 800, 760, 640, 60, Math.PI * 1.08, Math.PI * 1.92, 60, { c1: cy, c2: pk, c3: "#ffffff", off: "#1a0b24", glow: 18, scale: true, sc: "#b78ad0", ss: 32 });
    c.shadowColor = pk; c.shadowBlur = 40;
    text(c, gearTxt(d.gear), 800, 520, 360, pk, F.cond, "center", "800");
    c.shadowColor = cy; c.shadowBlur = 30;
    text(c, num(d.speed, 0), 800, 730, 110, cy, F.cond, "center", "800");
    c.shadowBlur = 0;
    text(c, "KM/H", 800, 805, 30, "#b78ad0", F.sans, "center", "800");
    text(c, Math.round(d.rpm || 0) + " RPM", 140, 840, 44, cy, F.mono, "left", "700");
    text(c, has(d.turbo) ? "BOOST " + d.turbo.toFixed(2) : "", 1460, 840, 44, pk, F.mono, "right", "700");
  }

  /* ---------- Karting / club (chrono au centre) ---------- */
  function kart(c, d, th, t) {
    c.fillStyle = "#e9ecef"; c.fillRect(0, 0, W, H);
    rr(c, 40, 40, W - 80, H - 80, 40); c.fillStyle = "#1b1e22"; c.fill();
    ledRow(c, d, 300, 110, 1000, 8, t, { r: 26 });
    text(c, fmtTime(d.cur), 800, 330, 190, "#fff", F.mono, "center", "700");
    text(c, "BEST " + fmtTime(d.best), 800, 470, 70, "#ffd400", F.mono, "center", "700");
    cell(c, 110, 560, 440, 260, { bg: "#0f1114", r: 20, label: "RPM", lc: "c", value: Math.round(d.rpm || 0), vs: 110 });
    cell(c, 580, 560, 440, 260, { bg: "#0f1114", r: 20, label: "RAPPORT", lc: "c", value: gearTxt(d.gear), vs: 170 });
    cell(c, 1050, 560, 440, 260, { bg: "#0f1114", r: 20, label: "EAU °C", lc: "c", value: num(d.water, 0), vs: 110, vcol: d.water > 105 ? "#ff3b30" : "#fff" });
  }

  /* ---------- Cup car (bandeaux gris, rapport a droite) ---------- */
  function cupCar(c, d, th, t) {
    c.fillStyle = "#0a0a0a"; c.fillRect(0, 0, W, H);
    ledBars(c, d, 60, 24, 1480, 34, 16, t);
    const band = (y, h, l, v, col) => { c.fillStyle = "#2b2d31"; c.fillRect(60, y, 980, 46); text(c, l, 80, y + 24, 28, "#d0d4d8", F.sans, "left", "800");
      c.fillStyle = "#131416"; c.fillRect(60, y + 46, 980, h - 46); text(c, v, 1020, y + 46 + (h - 46) / 2, Math.min(96, h * 0.72), col || "#fff", F.cond, "right", "800"); };
    band(90, 190, "DELTA", dTxt(d), dCol(d)); band(300, 170, "LAP TIME", fmtTime(d.cur)); band(490, 170, "LAST LAP", fmtTime(d.last));
    band(680, 190, "FUEL L · LAPS", num(d.fuel, 1) + " · " + num(d.fuelLaps, 1), fuelLow(d) ? "#ff3b30" : "#fff");
    c.fillStyle = "#131416"; c.fillRect(1080, 90, 460, 560);
    text(c, gearTxt(d.gear), 1310, 360, 470, d.limiter && blink(t) ? "#2f7bff" : "#ffd400", F.cond, "center", "800");
    text(c, num(d.speed, 0) + " km/h", 1310, 610, 54, "#c8ced4", F.cond, "center", "700");
    [["TC", d.tc, d.tcActive], ["ABS", d.abs, d.absActive]].forEach(([l, v, a], i) => {
      cell(c, 1080 + i * 235, 680, 225, 190, { bg: a ? "#c86b00" : "#2b2d31", label: l, lc: "c", lcol: "#fff", value: num(v), vs: 96 }); });
  }

  /* ---------- Hypercar (energie / hybride, bleu nuit) ---------- */
  function hypercar(c, d, th, t) {
    const g = c.createLinearGradient(0, 0, W, H); g.addColorStop(0, "#020617"); g.addColorStop(1, "#06142e"); c.fillStyle = g; c.fillRect(0, 0, W, H);
    const acc = th.accent || "#00e1ff";
    ledBars(c, d, 300, 26, 1000, 30, 12, t, { mode: "center" });
    text(c, gearTxt(d.gear), 865, 360, 380, "#fff", F.cond, "center", "800");
    text(c, num(d.speed, 0), 865, 600, 80, acc, F.cond, "center", "700");
    // jauge "energie" = carburant/stint
    const fe = d.fuelCap ? clamp(d.fuel / d.fuelCap, 0, 1) : 0;
    text(c, "ÉNERGIE / FUEL", 120, 110, 26, "#7aa5d8", F.sans, "left", "800");
    for (let i = 0; i < 18; i++) { c.fillStyle = (i + 0.5) / 18 <= fe ? (fe < 0.15 ? "#ff3b30" : acc) : "#0d2344"; rr(c, 120, 840 - i * 36, 120, 28, 5); c.fill(); }
    text(c, num(d.fuel, 1) + " L", 120, 160, 40, "#fff", F.cond, "left", "700");
    cell(c, 290, 140, 380, 170, { bg: "#0a1b36", r: 14, label: "DELTA", lcol: "#7aa5d8", value: dTxt(d), vcol: dCol(d), vs: 90 });
    cell(c, 290, 330, 380, 150, { bg: "#0a1b36", r: 14, label: "LAPS FUEL", lcol: "#7aa5d8", value: num(d.fuelLaps, 1), vs: 76, vcol: fuelLow(d) ? "#ff3b30" : "#fff" });
    cell(c, 1070, 140, 420, 170, { bg: "#0a1b36", r: 14, label: "LAST", lcol: "#7aa5d8", value: fmtTime(d.last), vs: 76 });
    cell(c, 1070, 330, 420, 150, { bg: "#0a1b36", r: 14, label: "BEST", lcol: "#7aa5d8", value: fmtTime(d.best), vs: 70, vcol: "#c86bff" });
    [["TC", num(d.tc), "#1f4fff"], ["ABS", num(d.abs), "#ffd400"], ["BB", has(d.bb) ? d.bb.toFixed(1) : "--", "#8a2be2"], ["MAP", num(d.map), "#ff7a00"]].forEach(([l, v, col], i) => {
      const x = 290 + i * 300; rr(c, x, 690, 280, 170, 14); c.fillStyle = "#0a1b36"; c.fill(); c.fillStyle = col; c.fillRect(x, 690, 280, 10);
      text(c, l, x + 22, 735, 28, "#7aa5d8", F.sans, "left", "800"); text(c, v, x + 258, 810, 80, "#fff", F.cond, "right", "800"); });
    tyres4(c, 1070, 500, 420, 170, d, { press: true });
  }

  /* ---------- Tourisme jour (fond clair, lisible au soleil) ---------- */
  function touringDay(c, d, th, t) {
    c.fillStyle = "#f4f5f7"; c.fillRect(0, 0, W, H);
    ledRow(c, d, 300, 50, 1000, 12, t, { r: 24, off: "#c8ccd2" });
    const L = "#5b636c", box = (x, y, w, h, l, v, col) => { rr(c, x, y, w, h, 14); c.fillStyle = "#fff"; c.fill(); c.lineWidth = 3; c.strokeStyle = "#d3d7dc"; c.stroke();
      text(c, l, x + 20, y + 32, 26, L, F.sans, "left", "800"); text(c, v, x + w - 20, y + h / 2 + 22, Math.min(90, h * 0.55), col || "#111", F.cond, "right", "800"); };
    rr(c, 560, 110, 480, 520, 20); c.fillStyle = "#111"; c.fill();
    text(c, gearTxt(d.gear), 800, 380, 430, th.gear || "#ffd400", F.cond, "center", "800");
    box(80, 110, 440, 160, "VITESSE", num(d.speed, 0)); box(80, 290, 440, 160, "DELTA", dTxt(d), has(d.delta) ? (d.delta <= 0 ? "#0a8a35" : "#c4170c") : "#111");
    box(80, 470, 440, 160, "TOUR", fmtTime(d.cur));
    box(1080, 110, 440, 160, "DERNIER", fmtTime(d.last)); box(1080, 290, 440, 160, "MEILLEUR", fmtTime(d.best), "#7a2fd0"); box(1080, 470, 440, 160, "POS / TOUR", "P" + (d.pos || "-") + " · " + (d.lap || 0));
    [["TC", num(d.tc)], ["ABS", num(d.abs)], ["BB", has(d.bb) ? d.bb.toFixed(1) : "--"], ["FUEL", num(d.fuel, 1)], ["EAU", num(d.water, 0) + "°"]].forEach(([l, v], i) => box(80 + i * 290, 670, 270, 190, l, v));
  }

  /* ---------- Stock car (compte-tours numerique + pressions) ---------- */
  function stockCar(c, d, th, t) {
    c.fillStyle = "#101010"; c.fillRect(0, 0, W, H);
    const max = d.maxRpm > 500 ? d.maxRpm : 9000, f = clamp((d.rpm || 0) / max, 0, 1);
    rr(c, 60, 60, 1480, 250, 20); c.fillStyle = "#000"; c.fill();
    text(c, Math.round(d.rpm || 0), 1480, 165, 170, f > 0.95 ? "#ff3b30" : "#ffb000", F.mono, "right", "700");
    text(c, "RPM", 100, 120, 34, "#777", F.sans, "left", "800");
    rr(c, 100, 262, 1380, 30, 6); c.fillStyle = "#1d1d1d"; c.fill(); rr(c, 100, 262, 1380 * f, 30, 6); c.fillStyle = f > 0.95 ? "#ff3b30" : "#ffb000"; c.fill();
    const g = [["WATER", num(d.water, 0) + "°", d.water > 105], ["OIL", num(d.oil, 0) + "°"], ["FUEL", num(d.fuel, 1)], ["SPEED", num(d.speed, 0)]];
    g.forEach(([l, v, w], i) => cell(c, 60 + i * 375, 350, 355, 240, { bg: w && blink(t) ? "#5a0a06" : "#1c1c1c", r: 16, label: l, lc: "c", lcol: "#aaa", ls: 30, value: v, vs: 110 }));
    cell(c, 60, 630, 520, 230, { bg: "#1c1c1c", r: 16, label: "GEAR", lc: "c", lcol: "#aaa", value: gearTxt(d.gear), vs: 170 });
    cell(c, 620, 630, 920, 230, { bg: "#1c1c1c", r: 16, label: "LAP · LAST · POS", lc: "c", lcol: "#aaa", value: (d.lap || 0) + " · " + fmtTime(d.last) + " · P" + (d.pos || "-"), vs: 80 });
  }

  /* ---------- Strategie carburant (page muret) ---------- */
  function fuelStrategy(c, d, th, t) {
    c.fillStyle = "#06090d"; c.fillRect(0, 0, W, H);
    text(c, "STRATÉGIE CARBURANT", 80, 70, 40, "#3fd0ff", F.sans, "left", "800");
    text(c, "P" + (d.pos || "-") + " · TOUR " + (d.lap || 0) + " · SESSION " + fmtClock(d.sessionLeft), 1520, 70, 34, "#8fa3b5", F.sans, "right", "700");
    const fe = d.fuelCap ? clamp(d.fuel / d.fuelCap, 0, 1) : 0;
    rr(c, 80, 130, 1440, 90, 16); c.fillStyle = "#121820"; c.fill();
    rr(c, 80, 130, 1440 * fe, 90, 16); c.fillStyle = fuelLow(d) ? "#ff3b30" : "#2fbf5a"; c.fill();
    text(c, num(d.fuel, 1) + " L / " + num(d.fuelCap, 0) + " L", 800, 177, 52, "#fff", F.cond, "center", "800");
    const lapsSess = d.sessionLeft && d.last ? d.sessionLeft / d.last : null;
    const need = lapsSess && d.fuelPerLap ? Math.max(0, lapsSess * d.fuelPerLap - d.fuel) : null;
    const items = [["CONSO / TOUR", d.fuelPerLap ? d.fuelPerLap.toFixed(2) + " L" : "--"], ["TOURS RESTANTS (FUEL)", num(d.fuelLaps, 1)],
      ["TOURS RESTANTS (SESSION)", lapsSess ? lapsSess.toFixed(1) : "--"], ["À AJOUTER POUR FINIR", need !== null ? need.toFixed(1) + " L" : "--"],
      ["DERNIER TOUR", fmtTime(d.last)], ["MEILLEUR TOUR", fmtTime(d.best)]];
    items.forEach(([l, v], i) => cell(c, 80 + (i % 3) * 485, 270 + Math.floor(i / 3) * 300, 465, 280,
      { bg: "#0f141b", r: 16, label: l, lcol: "#8fa3b5", ls: 26, hh: 50, value: v, vs: 100, vcol: i === 3 && need > 0 ? "#ffb000" : "#fff" }));
  }

  /* ---------- Moniteur pneus & freins ---------- */
  function tyreMonitor(c, d, th, t) {
    c.fillStyle = "#05070a"; c.fillRect(0, 0, W, H);
    text(c, "PNEUS & FREINS", 800, 60, 40, "#3fd0ff", F.sans, "center", "800");
    const pos = [[120, 120], [920, 120], [120, 500], [920, 500]], names = ["AVANT G", "AVANT D", "ARRIÈRE G", "ARRIÈRE D"];
    pos.forEach(([x, y], i) => {
      const tt = d.tyreT ? d.tyreT[i] : null, tp = d.tyreP ? d.tyreP[i] : null, bt = d.brakeT ? d.brakeT[i] : null, tw = d.tyreWear ? d.tyreWear[i] : null;
      rr(c, x, y, 560, 340, 22); c.fillStyle = "#10151c"; c.fill();
      rr(c, x + 20, y + 20, 200, 300, 30); c.fillStyle = tempCol(tt, 65, 95, 105); c.fill();
      text(c, has(tt) ? Math.round(tt) + "°" : "--", x + 120, y + 150, 80, "#000", F.cond, "center", "800");
      text(c, has(tp) ? tp.toFixed(tp > 5 ? 1 : 2) : "-.--", x + 120, y + 240, 44, "#000", F.mono, "center", "700");
      text(c, names[i], x + 250, y + 50, 30, "#8fa3b5", F.sans, "left", "800");
      text(c, "FREIN", x + 250, y + 120, 26, "#8fa3b5", F.sans, "left", "700");
      text(c, has(bt) ? Math.round(bt) + "°" : "--", x + 540, y + 160, 80, has(bt) && bt > 800 ? "#ff3b30" : has(bt) && bt < 200 ? "#2f7bff" : "#fff", F.cond, "right", "800");
      const wp = has(tw) ? (tw > 1.5 ? tw / 100 : tw) : null;
      text(c, "USURE", x + 250, y + 250, 26, "#8fa3b5", F.sans, "left", "700");
      text(c, wp !== null ? Math.round(wp * 100) + "%" : "--", x + 540, y + 285, 64, "#fff", F.cond, "right", "800");
    });
    text(c, "BB " + (has(d.bb) ? d.bb.toFixed(1) : "--") + "  ·  ABS " + num(d.abs) + "  ·  TC " + num(d.tc), 800, 870, 34, "#c8ced4", F.sans, "center", "700");
  }

  /* ---------- Pedales (coaching) ---------- */
  function pedals(c, d, th, t) {
    c.fillStyle = "#06080b"; c.fillRect(0, 0, W, H);
    const bar = (x, v, col, l) => { rr(c, x, 120, 200, 640, 18); c.fillStyle = "#141922"; c.fill();
      const h = 640 * clamp(v || 0, 0, 1); rr(c, x, 760 - h, 200, h, 18); c.fillStyle = col; c.fill();
      text(c, Math.round((v || 0) * 100) + "%", x + 100, 820, 56, "#fff", F.cond, "center", "800"); text(c, l, x + 100, 80, 30, "#8fa3b5", F.sans, "center", "800"); };
    bar(120, d.clutch, "#3f8bff", "EMBRAYAGE"); bar(380, d.brake, "#ff3b30", "FREIN"); bar(640, d.throttle, "#21e05d", "ACCÉLÉRATEUR");
    text(c, gearTxt(d.gear), 1200, 330, 360, "#fff", F.cond, "center", "800");
    text(c, num(d.speed, 0) + " km/h", 1200, 600, 80, "#c8ced4", F.cond, "center", "700");
    text(c, dTxt(d), 1200, 760, 80, dCol(d), F.cond, "center", "800");
    if (d.absActive) text(c, "ABS", 480, 450, 60, blink(t, 8) ? "#fff" : "#ff3b30", F.sans, "center", "800");
    if (d.tcActive) text(c, "TC", 740, 450, 60, blink(t, 8) ? "#fff" : "#ffb000", F.sans, "center", "800");
  }

  /* ---------- Synthwave (fun) ---------- */
  function synthwave(c, d, th, t) {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, "#1a0533"); g.addColorStop(0.55, "#3d0a4f"); g.addColorStop(0.56, "#0a0012"); g.addColorStop(1, "#000");
    c.fillStyle = g; c.fillRect(0, 0, W, H);
    const sun = c.createLinearGradient(0, 160, 0, 500); sun.addColorStop(0, "#ffd319"); sun.addColorStop(1, "#ff2975");
    c.beginPath(); c.arc(800, 500, 300, Math.PI, 0); c.fillStyle = sun; c.fill();
    for (let i = 0; i < 6; i++) { c.fillStyle = "#3d0a4f"; c.fillRect(500, 330 + i * 30, 600, 6 + i * 2); }
    c.strokeStyle = "#ff2bd6"; c.lineWidth = 2; const off = (t * 60) % 60;
    for (let i = 0; i < 10; i++) { const y = 500 + Math.pow(i / 10, 2) * 400 + off * (i / 10); c.beginPath(); c.moveTo(0, y); c.lineTo(W, y); c.stroke(); }
    for (let i = -12; i <= 12; i++) { c.beginPath(); c.moveTo(800 + i * 30, 500); c.lineTo(800 + i * 160, H); c.stroke(); }
    c.shadowColor = "#2bf3ff"; c.shadowBlur = 30;
    text(c, gearTxt(d.gear), 800, 360, 300, "#2bf3ff", F.cond, "center", "800");
    c.shadowColor = "#ff2bd6";
    text(c, num(d.speed, 0), 250, 700, 150, "#ff2bd6", F.cond, "center", "800"); text(c, Math.round(d.rpm || 0), 1350, 700, 130, "#ffd319", F.cond, "center", "800");
    c.shadowBlur = 0;
    text(c, "KM/H", 250, 800, 34, "#ffb3ef", F.sans, "center", "800"); text(c, "RPM", 1350, 800, 34, "#ffe99a", F.sans, "center", "800");
    ledBars(c, d, 300, 40, 1000, 30, 20, t);
  }

  const FAM = { minimal, coachDelta, driftNeon, kart, cupCar, hypercar, touringDay, stockCar, fuelStrategy, tyreMonitor, pedals, synthwave };
  Object.assign(RSIM.FAMILIES, FAM);
  Object.keys(FAM).forEach(k => RSIM.ASPECT[k] = [W, H]);
})();

;

/* ======================= dashcars.js ======================= */
/* RSIM - dashs reels des voitures d'AC Rally, reproduits d'apres tes captures en jeu (toile 1600 x 900).
   306 Maxi, 208 Rally4, Polo GTI R5, Delta S4, Quattro Gr4, Fabia RS Rally2, Delta Integrale Evo, Impreza S3, Xsara WRC. */
"use strict";
(function () {
  const W = 1600, H = 900, F = FONTS;
  const has = v => v !== null && v !== undefined && !isNaN(v);
  const maxR = d => d.maxRpm > 500 ? d.maxRpm : 8000;
  const blink = (t, hz) => Math.floor(t * hz) % 2 === 0;

  /* ---------- outils ---------- */
  function panel(c, col1, col2) {
    const g = c.createLinearGradient(0, 0, 0, H); g.addColorStop(0, col1); g.addColorStop(1, col2); c.fillStyle = g; c.fillRect(0, 0, W, H);
  }
  function screw(c, x, y, r) {
    const g = c.createRadialGradient(x - r / 3, y - r / 3, 1, x, y, r); g.addColorStop(0, "#777"); g.addColorStop(1, "#1a1a1a");
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = g; c.fill();
    c.strokeStyle = "#0a0a0a"; c.lineWidth = r * 0.3; c.beginPath(); c.moveTo(x - r * 0.6, y); c.lineTo(x + r * 0.6, y); c.stroke();
  }
  function lamp(c, x, y, r, on, col, offCol) {
    c.save(); if (on) { c.shadowColor = col; c.shadowBlur = r * 2.2; }
    const g = c.createRadialGradient(x - r * 0.3, y - r * 0.3, 1, x, y, r);
    g.addColorStop(0, on ? "#fff" : (offCol || "#2a2a2a")); g.addColorStop(0.35, on ? col : (offCol || "#202020")); g.addColorStop(1, on ? col : "#0c0c0c");
    c.beginPath(); c.arc(x, y, r, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.restore();
    c.strokeStyle = "#000"; c.lineWidth = 3; c.stroke();
  }
  function sqLamp(c, x, y, w, h, on, col, label, txtCol) {
    c.save(); if (on) { c.shadowColor = col; c.shadowBlur = 25; }
    rr(c, x, y, w, h, 6); c.fillStyle = on ? col : shade(col); c.fill(); c.restore();
    if (label) text(c, label, x + w / 2, y + h / 2, Math.min(h * 0.3, 22), txtCol || (on ? "#111" : "#555"), F.cond, "center", "700");
  }
  const shade = col => col.replace(/^#(..)(..)(..)$/, (_, r, g, b) => "#" + [r, g, b].map(v => Math.round(parseInt(v, 16) * 0.22).toString(16).padStart(2, "0")).join(""));
  /* cadran analogique : a0/a1 = angles (radians, sens horaire depuis 3 h) */
  function gauge(c, cx, cy, R, o) {
    const { min = 0, max = 10, val = 0, a0 = Math.PI * 0.75, a1 = Math.PI * 2.25, major = 10, minor = 5, labels = null,
      face = "#0b0b0b", ring = "#2b2b2b", num = "#eee", tick = "#ddd", needle = "#ff4a1a", red = null, redCol = "#d01010",
      glow = null, unit = "", unit2 = "", numSize = R * 0.17, numFont = F.cond, numR = 0.72 } = o;
    // boitier
    const gb = c.createLinearGradient(cx, cy - R * 1.1, cx, cy + R * 1.1); gb.addColorStop(0, "#5a5a5a"); gb.addColorStop(0.5, "#151515"); gb.addColorStop(1, "#3a3a3a");
    c.beginPath(); c.arc(cx, cy, R * 1.1, 0, Math.PI * 2); c.fillStyle = gb; c.fill();
    c.beginPath(); c.arc(cx, cy, R * 1.02, 0, Math.PI * 2); c.fillStyle = ring; c.fill();
    c.save(); c.beginPath(); c.arc(cx, cy, R, 0, Math.PI * 2); c.fillStyle = face; c.fill();
    if (glow) { const gg = c.createRadialGradient(cx, cy, R * 0.2, cx, cy, R); gg.addColorStop(0, glow); gg.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = gg; c.fill(); }
    const A = v => a0 + (a1 - a0) * (clamp(v, min, max) - min) / (max - min);
    if (red !== null) { c.strokeStyle = redCol; c.lineWidth = R * 0.12; c.beginPath(); c.arc(cx, cy, R * 0.86, A(red), A(max)); c.stroke(); }
    for (let i = 0; i <= major * minor; i++) {
      const v = min + (max - min) * i / (major * minor), a = A(v), big = i % minor === 0;
      c.strokeStyle = tick; c.lineWidth = big ? R * 0.035 : R * 0.015;
      c.beginPath(); c.moveTo(cx + Math.cos(a) * R * (big ? 0.78 : 0.84), cy + Math.sin(a) * R * (big ? 0.78 : 0.84));
      c.lineTo(cx + Math.cos(a) * R * 0.93, cy + Math.sin(a) * R * 0.93); c.stroke();
      if (big) { const lb = labels ? labels[i / minor] : String(Math.round(v)); if (lb !== undefined && lb !== null)
        text(c, lb, cx + Math.cos(a) * R * numR * 0.92, cy + Math.sin(a) * R * numR * 0.92, numSize, num, numFont, "center", "700"); }
    }
    if (unit) text(c, unit, cx, cy + R * 0.42, R * 0.11, num, F.sans, "center", "700");
    if (unit2) text(c, unit2, cx, cy - R * 0.35, R * 0.1, num, F.sans, "center", "700");
    // aiguille
    const a = A(has(val) ? val : min);
    c.save(); c.shadowColor = "rgba(0,0,0,.7)"; c.shadowBlur = 8; c.shadowOffsetY = 4;
    c.strokeStyle = needle; c.lineWidth = R * 0.045; c.lineCap = "round";
    c.beginPath(); c.moveTo(cx - Math.cos(a) * R * 0.15, cy - Math.sin(a) * R * 0.15); c.lineTo(cx + Math.cos(a) * R * 0.85, cy + Math.sin(a) * R * 0.85); c.stroke(); c.restore();
    c.beginPath(); c.arc(cx, cy, R * 0.09, 0, Math.PI * 2); c.fillStyle = "#111"; c.fill(); c.strokeStyle = "#444"; c.lineWidth = 2; c.stroke();
    // reflet vitre
    const gl = c.createLinearGradient(cx - R, cy - R, cx + R * 0.3, cy + R * 0.2); gl.addColorStop(0, "rgba(255,255,255,.10)"); gl.addColorStop(0.5, "rgba(255,255,255,0)");
    c.beginPath(); c.arc(cx, cy, R, 0, Math.PI * 2); c.fillStyle = gl; c.fill(); c.restore();
  }
  function plate(c, s, x, y, w, size) {
    rr(c, x - w / 2, y - size * 0.75, w, size * 1.5, 4); c.fillStyle = "#1a1a1a"; c.fill(); c.strokeStyle = "#3a3a3a"; c.lineWidth = 2; c.stroke();
    text(c, s, x, y + 1, size, "#c8c8c8", F.cond, "center", "700");
  }
  const rf = d => clamp(rpmFrac(d), 0, 1);
  const shiftOn = d => rf(d) > 0.93;

  /* ---------- Peugeot 306 Maxi : panneau noir, rapport 7 segments rouge, LEDs de shift verticales ---------- */
  function car306(c, d, th, t) {
    panel(c, "#16181c", "#0b0c0e");
    rr(c, 90, 90, 1420, 720, 60); c.fillStyle = "#1c1e22"; c.fill(); c.strokeStyle = "#2c2f35"; c.lineWidth = 6; c.stroke();
    // 3 voyants rouges en haut
    [700, 800, 900].forEach((x, i) => lamp(c, x, 190, 24, (i === 0 && d.limiter) || (i === 1 && (d.oil > 125)) || (i === 2 && d.water > 105 && blink(t, 3)), "#ff2a1a", "#3a1210"));
    // LEDs de shift verticales (vert en bas, jaune au dessus)
    const f = rf(d), L = [[0.93, "#ffd21a"], [0.88, "#ffd21a"], [0.83, "#ffd21a"], [0.75, "#21e05d"]];
    L.forEach(([th2, col], i) => lamp(c, 430, 320 + i * 95, 26, f >= th2 && !(f > 0.97 && !blink(t, 10)), col, "#26281e"));
    // afficheur rapport
    rr(c, 620, 280, 360, 420, 30); c.fillStyle = "#050505"; c.fill(); c.strokeStyle = "#2b2b2b"; c.lineWidth = 5; c.stroke();
    const g = d.gear < 0 ? "R" : d.gear === 0 ? "N" : String(Math.min(9, d.gear || 0));
    c.save(); c.shadowColor = "#ff1a0d"; c.shadowBlur = 30; seg7(c, g, 690, 320, 220, 330, "#ff2a12", "#2a0805"); c.restore();
    text(c, "GEARMASTER", 800, 680, 22, "#6a6a6a", F.sans, "center", "700");
    // interrupteurs / voyants a droite (decor + vrais etats)
    const sw = [["PHARES", d.lights, "#ffd21a"], ["PIT", d.limiter, "#ffd21a"], ["ABS", d.absActive, "#ffd21a"], ["TC", d.tcActive, "#21e05d"]];
    sw.forEach(([l, on, col], i) => { lamp(c, 1130 + (i % 2) * 140, 320 + Math.floor(i / 2) * 190, 18, !!on, col, "#22241c"); text(c, l, 1130 + (i % 2) * 140, 370 + Math.floor(i / 2) * 190, 22, "#777", F.cond, "center", "700"); });
    text(c, num(d.speed, 0), 1200, 680, 90, "#ff4a30", F.mono, "center", "700"); text(c, "KM/H", 1200, 745, 22, "#6a6a6a", F.sans, "center", "700");
    [[140, 140], [1460, 140], [140, 760], [1460, 760]].forEach(([x, y]) => screw(c, x, y, 12));
  }

  /* ---------- Peugeot 208 Rally4 : petit ecran couleur (rapport blanc, regime, vitesse) ---------- */
  function car208(c, d, th, t) {
    panel(c, "#0d0e10", "#050506");
    rr(c, 60, 40, 1480, 820, 40); c.fillStyle = "#1a1b1e"; c.fill();
    rr(c, 110, 150, 1380, 680, 18); c.fillStyle = "#000"; c.fill();
    // rangee de LEDs du boitier
    const n = 12, f = rf(d);
    for (let i = 0; i < n; i++) { const on = f > 0.6 + i * 0.033, col = i < 4 ? "#21e05d" : i < 8 ? "#ffd21a" : "#ff2a1a";
      lamp(c, 290 + i * 93, 95, 20, on && !(f > 0.97 && !blink(t, 10)), f > 0.97 ? "#2f7bff" : col, "#1e1e1e"); }
    text(c, gearTxt(d.gear), 800, 430, 380, "#ffffff", F.sans, "center", "700");
    // regime + vitesse
    text(c, num(d.rpm, 0).replace(/(\d)(?=(\d{3})+$)/, "$1 "), 470, 730, 92, "#ffffff", F.mono, "right", "700");
    rr(c, 490, 685, 120, 90, 8); c.fillStyle = "#0d2a3a"; c.fill(); text(c, "RPM", 550, 730, 30, "#3fd0ff", F.cond, "center", "700");
    rr(c, 1010, 660, 300, 140, 14); c.fillStyle = "#141414"; c.fill(); c.strokeStyle = "#3a3a3a"; c.lineWidth = 3; c.stroke();
    text(c, "Speed", 1160, 690, 30, "#ccc", F.sans, "center", "700"); text(c, num(d.speed, 0), 1160, 755, 72, "#3fd0ff", F.mono, "center", "700");
    if (d.limiter) text(c, "PIT", 800, 220, 60, blink(t, 3) ? "#ffd21a" : "#000", F.cond, "center", "800");
  }

  /* ---------- VW Polo GTI R5 : ecran Tremondi (rapport jaune sur bandes vert/orange/rouge) ---------- */
  function carPolo(c, d, th, t) {
    panel(c, "#101113", "#060607");
    rr(c, 60, 40, 1480, 820, 36); c.fillStyle = "#202226"; c.fill();
    rr(c, 100, 80, 1400, 700, 16); c.fillStyle = "#000"; c.fill();
    text(c, "TREMONDI", 800, 820, 26, "#777", F.sans, "center", "700");
    // 4 cases en haut a gauche (paliers de regime) + chrono jaune
    const f = rf(d);
    for (let i = 0; i < 4; i++) { rr(c, 170 + i * 150, 120, 135, 50, 4); c.lineWidth = 4; c.strokeStyle = "#e6e6e6"; c.stroke();
      if (f > 0.7 + i * 0.07) { c.fillStyle = i < 2 ? "#21e05d" : i < 3 ? "#ffd21a" : "#ff2a1a"; c.fill(); } }
    rr(c, 1000, 115, 440, 62, 6); c.lineWidth = 4; c.strokeStyle = "#e6e6e6"; c.stroke();
    text(c, fmtTime(d.cur).replace("-:--.---", "00:00.000"), 1220, 147, 50, "#ffe01a", F.mono, "center", "700");
    text(c, d.paused ? "Ignition OFF" : "Ignition ON", 1440, 205, 26, "#ffe01a", F.sans, "right", "700");
    // bandes de couleur (comme le vrai : vert en bas, orange, rouge en haut), qui montent avec le regime
    const bands = [["#21c84a", 0], ["#ff9a1a", 1], ["#ff3a1a", 2]], bx = [[420, 300], [880, 300]];
    bx.forEach(([x, w]) => bands.forEach(([col, k]) => { const y = 600 - k * 130, on = f > 0.35 + k * 0.22;
      c.fillStyle = on ? col : shade(col); c.beginPath(); c.moveTo(x, y); c.lineTo(x + w, y); c.lineTo(x + w, y - 120); c.quadraticCurveTo(x + w / 2, y - 150, x, y - 120); c.fill(); }));
    c.fillStyle = "#000"; c.fillRect(700, 210, 200, 420);
    // rapport jaune contoure
    c.save(); c.lineWidth = 16; c.strokeStyle = "#000"; c.font = "800 400px " + F.sans; c.textAlign = "center"; c.textBaseline = "middle";
    c.strokeText(gearTxt(d.gear), 800, 430); c.fillStyle = shiftOn(d) && blink(t, 8) ? "#fff" : "#ffe01a"; c.fillText(gearTxt(d.gear), 800, 430); c.restore();
    text(c, num(d.rpm, 0).replace(/(\d)(?=(\d{3})+$)/, "$1 "), 170, 310, 56, "#ffe01a", F.mono, "left", "700");
    text(c, has(d.turbo) ? d.turbo.toFixed(2).replace(".", ",") : num(d.speed, 0), 1430, 310, 56, "#ffe01a", F.mono, "right", "700");
    text(c, has(d.turbo) ? "bar" : "km/h", 1430, 360, 26, "#ffe01a", F.sans, "right", "700");
  }

  /* ---------- Lancia Delta S4 : planche noire, compte-tours rouge eclaire, mano, voyants ---------- */
  function carS4(c, d, th, t) {
    panel(c, "#141416", "#09090a");
    rr(c, 40, 60, 1520, 780, 24); c.fillStyle = "#18191b"; c.fill(); c.strokeStyle = "#2a2b2e"; c.lineWidth = 4; c.stroke();
    const tf = d.maxRpm > 500 ? d.maxRpm / 1000 : 9;
    gauge(c, 800, 450, 280, { min: 0, max: 10, val: (d.rpm || 0) / 1000, face: "#080808", num: "#ff3a1a", tick: "#ff3a1a", needle: "#ff5a2a",
      red: Math.min(9.5, tf * 0.88), redCol: "#ffb21a", glow: "rgba(255,40,10,.10)", unit: "x1000 1/min", numSize: 48 });
    gauge(c, 300, 300, 140, { min: 40, max: 140, major: 5, val: d.water, face: "#080808", num: "#ff3a1a", tick: "#ff3a1a", needle: "#ff5a2a", unit: "H₂O °C", numSize: 26 });
    gauge(c, 300, 640, 140, { min: 0, max: 8, major: 4, val: has(d.oil) ? clamp((d.oil - 40) / 12, 0, 8) : 0, face: "#080808", num: "#ff3a1a", tick: "#ff3a1a", needle: "#ff5a2a", unit: "OLIO bar", numSize: 26 });
    gauge(c, 1300, 560, 150, { min: -1, max: 2.5, major: 7, val: has(d.turbo) ? d.turbo : 0, face: "#0a0a0a", num: "#eee", tick: "#eee", needle: "#ff3a1a", unit: "TURBO bar", numSize: 24,
      labels: ["-1", "-.5", "0", ".5", "1", "1.5", "2", "2.5"] });
    sqLamp(c, 560, 70, 70, 50, d.water > 105 && blink(t, 3), "#ff2a1a", "TEMP"); sqLamp(c, 640, 70, 70, 50, d.oil > 125, "#ff2a1a", "OLIO");
    sqLamp(c, 720, 70, 70, 50, d.lights, "#21e05d", "FARI"); sqLamp(c, 800, 70, 70, 50, !d.paused, "#21e05d", "ACC");
    sqLamp(c, 880, 70, 70, 50, d.limiter, "#ff2a1a", "PIT"); sqLamp(c, 960, 70, 100, 50, has(d.fuelLaps) && d.fuelLaps < 2, "#ffb21a", "BENZINA");
    text(c, gearTxt(d.gear), 800, 640, 70, "#ff5a2a", F.cond, "center", "800");
    text(c, num(d.speed, 0) + " km/h", 800, 800, 44, "#ff3a1a", F.mono, "center", "700");
    [[80, 100], [1520, 100], [80, 800], [1520, 800]].forEach(([x, y]) => screw(c, x, y, 11));
  }

  /* ---------- Audi Quattro Gr4 : cadrans VDO (chiffres creme, aiguilles orange), plaques en allemand ---------- */
  function carQuattro(c, d, th, t) {
    panel(c, "#121315", "#08090a");
    rr(c, 30, 40, 1540, 820, 20); c.fillStyle = "#16171a"; c.fill();
    const cream = "#efe6c8", orange = "#ff6a1a", tf = d.maxRpm > 500 ? d.maxRpm / 1000 : 8;
    gauge(c, 800, 370, 240, { min: 0, max: 10, val: (d.rpm || 0) / 1000, num: cream, tick: cream, needle: "#e8e8e8", red: Math.min(9.5, tf * 0.9), redCol: "#c41010", unit: "1/min x1000", numSize: 50 });
    gauge(c, 280, 540, 200, { min: 0, max: 260, major: 13, minor: 2, val: d.speed, num: cream, tick: cream, needle: orange, unit: "km/h", numSize: 26,
      labels: ["0", null, "40", null, "80", null, "120", null, "160", null, "200", null, "240", null] });
    gauge(c, 280, 150, 80, { min: 0, max: 1, major: 2, val: has(d.fuel) && d.fuelCap ? d.fuel / d.fuelCap : 0.5, num: cream, tick: cream, needle: orange, labels: ["0", "½", "1"], numSize: 22 });
    plate(c, "BENZINDRUCK", 470, 150, 190, 22);
    gauge(c, 640, 720, 95, { min: 0, max: 2, major: 4, val: has(d.turbo) ? d.turbo : 0, num: cream, tick: cream, needle: orange, numSize: 22, labels: ["0", ".5", "1", "1.5", "2"] });
    plate(c, "LADEDRUCK", 640, 840, 170, 22);
    gauge(c, 1130, 230, 105, { min: 0, max: 10, major: 5, val: has(d.oil) ? clamp((d.oil - 40) / 9, 0, 10) : 0, num: cream, tick: cream, needle: orange, unit: "BAR", numSize: 22 });
    plate(c, "ÖLDRUCK", 1130, 365, 150, 22);
    gauge(c, 1380, 230, 105, { min: 50, max: 150, major: 5, val: d.oil, num: cream, tick: cream, needle: orange, unit: "°C", numSize: 22 });
    plate(c, "ÖLTEMP", 1380, 365, 140, 22);
    gauge(c, 1300, 620, 110, { min: 40, max: 120, major: 4, val: d.water, num: cream, tick: cream, needle: orange, unit: "°C", numSize: 22 });
    plate(c, "WASSER", 1300, 760, 140, 22);
    text(c, gearTxt(d.gear), 880, 760, 64, cream, F.cond, "center", "800");
    lamp(c, 1060, 760, 22, d.lights, "#2f7bff", "#101830"); lamp(c, 980, 760, 22, d.limiter, "#ff2a1a", "#301010");
  }

  /* ---------- Skoda Fabia RS Rally2 : petit ecran saumon, rapport noir geant ---------- */
  function carFabia(c, d, th, t) {
    panel(c, "#141518", "#0a0a0c");
    rr(c, 120, 60, 1360, 780, 30); c.fillStyle = "#0c0c0d"; c.fill(); c.strokeStyle = "#26272b"; c.lineWidth = 8; c.stroke();
    const f = rf(d), hot = f > 0.95 && blink(t, 8);
    const bg = hot ? "#ff3020" : "#ff7a66";
    const g = c.createLinearGradient(0, 160, 0, 780); g.addColorStop(0, bg); g.addColorStop(1, hot ? "#e01a10" : "#f06a58");
    rr(c, 180, 160, 1240, 620, 10); c.fillStyle = g; c.fill();
    text(c, gearTxt(d.gear), 800, 500, 470, "#111", F.sans, "center", "700");
    // petites infos du haut (comme sur le vrai)
    rr(c, 210, 110, 50, 36, 6); c.fillStyle = "#21e05d"; c.fill(); text(c, d.paused ? "Off" : "Rich", 280, 128, 26, "#ddd", F.sans, "left", "700");
    rr(c, 1300, 110, 90, 36, 8); c.fillStyle = "#ffd21a"; c.fill();
    text(c, num(d.speed, 0) + " km/h", 220, 735, 48, "#2a0a06", F.mono, "left", "700");
    text(c, num(d.rpm, 0), 1380, 735, 48, "#2a0a06", F.mono, "right", "700");
  }

  /* ---------- Lancia Delta Integrale Evo : afficheur Marelli orange (arc de regime 1-8, km/h, RPM, rapport) + boutons temoins ---------- */
  function carIntegrale(c, d, th, t) {
    // planche + casquette grise
    c.fillStyle = "#121315"; c.fillRect(0, 0, W, H);
    rr(c, 10, 40, 1580, 820, 50); c.fillStyle = "#1b1c1f"; c.fill(); c.strokeStyle = "#2c2d31"; c.lineWidth = 8; c.stroke();
    const gs = c.createLinearGradient(0, 80, 0, 820); gs.addColorStop(0, "#5a5c61"); gs.addColorStop(1, "#3c3e42");
    c.beginPath(); c.moveTo(40, 110); c.lineTo(230, 80); c.lineTo(230, 800); c.lineTo(40, 820); c.closePath(); c.fillStyle = gs; c.fill();
    c.beginPath(); c.moveTo(1560, 110); c.lineTo(1370, 80); c.lineTo(1370, 800); c.lineTo(1560, 820); c.closePath(); c.fill();
    rr(c, 215, 160, 1170, 580, 14); c.fillStyle = "#060608"; c.fill(); c.strokeStyle = "#2a2b2f"; c.lineWidth = 6; c.stroke();
    [[60, 140], [1540, 140], [60, 790], [1540, 790]].forEach(([x, y]) => screw(c, x, y, 11));
    // boutons temoins (noirs, picto blanc -> rouge quand alerte)
    const btn = (x, y, on, draw) => { c.save(); rr(c, x - 55, y - 55, 110, 110, 10); const g = c.createLinearGradient(0, y - 55, 0, y + 55);
      g.addColorStop(0, "#2a2a2d"); g.addColorStop(1, "#0d0d0f"); c.fillStyle = g; c.fill(); c.strokeStyle = "#000"; c.lineWidth = 4; c.stroke();
      const col = on ? "#ff2a12" : "#e8e8e8"; if (on) { c.shadowColor = "#ff2a12"; c.shadowBlur = 25; }
      c.strokeStyle = col; c.fillStyle = col; c.lineWidth = 5; c.lineCap = "round"; c.lineJoin = "round"; draw(x, y); c.restore(); };
    const lowV = false, oilW = has(d.oil) && d.oil > 125, fuelW = has(d.fuelLaps) && d.fuelLaps < 2, waterW = has(d.water) && d.water > 105;
    btn(135, 300, lowV, (x, y) => { c.strokeRect(x - 30, y - 15, 60, 38); c.fillRect(x - 22, y - 24, 12, 9); c.fillRect(x + 10, y - 24, 12, 9);
      c.beginPath(); c.moveTo(x - 22, y + 4); c.lineTo(x - 8, y + 4); c.moveTo(x + 8, y + 4); c.lineTo(x + 22, y + 4); c.moveTo(x + 15, y - 3); c.lineTo(x + 15, y + 11); c.stroke(); });
    btn(135, 620, oilW && blink(t, 3), (x, y) => { c.beginPath(); c.moveTo(x - 34, y + 14); c.lineTo(x + 14, y + 14); c.lineTo(x + 30, y - 6); c.lineTo(x + 10, y - 2);
      c.lineTo(x + 2, y - 10); c.lineTo(x - 22, y - 10); c.lineTo(x - 22, y + 2); c.lineTo(x - 34, y - 6); c.closePath(); c.stroke();
      c.beginPath(); c.moveTo(x - 12, y - 10); c.lineTo(x - 12, y - 18); c.moveTo(x - 18, y - 18); c.lineTo(x - 6, y - 18); c.stroke();
      c.beginPath(); c.arc(x + 34, y + 12, 4, 0, Math.PI * 2); c.fill(); });
    btn(1465, 300, fuelW && blink(t, 2), (x, y) => { text(c, "PRESS", x, y - 14, 22, c.fillStyle, F.cond, "center", "700"); text(c, "BENZINA", x, y + 14, 22, c.fillStyle, F.cond, "center", "700"); });
    btn(1465, 620, waterW && blink(t, 3), (x, y) => { c.beginPath(); c.moveTo(x, y - 30); c.lineTo(x, y + 8); c.moveTo(x, y - 22); c.lineTo(x + 12, y - 22);
      c.moveTo(x, y - 12); c.lineTo(x + 12, y - 12); c.moveTo(x, y - 2); c.lineTo(x + 12, y - 2); c.stroke();
      for (let k = 0; k < 2; k++) { c.beginPath(); for (let u = -30; u <= 30; u += 5) c.lineTo(x + u, y + 18 + k * 12 + Math.sin(u / 5) * 3); c.stroke(); } });

    // --- afficheur (dessine dans le repere de la capture, mis a l'echelle) ---
    c.save(); c.translate(162, 124); c.scale(1.45, 1.45);
    const OR = "#ff5a1e", INK = "#5c1004", cx = 484.7, cy = 504, R = 427, BW = 52;
    // echelle non lineaire comme le vrai (bas regime tasse) : angle de chaque millier releve sur la capture
    const TAB = [-160, -158, -151.2, -142, -127.3, -111, -94.5, -78.3, -64.8, -61.5], RMIN = 1000, RMAX = 8250;
    const ang = v => { const k = clamp(v, 0, 8250) / 1000, i = Math.min(8, Math.floor(k)); return (TAB[i] + (TAB[i + 1] - TAB[i]) * (k - i)) * Math.PI / 180; };
    const A0 = ang(RMIN), A1 = ang(RMAX);
    rr(c, 40, 40, 800, 370, 6); c.fillStyle = "#131118"; c.fill();
    c.save(); rr(c, 40, 40, 800, 370, 6); c.clip();
    // bande de regime : fines barres verticales, zone rouge 7-8 imprimee
    const rpm = has(d.rpm) ? d.rpm : 0, aR = ang(rpm), aRed = ang(7000);
    const N = 90;
    for (let i = 0; i < N; i++) { const a = A0 + (A1 - A0) * i / N, a2 = A0 + (A1 - A0) * (i + 0.65) / N;
      if (a >= aRed) break;
      const on = a < aR;
      c.beginPath(); c.arc(cx, cy, R + BW / 2, a, a2); c.arc(cx, cy, R - BW / 2, a2, a, true); c.closePath();
      c.fillStyle = on ? "#e8361a" : "#2a0d0a"; c.fill(); }
    c.save(); if (rpm >= 7000) { c.shadowColor = OR; c.shadowBlur = 18; }
    c.beginPath(); c.arc(cx, cy, R + BW / 2, aRed, A1); c.lineTo(cx + Math.cos(A1) * (R - BW / 2), cy + Math.sin(A1) * (R - BW / 2));
    c.arc(cx, cy, R - BW / 2, A1, aRed, true); c.closePath();
    c.fillStyle = rpm >= 7000 && blink(t, 8) ? "#ffb070" : OR; c.fill(); c.restore();
    // graduations + chiffres
    for (let v = 1000; v <= 8000; v += 500) { const a = ang(v), big = v % 1000 === 0;
      c.strokeStyle = "#c9c4c8"; c.lineWidth = big ? 4 : 2.5;
      c.beginPath(); c.moveTo(cx + Math.cos(a) * (R - BW / 2 - 8), cy + Math.sin(a) * (R - BW / 2 - 8));
      c.lineTo(cx + Math.cos(a) * (R - BW / 2 - (big ? 34 : 22)), cy + Math.sin(a) * (R - BW / 2 - (big ? 34 : 22))); c.stroke();
      if (big) text(c, String(v / 1000), cx + Math.cos(a) * (R - 80), cy + Math.sin(a) * (R - 80), 30, "#d6d0d4", F.sans, "center", "600"); }
    c.restore();
    // cases oranges retro-eclairees
    const lcd = (x, y, w, h) => { c.save(); c.shadowColor = OR; c.shadowBlur = 14; rr(c, x, y, w, h, 4);
      const g = c.createLinearGradient(0, y, 0, y + h); g.addColorStop(0, "#ff6a28"); g.addColorStop(1, "#f24a14"); c.fillStyle = g; c.fill(); c.restore(); };
    const OFF = "rgba(92,16,4,.09)";
    lcd(318, 212, 387, 81); text(c, "km/h", 350, 254, 34, INK, F.sans, "left", "italic 700");
    segNum(c, String(Math.round(Math.abs(d.speed || 0))), 540, 222, 36, 62, INK, OFF, 0.3, 3);
    lcd(278, 318, 504, 82); text(c, "RPM", 312, 361, 32, INK, F.sans, "left", "italic 700");
    segNum(c, String(Math.round(rpm)), 548, 328, 38, 63, INK, OFF, 0.3, 4);
    lcd(725, 163, 83, 109);
    const gt = d.gear < 0 ? "R" : d.gear === 0 ? "N" : String(Math.min(9, d.gear || 0));
    if (gt === "N") { c.strokeStyle = INK; c.lineWidth = 9; c.lineCap = "butt"; c.beginPath(); c.moveTo(745, 252); c.lineTo(745, 183); c.lineTo(788, 252); c.lineTo(788, 183); c.stroke(); }
    else seg7(c, gt, 742, 180, 50, 76, INK, OFF);
    // pastille du fabricant (sans logo)
    c.beginPath(); c.ellipse(770, 110, 48, 22, 0, 0, Math.PI * 2); c.fillStyle = "#8a8890"; c.fill(); c.strokeStyle = "#3a3840"; c.lineWidth = 3; c.stroke();
    c.restore();
    if (d.limiter) text(c, "PIT", 800, 205, 40, blink(t, 3) ? "#ff5a1e" : "#000", F.cond, "center", "800");
  }

  /* ---------- Subaru Impreza S3 : carbone, compte-tours creme Stack, mano eau, bandeau LCD de shift ---------- */
  function carImpreza(c, d, th, t) {
    c.fillStyle = "#101010"; c.fillRect(0, 0, W, H);
    // carbone
    for (let y = 0; y < H; y += 12) for (let x = (y / 12) % 2 ? 0 : 12; x < W; x += 24) { c.fillStyle = "#171717"; c.fillRect(x, y, 12, 12); }
    rr(c, 80, 40, 1440, 820, 160); c.strokeStyle = "#2a2a2a"; c.lineWidth = 10; c.stroke();
    const cream = "#e9dfb8";
    gauge(c, 860, 360, 250, { min: 0, max: 9, major: 9, val: (d.rpm || 0) / 1000, face: "#0b0b0b", num: cream, tick: cream, needle: "#f2e27a", red: null, unit: "STACK", numSize: 54, glow: "rgba(255,230,150,.06)" });
    gauge(c, 420, 450, 150, { min: 40, max: 120, major: 4, val: d.water, face: "#0b0b0b", num: cream, tick: cream, needle: "#f2e27a", unit: "WATER °C", numSize: 30 });
    // Max / Run
    [["Max", 1230], ["Run", 1380]].forEach(([l, x]) => { c.beginPath(); for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; c.lineTo(x + Math.cos(a) * 55, 280 + Math.sin(a) * 55); }
      c.closePath(); c.fillStyle = "#1c1c1c"; c.fill(); c.strokeStyle = "#3a3a3a"; c.lineWidth = 4; c.stroke(); text(c, l, x, 370, 32, "#ccc", F.sans, "center", "700"); });
    text(c, gearTxt(d.gear), 1305, 500, 120, cream, F.cond, "center", "800");
    // bandeau LCD de shift (s'allume pres du rupteur)
    const f = rf(d), on = f > 0.9 && !(f > 0.97 && !blink(t, 10));
    c.save(); if (on) { c.shadowColor = "#e8e050"; c.shadowBlur = 30; }
    rr(c, 330, 680, 940, 90, 8); c.fillStyle = on ? "#efe65a" : "#3a3a14"; c.fill(); c.restore();
    text(c, num(d.speed, 0) + " km/h", 800, 726, 56, on ? "#3a3a14" : "#8a8a40", F.mono, "center", "700");
    const tg = [["HORN", false], ["IND", false], ["REV", d.gear < 0], ["FOG", d.lights], ["INNER", d.lights], ["OUTER", d.lights]];
    tg.forEach(([l, s], i) => { const x = 220 + i * 230; text(c, l, x, 810, 24, "#aaa", F.sans, "center", "700"); lamp(c, x, 850, 16, s, "#ff3a1a", "#2a2a2a"); });
  }

  /* ---------- Citroen Xsara WRC : planche grise, LCD vert (KM/H + RPM), voyants ---------- */
  function carXsara(c, d, th, t) {
    panel(c, "#3b3e44", "#24262a");
    rr(c, 60, 60, 1480, 780, 120); c.fillStyle = "#2c2f34"; c.fill(); c.strokeStyle = "#4a4e55"; c.lineWidth = 6; c.stroke();
    // LCD vert
    const g = c.createLinearGradient(0, 420, 0, 720); g.addColorStop(0, "#b8f06a"); g.addColorStop(1, "#8ed04a");
    rr(c, 380, 420, 840, 300, 14); c.fillStyle = g; c.fill(); c.strokeStyle = "#1a1c1f"; c.lineWidth = 10; c.stroke();
    text(c, "KM/H", 420, 470, 44, "#1d3a0e", F.mono, "left", "700"); text(c, "RPM", 1180, 470, 44, "#1d3a0e", F.mono, "right", "700");
    segNum(c, num(d.speed, 0), 420, 520, 70, 150, "#1d3a0e", "rgba(29,58,14,.12)", 0.25, 3);
    segNum(c, num(d.rpm, 0), 845, 520, 70, 150, "#1d3a0e", "rgba(29,58,14,.12)", 0.25, 4);
    // rapport dans le coin
    rr(c, 1260, 420, 200, 300, 14); c.fillStyle = "#0e1012"; c.fill();
    c.save(); c.shadowColor = "#b8f06a"; c.shadowBlur = 18; seg7(c, d.gear < 0 ? "R" : d.gear === 0 ? "N" : String(Math.min(9, d.gear || 0)), 1300, 460, 120, 220, "#b8f06a", "#151a10"); c.restore();
    // voyants
    const f = rf(d);
    lamp(c, 300, 190, 22, f > 0.85, "#21e05d"); lamp(c, 1300, 190, 22, f > 0.85, "#21e05d");
    [["ENGINE", "#e8e8ff", !d.paused], ["HTP", "#21e05d", d.lights], ["FUEL", "#ff7a1a", has(d.fuelLaps) && d.fuelLaps < 2], ["CHANGE", "#e8e8ff", shiftOn(d) && blink(t, 8)]]
      .forEach(([l, col, on], i) => { const x = 560 + i * 160; lamp(c, x, 290, 24, on, col, "#3a3a3a"); text(c, l, x, 345, 20, "#bbb", F.sans, "center", "700"); });
    sqLamp(c, 240, 480, 60, 90, f > 0.75, "#8ee04a"); sqLamp(c, 1100 + 360, 330, 0, 0, false, "#000");
    lamp(c, 1430, 330, 24, d.limiter, "#ffd21a", "#3a3a14"); lamp(c, 1430, 760, 24, d.water > 105 && blink(t, 3), "#ff2a1a", "#3a1414");
    sqLamp(c, 1380, 740, 0, 0, false, "#000");
  }

  /* ---------- Hyundai i20 N Rally2 : bandes vert/jaune + grand centre rouge, rapport vert anis geant, infos en bas ---------- */
  function carI20(c, d, th, t) {
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    const f = rf(d), S = 0.6, SH = 0.96, flash = f >= SH, fon = flash && blink(t, 10);
    const G = "#00e676", Y = "#ffff00", RD = "#ff0d4d";
    // bandes : vert (exterieur) puis jaune, allumees selon le regime, flash au shift
    const gOn = flash ? fon : f >= S, yOn = flash ? fon : f >= S + (SH - S) / 2;
    const band = (x, w, col, on) => { c.fillStyle = on ? col : mix(col); c.fillRect(x, 0, w, H); };
    const mix = col => col === G ? "#0b5a33" : "#6b6b00";
    band(150, 180, G, gOn); band(1270, 180, G, gOn);
    band(330, 180, Y, yOn); band(1090, 180, Y, yOn);
    c.fillStyle = flash && fon ? "#2f7bff" : RD; c.fillRect(510, 0, 580, H);
    // regime en haut
    text(c, num(d.rpm, 0), 800, 75, 92, "#ffffff", F.sans, "center", "800");
    // rapport geant (police large)
    c.save(); c.translate(800, 520); c.scale(1.3, 1); text(c, gearTxt(d.gear), 0, 0, 820, "#80ff00", F.sans, "center", "900"); c.restore();
    text(c, num(d.speed, 0) + " km/h", 800, 830, 84, "#ffffff", F.sans, "center", "800");
    if (d.limiter) text(c, "PIT", 800, 160, 50, blink(t, 3) ? "#ffff00" : "#000", F.cond, "center", "800");
  }

  // grand affichage ABS / SCT / repartition dans le style de chaque dash
  RSIM.POPSTYLE = Object.assign(RSIM.POPSTYLE || {}, {
    carI20: { font: F.sans, weight: 900, color: "#80ff00", bg: "#000", accent: "#ff0d4d" },
    car306: { font: F.mono, weight: 700, color: "#ff2a12", bg: "#050505", accent: "#ff2a12" },
    car208: { font: F.sans, weight: 700, color: "#ffffff", bg: "#000", accent: "#3fd0ff" },
    carPolo: { font: F.sans, weight: 800, color: "#ffe01a", bg: "#000", accent: "#ffe01a" },
    carS4: { font: F.cond, weight: 800, color: "#ff3a1a", bg: "#080808", accent: "#ffb21a" },
    carQuattro: { font: F.cond, weight: 800, color: "#efe6c8", bg: "#16171a", accent: "#ff6a1a" },
    carFabia: { font: F.sans, weight: 700, color: "#111111", bg: "#ff7a66", accent: "#2a0a06" },
    carIntegrale: { font: F.mono, weight: 700, color: "#3a0c00", bg: "#ff6a1a", accent: "#3a0c00" },
    carImpreza: { font: F.cond, weight: 800, color: "#e9dfb8", bg: "#0b0b0b", accent: "#f2e27a" },
    carXsara: { font: F.mono, weight: 700, color: "#1d3a0e", bg: "#b8f06a", accent: "#1d3a0e" },
  });
  const FAM = { carI20, car306, car208, carPolo, carS4, carQuattro, carFabia, carIntegrale, carImpreza, carXsara };
  Object.assign(RSIM.FAMILIES, FAM);
  RSIM.ASPECT = RSIM.ASPECT || {};
  Object.keys(FAM).forEach(k => RSIM.ASPECT[k] = [W, H]);
})();

;

/* ======================= simhub.js ======================= */
/* RSIM - affiche les dashboards SimHub importes (simhub/<id>/dash.json, converti par shimport.py).
   Rectangles, textes (polices du dash), images, jauges, calques + formules NCalc / JS de SimHub branchees sur la telemetrie RSIM. */
"use strict";
(function () {
  const W = 1600, H = 900, CACHE = {};

  /* ---------- proprietes SimHub -> telemetrie RSIM ---------- */
  const tempC = v => (typeof v === "number" && v > 200) ? v - 273.15 : v;
  let CUR = null;                                   // dash en cours de dessin (etat local : phares, modes...)
  const fmtClock = s => { if (!(s >= 0)) return "0:00.0"; const m = Math.floor(s / 60), r = s - m * 60; return m + ":" + (r < 10 ? "0" : "") + r.toFixed(1); };
  const RAWC = /^(currentplayertelemetry|playernativetelemetry|currentplayer|data|scoring\.mscoringinfo|graphics|physics|telemetry)\./;
  function prop(d, name) {
    const raw0 = String(name).match(/GameRawData\.(.+)$/i);
    if (raw0 && d.raw) {                                // donnees brutes du jeu (LMU : noms SimHub)
      const rk = raw0[1].toLowerCase().replace(RAWC, "");
      if (rk in d.raw) return d.raw[rk];
      if (rk === "lightsstage") return d.lightsStage || 0;
      if (rk === "tccut") return d.raw.mtccut || 0;
    }
    const lmu = String(name).match(/lmuDataPlugin\..*?\.([^.]+)$/i);
    if (lmu) {
      const r = d.raw || {}, x = lmu[1].toLowerCase();
      if (x === "currentvirtualenergy") return (r.mvirtualenergy || 0) * 100;
      if (x === "maxvirtualenergy") return 100;
      if (x === "vm_antilockbrakesystemmap") return d.abs || 0;
      if (x === "vm_tractioncontrolmap") return d.tc || 0;
      if (x === "vm_tractioncontrolpowercutmap") return r.mtccut || 0;
      if (x === "vm_tractioncontrolslipanglemap") return r.mtcslip || 0;
      if (x === "vm_engine_mixture") return d.map || 0;
      return 0;
    }
    const n = String(name).replace(/^DataCorePlugin\.GameData\.(NewData\.)?/, "").replace(/^DataCorePlugin\.Computed\./, "")
      .replace(/^GameRawData\./, "").trim();
    const k = n.toLowerCase(), mr = d.maxRpm > 500 ? d.maxRpm : 8000, rpm = d.rpm || 0;
    switch (k) {
      case "rpms": case "rpm": return rpm;
      case "maxrpm": case "carsettings_maxrpm": return mr;
      case "gear": return d.gear < 0 ? "R" : d.gear === 0 ? "N" : String(d.gear || "N");
      case "speedkmh": case "speedlocal": case "speed": return d.speed || 0;
      case "speedmph": return (d.speed || 0) * 0.621371;
      case "carsettings_currentdisplayedrpmpercent": case "carsettings_rpmpercent": case "rpmpercent": return Math.max(0, Math.min(100, rpm / mr * 100));
      case "carsettings_currentgearredlinerpm": case "carsettings_redlinerpm": return d.shiftRpm > 0 ? d.shiftRpm : mr * 0.97;
      case "throttle": return (d.throttle || 0) * 100;
      case "brake": return (d.brake || 0) * 100;
      case "clutch": return (d.clutch || 0) * 100;
      case "watertemperature": return tempC(d.water) || 0;
      case "oiltemperature": return tempC(d.oil) || 0;
      case "turbo": case "turbobar": case "turbopercent": return d.turbo || 0;
      case "brakebias": return d.bb || 0;
      case "tracklength": return d.trackLen || 0;
      case "stintodo": case "sessionodo": case "trackpositionmeters": return (d.lapPct || 0) * (d.trackLen || 0);
      case "distancetofinish": case "distancetogo": return d.trackLen ? (1 - (d.lapPct || 0)) * d.trackLen : 0;
      case "trackpositionpercent": return (d.lapPct || 0) * 100;
      case "fuel": return d.fuel || 0;
      case "fuelpercent": return d.fuelCap > 0 ? d.fuel / d.fuelCap * 100 : 0;
      case "maxfuel": return d.fuelCap || 0;
      case "position": return d.pos || 0;
      case "currentlap": return d.lap || 0;
      case "currentlaptime": return d.cur || 0;
      case "lastlaptime": return d.last || 0;
      case "bestlaptime": return d.best || 0;
      case "tclevel": case "tc": return d.tc || 0;
      case "abslevel": case "abs": return d.abs || 0;
      case "tcactive": return d.tcActive ? 1 : 0;
      case "absactive": return d.absActive ? 1 : 0;
      case "pitlimiteron": return d.limiter ? 1 : 0;
      case "enginemap": return d.map || 0;
      case "carmodel": case "carid": return d.car || "";
      case "trackname": return d.track || "";
      case "gamename": return d.game || "";
      case "gamerunning": case "gameinmenu": return k === "gamerunning" ? 1 : 0;
      case "isinpit": return d.game === "Le Mans Ultimate" ? (d.inPit ? 1 : 0) : d.paused ? 1 : 0;
      case "ispaused": return d.paused ? 1 : 0;
      case "steeringangle": case "steer": return d.steer || 0;
      case "exhausttemperature": case "exhausttemp": return d.exhaustT || 0;
      case "turnindicatorleft": case "directionlightsleft": return d.blinkL ? 1 : 0;
      case "turnindicatorright": case "directionlightsright": return d.blinkR ? 1 : 0;
      case "headlights": return prop(d, "rsim.lights");
      case "highbeam": case "highbeams": return (d.lightsStage || 0) >= 2 ? 1 : 0;
      case "airtemperature": return d.airT || 0;
      case "roadtemperature": return d.roadT || 0;
      case "flag_green": return d.flagGreen ? 1 : 0;
      case "flag_yellow": return d.flagYellow ? 1 : 0;
      case "flag_blue": return d.flagBlue ? 1 : 0;
      case "completedlaps": return d.lapsDone != null ? d.lapsDone : Math.max(0, (d.lap || 0) - 1);
      case "currentsectorindex": return d.sector || 0;
      case "sessiontypename": return d.sessionName || d.session || "";
      case "sessiontimeleft": return d.sessionLeft || 0;
      case "trackcode": return d.track || "";
      case "isinpitlane": return d.pitLane || d.inPit ? 1 : 0;
      case "isinpitsince": return 0;
      case "fuel_lastlapconsumption": case "fuel_litersperlap": case "fuel_currentlapconsumption": return d.fuelPerLap || 0;
      case "fuel_remaininglaps": return d.fuelLaps || (d.fuelPerLap > 0 ? d.fuel / d.fuelPerLap : 0);
      case "fuel_remainingtime": return d.fuelPerLap > 0 && d.best ? d.fuel / d.fuelPerLap * d.best : 0;
      case "persistanttrackerplugin.sessionbestlivedeltaseconds": case "livedeltatobest": case "persistanttrackerplugin.sessionbestlastlapdelta":
      case "bestsplitdelta": case "selfsplitdelta": return d.delta || 0;
      case "persistanttrackerplugin.estimatedlaptime": case "persistanttrackerplugin.estimatedlaptime_sessionbestbased":
      case "persistanttrackerplugin.estimatedlaptime_alltimebestbased": case "persistanttrackerplugin.estimatedlaptime_sessionbestbasedsimhub":
        return d.best ? d.best + (d.delta || 0) : 0;
      case "playerleaderboardposition": return d.pos || 0;
      case "opponentscount": return 0;
      case "leaderboardopponentname": return "";
      case "currentgame": case "datacoreplugin.currentgame": return d.game || "";
      case "braketemperaturefrontleft": return tempC((d.brakeT || [])[0]) || 0;
      case "braketemperaturefrontright": return tempC((d.brakeT || [])[1]) || 0;
      case "braketemperaturerearleft": return tempC((d.brakeT || [])[2]) || 0;
      case "braketemperaturerearright": return tempC((d.brakeT || [])[3]) || 0;
      case "tyrepressurefrontleft": return ((d.tyreP || [])[0] || 0) * 14.5038;     // psi comme SimHub par defaut
      case "tyrepressurefrontright": return ((d.tyreP || [])[1] || 0) * 14.5038;
      case "tyrepressurerearleft": return ((d.tyreP || [])[2] || 0) * 14.5038;
      case "tyrepressurerearright": return ((d.tyreP || [])[3] || 0) * 14.5038;
      case "tyrepressureunit": return "psi";
      case "tyrewearfrontleft": return (1 - ((d.tyreWear || [])[0] || 1)) * 100;
      case "tyrewearfrontright": return (1 - ((d.tyreWear || [])[1] || 1)) * 100;
      case "tyrewearrearleft": return (1 - ((d.tyreWear || [])[2] || 1)) * 100;
      case "tyrewearrearright": return (1 - ((d.tyreWear || [])[3] || 1)) * 100;
      case "tyreswearavg": return (d.tyreWear || []).length ? (1 - d.tyreWear.reduce((a, b) => a + b, 0) / d.tyreWear.length) * 100 : 0;
      case "tyrestemperatureavg": return (d.tyreT || []).length ? d.tyreT.reduce((a, b) => a + b, 0) / d.tyreT.length : 0;
      case "carsettings_rpmredlinereached": return d.limiter || (d.maxRpm > 500 && rpm >= (d.shiftRpm > 0 ? d.shiftRpm : mr * 0.97)) ? 1 : 0;
      case "fuellow": return d.fuelCap > 0 && d.fuel / d.fuelCap < 0.1 ? 1 : 0;
      case "turbokpa": return d.turbo ? Math.round((1 + d.turbo) * 100) : 100;
      // pas envoyes par le jeu : estimations realistes a partir du regime / temperature
      case "oilpressure": return rpm > 300 ? 1.2 + Math.min(1, rpm / mr) * 4.8 : 0;
      case "waterpressure": { const w = tempC(d.water) || 20; return rpm > 300 ? 0.05 + Math.max(0, Math.min(1, (w - 20) / 80)) * 1.2 : 0; }
      case "engineon": case "enginestarted": case "engineignitionon": case "ignitionon": return rpm > 300 ? 1 : 0;
      case "blinkphase": return Math.floor(performance.now() / 400) % 2;
      // etats RSIM (touches sur le dash)
      case "lightson": case "rsim.lights": {
        const g = (d.lightsStage || 0) > 0 || !!d.lights;
        if (CUR) { if (g) CUR.gameLights = true; if (CUR.gameLights) return g ? 1 : 0; return CUR.vars.lights ? 1 : 0; }
        return g ? 1 : 0; }
      case "rsim.topmode": return CUR ? (CUR.vars.topMode || 0) : 0;
      case "rsim.wiper": case "wiper": return d.wiper || 0;
      case "stagetime": case "rsim.stagetime": return CUR && CUR.startAt ? (CUR.started ? (performance.now() - CUR.startAt) / 1000 : CUR.lastStage || 0) : 0;
      case "stagetimetext": return fmtClock(prop(d, "rsim.stagetime"));
      default: return 0;
    }
  }

  /* ---------- formules NCalc -> JS ---------- */
  const F = {
    abs: Math.abs, round: (v, n) => { const m = Math.pow(10, n || 0); return Math.round(v * m) / m; }, floor: Math.floor, ceiling: Math.ceil,
    sqrt: Math.sqrt, max: Math.max, min: Math.min, truncate: Math.trunc, isnull: (a, b) => (a === null || a === undefined || a === "") ? b : a,
    format: (v, f) => fmt(v, f), tostring: v => String(v), isnumber: v => typeof v === "number", pow: Math.pow,
    timespantoseconds: v => Number(v) || 0, tonumber: v => Number(v) || 0, todouble: v => Number(v) || 0, toint: v => Math.trunc(Number(v) || 0),
    // classement / adversaires : pas encore envoyes par RSIM
    driverbestlap: () => 0, driverlastlap: () => 0, drivername: () => "", repeatindex: () => 0,
    getopponentleaderboardposition_playerclassonly: () => 0, getplayerleaderboardposition: () => 0,
    contains: (a, b) => String(a).includes(String(b)), startswith: (a, b) => String(a).startsWith(String(b)),
    len: v => String(v).length, padleft: (v, n, c) => String(v).padStart(n, c || " "), padright: (v, n, c) => String(v).padEnd(n, c || " "),
    _: n => F[n] || (() => 0),
  };
  function fmtTime(v, f) {          // format TimeSpan SimHub : m\:ss\.fff, hh\:mm\:ss ...
    const neg = v < 0; v = Math.abs(v);
    const h = Math.floor(v / 3600), mi = Math.floor(v / 60) % 60, sec = Math.floor(v) % 60, fr = v - Math.floor(v);
    let out = "", i = 0;
    while (i < f.length) {
      const c = f[i];
      if (c === "\\") { out += f[i + 1] || ""; i += 2; continue; }
      let n = 1; while (f[i + n] === c) n++;
      const p2 = (x, k) => String(x).padStart(k, "0");
      if (c === "h") out += p2(h, n); else if (c === "m") out += p2(h * 60 > 0 && !/h/.test(f) ? mi + h * 60 : mi, n);
      else if (c === "s") out += p2(sec, n); else if (c === "f" || c === "F") out += String(Math.floor(fr * Math.pow(10, n))).padStart(n, "0");
      else out += f.slice(i, i + n);
      i += n;
    }
    return (neg ? "-" : "") + out;
  }
  function compile(b) {
    if (!b) return null;
    try {
      if (b.js) {
        const body = /\breturn\b/.test(b.js) ? b.js : "return (" + b.js + ");";
        const fn = new Function("$prop", "d", "root", "isnull", "format", "timespantoseconds", body);
        const R = {};                                   // "root" de SimHub : memoire propre a chaque formule
        return (d, K, CH) => fn(n => prop(d, n), d, R, F.isnull, F.format, v => Number(v) || 0);
      }
      let s = String(b.e).replace(/\r?\n/g, " ");
      s = s.replace(/\[([^\]]+)\]/g, (m, n) => "P(" + JSON.stringify(n) + ")");
      s = s.replace(/\bif\s*\(/gi, "IF(").replace(/\band\b/gi, "&&").replace(/\bor\b/gi, "||").replace(/\bnot\b/gi, "!");
      s = s.replace(/<>/g, "!=").replace(/([^<>=!])=(?!=)/g, "$1==");
      s = s.replace(/\bChanged\s*\(/gi, "CH(K,");
      s = s.replace(/(^|[^.\w])([A-Za-z_]\w*)\s*\(/g, (m, pre, f) => ["IF", "CH", "P"].includes(f) ? m : pre + "F._(" + JSON.stringify(f.toLowerCase()) + ")(");
      const fn = new Function("P", "IF", "CH", "K", "F", "return (" + s + ");");
      return (d, K, CH) => fn(n => prop(d, n), (c, a, x) => c ? a : x, CH, K, F);
    } catch (e) { console.warn("SimHub formule:", b, e); return () => 0; }
  }
  function fmt(v, f) {
    if (typeof v !== "number" || !isFinite(v)) return v === undefined || v === null ? "" : String(v);
    if (!f) { const av = Math.abs(v); return av >= 100 ? String(Math.round(v)) : av >= 10 ? String(Math.round(v * 10) / 10) : String(Math.round(v * 100) / 100); }   // pas de format : pas de decimales inutiles (regime lisse...)
    f = String(f).replace(/^\{0:?/, "").replace(/\}$/, "");
    if (/^[hmsf]/i.test(f) && /\\|[sf]/.test(f)) return fmtTime(v, f);
    const m = f.match(/^(0*)(?:\.(0+|#+))?/); if (!m) return String(v);
    const dec = m[2] ? m[2].length : 0, ints = Math.max(1, m[1].length);
    let s = Math.abs(v).toFixed(dec); let [a, b2] = s.split(".");
    while (a.length < ints) a = "0" + a;
    return (v < 0 ? "-" : "") + a + (b2 ? "." + b2 : "");
  }
  const lerpCol = (a, b, k) => {
    const pa = hexA(a), pb = hexA(b);
    return "rgba(" + [0, 1, 2].map(i => Math.round(pa[i] + (pb[i] - pa[i]) * k)).join(",") + "," + (pa[3] + (pb[3] - pa[3]) * k).toFixed(3) + ")";
  };
  const hexA = c => { const h = String(c || "#FFFFFFFF").replace("#", ""); const H8 = h.length === 8 ? h : "FF" + h;
    return [parseInt(H8.slice(2, 4), 16), parseInt(H8.slice(4, 6), 16), parseInt(H8.slice(6, 8), 16), parseInt(H8.slice(0, 2), 16) / 255]; };
  function gradCol(g, v) {
    const [v0, c0, vm, cm, v1, c1] = g; v = Number(v) || 0;
    if (vm !== null && vm !== undefined) {
      if (v <= vm) return lerpCol(c0, cm, Math.max(0, Math.min(1, (v - v0) / ((vm - v0) || 1))));
      return lerpCol(cm, c1, Math.max(0, Math.min(1, (v - vm) / ((v1 - vm) || 1))));
    }
    return lerpCol(c0, c1, Math.max(0, Math.min(1, (v - v0) / ((v1 - v0) || 1))));
  }
  const NAMED = { orange: "#FFA500", red: "#FF0000", lime: "#00FF00", green: "#008000", yellow: "#FFFF00", blue: "#0000FF", white: "#FFFFFF",
    cyan: "#00FFFF", magenta: "#FF00FF", purple: "#800080", black: "#000000", gray: "#808080", grey: "#808080" };
  const ledCol = c => NAMED[String(c).toLowerCase()] || (String(c).startsWith("#") ? argb(c) : c);
  const argb = c => {
    if (!c || typeof c !== "string") return null;
    const h = c.replace("#", "");
    if (h.length === 8) return "rgba(" + parseInt(h.slice(2, 4), 16) + "," + parseInt(h.slice(4, 6), 16) + "," + parseInt(h.slice(6, 8), 16) + "," + (parseInt(h.slice(0, 2), 16) / 255).toFixed(3) + ")";
    return "#" + h;
  };

  /* ---------- chargement ---------- */
  function load(id) {
    if (CACHE[id]) return CACHE[id];
    const C = CACHE[id] = { ready: false, imgs: {}, fontMap: {}, err: "", vars: {} };
    try { C.vars = JSON.parse(localStorage.getItem("shv:" + id) || "{}"); } catch (e) { }
    const pc = (window.RSIMAPI && RSIMAPI.url && !RSIMAPI.servedByAgent && !RSIMAPI.offline) ? RSIMAPI.url("") : "";   // appli (pages embarquees) : les dashs SimHub sont sur le PC
    const base = pc + "simhub/" + encodeURIComponent(id) + "/";
    let U = f => base + f;                                    // hors-ligne (apercu) : dash embarque en un seul fichier -> data: URI
    (window.RSIMOFF && RSIMOFF.simhub ? RSIMOFF.simhub(id) : Promise.resolve(null)).then(F => {
      if (F) U = f => F[f] || base + f;
      return Promise.all([F && F["dash.json"] ? F["dash.json"] : fetch(base + "dash.json").then(r => r.json()),
        F && F["rsim.json"] ? F["rsim.json"] : fetch(base + "rsim.json").then(r => r.ok ? r.json() : {}).catch(() => ({}))]);
    }).then(async ([ds, info]) => {
      const bind = (info && info.bind) || {};
      const fams = Object.keys(ds.fonts || {});
      await Promise.all(fams.map(async (fam, i) => {
        const alias = "SH_" + id + "_" + i;
        try { const ff = new FontFace(alias, "url(" + U(ds.fonts[fam]) + ")"); await ff.load(); document.fonts.add(ff); C.fontMap[fam] = alias; } catch (e) { }
      }));
      Object.entries(ds.images || {}).forEach(([n, fn]) => { const im = new Image(); im.src = U(fn); C.imgs[n] = im; });
      const prep = items => items.forEach(it => {
        const o = it.n && bind[it.n];                       // branchements RSIM (donnees reelles) par nom d'element
        if (o) Object.assign(it, o);
        if (it.opb) it._op = compile(it.opb);
        if (it.vis) it._vis = compile(it.vis);
        if (it.txt) it._txt = compile(it.txt);
        if (it.valb) it._val = compile(it.valb);
        if (it.colb) it._col = compile(it.colb);
        if (it.bgb) it._bg = compile(it.bgb);
        if (it.imgb) it._img = compile(it.imgb);
        it._k = Math.random().toString(36).slice(2);
        if (it.ch) prep(it.ch);
      });
      Object.entries((info && info.add) || {}).forEach(([si, its]) => { const sc = ds.screens[+si]; if (sc) sc.items.push(...its.map(it => Object.assign(it, { _added: true }))); });   // commandes ajoutees par RSIM
      ds.screens.forEach(s => prep(s.items));
      ds.screens.forEach(sc => sc._box = contentBox(ds, sc));
      C.ds = ds; C.info = info || {}; C.ready = true;
    }).catch(e => { C.err = (window.RSIMAPI && RSIMAPI.offline) ? "Dash SimHub pas encore copié sur le téléphone — ouvre l'appli une fois avec le PC allumé" : "Dash SimHub introuvable"; });
    return C;
  }

  /* ---------- zone utile : on recadre sur le contenu pour que le dash remplisse tout l'ecran ---------- */
  function contentBox(ds, scr) {
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, full = false;
    const add = it => { if (!(it.w > 0 && it.h > 0)) return;
      const visible = it.t !== "rect" || (it.bg && !/^#00/i.test(it.bg)) || it.bd || it.bgb;
      if (!visible || it.hide) return;
      if (it.w >= ds.w * 0.98 && it.h >= ds.h * 0.98) { if (it.t === "img" || it.t === "gauge") full = true; return; }   // fond uni : ne compte pas ; image / aiguille plein ecran = vrai contenu (cadrans en calques PNG)
      x0 = Math.min(x0, it.x); y0 = Math.min(y0, it.y); x1 = Math.max(x1, it.x + it.w); y1 = Math.max(y1, it.y + it.h); };
    const walk = items => items.forEach(it => it.t === "layer" ? walk(it.ch || []) : add(it));
    walk(scr.items);
    if (full || !(x1 > x0 && y1 > y0)) return [0, 0, ds.w, ds.h];
    x0 = Math.max(0, x0); y0 = Math.max(0, y0); x1 = Math.min(ds.w, x1); y1 = Math.min(ds.h, y1);
    if ((x1 - x0) * (y1 - y0) > ds.w * ds.h * 0.92) return [0, 0, ds.w, ds.h];   // deja plein ecran
    if ((x1 - x0) < ds.w * 0.7 || (y1 - y0) < ds.h * 0.7) return [0, 0, ds.w, ds.h];      // recadrage trop fort = dash mal compris : on montre tout (comme SimHub)
    return [x0, y0, x1 - x0, y1 - y0];
  }

  /* ---------- rendu ---------- */
  const CHG = {};
  function CH(K, ms, v) {
    const now = performance.now(), s = CHG[K];
    if (!s) { CHG[K] = { v, at: -1e9 }; return false; }
    if (s.v !== v) { s.v = v; s.at = now; }
    return now - s.at < ms;
  }
  function val(fn, d, it, dflt) { try { return fn ? fn(d, it._k, CH) : dflt; } catch (e) { return dflt; } }

  function drawItems(c, C, items, d, t) {
    for (const it of items) {
      if (it.hide) continue;
      if (it._vis && !val(it._vis, d, it, true)) continue;
      c.save();
      if (it._op) c.globalAlpha *= Math.max(0, Math.min(1, Number(val(it._op, d, it, 100)) / 100));
      else if (it.op !== undefined) c.globalAlpha *= it.op;
      const { x, y, w, h } = it;
      if (it.t === "layer") { drawItems(c, C, it.ch || [], d, t); c.restore(); continue; }
      const bg = it.t === "gauge" ? null : it._bg ? argb(val(it._bg, d, it, it.bg)) : argb(it.bg);   // jauge : pas de fond (souvent un cache)
      if (bg) { c.fillStyle = bg; if (it.r) { c.beginPath(); c.roundRect(x, y, w, h, it.r); c.fill(); } else c.fillRect(x, y, w, h); }
      if (it.bd && it.r) {                                   // bordure arrondie
        const lw = Math.max(...it.bd); c.lineWidth = lw; c.strokeStyle = argb(it.bdc) || "#fff";
        c.beginPath(); c.roundRect(x + lw / 2, y + lw / 2, w - lw, h - lw, Math.max(0, it.r - lw / 2)); c.stroke();
      } else if (it.bd) {
        const [bt, br, bb, bl] = it.bd; c.fillStyle = argb(it.bdc) || "#fff";
        if (bt) c.fillRect(x, y, w, bt); if (bb) c.fillRect(x, y + h - bb, w, bb); if (bl) c.fillRect(x, y, bl, h); if (br) c.fillRect(x + w - br, y, br, h);
      }
      if (it.t === "rect") {
      } else if (it.t === "text") {
        let s = it._txt ? val(it._txt, d, it, it.text) : it.text;
        if (it.txt && it.txt.f) s = fmt(s, it.txt.f); else if (typeof s === "number") s = fmt(s, null);
        if (it.maxLen && String(s).length > it.maxLen) s = String(s).slice(0, it.maxLen);   // ne sort pas de la case
        const fam = C.fontMap[it.font] ? '"' + C.fontMap[it.font] + '"' : '"' + it.font + '", Arial, sans-serif';
        c.font = (it.it ? "italic " : "") + (it.fw || 400) + " " + it.size + "px " + fam;
        if (it.pre || it.post) s = (it.pre || "") + s + (it.post || "");
        c.fillStyle = it._col ? (it.colb.grad ? gradCol(it.colb.grad, val(it._col, d, it, 0)) : argb(val(it._col, d, it, it.col))) : (argb(it.col) || "#fff");
        c.textAlign = it.ha === 1 ? "center" : it.ha === 2 ? "right" : "left";
        // comme WPF : on place la ligne de texte entiere (hauteur ascendante + descendante de la police), pas le dessin des lettres
        c.textBaseline = "alphabetic";
        const str = String(s ?? ""), m = c.measureText(str || "0");
        const asc = m.fontBoundingBoxAscent || it.size * 0.9, dsc = m.fontBoundingBoxDescent || it.size * 0.25;
        const tx = it.ha === 1 ? x + w / 2 : it.ha === 2 ? x + w : x;
        let ty = it.va === 0 ? y + asc : it.va === 2 ? y + h - dsc : y + h / 2 + (asc - dsc) / 2;
        if (it.va === 1 && (C.info || {}).glyphCenter) {          // police aux metriques bizarres (LCD) : on centre le dessin des chiffres dans la case
          const g = c.measureText("0"); ty = y + h / 2 + (g.actualBoundingBoxAscent - g.actualBoundingBoxDescent) / 2; }
        c.fillText(str, tx, ty);
      } else if (it.t === "dial") {                          // repere qui tourne (molette d'essuie-glace...)
        const n = it.steps || 4, v = Math.max(0, Math.min(n - 1, Number(val(it._val, d, it, 0)) || 0));
        const a = ((it.a0 ?? -60) + ((it.a1 ?? 60) - (it.a0 ?? -60)) * v / Math.max(1, n - 1) - 90) * Math.PI / 180;
        const cx = x + w / 2, cy = y + h / 2, r = Math.min(w, h) / 2;
        const col = argb(it.col) || "#fff";
        if (it.style === "dot") {                              // point blanc sur la molette + positions ecrites autour
          c.fillStyle = col; c.shadowColor = "rgba(0,0,0,.8)"; c.shadowBlur = 4;
          const pp = dialPts(it), cur = pp[Math.round(v)] || pp[0];
          c.beginPath(); c.arc(cur[0], cur[1], r * 0.11, 0, Math.PI * 2); c.fill(); c.shadowBlur = 0;
          c.font = "700 " + Math.round(r * 0.34) + "px Arial"; c.textAlign = "center"; c.textBaseline = "middle";
          for (let i = 0; i < n; i++) { const ai = ((it.a0 ?? -60) + ((it.a1 ?? 60) - (it.a0 ?? -60)) * i / Math.max(1, n - 1) - 90) * Math.PI / 180;
            c.fillStyle = i === Math.round(v) ? col : "rgba(255,255,255,.55)"; c.fillText(String(i), cx + Math.cos(ai) * r * (it.lr || 1.22), cy + Math.sin(ai) * r * (it.lr || 1.22)); }
        } else {
          c.strokeStyle = col; c.lineWidth = r * 0.16; c.lineCap = "round";
          c.beginPath(); c.moveTo(cx + Math.cos(a) * r * 0.25, cy + Math.sin(a) * r * 0.25); c.lineTo(cx + Math.cos(a) * r * 0.85, cy + Math.sin(a) * r * 0.85); c.stroke();
          if (it.label) { c.font = "700 " + Math.round(r * 0.55) + "px Arial"; c.fillStyle = col; c.textAlign = "center"; c.textBaseline = "middle";
            c.fillText(String(Math.round(v)), cx + (it.lx || 0), cy + (it.ly ?? -r * 1.45)); }
        }
      } else if (it.t === "glow") {                          // halo quand c'est allume (bouton des phares...)
        if (val(it._val, d, it, 0) || window.RSIM_PLACE) { const cx = x + w / 2, cy = y + h / 2, r = Math.min(w, h) / 2, g = c.createRadialGradient(cx, cy, r * 0.2, cx, cy, r * 1.3);
          const col = it.col || "#21e05d"; g.addColorStop(0, col); g.addColorStop(1, "rgba(0,0,0,0)");
          c.globalAlpha *= 0.85; c.fillStyle = g; c.beginPath(); c.arc(cx, cy, r * 1.3, 0, Math.PI * 2); c.fill(); }
      } else if (it.t === "leds") {
        const segs = it.segs || [], n = segs.length, mr = d.shiftRpm > 0 ? d.shiftRpm : (d.maxRpm > 500 ? d.maxRpm * 0.97 : 7500);
        const pct = (d.rpm || 0) / mr * 100, red = pct >= 100, bl = red && it.blink && Math.floor(performance.now() / 125) % 2 === 0;
        const gap = 6, sz = it.vert ? Math.min(w, (h - gap * (n - 1)) / n) : Math.min(h, (w - gap * (n - 1)) / n), r = sz / 2;
        segs.forEach((sg, i) => {
          const cx = it.vert ? x + w / 2 : x + r + i * ((w - sz) / Math.max(1, n - 1)), cy = it.vert ? y + h - r - i * ((h - sz) / Math.max(1, n - 1)) : y + h / 2;
          const on = red ? !bl : pct >= sg[0], col = red && sg[2] ? ledCol(sg[2]) : ledCol(sg[1]);
          c.beginPath(); c.arc(cx, cy, r * 0.92, 0, Math.PI * 2); c.fillStyle = on ? col : "#7f7f7f"; c.fill();
          c.lineWidth = r * 0.16; c.strokeStyle = on ? "rgba(255,255,255,.35)" : "#a9a9a9"; c.stroke();
        });
      } else if (it.t === "img") {
        let nm = it._img ? val(it._img, d, it, it.img) : it.img;
        if (it.toggle) { it._tg = it._tg || compile(it.toggle.b); nm = val(it._tg, d, it, false) ? it.toggle.on : it.toggle.off; }
        const im = C.imgs[nm];
        const tint = it.tintb ? (it._tint = it._tint || compile(it.tintb), val(it._tint, d, it, "")) : "";
        if (im && im.complete && im.naturalWidth && tint) {       // icone recoloree (ex : phares allumes en vert)
          const off = C.off || (C.off = document.createElement("canvas")); off.width = Math.ceil(w); off.height = Math.ceil(h);
          const o = off.getContext("2d"); o.clearRect(0, 0, off.width, off.height); o.drawImage(im, 0, 0, w, h);
          o.globalCompositeOperation = "multiply"; o.fillStyle = argb(tint) || tint; o.fillRect(0, 0, w, h);   // blanc -> couleur, noir reste noir
          o.globalCompositeOperation = "destination-in"; o.drawImage(im, 0, 0, w, h); o.globalCompositeOperation = "source-over";
          c.drawImage(off, x, y, w, h);
        } else if (im && im.complete && im.naturalWidth) c.drawImage(im, x, y, w, h);
        else if (/^library:.*indicat/i.test(nm || "")) {          // icones clignotant de la bibliotheque SimHub : fleche rouge
          const right = /right|rechts|droite/i.test((it.n || "") + nm) || (!/left|links|gauche/i.test(it.n || "") && x + w / 2 > (C.ds.w || 1280) / 2);
          const cx = x + w / 2, cy = y + h / 2, s = Math.min(w, h) * 0.42;
          const on = (right ? d.blinkR : d.blinkL) && Math.floor(performance.now() / 400) % 2 === 1;   // meme rythme que [BlinkPhase]
          if (on) { c.globalAlpha = 1; c.shadowColor = "#21e05d"; c.shadowBlur = 18; }
          c.fillStyle = on ? "#21e05d" : /green|vert/i.test(nm) ? "#19c819" : "#e01010"; c.beginPath();
          const dx = right ? 1 : -1;
          c.moveTo(cx + dx * s, cy); c.lineTo(cx, cy - s * 0.75); c.lineTo(cx, cy - s * 0.3); c.lineTo(cx - dx * s, cy - s * 0.3);
          c.lineTo(cx - dx * s, cy + s * 0.3); c.lineTo(cx, cy + s * 0.3); c.lineTo(cx, cy + s * 0.75); c.closePath(); c.fill();
        }
      } else if (it.t === "gauge") {
        const v = Number(it._val ? val(it._val, d, it, it.val) : it.val) || 0, f = Math.max(0, Math.min(1, (v - it.min) / ((it.max - it.min) || 1)));
        const bim = it.bimg && C.imgs[it.bimg];                 // image de fond de la jauge (ex : arc allume), toujours entiere
        if (bim && bim.complete && bim.naturalWidth) c.drawImage(bim, x, y, w, h);
        const im = it.gimg && C.imgs[it.gimg], fromEnd = it.align === 1 || it.align === 2 || (it.align === undefined && it.min > it.max);   // rempli depuis l'autre bout
        c.beginPath();
        if (it.arc) {                                          // compte-tours en arc : la limite suit les rayons (perpendiculaire a la courbe)
          const { cx, cy, r } = it.arc, xb = fromEnd ? x + w * (1 - f) : x + w * f;
          const th = -Math.acos(Math.max(-1, Math.min(1, (xb - cx) / r)));
          c.rect(x, y, w, h); c.clip(); c.beginPath(); c.moveTo(cx, cy);
          if (fromEnd) c.arc(cx, cy, r * 3, th, Math.PI * 0.35); else c.arc(cx, cy, r * 3, Math.PI * 0.65, th + Math.PI * 2);
          c.closePath();
        } else if (it.orient === 1) { if (fromEnd) c.rect(x, y, w, h * f); else c.rect(x, y + h * (1 - f), w, h * f); }
        else { if (fromEnd) c.rect(x + w * (1 - f), y, w * f, h); else c.rect(x, y, w * f, h); }
        c.clip();
        if (im && im.complete && im.naturalWidth) c.drawImage(im, x, y, w, h);
        else { c.fillStyle = argb(it.gcol) || "#f00"; c.fillRect(x, y, w, h); }
      }
      c.restore();
    }
  }

  // ecran a afficher : jeu ferme -> attente ; avant le "GO" -> ecran route ; speciale lancee -> ecran de course
  function pickScreen(C, d, th) {
    if (th.screen !== undefined && th.screen !== null) return th.screen;
    const inf = C.info || {}, run = inf.run || 0;
    if (d.connected === false || !d.car) return inf.idle !== undefined && inf.idle !== null ? inf.idle : (inf.pre ?? run);
    if (inf.pre === undefined || inf.pre === null) return run;
    const key = (d.car || "") + "|" + (d.track || "");
    if (C.key !== key) { C.key = key; C.started = false; }
    if (typeof d.cur === "number") C.hasCur = true;
    const pct = typeof d.lapPct === "number" ? d.lapPct : null, spd = d.speed || 0;
    const was = C.started;
    if ((d.cur || 0) > 0.05 || (pct !== null && pct > 0.002) || (spd > 3 && !d.paused)) C.started = true;   // chrono lance / on avance sur la speciale
    else if ((pct === null || pct <= 0.0005) && spd < 1 && !((d.cur || 0) > 0)) C.started = false;          // retour au depart (nouvelle speciale, recommencer)
    if (C.started && !was) C.startAt = performance.now();
    if (!C.started && was && C.startAt) C.lastStage = (performance.now() - C.startAt) / 1000;
    return C.started ? run : inf.pre;
  }

  function simhub(c, d, th, t) {
    th = th || {};
    const C = load(th.sh || ""); CUR = C; C.vars = C.vars || {};
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    if (!C.ready) { text(c, C.err || "Chargement du dash SimHub…", W / 2, H / 2, 40, "#888", FONTS.sans); return; }
    const ds = C.ds, sc = ds.screens[Math.min(ds.screens.length - 1, pickScreen(C, d, th))];
    const [bx, by, bw, bh] = th.full === false || sc.ingame === false ? [0, 0, ds.w, ds.h] : (sc._box || [0, 0, ds.w, ds.h]);
    c.save(); c.scale(W / bw, H / bh); c.translate(-bx, -by);
    c.fillStyle = argb(sc.bg && !String(sc.bg).toUpperCase().startsWith("#00") ? sc.bg : ds.bg) || "#000"; c.fillRect(0, 0, ds.w, ds.h);
    drawItems(c, C, sc.items, d, t);
    c.restore();
    C.geo = { sc, bx, by, sx: W / bw, sy: H / bh, d };
  }
  /* ---------- touches sur le dash : "tap" (1 appui) / "dtap" (double appui) definis dans rsim.json -> bind ---------- */
  function tap(th, X, Y) {
    const C = CACHE[(th || {}).sh || ""]; if (!C || !C.geo) return null;
    const g = C.geo, x = X / g.sx + g.bx, y = Y / g.sy + g.by, now = performance.now();
    let hit = null;
    const walk = items => { for (const it of items) { if (it.hide) continue;
      if (it._vis) { try { if (!it._vis(g.d, it._k, CH)) continue; } catch (e) { } }
      if (it.t === "layer") walk(it.ch || []);
      else if ((it.tap || it.dtap) && x >= it.x && x <= it.x + it.w && y >= it.y && y <= it.y + it.h) hit = it; } };
    walk(g.sc.items);
    if (!hit) return null;
    const dbl = hit._lastTap && now - hit._lastTap < 380; hit._lastTap = dbl ? 0 : now;
    const spec = dbl && hit.dtap ? hit.dtap : (!dbl || !hit.dtap ? hit.tap : null);
    if (!spec) return [];
    const send = [];
    String(spec).split("|").forEach(a => {
      if (a.startsWith("toggle:")) { const k = a.slice(7); C.vars[k] = C.vars[k] ? 0 : 1; try { localStorage.setItem("shv:" + th.sh, JSON.stringify(C.vars)); } catch (e) { } }
      else if (a) send.push(a);
    });
    return send;
  }
  /* ---------- grand affichage quand on change ABS / TC / repartition : avec le calque "BIAS" du dash s'il en a un ---------- */
  function popupLayer(items) {
    for (const it of items) {
      if (it.t === "layer" && it.vis && /changed\s*\(/i.test(it.vis.e || "")) return it;
      if (it.t === "layer") { const r = popupLayer(it.ch || []); if (r) return r; }
    }
    return null;
  }
  function biggestText(items) {
    let best = null;
    const walk = its => its.forEach(it => { if (it.t === "layer") walk(it.ch || []); else if (it.t === "text" && (!best || it.size > best.size)) best = it; });
    walk(items); return best;
  }
  function popup(c, th, pop, W_, H_) {
    const C = CACHE[(th || {}).sh || ""]; if (!C || !C.geo || !C.ready) return false;
    const g = C.geo, L = g.sc._pop === undefined ? (g.sc._pop = popupLayer(g.sc.items)) : g.sc._pop;
    if (!L || pop.kind === "ffb") {                         // pas de calque prevu (ou FFB) : grand affichage avec la police et la couleur du dash
      const big = g.sc._big === undefined ? (g.sc._big = biggestText(g.sc.items)) : g.sc._big;
      const fam = big && C.fontMap[big.font] ? '"' + C.fontMap[big.font] + '"' : big ? '"' + big.font + '", Arial, sans-serif' : "Arial, sans-serif";
      const col = (big && argb(big.col)) || "#fff", bg = argb(g.sc.bg && !/^#00/i.test(g.sc.bg) ? g.sc.bg : C.ds.bg) || "#000";
      c.save(); c.fillStyle = bg; c.fillRect(0, H_ * 0.1, W_, H_ * 0.8);
      c.textAlign = "center"; c.textBaseline = "middle"; c.fillStyle = col;
      c.font = (big && big.it ? "italic " : "") + (big && big.fw || 700) + " " + Math.round(H_ * 0.11) + "px " + fam; c.fillText(pop.label, W_ / 2, H_ * 0.24);
      c.font = (big && big.it ? "italic " : "") + (big && big.fw || 700) + " " + Math.round(H_ * 0.48) + "px " + fam; c.fillText(pop.value, W_ / 2, H_ * 0.58);
      c.restore(); return true;
    }
    if (pop.kind === "bb") return true;                     // le dash affiche deja sa repartition lui-meme
    const items = (L.ch || []).map(it => {
      const o = Object.assign({}, it); delete o.vis; delete o._vis;
      if (o.t === "text" && o._txt) { o.text = String(pop.value); delete o._txt; delete o.txt; }
      else if (o.t === "text" && /bias|repart|bb/i.test(o.text || "")) o.text = pop.label;
      return o;
    });
    c.save(); c.scale(g.sx, g.sy); c.translate(-g.bx, -g.by); drawItems(c, C, items, g.d, 0); c.restore();
    return true;
  }
  // positions du point blanc de la molette : placees a la main (pts) ou calculees en cercle
  function dialPts(it) {
    const n = it.steps || 4, cx = it.x + it.w / 2, cy = it.y + it.h / 2, r = Math.min(it.w, it.h) / 2, out = [];
    for (let i = 0; i < n; i++) {
      if (it.pts && it.pts[i]) { out.push(it.pts[i]); continue; }
      const a = ((it.a0 ?? -60) + ((it.a1 ?? 60) - (it.a0 ?? -60)) * i / Math.max(1, n - 1) - 90) * Math.PI / 180;
      out.push([Math.round(cx + Math.cos(a) * r * 0.62), Math.round(cy + Math.sin(a) * r * 0.62)]);
    }
    return out;
  }
  /* ---------- placement a la main des reperes ajoutes par RSIM (halo des phares, point de la molette...) ---------- */
  let EDIT = null;
  function movables(C) { const out = []; ((C.geo && C.geo.sc.items) || []).forEach(it => { if (it._added) out.push(it); }); return out; }
  function editStart(th, X, Y) {
    const C = CACHE[(th || {}).sh || ""]; if (!C || !C.geo) return false;
    const g = C.geo, x = X / g.sx + g.bx, y = Y / g.sy + g.by;
    for (const it of movables(C)) if (it.t === "dial" && it.style === "dot") {     // un point de la molette (chaque position se place a part)
      const pp = dialPts(it), k = pp.findIndex(p => Math.hypot(p[0] - x, p[1] - y) < 28);
      if (k >= 0) { it.pts = pp; EDIT = { C, th, dial: it, k, dx: pp[k][0] - x, dy: pp[k][1] - y }; return true; }
    }
    const hit = movables(C).filter(it => !it.tap).find(it => x >= it.x - 20 && x <= it.x + it.w + 20 && y >= it.y - 20 && y <= it.y + it.h + 20);
    if (!hit) return false;
    const grp = movables(C).filter(it => it === hit || (hit.grp && it.grp === hit.grp));
    EDIT = { C, th, grp, x0: x, y0: y, start: grp.map(it => [it.x, it.y, it.pts ? it.pts.map(p => p.slice()) : null]) };
    return true;
  }
  function editMove(X, Y) {
    if (!EDIT) return; const g = EDIT.C.geo, x = X / g.sx + g.bx, y = Y / g.sy + g.by;
    if (EDIT.dial) { EDIT.dial.pts[EDIT.k] = [Math.round(x + EDIT.dx), Math.round(y + EDIT.dy)]; return; }
    const dx = x - EDIT.x0, dy = y - EDIT.y0;
    EDIT.grp.forEach((it, i) => { const st = EDIT.start[i]; it.x = Math.round(st[0] + dx); it.y = Math.round(st[1] + dy);
      if (st[2]) it.pts = st[2].map(p => [Math.round(p[0] + dx), Math.round(p[1] + dy)]); });
  }
  function editEnd() {                                         // position bloquee : enregistree sur le PC
    if (!EDIT) return; const C = EDIT.C, id = EDIT.th.sh;
    const items = movables(C).map(it => Object.assign({ n: it.n, x: it.x, y: it.y }, it.pts ? { pts: it.pts } : {}));
    EDIT = null;
    fetch("api/simhub/layout?id=" + encodeURIComponent(id), { method: "POST", body: JSON.stringify({ items }) }).catch(() => { });
  }
  function editOverlay(c, th) {                                // cadres autour des reperes deplacables
    const C = CACHE[(th || {}).sh || ""]; if (!C || !C.geo) return 0;
    const g = C.geo, list = movables(C).filter(it => !it.tap);
    c.save(); c.scale(g.sx, g.sy); c.translate(-g.bx, -g.by);
    list.forEach(it => {
      if (it.t === "dial" && it.style === "dot") {            // les 4 points de la molette, numerotes, a deplacer un par un
        dialPts(it).forEach((p, i) => { c.setLineDash([]); c.lineWidth = 3; c.strokeStyle = "#ffd21a"; c.beginPath(); c.arc(p[0], p[1], 16, 0, Math.PI * 2); c.stroke();
          c.fillStyle = "#fff"; c.beginPath(); c.arc(p[0], p[1], 7, 0, Math.PI * 2); c.fill();
          c.fillStyle = "#ffd21a"; c.font = "700 20px Arial"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(String(i), p[0] + 24, p[1] - 18); });
        return; }
      c.setLineDash([8, 6]); c.lineWidth = 3; c.strokeStyle = "#ffd21a"; c.strokeRect(it.x - 6, it.y - 6, it.w + 12, it.h + 12); });
    c.restore(); return list.length;
  }
  RSIM.FAMILIES.simhub = simhub;
  RSIM.ASPECT = RSIM.ASPECT || {};
  RSIM.ASPECT.simhub = [W, H];
  function style(th) {                                       // police / couleurs du dash SimHub (pour les pages delta, classement, voiture)
    const C = CACHE[(th || {}).sh || ""]; if (!C || !C.ready || !C.ds) return null;
    const sc = (C.ds.screens || [])[0]; if (!sc) return null;
    const big = sc._big === undefined ? (sc._big = biggestText(sc.items || [])) : sc._big;
    return { font: big ? (big.it ? "i:" : "") + (C.fontMap[big.font] || big.font) : "", text: big && argb(big.col) || "",
      bg: argb(sc.bg && !/^#00/i.test(sc.bg) ? sc.bg : C.ds.bg) || "" };
  }
  function palette(th) {                                     // couleurs du dash SimHub : texte, couleur vive dominante, fond des cases (pour les packs d'overlays)
    const base = style(th); if (!base) return null;
    const C = CACHE[(th || {}).sh || ""], sc = (C.ds.screens || [])[0], acc = {}, pan = {};
    const hsl = h => { const m = /^#?([0-9a-f]{6})/i.exec(h || ""); if (!m) return null; const n = parseInt(m[1], 16), r = (n >> 16) / 255, g = (n >> 8 & 255) / 255, b = (n & 255) / 255,
      mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, s = mx === mn ? 0 : (mx - mn) / (1 - Math.abs(2 * l - 1)); return { s, l }; };
    const walk = its => (its || []).forEach(it => { if (it.t === "layer") return walk(it.ch);
      const a = (it.w || 0) * (it.h || 0), col = argb(it.col), bg = argb(it.bg);
      [col, bg].forEach((cc, i) => { const q = hsl(cc); if (q && q.s > 0.45 && q.l > 0.25 && q.l < 0.8) acc[cc.slice(0, 7)] = (acc[cc.slice(0, 7)] || 0) + (i ? a * 0.2 : (it.size || 10) * 40); });
      const q = hsl(bg); if (q && q.l < 0.25 && a > 400) pan[bg.slice(0, 7)] = (pan[bg.slice(0, 7)] || 0) + a; });
    walk(sc.items);
    const top = o => Object.keys(o).sort((x, y) => o[y] - o[x])[0];
    return Object.assign({}, base, { accent: top(acc) || "", panel: top(pan) || base.bg || "" });
  }
  const ready = th => { const C = CACHE[(th || {}).sh || ""]; return !!(C && C.ready && Object.values(C.imgs).every(im => im.complete)); };
  RSIM.SIMHUB = { load, prop, tap, popup, editStart, editMove, editEnd, editOverlay, style, palette, ready };
})();

;

/* ======================= multi.js ======================= */
/* RSIM Dash - ecrans multi-pages : un ecran = une liste de pages, chaque page affiche
   un dashboard existant (dash integre, dash perso, button box) ou "auto" (dash de la voiture).
   Format : { id, name, type:"multi", category:"Multi-pages", w:1600, h:900, pages:[ {ref:"d169_gt3oem", name:"Dash"}, ... ] } */
"use strict";
(function () {
  function isMulti(dsh) { return !!(dsh && dsh.type === "multi"); }

  /* ---- pages "auto:" (delta, classement, voiture) : construites a la volee aux couleurs du dash auto de la voiture ---- */
  const AUTOPG = { "auto:delta": "Delta", "auto:board": "Classement", "auto:stats": "Voiture", "auto:map": "Circuit", "auto:radar": "Radar" };
  const FAMCOL = { pnLane: "#1d6fe0", pnCenter: "#1d6fe0", rally: "#1d6fe0", rallyModern: "#1d6fe0", carI20: "#e10600", car208: "#1d6fe0", carFabia: "#21a84a",
    carXsara: "#e10600", car306: "#1d6fe0", carImpreza: "#1d4fe0", carPolo: "#1d6fe0", carS4: "#e10600", carQuattro: "#e10600", carIntegrale: "#e10600",
    gt3oem: "#ffd400", cupCar: "#e10600", hypercar: "#e10600", enduranceNight: "#ff8a00", formula: "#e10600" };
  const DEMO = { connected: true, gear: 3, rpm: 2600, maxRpm: 8000, speed: 124, throttle: 0.4, brake: 0, fuel: 42.6, fuelCap: 100, fuelLaps: 13.7, fuelPerLap: 3.1,
    tc: 3, abs: 2, map: 1, bb: 52.4, water: 91, oil: 104, tyreT: [84, 86, 82, 83], tyreP: [1.8, 1.8, 1.8, 1.8], lap: 7, pos: 4, cur: 41.2, last: 89.4, best: 88.9, delta: 0 };
  const PAL = {};
  const hx = (r, g, b) => "#" + [r, g, b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
  function paletteOf(p, d) {                                    // couleurs relevees sur le rendu du dash (marche pour tous : integres, SimHub, dashs reels)
    if (!p || typeof document === "undefined") return null;
    if (p.family === "simhub" && RSIM.SIMHUB) { RSIM.SIMHUB.load((p.theme || {}).sh || ""); if (!RSIM.SIMHUB.ready(p.theme)) return null; }   // attendre images + polices
    const real = !!(d && d.connected && !d.demo), e = PAL[p.id], now = Date.now();     // trame reelle du jeu : le dash affiche son vrai ecran de course
    if (e && (real && !e.real ? now - e.at < 1500 : (e.ok || e.n >= 8 || now - e.at < 1500))) return e.pal;
    const E = PAL[p.id] = { n: e && e.real === real ? e.n + 1 : 1, at: now, pal: e ? e.pal : null, ok: false, real };
    try {
      const asp = (RSIM.ASPECT && RSIM.ASPECT[p.family]) || [RSIM.W, RSIM.H], cw = 192, ch = Math.round(cw * asp[1] / asp[0]);
      const cv = document.createElement("canvas"); cv.width = cw; cv.height = ch; const c = cv.getContext("2d", { willReadFrequently: true });
      c.scale(cw / asp[0], ch / asp[1]); if (p.family === "simhub" && RSIM.SIMHUB) RSIM.SIMHUB.load((p.theme || {}).sh || "");
      if (!RSIM.FAMILIES[p.family]) return null;
      const dd = JSON.parse(JSON.stringify(real ? d : DEMO)); if (dd.maxRpm > 0) dd.rpm = Math.min(dd.rpm || 0, dd.maxRpm * 0.5);   // LED eteintes
      RSIM.FAMILIES[p.family](c, dd, p.theme || {}, 1);
      const px = c.getImageData(0, 0, cw, ch).data, B = {}, N = cw * ch;
      for (let i = 0; i < px.length; i += 4) { const k = (px[i] >> 4) << 8 | (px[i + 1] >> 4) << 4 | (px[i + 2] >> 4);
        const b = B[k] || (B[k] = [0, 0, 0, 0]); b[0]++; b[1] += px[i]; b[2] += px[i + 1]; b[3] += px[i + 2]; }
      const L = Object.values(B).map(b => { const r = b[1] / b[0], g = b[2] / b[0], bl = b[3] / b[0], mx = Math.max(r, g, bl), mn = Math.min(r, g, bl);
        let h = 0; if (mx > mn) { h = mx === r ? ((g - bl) / (mx - mn)) % 6 : mx === g ? (bl - r) / (mx - mn) + 2 : (r - g) / (mx - mn) + 4; h = (h * 60 + 360) % 360; }
        return { n: b[0], r, g, b: bl, s: mx ? (mx - mn) / mx : 0, v: mx / 255, l: (0.299 * r + 0.587 * g + 0.114 * bl) / 255, h }; }).sort((a, b) => b.n - a.n);
      if (!L[0] || L[0].n > N * 0.985) return E.pal;                       // rendu vide (police / images pas encore chargees) : on reessaiera
      const bg = L.find(x => x.l < 0.3 && x.n >= N * 0.08) || { r: L[0].r * 0.15, g: L[0].g * 0.15, b: L[0].b * 0.15, l: L[0].l * 0.15, n: 0 };   // fond = couleur sombre dominante
      const col = x => hx(x.r, x.g, x.b);
      let acc = null, best = 0;
      L.forEach(x => { if (x.n < N * 0.002 || x.s < 0.42 || x.v < 0.35 || Math.abs(x.l - bg.l) < 0.18) return; const sc = x.n * x.s * (x.h > 95 && x.h < 160 ? 0.35 : 1); if (sc > best) { best = sc; acc = x; } });
      const txt = L.filter(x => x.n >= N * 0.004 && x.s < 0.3 && x.l > 0.82).sort((a, b) => b.n - a.n)[0];
      const pan = L.find(x => x !== bg && x.n >= N * 0.03 && x.l > bg.l + 0.02 && x.l < bg.l + 0.3 && x.s < 0.5);
      E.pal = { bg: col(bg), acc: acc ? col(acc) : "", text: txt ? col(txt) : "#ffffff",
        panel: pan ? col(pan) : hx(bg.r + (255 - bg.r) * 0.07, bg.g + (255 - bg.g) * 0.07, bg.b + (255 - bg.b) * 0.08) };
      E.ok = (!!acc || E.n >= 3) && (real || p.family !== "simhub");      // SimHub sans jeu = souvent l'ecran de demarrage : on refera avec le jeu
    } catch (err) { }
    return E.pal;
  }
  const OVR = {                                              // retouches a la main (choisies par Remi)
    acr_i20_rally2: { bg: "#000000", panel: "#101317" },
    "sh:ac_rally_lancia_integrale": { lcd: true, dyf: 0.26, bg: "#1a1b16", panel: "#a9ad80", text: "#121510", acc: "#c9cd9e", lab: "#3b4128", pos: "#1f4d12", neg: "#7a1408" },
  };
  function themeOf(p, d) {
    const th = (p && p.theme) || {}, rally = !!(p && (p.mode === "rally" || /rally|^car|^pn/i.test(p.family || "") || /rall/i.test(p.cat || "")));
    const P = paletteOf(p, d) || {}, S = (p && p.family === "simhub" && RSIM.SIMHUB && RSIM.SIMHUB.style(th)) || {};
    const ok = v => v && v !== "transparent";
    return { acc: th.accent || th.shiftCol || P.acc || (p && FAMCOL[p.family]) || (rally ? "#1d6fe0" : "#7b5cff"),
      bg: ok(th.bg) ? th.bg : S.bg || P.bg || "#05070a", panel: th.panel || P.panel || "#10141a", text: th.text || S.text || P.text || "#ffffff",
      font: S.font || ({ sans: "Roboto", serif: "Georgia", mono: "Roboto Mono", cond: "Roboto Condensed" })[th.font] || th.font || "Roboto Condensed", rally, base: p ? p.id : "",
      led: Array.isArray(th.leds) ? th.leds.slice(0, 3) : [], ...((p && OVR[p.id]) || {}) };
  }
  const AUTOC = {};
  function autoPage(ref, p, d) {
    const T = themeOf(p, d), key = ref + "|" + JSON.stringify(T);
    if (AUTOC[key]) return AUTOC[key];
    const F = T.font, F2 = "Roboto Condensed", GD = T.pos || "#21e05d", BD = T.neg || "#ff3b30", L = [], box = (x, y, w, h) => L.push({ type: "rect", x, y, w, h, bg: T.panel, radius: 14 });
    const cell = (x, y, w, h, lab, field, o) => { box(x, y, w, h);
      L.push(Object.assign({ type: "value", fit: true, x, y, w, h, field, label: lab, labelSize: 30, labelFont: F2, labelColor: T.lab || T.acc, labelAlign: "center", align: "center", font: F, size: Math.round(h * 0.5), color: T.text, dyf: T.dyf || 0 }, o || {})); };
    L.push({ type: "rect", x: 0, y: 0, w: 1600, h: 900, bg: T.bg }, { type: "rect", x: 0, y: 0, w: 1600, h: 10, bg: T.acc });
    const keys = Object.keys(AUTOC); if (keys.length > 60) keys.slice(0, 30).forEach(k => delete AUTOC[k]);
    const head = txt => L.push({ type: "label", x: 0, y: 18, w: 1600, h: 64, text: txt, font: F2, size: 44, color: T.acc, bold: true });
    const fpsRules = [{ op: "<", v: 45, color: BD }, { op: "<", v: 58, color: "#ffd000" }];
    const fpsBadge = (x, y, w, h) => { box(x, y, w, h);              // FPS du jeu (PresentMon) : rouge sous 45, jaune sous 58
      L.push({ type: "label", x: x + 12, y, w: 90, h, text: "FPS", font: F2, size: Math.round(h * 0.42), color: T.lab || T.acc, bold: true, align: "left" },
        { type: "value", fit: true, x: x + 90, y, w: w - 100, h, field: "fps", decimals: 0, empty: "--", align: "right", font: F, size: Math.round(h * 0.7), color: T.text, dyf: T.dyf || 0, rules: fpsRules }); };
    const ffbBadge = (x, y, w, h) => { box(x, y, w, h);              // FFB % (RaceRoom) : rouge au-dela de 100 (ecretage)
      L.push({ type: "label", x: x + 12, y, w: 90, h, text: "FFB", font: F2, size: Math.round(h * 0.42), color: T.lab || T.acc, bold: true, align: "left" },
        { type: "value", fit: true, x: x + 90, y, w: w - 100, h, field: "ffbPct", decimals: 0, suffix: " %", empty: "--", align: "right", font: F, size: Math.round(h * 0.7), color: T.text, dyf: T.dyf || 0, rules: [{ op: ">", v: 100, color: BD }] }); };
    if (ref === "auto:delta") {
      head("DELTA vs MEILLEUR TOUR");
      L.push({ type: "leds", x: 1130, y: 30, w: 440, h: 40, count: 12, mode: "lr", shape: "dot", offColor: T.panel, c1: T.led[0] || "#00e13c", c2: T.led[1] || "#ffd000", c3: T.led[2] || "#ff1a0d" },
        { type: "leds", x: 30, y: 30, w: 440, h: 40, count: 12, mode: "rl", shape: "dot", offColor: T.panel, c1: T.led[0] || "#00e13c", c2: T.led[1] || "#ffd000", c3: T.led[2] || "#ff1a0d" });
      if (T.lcd) box(30, 90, 1540, 400);                    // ecran LCD vintage : le delta sur la dalle
      L.push({ type: "value", fit: true, x: 100, y: 90, w: 1400, h: 400, field: "delta", format: "delta", decimals: 2, font: F, size: 330, dyf: T.dyf || 0, color: T.text, align: "center", empty: "--.--",
        rules: [{ op: ">", v: 0, color: BD }, { op: "<=", v: 0, color: GD }] });
      cell(30, 510, 500, 190, "TOUR EN COURS", "cur", { format: "time" }); cell(550, 510, 500, 190, "DERNIER", "last", { format: "time" });
      cell(1070, 510, 500, 190, "MEILLEUR", "best", { format: "time", color: T.lcd ? T.text : "#c77dff" });
      box(30, 720, 260, 160); L.push({ type: "gear", x: 30, y: 720, w: 260, h: 160, font: F, size: 150, color: T.lcd ? T.text : T.acc, dyf: T.dyf || 0 });
      cell(310, 720, 400, 160, "KM/H", "speed"); cell(730, 720, 195, 160, "TOUR", "lap");
      cell(935, 720, 195, 160, "FPS", "fps", { decimals: 0, empty: "--", rules: fpsRules });
      cell(1150, 720, 420, 160, T.rally ? "SPÉCIALE" : "POSITION", T.rally ? "lap" : "pos", T.rally ? {} : { prefix: "P" });
    } else if (ref === "auto:board") {
      L.push({ type: "label", x: 0, y: 18, w: 1600, h: 64, text: "CLASSEMENT", field: "sessionName", font: F2, size: 44, color: T.acc, bold: true });
      L.push({ type: "board", x: 30, y: 90, w: 1540, h: 610, rowH: 60, font: F2, bg: T.panel, radius: 14, meBg: T.acc });
      cell(30, 720, 360, 160, "POSITION", "pos", { prefix: "P" }); cell(410, 720, 380, 160, "DELTA", "delta", { format: "delta",
        rules: [{ op: ">", v: 0, color: BD }, { op: "<=", v: 0, color: GD }] });
      cell(810, 720, 380, 160, "DERNIER", "last", { format: "time" }); cell(1210, 720, 360, 160, "TOUR", "lap");
      fpsBadge(1330, 20, 240, 60); ffbBadge(1070, 20, 240, 60);
    } else if (ref === "auto:map") {
      if (T.rally) L.push({ type: "stagemap", mode: "gps", x: 30, y: 30, w: 1130, h: 850, font: F2, bg: T.panel, radius: 14, acc: T.acc });   // rallye : GPS de la speciale
      else L.push({ type: "trackmap", x: 30, y: 30, w: 1130, h: 850, font: F2, bg: T.panel, radius: 14, dot: 16, trackW: 20 });
      cell(1180, 30, 390, 196, "POSITION", "pos", { prefix: "P" }); cell(1180, 244, 185, 196, "TOUR", "lap");
      cell(1385, 244, 185, 196, "FPS", "fps", { decimals: 0, empty: "--", rules: fpsRules });
      cell(1180, 458, 390, 196, "DERNIER", "last", { format: "time" }); cell(1180, 672, 390, 208, "DELTA", "delta", { format: "delta",
        rules: [{ op: ">", v: 0, color: BD }, { op: "<=", v: 0, color: GD }] });
      const pb = (x, txt, act) => L.push({ type: "button", x, y: 776, w: 230, h: 84, text: txt, act, when: "press", font: F2, size: 40, bold: true,
        color: T.text, bg: T.bg, border: T.acc, borderW: 3, radius: 14 });
      pb(50, "◀ PAGE", "page_prev"); pb(910, "PAGE ▶", "page_next");     // changer de page sans glisser (sur la carte)
    } else if (ref === "auto:radar") {
      head("RADAR");
      L.push({ type: "radar", x: 30, y: 90, w: 1000, h: 790, font: F2, bg: T.panel, radius: 14, acc: T.acc });
      cell(1050, 90, 520, 250, "DEVANT", "gapAhead", { decimals: 1, prefix: "-" }); cell(1050, 360, 520, 250, "DERRIÈRE", "gapBehind", { decimals: 1, prefix: "+" });
      cell(1050, 630, 520, 250, "POSITION", "pos", { prefix: "P" });
      fpsBadge(1330, 20, 240, 60); ffbBadge(1070, 20, 240, 60);
    } else {
      head("VOITURE");
      box(30, 90, 520, 790);
      L.push({ type: "label", x: 30, y: 100, w: 520, h: 44, text: "PNEUS °C", font: F2, size: 30, color: T.lab || T.acc, bold: true });
      L.push({ type: "tyres", x: 60, y: 150, w: 460, h: 330, font: F2, radius: 12 });
      L.push({ type: "label", x: 30, y: 492, w: 520, h: 44, text: "PRESSIONS", font: F2, size: 30, color: T.lab || T.acc, bold: true });
      L.push({ type: "tyres", x: 60, y: 540, w: 460, h: 320, show: "pressure", font: F2, radius: 12 });
      const C = [["CARBURANT L", "fuel", { decimals: 1 }], ["TOURS RESTANTS", "fuelLaps", { decimals: 1 }], ["CONSO / TOUR", "fuelPerLap", { decimals: 2 }],
        ["EAU °C", "water", { rules: [{ op: ">", v: 105, color: "#ff3b30" }] }], ["HUILE °C", "oil", { rules: [{ op: ">", v: 120, color: "#ff3b30" }] }], ["FREIN AV %", "bb", { decimals: 1 }],
        ["TC", "tc"], ["ABS", "abs"], ["MOTEUR", "map"]];
      C.forEach(([lab, f, o], i) => cell(570 + (i % 3) * 337, 90 + Math.floor(i / 3) * 267, 323, 253, lab, f, o));
      fpsBadge(1330, 20, 240, 60); ffbBadge(1070, 20, 240, 60);
    }
    return AUTOC[key] = { id: ref.replace(":", "_"), name: AUTOPG[ref], w: 1600, h: 900, pages: [{ widgets: L }] };
  }

  // d = trame telemetrie ; getDash(id) -> dash perso (ou null) ; profiles = liste cars.json
  function resolve(d, getDash, profiles) {
    let id = d.profile, page = d.page || 0, multi = null, scr = null;
    const S0 = /@(\d+)$/.exec(id || ""); if (S0) { id = id.slice(0, S0.index); scr = +S0[1]; page = scr; }     /* d290 : "dash@n" = affichage n d'un dash (ecran SimHub / page) */
    for (let depth = 0; depth < 3; depth++) {
      if (id && id.startsWith("custom:")) {
        const dsh = getDash(id.slice(7));
        if (!dsh) return { kind: "loading", multi };
        if (isMulti(dsh)) {
          if (multi) { id = "universal"; break; }               // pas de multi dans un multi
          const n = Math.max(1, (dsh.pages || []).length), pi = ((page % n) + n) % n, pg = (dsh.pages || [])[pi] || {};
          multi = { dsh, index: pi, count: n, name: pg.name || "" };
          if (AUTOPG[pg.ref]) {                                      // page aux couleurs du dash principal (page 1) : auto de la voiture ou celui choisi
            const m0 = ((dsh.pages || [])[0] || {}).ref, mainId = m0 && m0 !== "auto" && !AUTOPG[m0] && !String(m0).startsWith("custom:") ? m0 : d.autoProfile;
            const base = profiles.find(x => x.id === mainId) || profiles.find(x => x.id === d.autoProfile) || profiles.find(x => x.id === "universal");
            return { kind: "custom", dsh: autoPage(pg.ref, base, d), page: 0, multi };
          }
          id = pg.ref === "auto" || !pg.ref ? (d.autoProfile && d.autoProfile !== d.profile ? d.autoProfile : "universal") : pg.ref;
          page = pg.sub || 0;
          continue;
        }
        return { kind: "custom", dsh, page, multi };
      }
      break;
    }
    let p = profiles.find(x => x.id === id) || profiles.find(x => x.id === "universal");
    if (scr != null && p && p.family === "simhub") p = Object.assign({}, p, { theme: Object.assign({}, p.theme, { screen: scr }) });
    return { kind: "fam", p, multi };
  }
  function size(v) {
    if (v.kind === "custom") return [v.dsh.w || RSIM.W, v.dsh.h || RSIM.H];
    const asp = v.p && RSIM.ASPECT && RSIM.ASPECT[v.p.family];
    return asp ? [asp[0], asp[1]] : [RSIM.W, RSIM.H];
  }
  function draw(c, v, d, t) {
    if (v.kind === "custom") { RSIMC.draw(c, d, v.dsh, v.page, t); return true; }
    if (v.kind === "fam" && v.p && RSIM.FAMILIES[v.p.family]) { RSIM.FAMILIES[v.p.family](c, d, v.p.theme, t); return true; }
    return false;
  }
  // points de page + nom de la page (affiche 1,5 s apres un changement)
  function overlay(c, v, W, H, t, changedAt) {
    if (!v.multi || v.multi.count < 2) return;
    const age = t - changedAt, fa = window.RSIM_DOTS === "always" ? 1 : age < 2 ? 1 : Math.max(0, 1 - (age - 2) * 2);   // d283 : points discrets, visibles 2 s apres un changement de page
    if (fa <= 0.01) return;
    const n = v.multi.count, r = H * 0.0065, gap = r * 3.4, x0 = W / 2 - (n - 1) * gap / 2, y = H - r * 1.7;
    c.save(); c.globalAlpha = fa;
    for (let i = 0; i < n; i++) { c.beginPath(); c.arc(x0 + i * gap, y, r, 0, Math.PI * 2);
      c.fillStyle = i === v.multi.index ? "rgba(255,255,255,0.85)" : "rgba(255,255,255,0.25)"; c.fill(); }
    if (age < 1.5) {
      const a = Math.min(1, (1.5 - age) * 2), label = (v.multi.index + 1) + " / " + n + (v.multi.name ? "  ·  " + v.multi.name : "");
      c.globalAlpha = a; c.font = "700 " + Math.round(H * 0.045) + "px Rajdhani, Roboto, sans-serif";
      const tw = c.measureText(label).width + H * 0.06, th = H * 0.08;
      c.fillStyle = "rgba(0,0,0,0.75)"; c.beginPath(); c.roundRect(W / 2 - tw / 2, H * 0.44, tw, th, th / 2); c.fill();
      c.fillStyle = "#fff"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(label, W / 2, H * 0.44 + th / 2);
    }
    c.restore();
  }
  window.RSIMM = { isMulti, resolve, size, draw, overlay, autoPage, AUTOPG };
})();

;

/* ======================= pnlane.js ======================= */
/* Dash "Notes défilantes + rapport" (Mode Rally) : rapport en chiffre rouge digital a gauche,
   notes en fleches qui defilent de droite a gauche vers la ligne, dans le theme choisi dans Pacenotes
   (classic / arcade / elegant / real / sign), barre de progression qui se remplit jusqu'au virage. */
(function () {
  const W = 1100, H = 500, X0 = 300, LANE = 760, MAXD = 600;
  const LVC = { 1: "#ff2d2d", 2: "#ff7a1a", 3: "#ffb000", 4: "#ffe14a", 5: "#9be15d", 6: "#2fd06b", 0: "#ff2d2d" };
  const THS = ["acr", "dr2", "classic", "arcade", "elegant", "real", "sign"];
  let TH = "classic", thAt = 0;
  try { const o = JSON.parse(localStorage.getItem("rsimOv") || "{}"); if (THS.includes(o.style)) TH = o.style; } catch (e) {}
  function theme() {                                  // theme de Pacenotes (PC ou hors-ligne), relu toutes les 5 s
    const now = Date.now(); if (now - thAt < 5000) return TH; thAt = now;
    fetch((window.RSIMAPI && RSIMAPI.url ? RSIMAPI.url("api/overlay") : "api/overlay"), { cache: "no-store" }).then(r => r.json())
      .then(j => { if (j && THS.includes(j.style)) TH = j.style; }).catch(() => {});
    return TH;
  }
  if (!document.getElementById("rsim-pnfonts")) { const l = document.createElement("link"); l.id = "rsim-pnfonts"; l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=Rajdhani:wght@600;700&family=Russo+One&family=Cormorant+Garamond:ital,wght@1,600&family=Barlow+Condensed:wght@600;800&display=swap";
    document.head.appendChild(l); }

  /* ---- fleches : memes dessins que l'ecran des notes (SVG -> image, en cache) ---- */
  function parse(t) {
    const w = String(t || "").toLowerCase().split(/\s+/), dir = w.includes("gauche") ? -1 : w.includes("droite") ? 1 : 0, ep = w.includes("épingle");
    const lv = ep ? 0 : +(w.find(x => /^[1-6]$/.test(x)) || 0);
    const rest = String(t || "").replace(/^(et|dans|puis)\s+/i, "").replace(/^(gauche|droite)\s*/i, "").replace(/^([1-6]|épingle)\s*/i, "").replace(/^(gauche|droite)\s*/i, "");
    return { dir, ep, lv, rest: (ep ? "épingle " : "") + rest };
  }
  function path(dir, lv, ep) {
    if (ep) { const x0 = 50 - dir * 17, x1 = 50 + dir * 17; return { d: `M${x0} 94 L${x0} 38 A17 17 0 0 ${dir > 0 ? 1 : 0} ${x1} 38 L${x1} 60` }; }
    const ang = [0, 125, 100, 80, 60, 42, 25][lv] || 60, a = ang * Math.PI / 180 * dir, ex = 50 + Math.sin(a) * 34, ey = 50 - Math.cos(a) * 34;
    return { d: `M50 94 L50 60 Q50 46 ${ex.toFixed(1)} ${ey.toFixed(1)}` };
  }
  const mk = (id, fill) => `<defs><marker id="${id}" viewBox="0 0 10 10" refX="4" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${fill}"/></marker></defs>`;
  function danger(th) {
    const c = th === "arcade" ? "#ffe600" : th === "elegant" ? "#fff" : th === "sign" ? "#111" : "#ffb000";
    return (th === "arcade" ? `<polygon points="50,10 92,88 8,88" fill="none" stroke="#000" stroke-width="18" stroke-linejoin="round"/>` : "") +
      `<polygon points="50,10 92,88 8,88" fill="${th === "sign" ? "#ffc400" : "none"}" stroke="${c}" stroke-width="${th === "elegant" ? 3 : th === "arcade" ? 10 : 8}" stroke-linejoin="round"/>
      <rect x="45.5" y="36" width="9" height="28" rx="2" fill="${c}"/><circle cx="50" cy="74" r="5" fill="${c}"/>`;
  }
  function svgOf(t, th) {
    if ((th === "acr" || th === "dr2") && window.RSIMPN) return RSIMPN.svg(t, th).replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200" ');
    const { dir, ep, lv } = parse(t);
    let s;
    if (!dir) s = danger(th);
    else { const p = path(dir, lv, ep), num = lv ? String(lv) : "", nx = 50 - dir * 30, col = LVC[lv] || "#fff";
      if (th === "arcade") s = `${mk("ha", "#ffe600")}${mk("hb", "#000")}<path d="${p.d}" fill="none" stroke="#000" stroke-width="22" stroke-linecap="round" marker-end="url(#hb)"/>
        <path d="${p.d}" fill="none" stroke="#ffe600" stroke-width="13" stroke-linecap="round" marker-end="url(#ha)"/>
        ${num ? `<text x="${nx}" y="44" font-size="40" font-family="sans-serif" font-weight="900" fill="#18f0ff" stroke="#000" stroke-width="3" paint-order="stroke" text-anchor="middle" font-style="italic">${num}</text>` : ""}`;
      else if (th === "elegant") s = `${mk("he", "#fff")}<path d="${p.d}" fill="none" stroke="#fff" stroke-width="3.5" stroke-linecap="round" marker-end="url(#he)"/>
        ${num ? `<text x="${nx}" y="44" font-size="30" font-family="Georgia,serif" font-style="italic" fill="#fff" text-anchor="middle">${num}</text>` : ""}`;
      else if (th === "real") s = `${mk("hr", "#fff")}<path d="${p.d}" fill="none" stroke="#fff" stroke-width="9" marker-end="url(#hr)"/>
        ${num || ep ? `<circle cx="${nx}" cy="32" r="15" fill="${col}"/><text x="${nx}" y="40" font-size="${ep ? 13 : 22}" font-weight="800" font-family="sans-serif" fill="#000" text-anchor="middle">${ep ? "ÉP" : num}</text>` : ""}`;
      else if (th === "sign") s = `${mk("hs", "#111")}<rect x="18" y="18" width="64" height="64" rx="6" transform="rotate(45 50 50)" fill="#ffc400" stroke="#111" stroke-width="4"/>
        <g transform="translate(15 16) scale(.7)"><path d="${p.d}" fill="none" stroke="#111" stroke-width="11" stroke-linecap="round" marker-end="url(#hs)"/></g>
        ${num ? `<text x="${50 - dir * 15}" y="45" font-size="18" font-weight="800" font-family="sans-serif" fill="#111" text-anchor="middle">${num}</text>` : ""}`;
      else s = `${mk("hc", "#fff")}<path d="${p.d}" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round" marker-end="url(#hc)"/>
        ${num ? `<text x="${nx + dir * 2}" y="44" font-size="32" font-weight="800" fill="#fff" text-anchor="middle" font-family="sans-serif">${num}</text>` : ""}`; }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="200" height="200">${s}</svg>`;
  }
  const IMG = {};
  function img(t, th) {
    const k = th + "|" + t; if (IMG[k]) return IMG[k].complete ? IMG[k] : null;
    const i = new Image(); i.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svgOf(t, th)); IMG[k] = i; return null;
  }

  /* ---- styles des cartes ---- */
  const ST = {
    classic: { font: "Rajdhani", tw: 700, up: true, x: "#fff", m: "rgba(255,255,255,.85)", bar: "#1f5bff", hot: "#e10600" },
    arcade: { font: "Russo One", tw: 400, up: true, x: "#ffe600", m: "#18f0ff", bar: "#18f0ff", hot: "#ffe600" },
    elegant: { font: "Cormorant Garamond", tw: 600, it: true, x: "#fff", m: "rgba(255,255,255,.7)", mf: "Rajdhani", bar: "#ffffff", hot: "#ffb3a8" },
    real: { font: "Barlow Condensed", tw: 800, up: true, x: "#fff", m: null, bar: null, hot: "#ff2d2d" },
    sign: { font: "Barlow Condensed", tw: 800, up: true, x: "#111", m: "#fff", bar: "#ffc400", hot: "#ff2d2d" },
    acr: { font: "Barlow Condensed", tw: 800, up: true, x: "#fff", m: "#fff", bar: null, hot: "#ff2d2d" },
    dr2: { font: "Barlow Condensed", tw: 800, up: true, it: true, x: "#fff", m: "#fff", bar: null, hot: "#ff2d2d" },
  };
  const rr = (c, x, y, w, h, r) => { c.beginPath(); c.moveTo(x + r, y); c.arcTo(x + w, y, x + w, y + h, r); c.arcTo(x + w, y + h, x, y + h, r); c.arcTo(x, y + h, x, y, r); c.arcTo(x, y, x + w, y, r); c.closePath(); };
  function card(c, r, th, first, near, t) {          // dessine une note a l'origine (0,0 = coin haut-gauche), echelle 1 ; renvoie [w, h]
    const s = ST[th], p = parse(r.t), lv = LVC[p.ep ? 0 : p.lv] || "#888";
    let lab = p.rest || (p.lv ? "" : r.t); if (s.up) lab = lab.toUpperCase();
    c.font = `${s.it ? "italic " : ""}${s.tw} 19px "${s.font}", Rajdhani, sans-serif`;
    const w = Math.max(124, c.measureText(lab).width + 24 + (th === "sign" ? 16 : 0)), h = 150;
    c.save();
    if (th === "arcade") { c.save(); c.transform(1, 0, -0.14, 1, h / 2 * 0.14, 0); }
    if (th === "classic") { c.fillStyle = first ? (near ? "#e10600" : "#1f5bff") : "rgba(10,12,16,1)"; c.fillRect(0, 0, w, h); }
    else if (th === "arcade") { const col = first ? (near ? "#ffe600" : "#18f0ff") : "#ff2bd6";
      rr(c, 0, 0, w, h, 8); c.fillStyle = "rgba(20,0,40,1)"; c.fill(); c.shadowColor = col; c.shadowBlur = first ? 20 : 14; c.lineWidth = 3; c.strokeStyle = col; c.stroke(); c.shadowBlur = 0; }
    else if (th === "elegant") { rr(c, 0, 0, w, h, 18); c.fillStyle = first ? "rgba(0,0,0,.45)" : "rgba(255,255,255,.10)"; c.fill();
      c.lineWidth = 1; c.strokeStyle = first ? (near ? "#ffb3a8" : "rgba(255,255,255,.85)") : "rgba(255,255,255,.35)"; c.stroke(); }
    else if (th === "real") { rr(c, 0, 0, w, h, 4); c.fillStyle = "rgba(8,8,8,1)"; c.fill(); c.fillStyle = lv; c.fillRect(0, 0, w, 6); }
    else if (th === "acr" || th === "dr2") { rr(c, 0, 0, w, h, 6); c.fillStyle = "rgba(18,18,22,1)"; c.fill(); if (first && near) { c.lineWidth = 3; c.strokeStyle = "#ff2a2a"; c.stroke(); } }
    if (th === "arcade") c.restore();
    const im = img(r.t, th);
    const blink = th === "sign" && first && near && Math.floor(t * 4) % 2;
    if (im) { if (blink) { c.shadowColor = "#ffc400"; c.shadowBlur = 14; } c.drawImage(im, w / 2 - 46, 8, 92, 92); c.shadowBlur = 0; }
    c.textAlign = "center"; c.textBaseline = "middle";
    if (th === "sign" && lab) { const tw = c.measureText(lab).width + 16; c.fillStyle = "#ffc400"; c.fillRect(w / 2 - tw / 2, 103, tw, 23); c.lineWidth = 2; c.strokeStyle = "#111"; c.strokeRect(w / 2 - tw / 2, 103, tw, 23); }
    if (th === "arcade") { c.fillStyle = "#000"; c.fillText(lab, w / 2 + 2, 116); }
    c.fillStyle = s.x; c.fillText(lab, w / 2, 114);
    c.font = `700 15px "${s.mf || "Rajdhani"}", Rajdhani, sans-serif`; c.fillStyle = s.m || lv;
    c.fillText(Math.max(0, Math.round(r.in)) + " m", w / 2, 137);
    c.restore();
    return [w, h];
  }

  /* ---- rapport : chiffre 7 segments rouge, segments eteints visibles ---- */
  const T7 = 7, Hs = (x1, x2, y) => [[x1, y], [x1 + T7, y - T7], [x2 - T7, y - T7], [x2, y], [x2 - T7, y + T7], [x1 + T7, y + T7]],
    Vs = (x, y1, y2) => [[x, y1], [x + T7, y1 + T7], [x + T7, y2 - T7], [x, y2], [x - T7, y2 - T7], [x - T7, y1 + T7]];
  const SEG = { a: Hs(22, 78, 12), g: Hs(22, 78, 85), d: Hs(22, 78, 158), f: Vs(18, 16, 81), b: Vs(82, 16, 81), e: Vs(18, 89, 154), c: Vs(82, 89, 154) };
  const DIG = { N: "ceg", R: "efg", "-": "g", 0: "abcdef", 1: "bc", 2: "abged", 3: "abgcd", 4: "fgbc", 5: "afgcd", 6: "afgedc", 7: "abc", 8: "abcdefg", 9: "abcdfg" };
  function seven(c, ch, x, y, k) {
    const on = DIG[ch] || "";
    Object.entries(SEG).forEach(([n, pts]) => { const lit = on.includes(n);
      c.beginPath(); pts.forEach(([px, py], i) => { const X = x + (px + 8 - py * 0.105) * k, Y = y + py * k; i ? c.lineTo(X, Y) : c.moveTo(X, Y); }); c.closePath();
      c.fillStyle = lit ? "#ff1a1a" : "#2a0707"; if (lit) { c.shadowColor = "#ff1a1a"; c.shadowBlur = 18; } c.fill(); c.shadowBlur = 0; });
  }

  const BARC = [[50, [255, 26, 26]], [110, [255, 128, 0]], [180, [255, 208, 0]], [260, [33, 224, 93]]];
  const WXF = { dry: 1, damp: 1.3, wet: 1.6, snow: 2 }, WXL = { damp: "\u{1F4A7} HUMIDE", wet: "\u{1F4A7} PLUIE", snow: "\u2744 NEIGE" };
  const wxOf = d => (d.pn && d.pn.wx) || d.wx || "dry";
  function wxBadge(c, d, x, y) { const w = wxOf(d); if (!WXL[w]) return; c.save(); c.font = "800 18px Rajdhani, sans-serif"; c.textAlign = "center"; c.textBaseline = "middle";
    const tw = c.measureText(WXL[w]).width + 26; rr(c, x - tw / 2, y - 15, tw, 30, 15); c.fillStyle = w === "snow" ? "#dff3ff" : "#1f6bff"; c.fill();
    c.fillStyle = w === "snow" ? "#0b2a44" : "#fff"; c.fillText(WXL[w], x, y + 1); c.restore(); }
  function wxDot(c, r, x, y) { if (!r.wxc) return; c.save(); c.beginPath(); c.arc(x, y, 9, 0, 7); c.fillStyle = "#2f8bff"; c.shadowColor = "#2f8bff"; c.shadowBlur = 10; c.fill(); c.restore(); }
  function barCol(m, f) {                             // vert loin, jaune, orange, rouge a 50 m (x1,6 sous la pluie : rouge a 80 m)
    m = m / (f || 1);
    if (m <= BARC[0][0]) return "rgb(255,26,26)";
    for (let i = 1; i < BARC.length; i++) if (m <= BARC[i][0]) { const [d0, a0] = BARC[i - 1], [d1, a1] = BARC[i], f = (m - d0) / (d1 - d0);
      return "rgb(" + a0.map((v, j) => Math.round(v + (a1[j] - v) * f)).join(",") + ")"; }
    return "rgb(33,224,93)";
  }
  const START = {};                                   // distance au moment ou la note devient la prochaine (pour la barre)
  function pnLane(c, d, _th, t) {
    const th = theme(), s = ST[th];
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    // rapport
    rr(c, 28, 60, 250, 380, 14); c.fillStyle = "#050000"; c.fill(); c.lineWidth = 2; c.strokeStyle = "#1c0000"; c.stroke();
    const g = d.gear == null ? "-" : d.gear < 0 ? "R" : d.gear === 0 ? "N" : String(d.gear).slice(-1);
    seven(c, g, 28 + 125 - 50 * 1.75, 250 - 85 * 1.75, 1.75);
    // ligne d'arrivee des notes
    const lg = c.createLinearGradient(0, 60, 0, 440); lg.addColorStop(0, "rgba(255,26,26,0)"); lg.addColorStop(0.5, "#ff1a1a"); lg.addColorStop(1, "rgba(255,26,26,0)");
    c.fillStyle = lg; c.fillRect(X0, 60, 3, 380);
    const pn = d.pn, rows = pn && pn.next ? pn.next.slice(0, 4) : [];
    if (!rows.length) { c.fillStyle = "#555"; c.font = '600 24px Rajdhani, sans-serif'; c.textAlign = "center"; c.textBaseline = "middle";
      c.fillText(pn ? "Pas de notes pour cette spéciale" : "Notes : en attente d'une spéciale (Mode Rally)", X0 + LANE / 2 + 20, 250); return; }
    // barre de progression jusqu'au prochain virage
    const r0 = rows[0], id = r0.id != null ? r0.id : r0.t + "@" + Math.round((pn.d || 0) + r0.in);
    if (!START[id] || START[id].in < r0.in) { for (const k in START) delete START[k]; START[id] = { in: Math.max(60, r0.in) }; }
    const k = Math.max(0, Math.min(1, 1 - r0.in / START[id].in)), near = r0.in <= 50 * (WXF[wxOf(d)] || 1), p0 = parse(r0.t);
    const wf = WXF[wxOf(d)] || 1, bc = barCol(r0.in, wf), bx = X0 + 20, bw = W - bx - 30, by = 462, bh = th === "elegant" ? 4 : 12;
    rr(c, bx, by, bw, bh, bh / 2); c.fillStyle = "#151515"; c.fill();
    if (k > 0) { rr(c, bx, by, Math.max(bh, bw * k), bh, bh / 2); c.fillStyle = bc; if (th === "arcade" || r0.in <= 50 * wf) { c.shadowColor = bc; c.shadowBlur = 14; } c.fill(); c.shadowBlur = 0; }
    c.fillStyle = "#777"; c.font = '700 15px Rajdhani, sans-serif'; c.textAlign = "right"; c.textBaseline = "bottom"; c.fillText(Math.max(0, Math.round(r0.in)) + " m", bx + bw, by - 6);
    // notes : position = distance, poussees vers la droite pour ne jamais se chevaucher
    let edge = -1e9;
    rows.forEach((r, i) => {
      const first = i === 0, sc = first ? 1.55 : Math.max(0.75, 1.05 - r.in / 1600);
      c.save(); c.globalAlpha = r.in > 420 ? 0.55 : 1;
      c.font = `${s.it ? "italic " : ""}${s.tw} 19px "${s.font}", Rajdhani, sans-serif`;
      const p = parse(r.t); let lab = p.rest || (p.lv ? "" : r.t); if (s.up) lab = lab.toUpperCase();
      const cw = Math.max(124, c.measureText(lab).width + 24 + (th === "sign" ? 16 : 0)) * sc;
      let x = X0 + 20 + Math.max(0, r.in) / MAXD * LANE; if (x < edge) x = edge; edge = x + cw + 18;
      if (x + cw > W - 6) { c.restore(); edge = 1e9; return; }          // pas de note coupee au bord
      c.translate(x, 250 - 75 * sc); c.scale(sc, sc);
      card(c, r, th, first, first && near, t);
      c.restore(); wxDot(c, r, x + cw - 4, 250 - 75 * sc + 4);
    });
    wxBadge(c, d, W - 90, 28);
  }
  RSIM.FAMILIES.pnLane = pnLane;
  RSIM.ASPECT = RSIM.ASPECT || {};
  RSIM.PNCARD = { card: (...a) => card(...a), cardW: (...a) => cardW(...a), theme: () => theme(), THS };   /* element « notes du copilote » des dashs / overlays */
  /* variante : rapport au centre, prochain virage a gauche, virage d'apres a droite, barre sur toute la largeur */
  function cardW(c, r, th) { const s = ST[th], p = parse(r.t); let lab = p.rest || (p.lv ? "" : r.t); if (s.up) lab = lab.toUpperCase();
    c.font = `${s.it ? "italic " : ""}${s.tw} 19px "${s.font}", Rajdhani, sans-serif`; return Math.max(124, c.measureText(lab).width + 24 + (th === "sign" ? 16 : 0)); }
  function pnCenter(c, d, _th, t) {
    const th = theme(), s = ST[th];
    c.fillStyle = "#000"; c.fillRect(0, 0, W, H);
    rr(c, 425, 40, 250, 380, 14); c.fillStyle = "#050000"; c.fill(); c.lineWidth = 2; c.strokeStyle = "#1c0000"; c.stroke();
    const g = d.gear == null ? "-" : d.gear < 0 ? "R" : d.gear === 0 ? "N" : String(d.gear).slice(-1);
    seven(c, g, 550 - 50 * 1.75, 230 - 85 * 1.75, 1.75);
    const pn = d.pn, rows = pn && pn.next ? pn.next.slice(0, 2) : [];
    c.textAlign = "center"; c.textBaseline = "middle";
    if (!rows.length) { c.fillStyle = "#555"; c.font = "600 22px Rajdhani, sans-serif";
      c.fillText(pn ? "Pas de notes" : "En attente", 212, 230); c.fillText("d'une spéciale", 888, 230); return; }
    const r0 = rows[0], id = r0.id != null ? r0.id : r0.t + "@" + Math.round((pn.d || 0) + r0.in);
    if (!START[id] || START[id].in < r0.in) { for (const k in START) delete START[k]; START[id] = { in: Math.max(60, r0.in) }; }
    const k = Math.max(0, Math.min(1, 1 - r0.in / START[id].in)), near = r0.in <= 50 * (WXF[wxOf(d)] || 1), p0 = parse(r0.t);
    c.font = "700 16px Rajdhani, sans-serif"; c.fillStyle = "#666"; c.fillText("PROCHAIN", 212, 26); c.fillText("ENSUITE", 888, 26);
    [[r0, 212, 1.75, true], [rows[1], 888, 1.3, false]].forEach(([r, cx, sc, first]) => { if (!r) return;
      c.save(); if (!first) { c.globalAlpha = 0.6; c.filter = "grayscale(1)"; } const cw = cardW(c, r, th) * sc, fit = Math.min(1, 380 / cw);
      c.translate(cx - cw * fit / 2, 230 - 75 * sc * fit); c.scale(sc * fit, sc * fit); card(c, r, th, first, first && near, t); c.restore();
      wxDot(c, r, cx + cw * fit / 2 - 4, 230 - 75 * sc * fit + 4); });
    wxBadge(c, d, 550, 22);
    const wf = WXF[wxOf(d)] || 1, bc = barCol(r0.in, wf), bx = 30, bw = W - 60, by = 452, bh = th === "elegant" ? 6 : 22;
    rr(c, bx, by, bw, bh, bh / 2); c.fillStyle = "#151515"; c.fill();
    if (k > 0) { rr(c, bx, by, Math.max(bh, bw * k), bh, bh / 2); c.fillStyle = bc; if (th === "arcade" || r0.in <= 50 * wf) { c.shadowColor = bc; c.shadowBlur = 16; } c.fill(); c.shadowBlur = 0; }
    c.font = "800 18px Rajdhani, sans-serif"; c.textAlign = "right"; c.fillStyle = k > 0.93 ? "#000" : "#bbb"; c.fillText(Math.max(0, Math.round(r0.in)) + " m", bx + bw - 12, by + bh / 2 + 1);
  }
  RSIM.FAMILIES.pnCenter = pnCenter;
  RSIM.ASPECT.pnCenter = [W, H];

  RSIM.ASPECT = RSIM.ASPECT || {};
  RSIM.ASPECT.pnLane = [W, H];
})();
