/* RSC Dashboard - elements « photo » (boutons, voyants, rapports, instruments, matrices LED, cadrans, voitures, pneus,
   cadres, habillage, fonds). Images dans web/rsc/ ; dessin et animations dans rsc_*.js. Charge par rsim_plus.js. */
"use strict";
(function () {
  const C = window.RSIMC; if (!C || C.RSC_PHOTO) return; C.RSC_PHOTO = true;
  const BASE = ((document.currentScript && document.currentScript.src) || "").replace(/[^\/]*$/, "");
  window.RSC_BASE = BASE;
  const LIBS = ["rsc_boutons.js", "rsc_gear.js", "rsc_instr.js", "rsc_cadre.js"];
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
  const inten = w => w.intensity == null || w.intensity === "" ? 1 : clamp(num(w.intensity), 0, 2);
  /* pictogramme (icones de l'appli + les 7000 icones mdi) dans la zone (x, y, s) */
  function icoFn(name) { if (name && /^mdi:/.test(name) && C.ICONS && !window.RSIM_MDI && C.mdiReady) C.mdiReady(); return name && C.ICONS && C.ICONS[name] ? (c, x, y, s, col) => C.ICONS[name](c, x, y, s / 0.8, col) : null; }

  function register() {
    const { R, DEFAULTS, CATALOG } = C, BTN = window.RSCBTN, GEAR = window.RSCGEAR, INS = window.RSCINSTR, MX = window.RSCMATRIX, AUTO = window.RSCAUTO, DIAL = window.RSCDIAL, CAD = window.RSCCADRE;
    if (!BTN || !GEAR || !INS || !MX || !AUTO || !DIAL || !CAD) return;
    const KIND = id => (BTN.sprites[id] || {}).k;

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
      else if (k === "push" || k === "pushsq" || k === "func") st.v = lit != null ? (lit ? 1 : 0) : (w.latch === false ? (st.down ? 1 : 0) : (S(w).on ? 1 : 0));
      else st.v = lit != null ? (lit ? 1 : 0) : (S(w).on ? 1 : 0);
      if (k === "pushsq" || k === "lamp") st.deco = w.text ? { text: w.text } : w.icon ? { fn: icoFn(w.icon) } : null;
      if (w.mode) st.mode = w.mode;
      st.intensity = inten(w); back(c, w); place(c, w, sp.w, sp.h2, (x, y, s) => BTN.draw(c, img("boutons.webp"), id, x, y, s, st, t, dt, w.color));
    };
    /* ---------- voyant photo : base, couleur, icone / texte, allume par la telemetrie ---------- */
    R.rscvoyant = (c, w, d, t) => {
      const id = w.model || "v_rond", sp = BTN.sprites[id]; if (!sp) return; const st = S(w), dt = dtOf(w, t);
      let on = C.lampOn(w, d); if (on && w.blink) on = (t * 2.2) % 1 < 0.55;
      st.v = on ? 1 : 0; st.down = press(w, t); st.mode = w.mode || (id === "b_carre" ? "verre" : "icone");
      st.deco = w.text ? { text: w.text } : w.icon ? { fn: icoFn(w.icon) } : null;
      st.intensity = inten(w); back(c, w); place(c, w, sp.w, sp.h2, (x, y, s) => BTN.draw(c, img("boutons.webp"), id, x, y, s, st, t, dt, w.color));
    };
    /* ---------- indicateur de rapport 7 segments (cadres et ecrans combinables) ---------- */
    R.rscgear = (c, w, d, t) => {
      const inn = w.inner || "m1", fr = w.frame === undefined ? inn : w.frame, st = S(w), dt = dtOf(w, t), g = +d.gear;
      st.gear = isNaN(g) ? "N" : g < 0 ? "R" : g === 0 ? "N" : String(g); st.leds = GEAR.ledsFor((GEAR.frames || {})[fr] ? "m1" : (fr || inn), rpmFrac(d), true, t);
      const [sw, sh] = GEAR.size(inn, fr);
      const o = { color: hexOf(w.color), ledColor: hexOf(w.ledColor || w.color), frame: fr, inner: inn, intensity: inten(w), frameImg: img("gearframes.webp") }; back(c, w);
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
      o.intensity = inten(w); if (w.textSame === false && w.textColor) o.textColor = w.textColor; back(c, w); place(c, w, it.w, it.h, (x, y, s) => INS.draw(c, img("instr.webp"), id, x, y, s, st, dt, o));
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
    R.rscmatrix = (c, w, d, t) => {
      const id = w.model || "matrice_1", st = S(w), dt = dtOf(w, t);
      let txt = w.content === "text" ? (w.text || "") : w.content === "field" ? (() => { const x = v(d, w.field); return x == null ? "" : C.fmt(x, { format: w.format || "num", decimals: num(w.decimals) }) + (w.suffix || ""); })() : autoMsg(w, d, t);
      if (txt !== st._last) { st._last = txt; st._t0 = t; } st.text = txt; st.t = t - (st._t0 || 0);
      const o = { color: hexOf(w.color), speed: num(w.speed) || 12, intensity: inten(w) }; back(c, w);
      if (id === "ecran_matrice") { const it = INS.items[id]; place(c, w, it.w, it.h, (x, y, s) => INS.draw(c, img("instr.webp"), id, x, y, s, st, dt, o)); return; }
      const m = MX.items[id]; if (!m) return; place(c, w, m.w, m.h, (x, y, s) => MX.draw(c, img("matrices.webp"), id, x, y, s, st, dt, o));
    };
    /* ---------- cadrans photo ---------- */
    R.rscdial = (c, w, d, t) => {
      const s = w.model || "blanc"; if (!DIAL.styles[s]) return; const demi = s === "demi", size = Math.min(w.w, w.h * (demi ? 1.85 : 1)) * 0.98;
      const q = frac(w, d), dd = S(w); dd.q = dd.q == null ? q : dd.q + (q - dd.q) * Math.min(1, dtOf(w, t) * 12);
      back(c, w); const D0 = DIAL.styles[s].bague, dw = D0.w, dh = demi ? D0.h : D0.h; const draw1 = (x, y, sz) => DIAL.draw(c, img("cadrans.webp"), s, x, y, sz, dd.q, { min: num(w.min) / (num(w.div) || 1), max: num(w.max) / (num(w.div) || 1), ticks: num(w.ticks) || 8, redFrom: num(w.redFrom) || 2, unit: w.unit || "" });
      if (w.stretch) { c.save(); c.translate(w.x + w.w / 2, w.y + w.h / 2); c.scale(w.w / dw, w.h / dh); draw1(0, 0, dw); c.restore(); } else draw1(w.x + w.w / 2, w.y + w.h / 2, size);
    };
    /* ---------- pneus : voiture vue du dessus (temperature, usure, phares, feux stop) ou vue classique ---------- */
    const TYRE = d => ({ temp: [0, 1, 2, 3].map(i => tc((d.tyreT || [])[i])), wear: [0, 1, 2, 3].map(i => { const x = (d.tyreWear || [])[i]; return x == null ? 1 : x > 1.5 ? x / 100 : x; }) });
    R.rsccar = (c, w, d, t) => {
      const k = w.model || "gt", a = AUTO.cars[k]; if (!a) return; const st = S(w), ty = TYRE(d);
      st.temp = ty.temp; st.wear = ty.wear; st.brake = clamp(num(d.brake), 0, 1);
      const lights = w.lights === "auto" ? !!(d.lights || (+d.lightsStage || 0) >= 1) : w.lights !== "off";
      const HI = ["chaud", "xenon", "barre", "vintage"].indexOf(w.halo || "xenon"), haloH = w.halo === "aucun" ? 0 : 1.4;
      const sc = Math.min(w.w / (a.w + 120), w.h / (a.h * (1 + (lights ? haloH * 0.55 : 0))));
      const cy = w.y + w.h - a.h * sc / 2 - 4;
      AUTO.draw(c, img("autos.webp"), k, w.x + w.w / 2, cy, sc, st, { color: w.finish ? w.color : "", finish: w.finish || "", lights, halo: HI >= 0 && haloH ? img("halos.webp") : null, haloIdx: HI,
        number: w.number || "", tyre: w.tyre || (k === "mono" ? "mono" : "gt"), out: clamp(num(w.out), 0, 1) });
    };
    R.rsctyres = (c, w, d, t) => {
      const ty = TYRE(d); AUTO.classic(c, w.x + w.w / 2, w.y + w.h / 2, w.w, w.h, { temp: ty.temp, wear: ty.wear, brakeT: [0, 1, 2, 3].map(i => tc((d.brakeT || [])[i])) }, { tyre: w.tyre || "gt", center: w.center || "chassis" });
    };
    /* ---------- cadre photo plein ecran (s'allonge sans deformation) ---------- */
    let CM = null; fetch(BASE + "cadres/cadres.json").then(r => r.json()).then(j => { CM = j; if (window.RSIMC_onCat) window.RSIMC_onCat(); }).catch(() => {});
    R.rscframe = (c, w, d, t) => { if (!CM) return; const k = w.model || "demi_ovale_carbone", m = CM[k]; if (!m) return;
      CAD.draw(c, img("cadres/" + k + ".webp"), m, w.x, w.y, w.w, w.h, m.ovf ? img("cadres/" + m.ovf) : null); };
    /* ---------- habillage : plaques, vis, bagues, rivets (texte grave) ---------- */
    const HAB = {"plaque_alu": [0, 0, 284, 134], "cadre": [286, 0, 282, 157], "plaque_noire": [570, 0, 284, 133], "vis_cruci": [856, 0, 158, 157], "vis_btr": [1016, 0, 160, 160], "bague_chrome": [0, 162, 273, 266], "separateur": [275, 162, 281, 38], "bague_noire": [558, 162, 258, 256], "etiquette": [818, 162, 290, 115], "rivets": [0, 430, 292, 55], "pastille": [294, 430, 224, 230], "coin": [520, 430, 189, 172], "cache": [711, 430, 217, 263], "grille_ronde": [930, 430, 273, 268], "grille_rect": [0, 700, 278, 195], "plaque_vis": [280, 700, 224, 224]}, HABN = { plaque_alu: "Plaque alu", plaque_noire: "Plaque noire", vis_cruci: "Vis cruciforme", vis_btr: "Vis BTR", cadre: "Cadre", separateur: "Séparateur", rivets: "Rivets", coin: "Coin",
  bague_chrome: "Bague chrome", bague_noire: "Bague noire", etiquette: "Étiquette", pastille: "Pastille logo", grille_ronde: "Grille ronde", grille_rect: "Grille rectangle", cache: "Cache rabattable", plaque_vis: "Plaque vissée" };
    function engrave(c, s, x, y, ww, hh, light) { let fs = hh * 0.42; c.font = "700 " + fs + "px 'Roboto Condensed','Arial Narrow',sans-serif"; const tw = c.measureText(s).width; if (tw > ww * 0.84) { fs *= ww * 0.84 / tw; c.font = "700 " + fs + "px 'Roboto Condensed','Arial Narrow',sans-serif"; }
      c.textAlign = "center"; c.textBaseline = "middle"; if (light) { c.fillStyle = "#d9dde3"; c.fillText(s, x, y); return; } c.fillStyle = "rgba(255,255,255,.18)"; c.fillText(s, x, y + 1.5); c.fillStyle = "rgba(0,0,0,.75)"; c.fillText(s, x, y); }
    R.rsctrim = (c, w, d, t) => { const k = w.model || "plaque_alu", r = HAB[k]; if (!r) return; const im = img("habillage.webp"); if (!im.complete) return; back(c, w);
      c.drawImage(im, r[0], r[1], r[2], r[3], w.x, w.y, w.w, w.h); if (w.text) engrave(c, w.text, w.x + w.w / 2, w.y + w.h / 2, w.w, w.h, k === "plaque_noire" || k === "etiquette"); };

    /* ---------- reglages par defaut ---------- */
    Object.assign(DEFAULTS, {
      rscbtn: { w: 150, h: 150, model: "start_noir", color: "#ff2a1a", text: "", icon: "", latch: true, positions: 6, field: "", op: "==", v: 1, key: "", act: "" , intensity: 1, stretch: false, bgOn: false, bgColor: "#000000", radius: 8 },
      rscvoyant: { w: 90, h: 90, model: "v_rond", color: "#ff8a1a", mode: "icone", icon: "abs", text: "", field: "absActive", op: "==", v: 1, blink: false , intensity: 1, stretch: false, bgOn: false, bgColor: "#000000", radius: 8 },
      rscgear: { w: 220, h: 240, inner: "m1", frame: "m1", color: "#ff2a1a", ledColor: "#ff2a1a", stretch: true , intensity: 1, bgOn: false, bgColor: "#000000", radius: 8 },
      rscinstr: { w: 420, h: 84, model: "shift10", color: "#ff2a1a", field: "", min: 0, max: 100, start: 0.6 , intensity: 1, textSame: true, textColor: "#ffffff", stretch: true, bgOn: false, bgColor: "#000000", radius: 8 },
      rscmatrix: { w: 600, h: 120, model: "matrice_1", color: "#ff2a1a", content: "auto", text: "PIT", field: "", speed: 12, every: 3 , intensity: 1, stretch: true, bgOn: false, bgColor: "#000000", radius: 8 },
      rscdial: { w: 260, h: 260, model: "blanc", field: "speed", min: 0, max: 280, ticks: 7, redFrom: 2, unit: "km/h", div: 1 , stretch: false, bgOn: false, bgColor: "#000000", radius: 8 },
      rsccar: { w: 300, h: 420, model: "gt", color: "#c8102e", finish: "", number: "", tyre: "", out: 0.2, lights: "auto", halo: "xenon" },
      rsctyres: { w: 300, h: 200, tyre: "", center: "chassis" },
      rscframe: { w: 1000, h: 450, model: "demi_ovale_carbone" },
      rsctrim: { w: 240, h: 110, model: "plaque_alu", text: "" , bgOn: false, bgColor: "#000000", radius: 8 },
    });
    C.RSC_LAB = { model: "Modèle", color: "Couleur", ledColor: "Couleur des LED", text: "Texte", icon: "Icône", latch: "Reste allumé après l'appui", positions: "Nombre de positions", field: "Allumé / valeur selon",
      op: "Condition", v: "Valeur", mode: "Rendu de la lumière", blink: "Clignote", inner: "Écran", frame: "Boîtier", start: "Début des LED (0 à 1)", content: "Contenu", speed: "Vitesse de défilement", every: "Secondes par message",
      min: "Minimum", max: "Maximum", maxField: "Maximum selon", ticks: "Graduations", redFrom: "Zone rouge (0 à 1)", unit: "Unité", div: "Diviser par", finish: "Peinture", number: "Numéro", tyre: "Pneus", out: "Sortie des pneus (0 à 1)",
      lights: "Phares", stretch: "Étirer à la taille du cadre", intensity: "Luminosité (0 à 2)", textSame: "Chiffres de la même couleur que l'écran", textColor: "Couleur des chiffres", bgOn: "Fond derrière", bgColor: "Couleur du fond", radius: "Arrondi du fond", halo: "Faisceau des phares", center: "Milieu", suffix: "Après la valeur", format: "Format", decimals: "Décimales", lowColor: "Couleur réserve", shift: "Seuil (0 à 1)" };
    C.FULLW = (C.FULLW || []).concat(["rscframe"]);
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
    const fonds = FD.map(f => [("Fond " + f.replace(/_/g, " ")), "image", { src: BASE + "fonds/" + f + ".webp", fit: "cover", w: 1000, h: 450 }]);
    const trims = Object.keys(HAB).map(i => { const r = HAB[i], k = Math.min(240 / r[2], 160 / r[3]); return [HABN[i] || i, "rsctrim", { model: i, w: Math.round(r[2] * k), h: Math.round(r[3] * k), text: /plaque|etiquette/.test(i) ? "RSC" : "" }]; });
    { const i = CATALOG.findIndex(x => x[0] === "Boutons réels"); if (i >= 0) CATALOG.splice(i, 1); }      // anciens boutons decoupes : remplaces
    const at = Math.min(CATALOG.length, 1);
    CATALOG.splice(at, 0, ["Boutons photo", "🔴", btn], ["Voyants photo", "💡", voy], ["Rapports photo", "7", gears], ["Instruments photo", "⏲", ins], ["Matrices LED", "▦", mats], ["Cadrans photo", "◔", dials],
      ["Voitures et pneus", "🏎", cars.concat(tyres)], ["Cadres d'écran", "▭", []], ["Fonds matières", "▩", fonds], ["Habillage", "🔩", trims]);
    const fillFrames = () => { const e = CATALOG.find(x => x[0] === "Cadres d'écran"); if (e && CM && !e[2].length) { e[2].push(...Object.keys(CM).map(i => [CM[i].n, "rscframe", { model: i }])); if (window.RSIMC_onCat) window.RSIMC_onCat(); } };
    fillFrames(); const t0 = setInterval(() => { if (CM) { clearInterval(t0); fillFrames(); } }, 300);
    if (window.RSIMC_onCat) window.RSIMC_onCat();
  }
  /* charge les bibliotheques dans l'ordre puis enregistre les elements */
  (function next(i) { if (i >= LIBS.length) { register(); return; } const s = document.createElement("script"); s.charset = "utf-8"; s.src = BASE + LIBS[i]; s.onload = () => next(i + 1); s.onerror = () => next(i + 1); document.head.appendChild(s); })(0);
})();
