/* RSIM - packs d'overlays : un ecran complet par voiture (dash de la voiture + delta, temps, carte, pneus...)
   au style du dash de la voiture (couleurs, police, logo de la marque). Modifiable par voiture (dash "pack_<profil>_<rallye|circuit>").
   Utilise par dashov.html (overlay en jeu) et overlays.html (apercus, modifier / reinitialiser). */
"use strict";
window.RSIMPACK = (() => {
  /* palettes des dashs « par voiture » (dessines a la main, pas de theme dans cars.json) */
  const CARS = {
    carI20: { accent: "#ffe01a", accent2: "#00aad2", text: "#ffffff", panel: "rgba(6,12,24,.84)", digit: "7 Segments", font: "Rajdhani", brand: "hyundai" },
    car208: { accent: "#3fd0ff", accent2: "#ffd21a", text: "#ffffff", panel: "rgba(8,10,14,.84)", digit: "7 Segments", font: "Rajdhani", brand: "peugeot" },
    carFabia: { accent: "#ff3020", accent2: "#ffd21a", text: "#ffffff", panel: "rgba(26,8,6,.84)", digit: "7 Segments", font: "Rajdhani", brand: "skoda" },
    carXsara: { accent: "#21e05d", accent2: "#b8f06a", text: "#e8ffe0", panel: "rgba(8,20,6,.84)", digit: "Matrice LED", font: "Share Tech Mono", brand: "citroen" },
    car306: { accent: "#ffd21a", accent2: "#21e05d", text: "#ffffff", panel: "rgba(10,10,10,.84)", digit: "7 Segments", font: "Rajdhani", brand: "peugeot" },
    carImpreza: { accent: "#efe65a", accent2: "#3f7bff", text: "#f2e27a", panel: "rgba(14,14,6,.84)", digit: "7 Segments", font: "Rajdhani", brand: "subaru" },
    carPolo: { accent: "#ffe01a", accent2: "#3fa8ff", text: "#ffffff", panel: "rgba(6,10,20,.84)", digit: "7 Segments", font: "Rajdhani", brand: "volkswagen" },
    carS4: { accent: "#ff5a2a", accent2: "#ffb21a", text: "#ffe8d8", panel: "rgba(12,6,4,.84)", digit: "7 Segments", font: "Rajdhani", brand: "lancia" },
    carQuattro: { accent: "#ff6a1a", accent2: "#efe6c8", text: "#efe6c8", panel: "rgba(20,10,8,.84)", digit: "7 Segments", font: "Rajdhani", brand: "audi" },
    carIntegrale: { accent: "#ff2a12", accent2: "#e8e8e8", text: "#e8e8e8", panel: "rgba(24,25,28,.86)", digit: "7 Segments", font: "Rajdhani", brand: "lancia" },
  };
  const BRANDS = ["hyundai", "peugeot", "skoda", "citroen", "subaru", "volkswagen", "lancia", "audi", "ferrari", "porsche", "bmw", "aston martin", "corvette", "chevrolet", "ford",
    "lamborghini", "lexus", "mclaren", "mercedes", "toyota", "ford", "renault", "alpine", "opel", "fiat", "alfa romeo", "mitsubishi", "nissan", "honda", "mazda", "seat", "cupra", "mini", "volvo"];
  let LOGOS = null;
  const logos = () => LOGOS || (LOGOS = fetch("img/logos/index.json").then(r => r.ok ? r.json() : null).then(j => {
    const m = {}; ((j && j.cars) || []).forEach(o => { m[String(o.name).toLowerCase()] = "img/logos/" + o.file; }); return m; }).catch(() => ({})));
  function brandOf(p, th) {
    if (th && th.brand) return th.brand;
    const s = ((p && (p.name + " " + (p.match || []).join(" "))) || "").toLowerCase().replace("š", "s").replace("ë", "e");
    return BRANDS.find(b => s.includes(b)) || (/vw\b|polo|golf/.test(s) ? "volkswagen" : /amg/.test(s) ? "mercedes" : /z06/.test(s) ? "chevrolet" : "");
  }
  const FONTMAP = { mono: "Roboto Mono", sans: "Roboto Condensed", seg: "7 Segments", digital: "7 Segments" };
  /* theme du pack a partir du profil (dash) de la voiture */
  async function theme(p) {
    p = p || {}; const t = p.theme || {};
    let th;
    if (CARS[p.family]) th = Object.assign({}, CARS[p.family]);
    else if (p.family === "simhub" && window.RSIM && RSIM.SIMHUB) {
      RSIM.SIMHUB.load(t.sh);
      for (let i = 0; i < 40 && !(RSIM.SIMHUB.palette(t) || null); i++) await new Promise(z => setTimeout(z, 150));
      const s = RSIM.SIMHUB.palette(t) || {};
      th = { accent: s.accent || "#E10600", accent2: s.text || "#ffffff", text: s.text || "#ffffff", panel: hexA(s.panel || "#0a0c10", 0.84), digit: s.font || "Rajdhani", font: s.font || "Rajdhani" };
    } else if (p.family === "analog") th = { accent: t.red || t.accent || "#d7261e", accent2: t.ink || "#ececec", text: t.ink === "#151515" ? "#ffffff" : (t.ink || "#ffffff"), panel: "rgba(14,14,14,.84)", digit: "Rajdhani", font: "Rajdhani" };
    else th = { accent: t.accent || t.border || "#E10600", accent2: t.gear || "#ffffff", text: t.text || "#ffffff", panel: hexA(t.panel || t.bg || "#0a0c10", 0.84),
      digit: FONTMAP[t.font] || "Rajdhani", font: t.font === "mono" ? "Roboto Mono" : "Rajdhani" };
    const L = await logos(), b = brandOf(p, th);
    th.logo = b && (L[b] || L[b.replace(" ", "-")] || Object.keys(L).filter(k => k.startsWith(b)).map(k => L[k])[0]) || "";
    th.name = p.name || "";
    return th;
  }
  function hexA(h, a) { const m = /^#?([0-9a-f]{6})/i.exec(h || ""); if (!m) return h; const n = parseInt(m[1], 16); return `rgba(${n >> 16},${n >> 8 & 255},${n & 255},${a})`; }
  const isRally = (p, d) => !!((d && d.rally) || /rally|wrc|dirt/i.test((d && d.game) || "") || (p && (/rally|wrc/i.test((p.games || []).join(" ") + " " + (p.game || "") + " " + (p.cat || "") + " " + (p.id || "")) || /^acr_|^sh:acr_/.test(p.id || ""))));

  /* ---------- construction du pack (ecran 1920x1080, fond transparent) ---------- */
  function build(p, disc, th, opt) {
    opt = opt || {}; th = th || {};
    const W = [], A = th.accent || "#E10600", T = th.text || "#fff", P = th.panel || "rgba(8,10,14,.84)", F = th.font || "Rajdhani", G = th.digit || F;
    let n = 0; const id = () => "pk" + (n++);
    const race = disc !== "rally";                         /* circuit : carbone + panneaux aero (coins coupes), bandeau couleur du dash */
    const panel = (x, y, w, h, label, cond) => { const n0 = W.length;
      if (race) W.push({ id: id(), type: "shape", shape: "aero", x, y, w, h, bg: hexA("#08090b", 0.9), carbon: 0.75, cut: Math.min(22, h * 0.3), border: hexA(A, 0.55), borderW: 1.5 },
        { id: id(), type: "shape", shape: "parallelogram", x: x + Math.min(22, h * 0.3) + 6, y: y, w: Math.min(w * 0.42, 170), h: 5, bg: A, skew: 45 },
        { id: id(), type: "shape", shape: "parallelogram", x: x + w - 70, y: y + h - 5, w: 56, h: 5, bg: hexA(A, 0.6), skew: 45 });
      else W.push({ id: id(), type: "shape", shape: "round", x, y, w, h, bg: P, radius: 10 }, { id: id(), type: "shape", shape: "rect", x, y: y + 8, w: 4, h: h - 16, bg: A });
      if (label) W.push({ id: id(), type: "label", text: label, x: x + (race ? 22 : 16), y: y + 8, w: w - 30, h: 24, font: F, size: race ? 17 : 18, color: A, align: "left", bold: true });
      if (cond) for (let i = n0; i < W.length; i++) W[i].showIf = cond; };
    const logo = (x, y, w, h) => { if (th.logo) W.push({ id: id(), type: "image", src: th.logo, x, y, w, h, fit: "contain" }); };
    const val = (x, y, w, h, label, field, o) => { panel(x, y, w, h, label);
      W.push(Object.assign({ id: id(), type: "value", x: x + 8, y: y + 28, w: w - 16, h: h - 32, field, label: "", font: G, size: Math.round((h - 32) * 0.72), fit: true, color: T, bg: "", align: "center" }, o || {})); };
    const dashW = Object.assign({ id: id(), type: "dashref", name: p ? p.name : "Dash", fit: "contain", transparent: false },
      p && (p.family === "custom" || /^custom:/.test(p.id || "")) ? { dash: String(p.id).replace(/^custom:/, "") } : { family: (p || {}).family || "gt3", theme: (p || {}).theme || {} });
    const mapW = (x, y, w, h) => {                        /* carte : fond transparent, juste le trace + la fleche, couleur du dash */
      const v = opt.map || (disc === "rally" ? "3d" : "trackmap");
      if (v === "trackmap") W.push({ id: id(), type: "trackmap", x, y, w, h, font: F, bg: "rgba(0,0,0,0)", dot: 11, trackW: 9, inK: 0.55, lineOut: "rgba(0,0,0,.45)", lineIn: A, meColor: A });
      else W.push({ id: id(), type: "gps", x, y, w, h, view: v === "full" ? "2d" : v, bg: "rgba(0,0,0,0)", sky: "rgba(0,0,0,0)", lineOnly: true, lineW: 5, shadow: true,
        color: A, acc: hexA(A, 0.35), arrow: A, noInfo: true, zoom: v === "full" ? 0.25 : 1 }); };
    if (disc === "rally") {
      if (opt.notes !== 0) W.push({ id: id(), type: "pncards", x: 600, y: 22, w: 720, h: 200, count: +opt.notes || 3, style: opt.pnStyle || "auto", layout: "row", warn: 80, bg: "" });   /* notes du copilote */
      W.push({ id: id(), type: "stagebar", x: 34, y: 230, w: 76, h: 620, color: A, track: "rgba(255,255,255,.14)", bg: P, text: T, font: F, logo: th.logo || "", radius: 14 });
      Object.assign(dashW, { x: 610, y: 742, w: 700, h: 315 }); W.push(dashW);
      mapW(1540, 690, 350, 350);
      val(1540, 40, 350, 110, "DELTA", "delta", { format: "delta", decimals: 2, rules: [{ op: "<", v: 0, color: "#21e05d" }, { op: ">", v: 0, color: "#ff3b30" }] });
      val(1540, 162, 350, 110, "TEMPS", "cur", { format: "time" });
      panel(30, 40, 430, 70, ""); W.push({ id: id(), type: "value", x: 46, y: 46, w: th.logo ? 330 : 400, h: 58, field: "car", format: "text", label: "", font: F, size: 34, fit: true, color: T, bg: "", align: "left" });
      logo(390, 48, 60, 54);
      val(30, 122, 210, 96, "HEURE", "", {}); W[W.length - 1] = { id: id(), type: "clock", x: 38, y: 150, w: 194, h: 64, label: "", font: G, color: T, bg: "" };
      val(250, 122, 210, 96, "PISTE °C", "roadT", { decimals: 0 });
      panel(1320, 880, 205, 160, "PNEUS"); W.push({ id: id(), type: "tyres", x: 1334, y: 910, w: 177, h: 122, show: "temp", font: F });
    } else {
      Object.assign(dashW, { x: 610, y: 742, w: 700, h: 315 }); W.push(dashW);
      panel(30, 150, 440, 520, "CLASSEMENT", { field: "board", op: "!=", v: -99999 }); W.push({ id: id(), type: "board", x: 38, y: 182, w: 424, h: 480, font: F, rowH: 38, bg: "rgba(0,0,0,0)", radius: 0, mode: "around", gap: "leader", meBg: hexA(A, 0.35), showIf: { field: "board", op: "!=", v: -99999 } });
      W.push({ id: id(), type: "shape", shape: "ellipse", x: 860, y: 380, w: 200, h: 200, bg: hexA("#000000", 0.35), showIf: { field: "posX", op: "!=", v: -99999 } },
        { id: id(), type: "radar", x: 870, y: 390, w: 180, h: 180, bg: "rgba(0,0,0,0)", acc: A, font: F, showIf: { field: "posX", op: "!=", v: -99999 } });
      val(1540, 40, 350, 110, "DELTA", "delta", { format: "delta", decimals: 2, rules: [{ op: "<", v: 0, color: "#21e05d" }, { op: ">", v: 0, color: "#ff3b30" }] });
      logo(1828, 48, 52, 34);
      val(1540, 162, 350, 110, "TOUR", "cur", { format: "time" });
      val(1540, 284, 170, 96, "MEILLEUR", "best", { format: "time", size: 34 }); val(1720, 284, 170, 96, "DERNIER", "last", { format: "time", size: 34 });
      panel(30, 40, 440, 96, ""); logo(384, 50, 74, 76);
      W.push({ id: id(), type: "value", x: 46, y: 46, w: th.logo ? 330 : 420, h: 50, field: "car", format: "text", label: "", font: F, size: 30, fit: true, color: T, bg: "", align: "left" },
        { id: id(), type: "clock", x: 46, y: 92, w: 200, h: 40, label: "", font: G, color: T, bg: "", seconds: false },
        { id: id(), type: "value", x: 200, y: 92, w: 180, h: 40, field: "roadT", label: "", font: G, size: 28, color: A, bg: "", align: "right", decimals: 0, suffix: " °C piste" });
      mapW(1540, 690, 350, 350);
      panel(1320, 880, 205, 160, "PNEUS"); W.push({ id: id(), type: "tyres", x: 1334, y: 910, w: 177, h: 122, show: "temp", font: F });
      panel(30, 880, 560, 160, "FREINAGE / PÉDALES"); W.push({ id: id(), type: "pedals", x: 40, y: 908, w: 540, h: 124, bg: "", mode: "both", clutch: true, brakeColor: "#ff3b30", throttleColor: "#21e05d", clutchColor: "#3f7bff", lineW: 3 });
    }
    return { id: opt.id || "", name: "Pack " + (p ? p.name : "") + (disc === "rally" ? " · rallye" : " · circuit"), category: "Packs overlay", w: 1920, h: 1080, bg: "rgba(0,0,0,0)", match: [],
      pack: { profile: p && p.id, disc }, pages: [{ widgets: W }] };
  }
  /* boutons du pack (fenetre cliquable a part) : contact + demarreur, au style de la voiture */
  function buttons(th, opt) {
    th = th || {}; opt = opt || {}; const sd = opt.sd !== false;
    const W = [{ id: "b0", type: "shape", shape: "round", x: 0, y: 0, w: 340, h: 170, bg: th.panel || "rgba(8,10,14,.84)", radius: 14 }];
    if (sd) W.push({ id: "b1", type: "switch", style: "image", src: "img/sd/kill_red.png", x: 20, y: 12, w: 90, h: 146, color: th.accent || "#ff2a1a", act: "key", key: opt.ign || "I", label: "" },
      { id: "b2", type: "button", style: "image", src: "img/sd/start.png", x: 140, y: 5, w: 190, h: 160, act: "key", key: opt.start || "S", when: "press" });
    else W.push({ id: "b1", type: "button", style: "cap", text: "IGNITION", cap: "#333", color: th.text || "#fff", x: 16, y: 20, w: 150, h: 130, act: "key", key: opt.ign || "I", font: th.font || "Rajdhani", size: 24 },
      { id: "b2", type: "button", style: "cap", text: "START", cap: th.accent || "#d01818", color: "#fff", x: 176, y: 20, w: 150, h: 130, act: "key", key: opt.start || "S", font: th.font || "Rajdhani", size: 30 });
    return { id: "packbtn", name: "Boutons moteur", w: 340, h: 170, bg: "rgba(0,0,0,0)", pages: [{ widgets: W }] };
  }
  return { theme, build, buttons, isRally, CARS, hexA };
})();
