/* RSIM · styles de notes "ACR" (tuiles de couleur, facon Assetto Corsa Rally) et "DiRT Rally 2.0" (contour colore penche).
   Dessins originaux RSIM inspires de la lecture des notes de ces jeux. Utilise par overlay.html, les dashs (rsim.js) et guide.html. */
"use strict";
(function () {
  /* texte de la note -> direction, niveau, type */
  function parse(t) {
    const s = String(t || "").toLowerCase(), w = s.split(/\s+/);
    const dir = w.includes("gauche") ? -1 : w.includes("droite") ? 1 : 0;
    const hp = w.includes("épingle"), sq = w.includes("équerre");
    const lv = hp || sq ? 0 : +(w.find(x => /^[1-6]$/.test(x)) || 0);
    return { dir, hp, sq, lv, flat: !lv && !hp && !sq && /\b(plat|tout droit)\b/.test(s),
      caution: /prudence|attention/.test(s) && !!dir, dontcut: /ne coupe pas/.test(s), cut: /\bcoupe\b/.test(s) && !/ne coupe/.test(s),
      maybe: /peut-être|saut/.test(s), water: /\b(eau|gué|flaque)\b/.test(s), jump: /\b(saut|bosse|crête)\b/.test(s), narrow: /étroit/.test(s),
      finish: /arrivée/.test(s), opens: /ouvre/.test(s), tightens: /referme|se resserre/.test(s) };
  }
  /* trace de la fleche selon le niveau (0 = tout droit) */
  function path(p) {                                  /* tout reste dans la case (16..84) : depart en bas, fleche cadree */
    const d = p.dir || 1;
    if (p.hp) { const x0 = 50 - d * 13, x1 = 50 + d * 13; return `M${x0} 82 L${x0} 42 A13 13 0 0 ${d > 0 ? 1 : 0} ${x1} 42 L${x1} 62`; }
    if (p.sq) { const x0 = 50 - d * 8; return `M${x0} 82 L${x0} 48 L${x0 + d * 28} 48`; }
    if (!p.dir) return "M50 82 L50 28";
    const ang = [0, 125, 100, 80, 60, 40, 22][p.lv] || 40, a = ang * Math.PI / 180 * d, ex = 50 + Math.sin(a) * 26, ey = 54 - Math.cos(a) * 26;
    return `M50 82 L50 64 Q50 54 ${ex.toFixed(1)} ${ey.toFixed(1)}`;
  }
  const head = (id, fill) => `<defs><marker id="${id}" viewBox="0 0 10 10" refX="3" refY="5" markerWidth="2.6" markerHeight="2.6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${fill}"/></marker></defs>`;
  const tag = p => p.hp ? "Hp" : p.sq ? "Sq" : p.lv ? String(p.lv) : "";

  /* ---------- ACR : tuile pleine, couleur = difficulte (vert rapide -> rouge lent), fleche noire ---------- */
  const ACRC = { 6: ["#2fd12f", "#8ff05a"], 5: ["#5fd83a", "#b6f37a"], 4: ["#e8e23a", "#fbf68e"], 3: ["#f0a52e", "#f8d27a"], 2: ["#ee5a24", "#f7a06e"], 1: ["#e31b1b", "#fb6a5e"], 0: ["#e31b1b", "#fb6a5e"] };
  let uid = 0;
  function acr(t) {
    const p = parse(t), id = "a" + (++uid);
    if (!p.dir && !p.flat) return acrHazard(p, id);
    const [c0, c1] = p.flat ? ACRC[6] : ACRC[p.hp || p.sq ? 0 : p.lv] || ACRC[4], tx = tag(p), red = p.hp || p.sq;
    return `<svg viewBox="0 0 100 100"><defs><linearGradient id="${id}g" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="${c0}"/><stop offset="1" stop-color="${c1}"/></linearGradient></defs>${head(id, "#111")}
      <rect x="10" y="10" width="80" height="80" rx="3" fill="url(#${id}g)" stroke="#1a1a1a" stroke-width="3" transform="skewY(-2) translate(0 1)"/>
      <path d="${path(p)}" fill="none" stroke="#111" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" marker-end="url(#${id})"/>
      <circle cx="${p.sq ? 50 - (p.dir || 1) * 8 : p.hp ? 50 - (p.dir || 1) * 13 : 50}" cy="82" r="4.5" fill="#111"/>
      ${tx ? `<text x="14" y="85" font-size="${red ? 15 : 20}" font-weight="900" font-family="Arial,sans-serif" fill="${red ? "#7a0000" : "#111"}">${tx}</text>` : ""}
      ${badges(p, "acr")}</svg>`;
  }
  function acrHazard(p, id) {
    const sym = p.water ? `<path d="M26 54 q8 -8 16 0 t16 0 t16 0 M26 66 q8 -8 16 0 t16 0 t16 0" fill="none" stroke="#111" stroke-width="5" stroke-linecap="round"/>`
      : p.jump ? `<path d="M18 66 L36 66 Q50 30 64 66 L82 66" fill="none" stroke="#111" stroke-width="6" stroke-linecap="round"/>`
      : p.finish ? `<path d="M34 82 L34 22" stroke="#111" stroke-width="6"/><path d="M34 22 L70 30 L34 46 Z" fill="#111"/>`
      : `<rect x="45" y="26" width="10" height="34" rx="3" fill="#111"/><circle cx="50" cy="72" r="6" fill="#111"/>`;
    return `<svg viewBox="0 0 100 100"><rect x="10" y="10" width="80" height="80" rx="3" fill="${p.finish ? "#eee" : "#f0a52e"}" stroke="#1a1a1a" stroke-width="3" transform="skewY(-2) translate(0 1)"/>${sym}</svg>`;
  }

  /* ---------- DiRT Rally 2.0 : cadre sombre penche, contour + fleche de couleur, numero blanc en italique ---------- */
  const DRC = { 6: "#33e05a", 5: "#33e05a", 4: "#9be22d", 3: "#ffb21f", 2: "#ff7a1a", 1: "#ff5a1f", 0: "#ff2424" };
  function dr2(t) {
    const p = parse(t), id = "d" + (++uid);
    if (!p.dir && !p.flat) return dr2Hazard(p);
    const c = p.flat ? DRC[6] : p.hp ? DRC[0] : p.sq ? DRC[1] : DRC[p.lv] || DRC[4], tx = tag(p);
    return `<svg viewBox="0 0 100 100">${head(id, c)}
      <g transform="skewX(-8) translate(8 0)"><rect x="16" y="12" width="74" height="74" rx="10" fill="#1d1519" fill-opacity=".92" stroke="${c}" stroke-width="5"/></g>
      <g transform="translate(3 0)"><path d="${path(p)}" fill="none" stroke="${c}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" marker-end="url(#${id})"/></g>
      ${tx ? `<text x="4" y="92" font-size="${p.hp || p.sq ? 19 : 28}" font-weight="900" font-style="italic" font-family="Arial,sans-serif" fill="#fff" stroke="#000" stroke-width="2" paint-order="stroke">${tx}</text>` : ""}
      ${badges(p, "dr2")}</svg>`;
  }
  function dr2Hazard(p) {
    const o = "#ff8a1f", sym = p.water ? `<path d="M24 50 q10 30 26 30 q16 0 26 -30" fill="none" stroke="${o}" stroke-width="5"/><path d="M36 50 q5 -5 10 0 t10 0 t10 0 M36 60 q5 -5 10 0 t10 0 t10 0" fill="none" stroke="#2fb4ff" stroke-width="5" stroke-linecap="round"/>`
      : p.jump ? `<path d="M22 64 L34 64 Q50 26 66 64 L80 64" fill="none" stroke="${o}" stroke-width="6" stroke-linecap="round"/>`
      : p.narrow ? `<path d="M40 30 L30 72 M62 30 L70 72" stroke="${o}" stroke-width="6" stroke-linecap="round"/>`
      : p.finish ? `<path d="M38 80 L50 24" stroke="#fff" stroke-width="6" stroke-linecap="round"/><path d="M50 24 L76 34 L48 46 Z" fill="#fff"/>`
      : `<rect x="45" y="26" width="10" height="32" rx="3" fill="#ff2424"/><circle cx="50" cy="70" r="6" fill="#ff2424"/>`;
    return `<svg viewBox="0 0 100 100"><g transform="skewX(-8) translate(8 0)"><rect x="16" y="12" width="74" height="74" rx="10" fill="#1d1519" fill-opacity=".92" stroke="${p.finish ? "#fff" : o}" stroke-width="5"/></g>${sym}</svg>`;
  }

  /* petits badges : prudence (!), ne coupe pas, saut peut-etre (?) , ouvre / se referme */
  function badges(p, st) {
    let b = "";
    if (p.caution) b += st === "acr" ? `<circle cx="16" cy="16" r="11" fill="#ff8a00" stroke="#111" stroke-width="2"/><text x="16" y="22" font-size="17" font-weight="900" text-anchor="middle" fill="#111" font-family="Arial">!</text>`
      : `<rect x="70" y="70" width="24" height="22" rx="4" fill="#1d1519" stroke="#fff" stroke-width="2.5"/><text x="82" y="88" font-size="17" font-weight="900" text-anchor="middle" fill="#ff2a4a" font-family="Arial">!</text>`;
    if (p.dontcut) b += st === "acr" ? `<circle cx="84" cy="16" r="11" fill="#ddd" stroke="#111" stroke-width="2"/><path d="M76 8 L92 24" stroke="#111" stroke-width="4"/>`
      : `<rect x="64" y="70" width="32" height="22" rx="4" fill="#1d1519" stroke="#fff" stroke-width="2.5"/><text x="80" y="88" font-size="15" font-weight="900" font-style="italic" text-anchor="middle" fill="#ff2a4a" font-family="Arial">Dc</text>`;
    if (p.maybe && p.dir) b += `<circle cx="84" cy="84" r="11" fill="#2f6bff" stroke="#111" stroke-width="2"/><text x="84" y="90" font-size="16" font-weight="900" text-anchor="middle" fill="#fff" font-family="Arial">?</text>`;
    if (p.opens || p.tightens) b += `<text x="78" y="30" font-size="24" font-weight="900" text-anchor="middle" fill="#fff" stroke="#000" stroke-width="2" paint-order="stroke" font-family="Arial">${p.opens ? "&gt;" : "&lt;"}</text>`;
    return b;
  }
  window.RSIMPN = { parse, acr, dr2, svg: (t, th) => th === "acr" ? acr(t) : th === "dr2" ? dr2(t) : null };
})();
