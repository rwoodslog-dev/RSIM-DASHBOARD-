/* RSC Dashboard - elements « photo » (boutons, voyants, rapports, instruments, matrices LED, cadrans, voitures, pneus,
   cadres, habillage, fonds). Images dans web/rsc/ ; dessin et animations dans rsc_*.js. Charge par rsim_plus.js. */
"use strict";
(function () {
  const C = window.RSIMC; if (!C || C.RSC_PHOTO) return; C.RSC_PHOTO = true;
  const BASE = ((document.currentScript && document.currentScript.src) || "").replace(/[^\/]*$/, "");
  window.RSC_BASE = BASE;
  const LIBS = ["rsc_boutons.js", "rsc_gear.js", "rsc_instr.js", "rsc_cadre.js"];
  /* d284 : positions des phares / feux arriere placees par l'utilisateur (feux.html) */
  window.RSC_FEUX = window.RSC_FEUX || {}; try { const k = localStorage.getItem("rscFeux"); if (k) window.RSC_FEUX = JSON.parse(k); } catch (e) {}
  fetch("api/feux", { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => { if (j && typeof j === "object" && !j.error) { window.RSC_FEUX = j; try { localStorage.setItem("rscFeux", JSON.stringify(j)); } catch (e) {} } }).catch(() => {});
  const IMG = {}; const img = f => { if (!IMG[f]) { IMG[f] = new Image(); IMG[f].src = BASE + f; } return IMG[f]; };
  const hexOf = c => ({ rouge: "#ff2a1a", orange: "#ff8a1a", jaune: "#ffd21a", vert: "#22d04a", turquoise: "#1fd6c8", bleu: "#2a7cff", violet: "#9b4dff", rose: "#ff4fa8", blanc: "#ffffff" }[c] || c || "#ff2a1a");
  const num = v => { const n = +v; return isNaN(n) ? 0 : n; };
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const v = (d, f) => C.val(d || {}, f);
  const frac = (w, d) => { const x = num(v(d, w.field)), lo = num(w.min), hi = w.maxField ? num(v(d, w.maxField)) || num(w.max) : num(w.max); return hi > lo ? clamp((x - lo) / (hi - lo), 0, 1) : 0; };
  const rpmFrac = d => d && d.maxRpm > 0 ? clamp(d.rpm / d.maxRpm, 0, 1) : 0;
  const SM = new WeakMap(); const S = w => { let s = SM.get(w); if (!s) SM.set(w, s = {}); return s; };     // etat d'animation hors du dash (jamais enregistre)
  const dtOf = (w, t) => { const s = S(w), p = s.rt; s.rt = t; return p == null ? 1 / 60 : clamp(t - p, 0, 0.1); };
  const press = (w, t) => !!(w._pressed && t - w._pressed < 0.2);
  const newPress = w => { const s = S(w); if (w._pressed && w._pressed !== s.pk) { s.pk = w._pressed; return true; } return false; };
  const tc = t => (t == null ? null : t > 200 ? t - 273.15 : t);
  const fit = (w, sw, sh) => Math.min(w.w / sw, w.h / sh);
  /* d269 : etire a la taille du cadre (largeur et hauteur libres) ou garde les proportions */
  const place = (c, w, sw, sh, fn) => { if (w.stretch) { c.save(); c.translate(w.x + w.w / 2, w.y + w.h / 2); c.scale(w.w / sw, w.h / sh); fn(0, 0, 1); c.restore(); } else fn(w.x + w.w / 2, w.y + w.h / 2, fit(w, sw, sh)); };
  /* fond derriere l'element : transparent ou couleur au choix (coins arrondis) */
  const back = (c, w) => { if (!w.bgOn) return; c.save(); C.H_.rrect(c, w.x, w.y, w.w, w.h, num(w.radius)); c.fillStyle = w.bgColor || "#000000"; c.fill(); c.restore(); };
  const fcss = w => w.font ? (z => C.H_.fontCss(w.font, z, w.bold !== false)) : null;   // d272 : police au choix
  const tsz = w => clamp((num(w.textSize) || 100) / 100, 0.3, 3);   // d276 : taille du texte (en %)
  const tcol = w => w.textSame === false && w.textColor ? w.textColor : null;   // d273 : couleur des textes au choix
  const inten = w => w.intensity == null || w.intensity === "" ? 1 : clamp(num(w.intensity), 0, 2);
  /* pictogramme (icones de l'appli + les 7000 icones mdi) dans la zone (x, y, s) */
  function icoFn(name) { if (name && /^mdi:/.test(name) && C.ICONS && !window.RSIM_MDI && C.mdiReady) C.mdiReady(); return name && C.ICONS && C.ICONS[name] ? (c, x, y, s, col) => C.ICONS[name](c, x, y, s / 0.8, col) : null; }

  function register() {
    const { R, DEFAULTS, CATALOG } = C, BTN = window.RSCBTN, GEAR = window.RSCGEAR, INS = window.RSCINSTR, MX = window.RSCMATRIX, AUTO = window.RSCAUTO, DIAL = window.RSCDIAL, CAD = window.RSCCADRE;
    if (!BTN || !GEAR || !INS || !MX || !AUTO || !DIAL || !CAD) return;
    const KIND = id => (BTN.sprites[id] || {}).k;

    /* d306 : interrupteur a capot (sécurité / ignition) : 1er appui = on leve juste le capot (aucune touche),
       2e appui = interrupteur ON (touche), 3e appui = le capot se referme et coupe (touche) */
    /* d310 : boutons « a etat » (phares, pit, warning, essuie-glace, DRS...) : restent allumes apres l'appui, sauf si on a choisi autrement dans l'editeur */
    C.LATCHY = w => /pit|limit|phare|light|essuie|wiper|warning|feux|drs|ventil/i.test((w.model || "") + " " + (w.text || "")) && !/appel|flash/i.test(w.text || "");
    C.latchOf = w => w.latch === false && !w.latchUser && C.LATCHY(w) ? true : w.latch !== false;
    /* d310 : coupe-contact : le bouton est-il sur ON ? (cle : des le 1er cran ; capot : interrupteur leve ; molette : hors 0 ; le reste : allume) */
    C.isOn = w => { const sp = w && w.type === "rscbtn" && BTN.sprites[w.model || ""]; if (!sp) return false; const k = sp.k, p = S(w).pos || 0;
      if (k === "cover") return p >= sp.f.length - 1; if (k === "key") return p >= 1; if (/^knob/.test(k)) return p > 0; return !!S(w).on; };
    C.cutBlocked = (dsh, w) => { if (!dsh || !w || !w.id) return null; let r = null;
      (dsh.pages || []).forEach(pg => (pg.widgets || []).forEach(c => { if (!r && c !== w && c.cut && Array.isArray(c.cutFor) && c.cutFor.includes(w.id) && !C.isOn(c)) r = c; }));
      return r; };
    C.coverOpening = w => { const sp = w && w.type === "rscbtn" && BTN.sprites[w.model || ""]; return !!(sp && sp.k === "cover" && !(S(w).pos || 0)); };
    /* ---------- bouton photo : appui anime, LED, couleur, icone ou texte ---------- */
    R.rscbtn = (c, w, d, t) => {
      const id = w.model || "start_noir", sp = BTN.sprites[id]; if (!sp) return; const k = sp.k, st = S(w), dt = dtOf(w, t), n = Math.max(2, num(w.positions) || 6);
      if (newPress(w)) {                                            // nouvel appui : etat suivant
        if (k === "knob" || k === "knobled" || k === "knobring") S(w).pos = ((S(w).pos || 0) + 1) % n;
        else if (k === "cover" || k === "key") S(w).pos = ((S(w).pos || 0) + 1) % sp.f.length;
        else S(w).on = !S(w).on;
      }
      st.down = press(w, t);
      const lit = w.field ? C.lampOn(w, d) : null;
      if (k === "knob" || k === "knobled" || k === "knobring") { st.v = S(w).pos || 0; st.n = n; st.lit = w.field ? (lit ? 1 : 0.25) : 1; }
      else if (k === "cover" || k === "key") st.v = S(w).pos || 0;
      else if (k === "push" || k === "pushsq" || k === "func") st.v = lit != null ? (lit ? 1 : 0) : (!C.latchOf(w) ? (st.down ? 1 : 0) : (S(w).on ? 1 : 0));
      else st.v = lit != null ? (lit ? 1 : 0) : (S(w).on ? 1 : 0);
      if (k === "pushsq" || k === "lamp") st.deco = w.text ? { text: w.text, font: w.font || "", color: tcol(w), size: tsz(w) } : w.icon ? { fn: icoFn(w.icon) } : null;
      if (w.mode) st.mode = w.mode;
      st.intensity = inten(w); back(c, w); place(c, w, sp.w, sp.h2, (x, y, s) => BTN.draw(c, img("boutons.webp"), id, x, y, s, st, t, dt, w.color));
    };
    /* ---------- voyant photo : base, couleur, icone / texte, allume par la telemetrie ---------- */
    R.rscvoyant = (c, w, d, t) => {
      const id = w.model || "v_rond", sp = BTN.sprites[id]; if (!sp) return; const st = S(w), dt = dtOf(w, t);
      let on = C.lampOn(w, d); if (on && w.blink) on = (t * 2.2) % 1 < 0.55;
      st.v = on ? 1 : 0; st.down = press(w, t); st.mode = w.mode || (id === "b_carre" ? "verre" : "icone");
      st.deco = w.text ? { text: w.text, font: w.font || "", color: tcol(w), size: tsz(w) } : w.icon ? { fn: icoFn(w.icon) } : null;
      st.intensity = inten(w); back(c, w); place(c, w, sp.w, sp.h2, (x, y, s) => BTN.draw(c, img("boutons.webp"), id, x, y, s, st, t, dt, w.color));
    };
    /* ---------- indicateur de rapport 7 segments (cadres et ecrans combinables) ---------- */
    R.rscgear = (c, w, d, t) => {
      const inn = w.inner || "m1", fr = w.frame === undefined ? inn : w.frame, st = S(w), dt = dtOf(w, t), g = +d.gear;
      st.gear = isNaN(g) ? "N" : g < 0 ? "R" : g === 0 ? "N" : String(g); st.leds = GEAR.ledsFor((GEAR.frames || {})[fr] ? "m1" : (fr || inn), rpmFrac(d), true, t);
      const [sw, sh] = GEAR.size(inn, fr);
      const o = { color: hexOf(w.color), ledColor: hexOf(w.ledColor || w.color), frame: fr, inner: inn, intensity: inten(w), frameImg: img("gearframes.webp"), fontCss: fcss(w), align: w.align || "center", textScale: tsz(w) }; back(c, w);
      if (w.stretch !== false) { c.save(); c.translate(w.x + w.w / 2, w.y + w.h / 2); c.scale(w.w / sw, w.h / sh); GEAR.draw(c, img("gears.webp"), inn, 0, 0, 1, st, dt, o); c.restore(); return; }   // d267 : s'etire a la taille choisie
      GEAR.draw(c, img("gears.webp"), inn, w.x + w.w / 2, w.y + w.h / 2, fit(w, sw, sh), st, dt, o);
    };
    /* ---------- instruments : shift lights, LED, jauge, compteurs, ecrans ---------- */
    R.rscinstr = (c, w, d, t) => {
      const id = w.model || "shift10", it = INS.items[id]; if (!it) return; const st = S(w), dt = dtOf(w, t), o = { color: hexOf(w.color) };
      st.t = t;
      if (id === "shift10" || id === "shift5") { st.value = w.field ? frac(w, d) : rpmFrac(d); o.from = num(w.start) || 0.6; }
      else if (id === "led_rond" || id === "led_carre") st.value = w.field ? C.lampOn(w, d) : rpmFrac(d) >= (num(w.shift) || 0.95);
      else if (id === "jauge") { st.value = w.field ? frac(w, d) : (v(d, "fuelFrac") || 0); if (st.value < 0.15) o.color = hexOf(w.lowColor || "#ff2a1a"); }
      else if (id === "compteur" || id === "compteur_p") { st.value = frac(w, d); Object.assign(o, { max: num(w.max) / (num(w.div) || 1), min: num(w.min) / (num(w.div) || 1), ticks: num(w.ticks) || 8, redFrom: num(w.redFrom) || 0.85, unit: w.unit || "" }); }
      else if (id === "ecran_gear") { const g = +d.gear; st.text = isNaN(g) ? "N" : g < 0 ? "R" : g === 0 ? "N" : String(g); }
      else { const x = v(d, w.field); st.text = x == null ? "" : C.fmt(x, { format: w.format || "num", decimals: num(w.decimals) }); if (w.suffix) st.text += w.suffix; }
      o.intensity = inten(w); o.fontCss = fcss(w); o.fontFam = w.font || ""; o.labelColor = tcol(w); o.textScale = tsz(w); if (w.align) o.align = w.align; if (w.textSame === false && w.textColor) o.textColor = w.textColor; back(c, w); place(c, w, it.w, it.h, (x, y, s) => INS.draw(c, img("instr.webp"), id, x, y, s, st, dt, o));
    };
    /* ---------- matrices de LED : messages (PIT, compte a rebours, FFB, TC, ABS...), texte libre ou valeur ---------- */
    function autoMsg(w, d, t) {
      if (d.limiter || d.pitLane) return "PIT";
      const hb = num(v(d, "handbrake")); if (hb > 0.5) return "FREIN A MAIN";
      const L = [];
      if (d.pos) L.push("P" + d.pos); if (d.lap) L.push("L" + d.lap);
      if (d.fuel != null && !isNaN(+d.fuel)) L.push("FUEL " + Math.round(d.fuel) + "L");
      const ffb = v(d, "ffbPct"); if (ffb != null && !isNaN(+ffb)) L.push("FFB " + Math.round(ffb) + "%");
      if (d.tc != null) L.push("TC " + d.tc); if (d.abs != null) L.push("ABS " + d.abs); if (d.bb) L.push("BB " + (+d.bb).toFixed(1));
      if (!L.length) return ""; const k = Math.floor(t / (num(w.every) || 3)) % L.length; return L[k];
    }
    /* d284 : matrice avec une police au choix (au lieu des points LED) : meme messages, texte lumineux qui defile s'il est trop long */
    const mxFont = (c, r, txt, w, t, t0, col, I) => { c.save(); c.beginPath(); c.rect(r[0], r[1], r[2], r[3]); c.clip();
      const H = C.H_, dk = H.DIGI && H.DIGI[w.font] && H.digiOK(txt) ? H.DIGI[w.font] : null;      /* 7 segments : lettres et chiffres dessines comme un afficheur */
      let fs = r[3] * (dk ? 0.86 : 0.8) * tsz(w); c.font = C.H_.fontCss(dk ? "Arial" : w.font, fs, true); const tw = dk ? H.digiW(txt, fs, dk) : c.measureText(txt).width;
      let x = r[0] + r[2] / 2; c.textAlign = "center";
      if (tw > r[2] * 0.96) { const L = tw + r[2] * 0.3, sp = (num(w.speed) || 12) * r[3] * 0.08, k = ((t - (t0 || 0)) * sp) % (L + r[2]); c.textAlign = "left"; x = r[0] + r[2] - k; }
      c.textBaseline = "middle"; c.fillStyle = col; c.shadowColor = col; c.shadowBlur = r[3] * 0.25 * Math.min(1.5, I); c.globalAlpha = Math.min(1, 0.3 + 0.7 * I);
      if (dk) { c.restore(); c.save(); c.beginPath(); c.rect(r[0], r[1], r[2], r[3]); c.clip();
        c.globalAlpha = Math.min(1, 0.3 + 0.7 * I); H.digi(c, txt, c.textAlign === "left" ? x : x, r[1] + r[3] * 0.5, fs, col, c.textAlign === "left" ? "left" : "center", r[3] * 0.2 * Math.min(1.5, I), dk); c.restore(); return; }
      c.fillText(txt, x, r[1] + r[3] * 0.53); c.shadowBlur = 0; c.globalAlpha = Math.min(1, 0.5 * I); c.fillText(txt, x, r[1] + r[3] * 0.53); c.restore(); };
    R.rscmatrix = (c, w, d, t) => {
      const id = w.model || "matrice_1", st = S(w), dt = dtOf(w, t);
      let txt = w.content === "text" ? (w.text || "") : w.content === "field" ? (() => { const x = v(d, w.field); return x == null ? "" : C.fmt(x, { format: w.format || "num", decimals: num(w.decimals) }) + (w.suffix || ""); })() : autoMsg(w, d, t);
      if (txt !== st._last) { st._last = txt; st._t0 = t; } st.text = txt; st.t = t - (st._t0 || 0);
      const o = { color: hexOf(w.color), speed: num(w.speed) || 12, intensity: inten(w) }; back(c, w);
      if (id === "ecran_matrice") { const it = INS.items[id]; place(c, w, it.w, it.h, (x, y, s) => INS.draw(c, img("instr.webp"), id, x, y, s, st, dt, o)); return; }
      const m = MX.items[id]; if (!m) return;
      if (w.font) { const keep = st.text; st.text = ""; place(c, w, m.w, m.h, (x, y, s) => { MX.draw(c, img("matrices.webp"), id, x, y, s, st, dt, o);
          const p = m.d || 20, X0 = x - m.w * s / 2, Y0 = y - m.h * s / 2, r = [X0 + (m.cols[0] - p) * s, Y0 + (m.rows[0] - p) * s, (m.cols[m.cols.length - 1] - m.cols[0] + 2 * p) * s, (m.rows[m.rows.length - 1] - m.rows[0] + 2 * p) * s];
          const g = c.createLinearGradient(0, r[1], 0, r[1] + r[3]); g.addColorStop(0, "#0d0e10"); g.addColorStop(1, "#040405"); c.fillStyle = g; c.beginPath(); c.roundRect(r[0], r[1], r[2], r[3], 6 * s); c.fill();
          mxFont(c, r, keep, w, t, st._t0, o.color, o.intensity); }); st.text = keep; return; }
      place(c, w, m.w, m.h, (x, y, s) => MX.draw(c, img("matrices.webp"), id, x, y, s, st, dt, o));
    };
    /* ---------- cadrans photo ---------- */
    R.rscdial = (c, w, d, t) => {
      const s = w.model || "blanc"; if (!DIAL.styles[s]) return; const demi = s === "demi", size = Math.min(w.w, w.h * (demi ? 1.85 : 1)) * 0.98;
      const q = frac(w, d), dd = S(w); dd.q = dd.q == null ? q : dd.q + (q - dd.q) * Math.min(1, dtOf(w, t) * 12);
      back(c, w); const D0 = DIAL.styles[s].bague, dw = D0.w, dh = demi ? D0.h : D0.h; const draw1 = (x, y, sz) => DIAL.draw(c, img("cadrans.webp"), s, x, y, sz, dd.q, { min: num(w.min) / (num(w.div) || 1), max: num(w.max) / (num(w.div) || 1), ticks: num(w.ticks) || 8, redFrom: num(w.redFrom) || 2, unit: w.unit || "", fontFam: w.font || "", labelColor: tcol(w), textScale: tsz(w) });
      if (w.stretch) { c.save(); c.translate(w.x + w.w / 2, w.y + w.h / 2); c.scale(w.w / dw, w.h / dh); draw1(0, 0, dw); c.restore(); } else draw1(w.x + w.w / 2, w.y + w.h / 2, size);
    };
    /* ---------- pneus : voiture vue du dessus (temperature, usure, phares, feux stop) ou vue classique ---------- */
    const TYRE = d => ({ temp: [0, 1, 2, 3].map(i => tc((d.tyreT || [])[i])), wear: [0, 1, 2, 3].map(i => { const x = (d.tyreWear || [])[i]; return x == null ? 1 : x > 1.5 ? x / 100 : x; }) });
    R.rsccar = (c, w, d, t) => {
      const k = w.model || "gt", a = AUTO.cars[k]; if (!a) return; const st = S(w), ty = TYRE(d);
      st.temp = ty.temp; st.wear = ty.wear; st.brake = clamp(num(d.brake), 0, 1);
      const lights = w.lights === "auto" ? !!(d.lights || (+d.lightsStage || 0) >= 1) : w.lights !== "off";
      const HI = ["chaud", "xenon", "barre", "vintage"].indexOf(w.halo || "xenon"), haloH = w.halo === "aucun" ? 0 : 1.4;
      const sc = Math.min(w.w / (a.w + 120), w.h / (a.h * (1 + (lights && k !== "mono" ? haloH * 0.42 : 0))));
      const cy = w.y + w.h - a.h * sc / 2 - 4;
      AUTO.draw(c, img("autos.webp"), k, w.x + w.w / 2, cy, sc, st, { color: w.finish ? w.color : "", finish: w.finish || "", lights, halo: HI >= 0 && haloH ? true : null, haloIdx: HI,
        number: w.number || "", fontFam: w.font || "", labelColor: tcol(w), textScale: tsz(w), tyre: w.tyre || (k === "mono" ? "mono" : "gt"), out: clamp(num(w.out), 0, 1) });
    };
    R.rsctyres = (c, w, d, t) => {
      const ty = TYRE(d); AUTO.classic(c, w.x + w.w / 2, w.y + w.h / 2, w.w, w.h, { temp: ty.temp, wear: ty.wear, brakeT: [0, 1, 2, 3].map(i => tc((d.brakeT || [])[i])) }, { tyre: w.tyre || "gt", center: w.center || "chassis", fontFam: w.font || "", labelColor: tcol(w), textScale: tsz(w) });
    };
    /* ---------- cadre photo plein ecran (s'allonge sans deformation) ---------- */
    let CM = null; fetch(BASE + "cadres/cadres.json").then(r => r.json()).then(j => { CM = j; if (window.RSIMC_onCat) window.RSIMC_onCat(); }).catch(() => {});
    R.rscframe = (c, w, d, t) => { if (!CM) return; const k = w.model || "demi_ovale_carbone", m = CM[k]; if (!m) return;
      CAD.draw(c, img("cadres/" + k + ".webp"), m, w.x, w.y, w.w, w.h, m.ovf ? img("cadres/" + m.ovf) : null); };
    /* ---------- habillage : plaques, vis, bagues, rivets (texte grave) ---------- */
    const HAB = {"plaque_alu": [0, 0, 284, 134], "cadre": [286, 0, 282, 157], "plaque_noire": [570, 0, 284, 133], "vis_cruci": [856, 0, 158, 157], "vis_btr": [1016, 0, 160, 160], "bague_chrome": [0, 162, 273, 266], "separateur": [275, 162, 281, 38], "bague_noire": [558, 162, 258, 256], "etiquette": [818, 162, 290, 115], "rivets": [0, 430, 292, 55], "pastille": [294, 430, 224, 230], "coin": [520, 430, 189, 172], "cache": [711, 430, 217, 263], "grille_ronde": [930, 430, 273, 268], "grille_rect": [0, 700, 278, 195], "plaque_vis": [280, 700, 224, 224]}, HABN = { plaque_alu: "Plaque alu", plaque_noire: "Plaque noire", vis_cruci: "Vis cruciforme", vis_btr: "Vis BTR", cadre: "Cadre", separateur: "Séparateur", rivets: "Rivets", coin: "Coin",
  bague_chrome: "Bague chrome", bague_noire: "Bague noire", etiquette: "Étiquette", pastille: "Pastille logo", grille_ronde: "Grille ronde", grille_rect: "Grille rectangle", cache: "Cache rabattable", plaque_vis: "Plaque vissée" };
    function engrave(c, s, x, y, ww, hh, light, font, col, al, sz) { const FF = font ? "'" + font + "',sans-serif" : "'Roboto Condensed','Arial Narrow',sans-serif"; let fs = hh * 0.42 * (sz || 1); c.font = "700 " + fs + "px " + FF; const tw = c.measureText(s).width; if (tw > ww * 0.84) { fs *= ww * 0.84 / tw; c.font = "700 " + fs + "px " + FF; }
      c.textAlign = al || "center"; c.textBaseline = "middle"; if (al === "left") x -= ww * 0.42; else if (al === "right") x += ww * 0.42;
      if (col) { c.fillStyle = col; c.fillText(s, x, y); return; } if (light) { c.fillStyle = "#d9dde3"; c.fillText(s, x, y); return; } c.fillStyle = "rgba(255,255,255,.18)"; c.fillText(s, x, y + 1.5); c.fillStyle = "rgba(0,0,0,.75)"; c.fillText(s, x, y); }
    R.rsctrim = (c, w, d, t) => { const k = w.model || "plaque_alu", r = HAB[k]; if (!r) return; const im = img("habillage.webp"); if (!im.complete) return; back(c, w);
      c.drawImage(im, r[0], r[1], r[2], r[3], w.x, w.y, w.w, w.h); if (w.text) engrave(c, w.text, w.x + w.w / 2, w.y + w.h / 2, w.w, w.h, k === "plaque_noire" || k === "etiquette", w.font || "", tcol(w), w.align, tsz(w)); };

    /* ---------- d271 : boitiers assortis aux fonds (shift lights 9 LED, ecran, matrice LED, jauge) ---------- */
    const BX = {"alu": {"shift": {"x": 0, "w": 790, "h": 65, "leds": [[101.5, 30.7, 18.2], [174.5, 30.7, 18.2], [247.5, 30.7, 18.2], [320.5, 30.7, 18.2], [394.5, 30.7, 18.2], [467.5, 30.7, 18.2], [542.5, 30.7, 18.2], [615.5, 30.7, 18.2], [688.5, 30.7, 18.2]], "y": 0}, "ecran": {"x": 0, "w": 416, "h": 219, "win": [35, 36, 346, 149], "y": 69}, "matrice": {"x": 420, "w": 416, "h": 98, "win": [32, 28, 351, 42], "y": 69}, "jauge": {"x": 840, "w": 100, "h": 276, "win": [31, 29, 38, 218], "y": 69}}, "titane": {"shift": {"x": 0, "w": 795, "h": 67, "leds": [[102.1, 31.7, 18.8], [175.6, 31.7, 18.8], [249.1, 31.7, 18.8], [322.5, 31.7, 18.8], [397.0, 31.7, 18.8], [470.5, 31.7, 18.8], [545.9, 31.7, 18.8], [619.4, 31.7, 18.8], [692.9, 31.7, 18.8]], "y": 349}, "ecran": {"x": 0, "w": 424, "h": 226, "win": [37, 38, 350, 151], "y": 420}, "matrice": {"x": 428, "w": 417, "h": 101, "win": [33, 29, 351, 43], "y": 420}, "jauge": {"x": 849, "w": 104, "h": 290, "win": [33, 32, 38, 226], "y": 420}}, "anodise": {"shift": {"x": 0, "w": 790, "h": 63, "leds": [[101.5, 29.8, 17.7], [174.5, 29.8, 17.7], [247.5, 29.8, 17.7], [320.5, 29.8, 17.7], [394.5, 29.8, 17.7], [467.5, 29.8, 17.7], [542.5, 29.8, 17.7], [615.5, 29.8, 17.7], [688.5, 29.8, 17.7]], "y": 714}, "ecran": {"x": 0, "w": 425, "h": 230, "win": [37, 38, 351, 155], "y": 781}, "matrice": {"x": 429, "w": 421, "h": 100, "win": [33, 31, 354, 39], "y": 781}, "jauge": {"x": 854, "w": 103, "h": 281, "win": [32, 30, 38, 221], "y": 781}}, "carbone_mat": {"shift": {"x": 0, "w": 792, "h": 64, "leds": [[101.8, 30.2, 18.0], [174.9, 30.2, 18.0], [248.1, 30.2, 18.0], [321.3, 30.2, 18.0], [395.5, 30.2, 18.0], [468.7, 30.2, 18.0], [543.9, 30.2, 18.0], [617.1, 30.2, 18.0], [690.2, 30.2, 18.0]], "y": 1066}, "ecran": {"x": 0, "w": 425, "h": 229, "win": [36, 35, 353, 158], "y": 1134}, "matrice": {"x": 429, "w": 420, "h": 99, "win": [32, 29, 355, 40], "y": 1134}, "jauge": {"x": 853, "w": 104, "h": 284, "win": [32, 31, 39, 223], "y": 1134}}, "carbone_brillant": {"shift": {"x": 0, "w": 804, "h": 66, "leds": [[103.3, 31.2, 18.5], [177.6, 31.2, 18.5], [251.9, 31.2, 18.5], [326.2, 31.2, 18.5], [401.5, 31.2, 18.5], [475.8, 31.2, 18.5], [552.1, 31.2, 18.5], [626.4, 31.2, 18.5], [700.7, 31.2, 18.5]], "y": 1422}, "ecran": {"x": 0, "w": 433, "h": 238, "win": [37, 38, 358, 163], "y": 1492}, "matrice": {"x": 437, "w": 418, "h": 106, "win": [37, 32, 345, 42], "y": 1492}, "jauge": {"x": 859, "w": 116, "h": 305, "win": [36, 32, 44, 240], "y": 1492}}, "carbone_forge": {"shift": {"x": 0, "w": 796, "h": 66, "leds": [[102.3, 31.2, 18.5], [175.8, 31.2, 18.5], [249.4, 31.2, 18.5], [322.9, 31.2, 18.5], [397.5, 31.2, 18.5], [471.1, 31.2, 18.5], [546.6, 31.2, 18.5], [620.2, 31.2, 18.5], [693.7, 31.2, 18.5]], "y": 1801}, "ecran": {"x": 0, "w": 428, "h": 235, "win": [39, 39, 349, 158], "y": 1871}, "matrice": {"x": 432, "w": 419, "h": 102, "win": [35, 32, 349, 39], "y": 1871}, "jauge": {"x": 855, "w": 110, "h": 293, "win": [36, 34, 38, 227], "y": 1871}}}, BXN = { alu: "Alu brossé", titane: "Titane", anodise: "Anodisé noir", carbone_mat: "Carbone mat", carbone_brillant: "Carbone brillant", carbone_forge: "Carbone forgé" };
    const SHC = ["#22e04a", "#22e04a", "#22e04a", "#22e04a", "#ffd21a", "#ffd21a", "#ffd21a", "#ff2a1a", "#ff2a1a"];
    const screen = (c, r, col, I) => { const g = c.createLinearGradient(r[0], r[1], r[0], r[1] + r[3]); g.addColorStop(0, "#0d0e10"); g.addColorStop(1, "#040405"); c.fillStyle = g; c.fillRect(r[0], r[1], r[2], r[3]);
      if (col && I > 0) { c.save(); c.globalAlpha = 0.10 * Math.min(1.5, I); c.fillStyle = col; c.fillRect(r[0], r[1], r[2], r[3]); c.restore(); } };
    const glowDot = (c, x, y, r, col, a) => { if (a < 0.02) return; const g = c.createRadialGradient(x, y, 0, x, y, r * 2.3); g.addColorStop(0, col); g.addColorStop(0.4, col); g.addColorStop(1, "rgba(0,0,0,0)");
      c.save(); c.globalCompositeOperation = "lighter"; c.globalAlpha = Math.min(1, a * 0.5); c.fillStyle = g; c.fillRect(x - r * 2.3, y - r * 2.3, r * 4.6, r * 4.6); c.restore();
      c.save(); c.globalAlpha = Math.min(1, a); const g2 = c.createRadialGradient(x - r * 0.3, y - r * 0.35, 0, x, y, r); g2.addColorStop(0, "#ffffff"); g2.addColorStop(0.35, col); g2.addColorStop(1, col); c.fillStyle = g2; c.beginPath(); c.arc(x, y, r, 0, 7); c.fill(); c.restore(); };
    const mxDraw = (c, w, d, t, st, r0, col, I, H) => { screen(c, r0, null, 0);
      if (w.font) { const txt = w.content === "text" ? (w.text || "") : w.content === "field" ? (() => { const x = v(d, w.field); return x == null ? "" : C.fmt(x, { format: w.format || "num", decimals: num(w.decimals) }) + (w.suffix || ""); })() : autoMsg(w, d, t);
        if (txt !== st.last) { st.last = txt; st.t0 = t; } mxFont(c, [r0[0] + r0[2] * 0.02, r0[1], r0[2] * 0.96, r0[3]], txt, w, t, st.t0, col, I); return; } const rows = 5, ph0 = Math.min(r0[3] / rows, H * 0.108),     // meme densite de LED que les premieres matrices (40 x 5)
        cols = Math.max(5, Math.floor((r0[2] - ph0 * 0.8) / ph0)), r = [r0[0] + (r0[2] - cols * ph0) / 2, r0[1] + (r0[3] - rows * ph0) / 2, cols * ph0, rows * ph0], ph = ph0, pw = ph0, rd = ph0 * 0.36;
      const txt = w.content === "text" ? (w.text || "") : w.content === "field" ? (() => { const x = v(d, w.field); return x == null ? "" : C.fmt(x, { format: w.format || "num", decimals: num(w.decimals) }) + (w.suffix || ""); })() : autoMsg(w, d, t);
      if (txt !== st.last) { st.last = txt; st.t0 = t; } const bits = window.RSCMATRIX ? RSCMATRIX.bits(txt) : []; let off;
      if (bits.length <= cols) off = Math.floor((cols - bits.length) / 2); else { const L = bits.length + 4, kk = Math.floor(((t - (st.t0 || 0)) * (num(w.speed) || 12)) % (L + cols)); off = cols - kk; }
      for (let ri = 0; ri < rows; ri++) for (let ci = 0; ci < cols; ci++) { const x = r[0] + pw * (ci + 0.5), y = r[1] + ph * (ri + 0.5), bx = ci - off, on = bx >= 0 && bx < bits.length && bits[bx][ri];
        c.fillStyle = "#1c1d20"; c.beginPath(); c.arc(x, y, rd, 0, 7); c.fill(); if (on) glowDot(c, x, y, rd, col, I); } };
    R.rscbox = (c, w, d, t) => {
      const mat = BX[w.model || "alu"] || BX.alu, k = w.kind || "shift", e = mat[k]; if (!e) return; const im = img("boitiers.webp"); if (!im.complete || !im.naturalWidth) return;
      const st = S(w), dt = dtOf(w, t), I = inten(w), col = hexOf(w.color); back(c, w);
      let sx = w.w / e.w, sy = w.h / e.h, ox = w.x, oy = w.y; if (w.stretch === false) { sx = sy = Math.min(sx, sy); ox = w.x + (w.w - e.w * sx) / 2; oy = w.y + (w.h - e.h * sy) / 2; }
      c.save(); c.translate(ox, oy); c.scale(sx, sy);
      if (k === "ecran") { const r = e.win; screen(c, r, col, I); const x = v(d, w.field || "speed"); let s0 = x == null ? "" : C.fmt(x, { format: w.format || "num", decimals: num(w.decimals) }) + (w.suffix || "");
        const tc = w.textSame === false && w.textColor ? w.textColor : col; c.save(); c.beginPath(); c.rect(r[0], r[1], r[2], r[3]); c.clip(); let fs = r[3] * 0.62; const FC = fcss(w) || (z => "700 " + z + "px 'DSEG7 Classic','Share Tech Mono',monospace"), al = w.align || "right";
        c.font = FC(fs); const tw = c.measureText(s0).width; if (tw > r[2] * 0.88) { fs *= r[2] * 0.88 / tw; c.font = FC(fs); }
        fs *= tsz(w); c.font = FC(fs); c.textAlign = al; c.textBaseline = "middle"; c.fillStyle = tc; c.shadowColor = tc; c.shadowBlur = 12 * I; c.globalAlpha = Math.min(1, 0.35 + 0.65 * I);
        c.fillText(s0, al === "center" ? r[0] + r[2] / 2 : al === "left" ? r[0] + r[2] * 0.05 : r[0] + r[2] * 0.95, r[1] + r[3] / 2); c.restore(); }
      else if (k === "jauge") { const r = e.win; screen(c, r, null, 0); const q = w.field ? frac(w, d) : (v(d, "fuelFrac") || 0); st.q = st.q == null ? q : st.q + (q - st.q) * Math.min(1, dt * 6);
        const h = r[3] * clamp(st.q, 0, 1), fc = st.q < 0.15 ? hexOf(w.lowColor || "#ff2a1a") : col; c.save(); c.globalAlpha = Math.min(1, I); c.shadowColor = fc; c.shadowBlur = 10 * I;
        const g = c.createLinearGradient(r[0], 0, r[0] + r[2], 0); g.addColorStop(0, fc); g.addColorStop(0.5, "#ffffff"); g.addColorStop(1, fc); c.fillStyle = fc; c.fillRect(r[0] + 2, r[1] + r[3] - h, r[2] - 4, h);
        c.globalAlpha = 0.25 * Math.min(1, I); c.fillStyle = g; c.fillRect(r[0] + 2, r[1] + r[3] - h, r[2] - 4, h); c.restore(); }
      else if (k === "matrice") {                       // d282 : cadre fin (9 tranches) -> ecran aussi grand que les premieres matrices
        c.scale(1 / sx, 1 / sy); const W = e.w * sx, H = e.h * sy, wn = e.win, sl = wn[0], stp = wn[1], sr = e.w - wn[0] - wn[2], sb = e.h - wn[1] - wn[3];
        const f = Math.min(H * (num(w.bezel) || 0.13) / stp, W * 0.08 / sl), L = sl * f, T = stp * f, Rr = sr * f, B = sb * f, r = [L, T, W - L - Rr, H - T - B];
        mxDraw(c, w, d, t, st, r, col, I, H);
        const mw = wn[2], mh = wn[3], X = e.x, Y = e.y;
        const tile = (sx0, sy0, sw, sh, dx, dy, dw, dh, horiz) => { const seg = (horiz ? sw * dh / sh : sh * dw / sw); let p = 0;   // repete la matiere (pas d'etirement)
          while (p < (horiz ? dw : dh) - 0.5) { const n = Math.min(seg, (horiz ? dw : dh) - p), q = n / seg;
            if (horiz) c.drawImage(im, sx0, sy0, sw * q, sh, dx + p, dy, n, dh); else c.drawImage(im, sx0, sy0, sw, sh * q, dx, dy + p, dw, n); p += n; } };
        c.drawImage(im, X, Y, sl, stp, 0, 0, L, T); c.drawImage(im, X + e.w - sr, Y, sr, stp, W - Rr, 0, Rr, T);
        c.drawImage(im, X, Y + e.h - sb, sl, sb, 0, H - B, L, B); c.drawImage(im, X + e.w - sr, Y + e.h - sb, sr, sb, W - Rr, H - B, Rr, B);
        tile(X + sl, Y, mw, stp, L, 0, W - L - Rr, T, true); tile(X + sl, Y + e.h - sb, mw, sb, L, H - B, W - L - Rr, B, true);
        tile(X, Y + stp, sl, mh, 0, T, L, H - T - B, false); tile(X + e.w - sr, Y + stp, sr, mh, W - Rr, T, Rr, H - T - B, false);
        c.restore(); return; }
      c.drawImage(im, e.x, e.y, e.w, e.h, 0, 0, e.w, e.h);                  // le boitier par-dessus
      if (k === "shift") { const q = w.field ? frac(w, d) : rpmFrac(d), n = e.leds.length, lo = num(w.start) || 0.6, flash = q >= 0.97;
        e.leds.forEach((L, i) => { const want = flash ? ((t * 9) % 1 < 0.5 ? 1 : 0) : (q >= lo + (1 - lo) * 0.95 * i / n ? 1 : 0); st["l" + i] = st["l" + i] == null ? want : st["l" + i] + (want - st["l" + i]) * Math.min(1, dt * 40);
          glowDot(c, L[0], L[1], L[2] * 0.82, flash ? hexOf(w.flashColor || "#2a7cff") : SHC[i % SHC.length], st["l" + i] * I); }); }
      c.restore();
    };
    /* ---------- d273 : fond matiere avec luminosite (plus fonce / plus clair) ---------- */
    const FONDS = { carbone_mat: "Carbone mat", carbone_brillant: "Carbone brillant", carbone_forge: "Carbone forgé", alu_brosse: "Alu brossé", anodise_noir: "Anodisé noir", titane: "Titane",
      tole_perforee: "Tôle perforée", tole_larmee: "Tôle larmée", alcantara: "Alcantara", cuir: "Cuir", caoutchouc: "Caoutchouc", ceramique_noire: "Céramique noire" };
    R.rscfond = (c, w, d, t) => { const im = img("fonds/" + (w.model || "carbone_mat") + ".webp"); if (!im.complete || !im.naturalWidth) return;
      const k = Math.max(w.w / im.naturalWidth, w.h / im.naturalHeight), iw = im.naturalWidth * k, ih = im.naturalHeight * k;
      c.save(); C.H_.rrect(c, w.x, w.y, w.w, w.h, num(w.radius)); c.clip(); c.drawImage(im, w.x + (w.w - iw) / 2, w.y + (w.h - ih) / 2, iw, ih);
      const b = w.light == null || w.light === "" ? 1 : clamp(num(w.light), 0, 2);
      if (b < 1) { c.fillStyle = "rgba(0,0,0," + (1 - b) + ")"; c.fillRect(w.x, w.y, w.w, w.h); }
      else if (b > 1) { c.globalCompositeOperation = "screen"; c.fillStyle = "rgba(255,255,255," + ((b - 1) * 0.55) + ")"; c.fillRect(w.x, w.y, w.w, w.h); }
      if (w.tintOn) { c.globalCompositeOperation = "soft-light"; c.globalAlpha = 0.6; c.fillStyle = w.tint || "#ff2a1a"; c.fillRect(w.x, w.y, w.w, w.h); }
      c.restore(); };
    /* ---------- d279 : manette (facade carbone forge RSC, joystick, croix, trackpad, boutons) ---------- */
    const MP = {"base": [0, 0, 360, 352], "knob": [364, 0, 360, 358], "dpad": [728, 0, 360, 354], "dpad_up": [1092, 0, 360, 351], "track": [1456, 0, 360, 242], "track_on": [1820, 0, 360, 259], "b1": [2184, 0, 340, 331], "b2": [2528, 0, 337, 331], "b3": [2869, 0, 338, 331], "b4": [3211, 0, 337, 330], "b1p": [3552, 0, 340, 331], "b2p": [3896, 0, 337, 331], "b3p": [4237, 0, 338, 331], "b4p": [4579, 0, 337, 331]}, MF = {"sport": {"w": 1280, "h": 569, "holes": [[78, 129, 274, 271], [928, 129, 273, 273]]}, "minimal": {"w": 1280, "h": 563, "holes": [[77, 127, 284, 280], [919, 128, 283, 279]]}, "futur": {"w": 1280, "h": 579, "holes": [[78, 137, 278, 276], [925, 137, 278, 276]]}};
    const part = (c, k, x, y, w, h, rot) => { const r = MP[k], im = img("manette.webp"); if (!r || !im.complete) return; if (rot) { c.save(); c.translate(x + w / 2, y + h / 2); c.rotate(rot); c.drawImage(im, r[0], r[1], r[2], r[3], -w / 2, -h / 2, w, h); c.restore(); } else c.drawImage(im, r[0], r[1], r[2], r[3], x, y, w, h); };
    R.rscmanette = (c, w, d, t) => { const m = MF[w.model || "sport"]; if (!m) return; const im = img("manette_" + (w.model || "sport") + ".webp"); if (!im.complete || !im.naturalWidth) return;
      const k = Math.min(w.w / m.w, w.h / m.h); c.drawImage(im, w.x + (w.w - m.w * k) / 2, w.y + (w.h - m.h * k) / 2, m.w * k, m.h * k); };
    const oldStick = R.stick, oldPad = R.pad;
    R.stick = (c, w, d, t) => { if (w.skin !== "rsc") return oldStick(c, w, d, t);
      const s = Math.min(w.w, w.h), x = w.x + (w.w - s) / 2, y = w.y + (w.h - s) / 2; part(c, "base", x, y, s, s);
      const kr = s * 0.62, kx = x + s / 2 + (w._kx || 0) * s * 0.2 - kr / 2, ky = y + s / 2 + (w._ky || 0) * s * 0.2 - kr / 2;
      const on = w._dirs || {}; if (Object.keys(on).length) { c.save(); c.globalCompositeOperation = "lighter"; const g = c.createRadialGradient(x + s / 2, y + s / 2, s * 0.3, x + s / 2, y + s / 2, s * 0.5); g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, (w.color || "#ff2a1a") + "88"); c.fillStyle = g; c.beginPath(); c.arc(x + s / 2, y + s / 2, s * 0.5, 0, 7); c.fill(); c.restore(); }
      c.save(); c.shadowColor = "rgba(0,0,0,.7)"; c.shadowBlur = s * 0.06; c.shadowOffsetY = s * 0.02; part(c, "knob", kx, ky, kr, kr); c.restore(); };
    R.pad = (c, w, d, t) => { if (w.skin !== "rsc") return oldPad(c, w, d, t); const fl = w._flash && t - w._flash.t < 0.3;
      part(c, fl ? "track_on" : "track", w.x, w.y, w.w, w.h); if (w.text) { c.save(); c.font = C.H_.fontCss(w.font || "RSC Titre", Math.min(w.w, w.h) * 0.1, true); c.fillStyle = "rgba(255,255,255,.25)"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(w.text, w.x + w.w / 2, w.y + w.h / 2); c.restore(); } };
    const dpadDir = w => { if (!w._tapL) return null; const dx = w._tapL[0] - (w.x + w.w / 2), dy = w._tapL[1] - (w.y + w.h / 2); if (Math.hypot(dx, dy) < Math.min(w.w, w.h) * 0.12) return "OK"; return Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "RIGHT" : "LEFT") : (dy > 0 ? "DOWN" : "UP"); };
    R.rscdpad = (c, w, d, t) => { const s = Math.min(w.w, w.h), x = w.x + (w.w - s) / 2, y = w.y + (w.h - s) / 2, dn = press(w, t) || w._down, dir = dn ? dpadDir(w) : null;
      const rot = { UP: 0, RIGHT: Math.PI / 2, DOWN: Math.PI, LEFT: -Math.PI / 2 }[dir];
      if (rot != null) part(c, "dpad_up", x, y, s, s, rot); else part(c, "dpad", x, y, s, s); };
    R.rscpadbtn = (c, w, d, t) => { const s = Math.min(w.w, w.h), x = w.x + (w.w - s) / 2, y = w.y + (w.h - s) / 2, dn = press(w, t) || w._down, n = clamp(Math.round(num(w.variant) || 1), 1, 4);
      part(c, "b" + n + (dn ? "p" : ""), x, y, s, s);
      if (w.text) { let fs = s * 0.2 * tsz(w); c.save(); c.font = C.H_.fontCss(w.font || "RSC Titre", fs, true); const tw = c.measureText(w.text).width; if (tw > s * 0.66) { fs *= s * 0.66 / tw; c.font = C.H_.fontCss(w.font || "RSC Titre", fs, true); }
        const col = hexOf(w.color || "#ffffff"); c.fillStyle = col; c.shadowColor = col; c.shadowBlur = dn ? 14 : 4; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(w.text, x + s / 2, y + s / 2 + (dn ? s * 0.015 : 0)); c.restore(); } };
    const oldPA = C.pressActions;
    C.pressActions = (w, phase, d) => { if (w.type === "rscdpad") { if (phase !== "down") return []; const dir = dpadDir(w) || "OK";
        const k = { UP: w.keyUp || "UP", DOWN: w.keyDown || "DOWN", LEFT: w.keyLeft || "LEFT", RIGHT: w.keyRight || "RIGHT", OK: w.keyOk || "ENTER" }[dir]; return k ? ["key:" + k] : []; }
      return oldPA(w, phase, d); };
    /* ---------- reglages par defaut ---------- */
    Object.assign(DEFAULTS, {
      rscbtn: { w: 150, h: 150, model: "start_noir", color: "#ff2a1a", text: "", icon: "", latch: true, positions: 6, field: "", op: "==", v: 1, key: "", act: "" , intensity: 1, stretch: false, bgOn: false, bgColor: "#000000", radius: 8 , font: "", textSame: true, textColor: "#ffffff" , textSize: 100 },
      rscvoyant: { w: 90, h: 90, model: "v_rond", color: "#ff8a1a", mode: "icone", icon: "abs", text: "", field: "absActive", op: "==", v: 1, blink: false , intensity: 1, stretch: false, bgOn: false, bgColor: "#000000", radius: 8 , font: "", textSame: true, textColor: "#ffffff" , textSize: 100 },
      rscgear: { w: 220, h: 240, inner: "m1", frame: "m1", color: "#ff2a1a", ledColor: "#ff2a1a", stretch: true , intensity: 1, bgOn: false, bgColor: "#000000", radius: 8 , font: "", align: "center"  , textSize: 100 },
      rscinstr: { w: 420, h: 84, model: "shift10", color: "#ff2a1a", field: "", min: 0, max: 100, start: 0.6 , intensity: 1, textSame: true, textColor: "#ffffff", stretch: true, bgOn: false, bgColor: "#000000", radius: 8 , font: "", align: "right"  , textSize: 100 },
      rscmatrix: { w: 600, h: 120, model: "matrice_1", color: "#ff2a1a", content: "auto", text: "PIT", field: "", speed: 12, every: 3 , intensity: 1, stretch: true, bgOn: false, bgColor: "#000000", radius: 8, font: "", textSize: 100 },
      rscdial: { w: 260, h: 260, model: "blanc", field: "speed", min: 0, max: 280, ticks: 7, redFrom: 2, unit: "km/h", div: 1 , stretch: false, bgOn: false, bgColor: "#000000", radius: 8 , font: "", textSame: true, textColor: "#ffffff" , textSize: 100 },
      rsccar: { w: 300, h: 420, model: "gt", color: "#c8102e", finish: "", number: "", tyre: "", out: 0.2, lights: "auto", halo: "xenon" , font: "", textSame: true, textColor: "#ffffff" , textSize: 100 },
      rsctyres: { w: 300, h: 200, tyre: "", center: "chassis" , font: "", textSame: true, textColor: "#ffffff" , textSize: 100 },
      rscframe: { w: 1000, h: 450, model: "demi_ovale_carbone" },
      rscbox: { w: 600, h: 50, model: "alu", kind: "shift", color: "#ff2a1a", field: "", min: 0, max: 100, start: 0.6, intensity: 1, stretch: true, content: "auto", text: "PIT", textSame: true, textColor: "#ffffff", bgOn: false, bgColor: "#000000", radius: 8 , font: "", align: "right"  , textSize: 100 },
      rscfond: { w: 1000, h: 450, model: "carbone_mat", light: 1, tintOn: false, tint: "#ff2a1a", radius: 0 },
      rscmanette: { w: 1280, h: 570, model: "sport" },
      rscdpad: { w: 270, h: 270, keyUp: "UP", keyDown: "DOWN", keyLeft: "LEFT", keyRight: "RIGHT", keyOk: "ENTER" },
      rscpadbtn: { w: 120, h: 120, text: "OK", font: "RSC Titre", color: "#ffffff", textSize: 100, variant: 1, key: "ENTER", act: "", when: "press" },
      rsctrim: { w: 240, h: 110, model: "plaque_alu", text: "" , bgOn: false, bgColor: "#000000", radius: 8 , font: "", textSame: true, textColor: "#ffffff", align: "center" , textSize: 100 },
    });
    C.RSC_LAB = { model: "Modèle", color: "Couleur", ledColor: "Couleur des LED", text: "Texte", icon: "Icône", latch: "Reste allumé après l'appui (phares, pit…)", positions: "Nombre de positions", field: "Allumé / valeur selon",
      op: "Condition", v: "Valeur", mode: "Rendu de la lumière", blink: "Clignote", inner: "Écran", frame: "Boîtier", start: "Début des LED (0 à 1)", content: "Contenu", speed: "Vitesse de défilement", every: "Secondes par message",
      min: "Minimum", max: "Maximum", maxField: "Maximum selon", ticks: "Graduations", redFrom: "Zone rouge (0 à 1)", unit: "Unité", div: "Diviser par", finish: "Peinture", number: "Numéro", tyre: "Pneus", out: "Sortie des pneus (0 à 1)",
      font: "Police", textSize: "Taille du texte (%)", align: "Alignement", light: "Luminosité (0 = noir, 1 = normal, 2 = clair)", tintOn: "Teinter le fond", tint: "Couleur de la teinte", kind: "Type", lights: "Phares", stretch: "Étirer à la taille du cadre", intensity: "Luminosité (0 à 2)", textSame: "Texte de la couleur d'origine", textColor: "Couleur du texte", bgOn: "Fond derrière", bgColor: "Couleur du fond", radius: "Arrondi du fond", halo: "Faisceau des phares", center: "Milieu", suffix: "Après la valeur", format: "Format", decimals: "Décimales", lowColor: "Couleur réserve", shift: "Seuil (0 à 1)" };
    C.FULLW = (C.FULLW || []).concat(["rscframe", "rscfond"]);
    const old = C.OPTS; C.OPTS = (w, k) => {                        // listes de choix pour l'editeur
      const r = old ? old(w, k) : null; if (r) return r; const T = w.type;
      if (k === "model" && T === "rscbtn") return Object.keys(BTN.sprites).filter(i => !/^v_/.test(i)).map(i => [i, BTN.sprites[i].n]);
      if (k === "model" && T === "rscvoyant") return [["v_rond", "Voyant rond"], ["v_carre", "Voyant carré"], ["v_rect", "Voyant rectangle"], ["b_carre", "Bouton carré lumineux"]];
      if (k === "model" && T === "rscinstr") return [["shift10", "Shift lights 10 LED"], ["shift5", "Shift lights 5 LED"], ["led_rond", "LED shift ronde"], ["led_carre", "LED shift carrée"], ["jauge", "Jauge (carburant)"], ["compteur", "Compteur"], ["compteur_p", "Petit compteur"], ["ecran_lcd", "Écran LCD"], ["ecran_gear", "Écran rapport"], ["ecran_seg", "Écran segments"]];
      if (k === "model" && T === "rscmatrix") return [["matrice_1", "Matrice alu (40 x 5)"], ["matrice_2", "Matrice carbone (35 x 5)"], ["matrice_3", "Matrice vintage (26 x 5)"], ["ecran_matrice", "Petite matrice (15 x 5)"]];
      if (k === "model" && T === "rscdial") return [["blanc", "Blanc"], ["carbone", "Carbone"], ["orange", "Orange"], ["demi", "Demi-rond"]];
      if (k === "model" && T === "rsccar") return Object.keys(AUTO.cars).map(i => [i, { gt: "GT", mono: "Monoplace", rallye_wrc: "Rallye WRC", rallye_groupeb: "Rallye groupe B", rallye_rally2: "Rallye Rally2", dtm: "DTM", supertourisme: "Supertourisme", dtm_90: "DTM années 90" }[i] || i]);
      if (k === "model" && T === "rscframe") return CM ? Object.keys(CM).map(i => [i, CM[i].n]) : [[w.model, w.model]];
      if (k === "model" && T === "rsctrim") return Object.keys(HAB).map(i => [i, HABN[i] || i]);
      if ((k === "field" || k === "maxField") && /^rsc/.test(T)) return [["", k === "maxField" ? "— nombre « max » —" : "— aucune —"]].concat((C.FIELDS || []).map(f => [f[0], f[1]]));
      if (k === "model" && T === "rscbox") return Object.keys(BX).map(i => [i, BXN[i] || i]);
      if (k === "kind" && T === "rscbox") return [["shift", "Shift lights (9 LED)"], ["ecran", "Écran (valeur)"], ["matrice", "Matrice LED (messages)"], ["jauge", "Jauge (carburant)"]];
      if (k === "font" && (T === "rscmatrix" || (T === "rscbox" && w.kind === "matrice"))) return [["", "Points LED (d'origine)"], ["7 Segments", "7 segments"], ["7 Segments penchés", "7 segments penchés"], ["RSC Titre", "RSC Titre"], ["RSC Texte", "RSC Texte"]]
        .concat((C.FONT_LIST || []).filter(f => !/^7 Segments|^Matrice LED|^RSC /.test(f)).map(f => [f, f]));
      if (k === "font" && /^rsc/.test(T)) return [["", T === "rscgear" ? "D'origine (segments photo)" : "D'origine"], ["RSC Titre", "RSC Titre (police du logo RSC)"], ["RSC Texte", "RSC Texte (police de l'appli)"]]
        .concat((C.FONT_LIST || []).filter(f => !/^7 Segments|^Matrice LED|^RSC /.test(f)).map(f => [f, f]));
      if (k === "align" && /^rsc/.test(T)) return [["left", "À gauche"], ["center", "Centré"], ["right", "À droite"]];
      if (k === "model" && T === "rscfond") return Object.keys(FONDS).map(i => [i, FONDS[i]]);
      if (k === "mode" && T === "pad") return [["fleches", "Flèches + Entrée (menus)"], ["mouse", "Souris du PC (tape = clic, appui long = clic droit, double tape + glisser = maintenir)"]];
      if (k === "model" && T === "rscmanette") return [["sport", "Sport (bandes LED)"], ["minimal", "Minimaliste"], ["futur", "Futuriste (3 zones)"]];
      if (k === "inner") return [["m1", "Écran noir"], ["m2", "Écran rouge"]];
      if (k === "frame" && T === "rscgear") return [["m1", "Boîtier noir (3 LED)"], ["m2", "Boîtier carbone (1 LED)"]].concat(Object.keys(GEAR.frames || {}).map(f => [f, "Boîtier " + GEAR.frames[f].n.toLowerCase() + " (3 LED)"])).concat([["", "Sans cadre"]]);
      if (k === "mode" && (T === "rscvoyant" || T === "rscbtn")) return [["icone", "Icône lumineuse"], ["verre", "Verre coloré"]];
      if (k === "content") return [["auto", "Automatique (PIT, FFB, TC, ABS, carburant...)"], ["text", "Texte fixe"], ["field", "Valeur de télémétrie"]];
      if (k === "finish") return [["", "Couleur d'origine"], ["mat", "Peinture mate"], ["brillant", "Peinture brillante"]];
      if (k === "lights") return [["auto", "Comme dans le jeu"], ["on", "Toujours allumés"], ["off", "Éteints"]];
      if (k === "halo") return [["xenon", "Xénon bleuté"], ["chaud", "Halogène chaud"], ["barre", "Rampe de phares (rallye)"], ["vintage", "Vintage orangé"], ["aucun", "Aucun halo"]];
      if (k === "tyre") return [["", "Slick (selon la voiture)"], ["pluie", "Pluie"], ["terre", "Terre (rallye)"], ["neige", "Neige"]];
      if (k === "center") return [["chassis", "Châssis"], ["silhouette", "Silhouette"], ["infos", "Infos"], ["freins", "Freins"]];
      return null;
    };

    /* ---------- catalogue ---------- */
    if (!CATALOG || CATALOG.some(x => x[0] === "Boutons photo")) return;
    const PRE = [
 ["Voiture", [["Essence","v_rond","gas-station","orange"],["Huile","v_rond","oil","rouge"],["Batterie","v_rond","car-battery","rouge"],["Température","v_rond","coolant-temperature","rouge"],["Moteur","v_rond","engine","orange"],["ABS","v_rond","car-brake-abs","orange"],["Antipatinage","v_rond","car-traction-control","orange"],["ESP","v_rond","car-esp","orange"],["Airbag","v_rond","airbag","rouge"],["Ceinture","v_rond","seatbelt","rouge"],["Frein à main","v_rond","car-brake-parking","rouge"],["Freins","v_rond","car-brake-alert","rouge"],["Porte","v_rond","car-door","rouge"],["Pneus","v_rond","car-tire-alert","orange"],["Embrayage","v_rond","car-clutch","orange"],["Entretien","v_rond","car-wrench","orange"]]],
 ["Éclairage", [["Feux","v_carre","car-light-dimmed","vert"],["Plein phares","v_carre","car-light-high","bleu"],["Antibrouillard","v_carre","car-light-fog","vert"],["Veilleuses","v_carre","car-parking-lights","vert"],["Clignotant G","v_carre","arrow-left-bold","vert"],["Clignotant D","v_carre","arrow-right-bold","vert"],["Warning","v_carre","hazard-lights","rouge"],["Désembuage","v_carre","car-defrost-rear","orange"]]],
 ["Course", [["Limiteur","v_rect","","orange","PIT"],["DRS","v_rect","","vert","DRS"],["Shift","v_rond","lightning-bolt","rouge"],["Turbo","v_rond","turbine","bleu"],["Régulateur","v_rond","car-cruise-control","vert"],["Rapport","v_rond","car-shift-pattern","blanc"],["Drapeau jaune","v_carre","flag","jaune"],["Drapeau bleu","v_carre","flag","bleu"],["Damier","v_carre","flag-checkered","blanc"],["Pluie","v_rond","water-percent","bleu"],["Gel","v_rond","snowflake","bleu"],["Vitesse","v_rond","speedometer","blanc"]]],
 ["Volant et FFB", [["FFB +","b_carre","","orange","FFB +"],["FFB −","b_carre","","orange","FFB −"],["FFB défaut","b_carre","","blanc","RESET"],["Amortis.","b_carre","","bleu","DAMP"],["Friction","b_carre","","bleu","FRIC"],["Inertie","b_carre","","bleu","INER"],["Angle","b_carre","","vert","900°"],["Calibrer","b_carre","steering","blanc"],["Profil 1","b_carre","","vert","P1"],["Profil 2","b_carre","","vert","P2"],["Profil 3","b_carre","","vert","P3"],["Réglages","b_carre","tune-variant","blanc"]]]
], LAMPF = { "ABS": ["absActive"], "Antipatinage": ["tcActive"], "Frein à main": ["handbrake", ">", 0.5], "Limiteur": ["limiter"], "Feux": ["lights"], "Plein phares": ["highbeam"],
      "Clignotant G": ["blinkL"], "Clignotant D": ["blinkR"], "Drapeau jaune": ["flagYellow"], "Drapeau bleu": ["flagBlue"], "Shift": ["rpmPct", ">=", 96], "Essence": ["fuelFrac", "<", 0.1], "Température": ["water", ">", 110] };
    const pal = c => hexOf(c);
    const btn = Object.keys(BTN.sprites).filter(i => !/^v_/.test(i)).map(i => { const sp = BTN.sprites[i], k = Math.min(150 / sp.w, 150 / sp.h2);
      return [sp.n, "rscbtn", { model: i, w: Math.round(sp.w * k), h: Math.round(sp.h2 * k), color: /bleu/.test(i) ? "#2a7cff" : /vert/.test(i) ? "#22d04a" : "#ff2a1a", text: i === "b_carre" ? "BTN" : "" }]; });
    const voy = [].concat(...PRE.map(([cat, items]) => items.map(([name, base, icon, col, text]) => { const f = LAMPF[name] || [""], sp = BTN.sprites[base], k = Math.min(90 / sp.w, 90 / sp.h2);
      return [name, "rscvoyant", { model: base, w: Math.round(sp.w * k), h: Math.round(sp.h2 * k), color: pal(col), icon: icon ? "mdi:" + icon : "", text: text || "", field: f[0], op: f[1] || "==", v: f[2] === undefined ? 1 : f[2], mode: base === "b_carre" ? "verre" : "icone" }]; })));
    const gears = [["Rapport · boîtier noir", { inner: "m1", frame: "m1" }], ["Rapport · boîtier carbone", { inner: "m2", frame: "m2" }], ["Rapport · écran noir seul", { inner: "m1", frame: "", w: 150, h: 200 }],
      ["Rapport · écran rouge seul", { inner: "m2", frame: "", w: 150, h: 200 }], ["Rapport · carbone + écran noir", { inner: "m1", frame: "m2" }], ["Rapport · noir + écran rouge", { inner: "m2", frame: "m1" }]].concat([].concat(...Object.keys(GEAR.frames || {}).map(f => [["Rapport · " + GEAR.frames[f].n.toLowerCase() + " + écran noir", { inner: "m1", frame: f, w: 200, h: 340 }], ["Rapport · " + GEAR.frames[f].n.toLowerCase() + " + écran rouge", { inner: "m2", frame: f, w: 200, h: 340 }]]))).map(([n, o]) => [n, "rscgear", o]);
    const ins = [["Shift lights 10 LED", { model: "shift10", w: 500, h: 100 }], ["Shift lights 5 LED", { model: "shift5", w: 360, h: 100 }], ["LED shift ronde", { model: "led_rond", w: 110, h: 110 }], ["LED shift carrée", { model: "led_carre", w: 110, h: 110 }],
      ["Jauge carburant", { model: "jauge", w: 70, h: 160, field: "fuelFrac", min: 0, max: 1 }], ["Compte-tours", { model: "compteur", w: 260, h: 260, field: "rpm", max: 9000, maxField: "maxRpm", div: 1000, ticks: 9, unit: "x1000 tr/min" }],
      ["Température d'eau", { model: "compteur_p", w: 180, h: 180, field: "water", min: 40, max: 140, ticks: 5, redFrom: 0.8, unit: "°C" }], ["Écran rapport", { model: "ecran_gear", w: 150, h: 145 }],
      ["Vitesse (segments)", { model: "ecran_seg", w: 300, h: 100, field: "speed" }], ["Temps au tour (LCD)", { model: "ecran_lcd", w: 300, h: 125, field: "cur", format: "time" }]].map(([n, o]) => [n, "rscinstr", o]);
    const mats = [["Matrice LED alu", { model: "matrice_1", w: 700, h: 139 }], ["Matrice LED carbone", { model: "matrice_2", w: 700, h: 141 }], ["Matrice LED vintage", { model: "matrice_3", w: 700, h: 148 }], ["Petite matrice LED", { model: "ecran_matrice", w: 300, h: 128 }],
      ["Matrice : FFB %", { model: "matrice_1", w: 700, h: 139, content: "field", field: "ffbPct", suffix: "%" }]].map(([n, o]) => [n, "rscmatrix", o]);
    const dials = [["Cadran blanc (vitesse)", { model: "blanc" }], ["Cadran carbone (eau)", { model: "carbone", field: "water", min: 40, max: 140, ticks: 5, redFrom: 0.8, unit: "°C" }],
      ["Cadran orange (régime)", { model: "orange", field: "rpm", max: 9000, div: 1000, ticks: 9, redFrom: 0.85, unit: "x1000" }], ["Cadran demi-rond (turbo)", { model: "demi", field: "turbo", min: 0, max: 2, ticks: 4, redFrom: 0.9, unit: "BAR", w: 300, h: 170 }]].map(([n, o]) => [n, "rscdial", o]);
    const cars = Object.keys(AUTO.cars).map(i => [(C.OPTS({ type: "rsccar" }, "model").find(x => x[0] === i) || [0, i])[1] + " (pneus)", "rsccar", { model: i }]);
    const tyres = [["Pneus · châssis", { center: "chassis" }], ["Pneus · silhouette", { center: "silhouette" }], ["Pneus · infos", { center: "infos" }], ["Pneus · freins", { center: "freins" }]].map(([n, o]) => [n, "rsctyres", o]);
    const FD = ["carbone_mat", "carbone_brillant", "carbone_forge", "alu_brosse", "anodise_noir", "titane", "tole_perforee", "tole_larmee", "alcantara", "cuir", "caoutchouc", "ceramique_noire"];
    const fonds = FD.map(f => ["Fond " + (FONDS[f] || f).toLowerCase(), "rscfond", { model: f }]).concat(FD.slice(0, 6).map(f => ["Fond " + (FONDS[f] || f).toLowerCase() + " foncé", "rscfond", { model: f, light: 0.55 }]));
    const trims = Object.keys(HAB).map(i => { const r = HAB[i], k = Math.min(240 / r[2], 160 / r[3]); return [HABN[i] || i, "rsctrim", { model: i, w: Math.round(r[2] * k), h: Math.round(r[3] * k), text: /plaque|etiquette/.test(i) ? "RSC" : "" }]; });
    { const i = CATALOG.findIndex(x => x[0] === "Boutons réels"); if (i >= 0) CATALOG.splice(i, 1); }      // anciens boutons decoupes : remplaces
    const boxes = [].concat(...Object.keys(BX).map(mm => [["Shift lights · " + BXN[mm], { model: mm, kind: "shift", w: 600, h: 50 }], ["Écran vitesse · " + BXN[mm], { model: mm, kind: "ecran", field: "speed", w: 320, h: 170 }],
      ["Matrice LED · " + BXN[mm], { model: mm, kind: "matrice", w: 700, h: 139 }], ["Jauge carburant · " + BXN[mm], { model: mm, kind: "jauge", field: "fuelFrac", min: 0, max: 1, w: 70, h: 200, color: "#22d04a" }]].map(([n, o]) => [n, "rscbox", o])));
    /* d283 : tous les elements des manettes, a poser dans n'importe quel dash */
    const pads = [["Façade manette sport", "rscmanette", { model: "sport", w: 900, h: 400 }], ["Façade manette minimaliste", "rscmanette", { model: "minimal", w: 900, h: 400 }], ["Façade manette futuriste", "rscmanette", { model: "futur", w: 900, h: 400 }],
      ["Joystick RSC (flèches)", "stick", { skin: "rsc", w: 260, h: 260, color: "#ff2a1a", dead: 0.3 }], ["Croix directionnelle", "rscdpad", { w: 240, h: 240 }],
      ["Trackpad souris du PC", "pad", { skin: "rsc", mode: "mouse", sens: 2.2, text: "SOURIS", w: 420, h: 280, color: "#ff2a1a" }], ["Trackpad flèches + Entrée", "pad", { skin: "rsc", mode: "fleches", w: 420, h: 280, color: "#ff2a1a" }],
      ["Bouton manette OK (Entrée)", "rscpadbtn", { text: "OK", key: "ENTER", variant: 3 }], ["Bouton manette Retour (Échap)", "rscpadbtn", { text: "RETOUR", key: "ESC", variant: 2 }],
      ["Bouton manette Menu (Tab)", "rscpadbtn", { text: "MENU", key: "TAB", variant: 1 }], ["Bouton manette Espace", "rscpadbtn", { text: "ESPACE", key: "SPACE", variant: 4 }]];
    ["manette.webp", "manette_sport.webp", "manette_minimal.webp", "manette_futur.webp"].forEach(f => { const im = img(f); if (!im.complete) im.addEventListener("load", () => { if (window.RSIMC_onCat) window.RSIMC_onCat(); }, { once: true }); });
    const at = Math.min(CATALOG.length, 1);
    CATALOG.splice(at, 0, ["Boutons photo", "🔴", btn], ["Voyants photo", "💡", voy], ["Rapports photo", "7", gears], ["Instruments photo", "⏲", ins], ["Boîtiers assortis aux fonds", "▣", boxes], ["Matrices LED", "▦", mats], ["Cadrans photo", "◔", dials],
      ["Voitures et pneus", "🏎", cars.concat(tyres)], ["Cadres d'écran", "▭", []], ["Fonds matières", "▩", fonds], ["Habillage", "🔩", trims], ["Manette", "🎮", pads]);
    const fillFrames = () => { const e = CATALOG.find(x => x[0] === "Cadres d'écran"); if (e && CM && !e[2].length) { e[2].push(...Object.keys(CM).map(i => [CM[i].n, "rscframe", { model: i }])); if (window.RSIMC_onCat) window.RSIMC_onCat(); } };
    fillFrames(); const t0 = setInterval(() => { if (CM) { clearInterval(t0); fillFrames(); } }, 300);
    if (window.RSIMC_onCat) window.RSIMC_onCat();
  }
  /* charge les bibliotheques dans l'ordre puis enregistre les elements */
  (function next(i) { if (i >= LIBS.length) { register(); return; } const s = document.createElement("script"); s.charset = "utf-8"; s.src = BASE + LIBS[i]; s.onload = () => next(i + 1); s.onerror = () => next(i + 1); document.head.appendChild(s); })(0);
})();
