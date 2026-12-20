/* RSIM - mode hors-ligne : remplace le PC quand il n'est pas joignable (appli sans PC, apercu web).
   - donnees : derniere synchro avec le PC (IndexedDB rsim/kv "pack") sinon pack embarque (pack.json)
   - trames : simulation (comme "start.bat demo") a 30 Hz sur api/stream, voiture de demo au choix
   - actions de la box (pages, compteurs, dash choisi) traitees ici ; les touches ne partent nulle part
   Charge par api.js (avant les scripts de la page) uniquement en hors-ligne. */
"use strict";
(function () {
  /* ---------- stockage ---------- */
  const IDB = {
    db: null,
    open() { return this.db || (this.db = new Promise(res => { setTimeout(() => res(null), 2500);      /* IndexedDB muet : on continue sans */
      try { const r = indexedDB.open("rsim", 1);
      r.onupgradeneeded = () => r.result.createObjectStore("kv"); r.onsuccess = () => res(r.result); r.onerror = () => res(null); } catch (e) { res(null); } })); },
    async get(k) { const db = await this.open(); if (!db) return null;
      return new Promise(res => { setTimeout(() => res(null), 4000); try { const q = db.transaction("kv").objectStore("kv").get(k); q.onsuccess = () => res(q.result || null); q.onerror = () => res(null); } catch (e) { res(null); } }); },
    async set(k, v) { const db = await this.open(); if (!db) return false;
      return new Promise(res => { setTimeout(() => res(false), 4000); try { const tx = db.transaction("kv", "readwrite"); tx.objectStore("kv").put(v, k); tx.oncomplete = () => res(true); tx.onerror = () => res(false); } catch (e) { res(false); } }); },
  };
  const LS = { get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
               set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} } };

  /* ---------- voitures de demo (une liste par module) ---------- */
  const CARS = {
    rally: [["AC Rally", "Hyundai i20 N Rally2", 7600], ["AC Rally", "Peugeot 208 Rally4", 7200], ["AC Rally", "Škoda Fabia RS Rally2", 7400],
            ["AC Rally", "VW Polo GTI R5", 7600], ["AC Rally", "Lancia Delta Integrale Evo", 7000], ["AC Rally", "Citroën Xsara WRC", 7800],
            ["AC Rally", "Lancia Delta S4", 8200], ["AC Rally", "Audi Quattro Gr4", 7400], ["AC Rally", "Subaru Impreza S3", 7600]],
    gt3: [["Le Mans Ultimate", "Ferrari 296 LMGT3", 7800], ["Le Mans Ultimate", "Porsche 911 GT3 R LMGT3", 9400], ["Le Mans Ultimate", "BMW M4 LMGT3", 7400],
          ["Le Mans Ultimate", "Mercedes-AMG LMGT3", 7600], ["Le Mans Ultimate", "McLaren 720S LMGT3 Evo", 8000], ["Le Mans Ultimate", "Aston Martin Vantage AMR LMGT3", 7200],
          ["Le Mans Ultimate", "Lamborghini Huracan LMGT3 Evo2", 8500], ["Le Mans Ultimate", "Ford Mustang LMGT3", 7600], ["Le Mans Ultimate", "Corvette Z06 LMGT3.R", 8800],
          ["Le Mans Ultimate", "Lexus RC F LMGT3", 7500], ["ACC", "Ferrari 296 GT3", 7800]],
  };
  const modeNow = () => (window.RSIMAPI && RSIMAPI.mode) || "gt3";
  function demoCar() {
    const m = modeNow(), l = CARS[m], i = LS.get("rsimDemoCar:" + m, 0);
    return l[Math.max(0, Math.min(l.length - 1, i | 0))];
  }

  /* ---------- etat local (remplace celui du PC) ---------- */
  const S = Object.assign({ live: null, ctr: {}, assign: {}, dashes: {}, page: 0, lastAuto: null }, LS.get("rsimOffState", {}));
  const save = () => LS.set("rsimOffState", { live: S.live, ctr: S.ctr, assign: S.assign, dashes: S.dashes, page: S.page, pn: S.pn, ov: S.ov, wx: S.wx });
  let P = {}, rev = 1;
  const OFF = window.RSIMOFF = { IDB, CARS, demoCar, ready: null, info: null,
    setCar(i) { LS.set("rsimDemoCar:" + modeNow(), i); S.page = 0; rev++; },
    reset() { localStorage.removeItem("rsimOffState"); location.reload(); } };
  OFF.ready = (async () => {
    let pk = await IDB.get("pack");
    if (!pk) { try { pk = await (await window.__rsimFetch("pack.json", { cache: "no-store" })).json(); OFF.source = "embarqué"; } catch (e) { pk = {}; OFF.source = "aucune donnée"; } }
    else OFF.source = "synchro PC";
    P = pk || {}; OFF.info = P._info || null;
    if (!S.live) S.live = (P["api/live"] && { main: P["api/live"].main || "auto", pages: P["api/live"].extra || [] }) || { main: "auto", pages: [] };
    if (!S.live.games) {                                      /* pages par jeu (synchro du PC) : reglables hors-ligne */
      const G = P["api/live/games"]; S.live.games = {};
      ((G && G.games) || []).forEach(g => { const r = (g.pages || []).map(x => x.ref || "auto"); S.live.games[g.game] = { main: r[0] || "auto", pages: r.slice(1) }; });
      S.live.cur = (G && G.cur) || "";
      if (S.live.cur && S.live.games[S.live.cur]) Object.assign(S.live, { main: S.live.games[S.live.cur].main, pages: S.live.games[S.live.cur].pages.slice() });
    }
    if (!Object.keys(S.assign).length && P["api/assign"]) S.assign = P["api/assign"];
    if (!Object.keys(S.ctr).length && P["api/ctr"]) S.ctr = P["api/ctr"];
  })();

  /* ---------- profils / dashs ---------- */
  const carsJson = () => P["cars.json"] || { profiles: [], defaults: {} };
  const dashById = id => S.dashes[id] || P["api/dashboard?id=" + encodeURIComponent(id)] || null;
  function dashList() {
    const l = (P["api/dashboards"] || []).map(x => Object.assign({}, x));
    Object.values(S.dashes).forEach(d => { const e = l.find(x => x.id === d.id), v = { id: d.id, name: d.name || d.id, pages: (d.pages || []).length, mode: d.mode || "both" };
      if (e) Object.assign(e, v); else l.push(v); });
    return l;
  }
  function profiles() {
    const pr = (carsJson().profiles || []).filter(p => !(p.family === "custom" && S.dashes[p.id.slice(7)]));
    Object.values(S.dashes).forEach(d => pr.push({ id: "custom:" + d.id, name: (d.category === "Button box" ? "🎛 " : d.type === "multi" ? "▤ " : "★ ") + (d.name || d.id),
      family: "custom", cat: d.category || "Mes dashboards perso", aspect: d.w === 1600 ? "16:9" : null, games: [], match: d.match || [], mode: d.mode || "both" }));
    return pr;
  }
  const isMulti = id => !!(id && id.startsWith("custom:") && (dashById(id.slice(7)) || {}).type === "multi");
  function resolve(game, car, cls) {
    const key = game + "|" + car;
    if (S.assign[key] && !isMulti(S.assign[key])) return S.assign[key];
    const hay = (car + " " + (cls || "")).toLowerCase();
    for (const p of profiles()) {
      if (isMulti(p.id)) continue;
      const g = p.games || [];
      if (g.length && !g.some(x => game.toLowerCase().includes(x.toLowerCase()))) continue;
      if ((p.match || []).some(m => hay.includes(m.toLowerCase()))) return p.id;
    }
    const df = carsJson().defaults || {};
    for (const k in df) if (k !== "*" && game.toLowerCase().includes(k.toLowerCase())) return df[k];
    return df["*"] || "universal";
  }
  const nameOf = ref => ref === "auto" ? "Dash auto" : ({ "auto:delta": "Delta", "auto:board": "Classement", "auto:stats": "Voiture", "auto:map": "Circuit", "auto:radar": "Radar" })[ref] || ((profiles().find(p => p.id === ref) || {}).name || ref).replace(/^[★🎛▤] /, "");
  const OLD_BB = { bb_gt3: "bbg_acc", bb_rally: "bbg_acr", bb_proto: "bbg_lmu" };
  const fits = ref => { if (!ref || ref === "auto" || !window.RSIMAPI || !RSIMAPI.mode) return true;     /* dash de l'autre module -> ignore ici */
    const p = profiles().find(x => x.id === ref); return !p || RSIMAPI.inMode(p); };
  function expand(ref) {
    if (ref && OLD_BB[ref.slice(7)]) ref = "custom:" + OLD_BB[ref.slice(7)];
    if (ref && ref.startsWith("custom:")) { const d = dashById(ref.slice(7));
      if (d && d.type === "multi") return (d.pages || []).map(pg => ({ ref: pg.ref || "auto", name: pg.name || nameOf(pg.ref || "auto") })); }
    return [{ ref, name: nameOf(ref) }];
  }
  function liveDash() {
    let pages = []; const main = fits(S.live.main) ? S.live.main || "auto" : "auto";
    [main, ...(S.live.pages || []).filter(fits)].forEach(r => pages = pages.concat(expand(r)));
    return { id: "__live", name: "Dash en direct", type: "multi", w: 1600, h: 900, pages, main, extra: (S.live.pages || []).slice(), game: S.live.cur || "" };
  }
  /* jeux toujours proposes (meme liste que LIVE_GAMES de server.py) : [nom telemetrie, nom affiche] */
  const GAMES = [["AMS3", "AMS3"], ["RaceRoom", "RaceRoom"], ["Assetto Corsa", "AC"], ["ACC", "ACC"], ["AC Rally", "ACR"],
    ["DiRT Rally 2.0", "DiRT Rally 2.0"], ["EA WRC", "EA WRC"], ["WRC Generations", "WRC Generations"], ["Richard Burns Rally", "RBR"]];
  function liveGames() {
    const G = S.live.games || {}, out = [], lab = Object.fromEntries(GAMES);
    GAMES.map(g => g[0]).concat(Object.keys(G)).forEach(g => { if (!g || g.includes("/") || out.some(o => o.game === g)) return;
      const e = g === S.live.cur ? S.live : G[g] || { main: "auto", pages: [] }, r = [e.main || "auto"].concat(e.pages || []);
      out.push({ game: g, label: lab[g] || g, pages: r.map(ref => ({ ref, name: ref === "auto" ? "Page auto" : nameOf(ref) })) }); });
    return { cur: S.live.cur || "", connected: false, offline: true, games: out };
  }
  function useGame(g) {
    if (!g || g === S.live.cur) return;
    const G = S.live.games || (S.live.games = {});
    if (S.live.cur) G[S.live.cur] = { main: S.live.main || "auto", pages: (S.live.pages || []).slice() };
    const e = G[g] || { main: "auto", pages: [] };
    Object.assign(S.live, { cur: g, main: e.main || "auto", pages: (e.pages || []).slice() }); G[g] = { main: S.live.main, pages: S.live.pages.slice() };
    S.page = 0; rev++; save();
  }
  const nPages = () => Math.max(1, liveDash().pages.length);
  function setLive(main, pages) {
    if (main != null) S.live.main = main || "auto";
    if (pages != null) S.live.pages = pages.filter(p => p && p !== "custom:__live").slice(0, 20);
    const e = { main: S.live.main || "auto", pages: (S.live.pages || []).slice() };
    if (S.live.cur) { (S.live.games || (S.live.games = {}))[S.live.cur] = e; queue("api/live/games", { games: { [S.live.cur]: e } }); }    /* renvoye au PC a la reconnexion */
    else queue("api/live", e);
    rev++; save();
  }
  function action(a) {
    a = (a || "").trim(); const ids = profiles().map(p => p.id);
    if (a.includes("|")) { a.split("|").forEach(action); return true; }
    if (a === "page_next") S.page = (S.page + 1) % nPages();
    else if (a === "page_prev") S.page = (S.page - 1 + nPages()) % nPages();
    else if ((a === "dash_next" || a === "dash_prev") && ids.length) { let m = S.live.main; if (m === "auto") m = S.lastAuto;
      const i = Math.max(0, ids.indexOf(m)); setLive(ids[(i + (a === "dash_next" ? 1 : -1) + ids.length) % ids.length]); S.page = 0; }
    else if (a === "dash_auto") { setLive("auto"); S.page = 0; }
    else if (a.startsWith("dash:")) { setLive(a.slice(5)); S.page = 0; }
    else if (a.startsWith("live_add:")) { setLive(null, (S.live.pages || []).concat([a.slice(9)])); S.page = nPages() - 1; }
    else if (a.startsWith("live_game:")) useGame(a.slice(10));
    else if (a.startsWith("live_rep:")) { const [o, n] = a.slice(9).split("=>"), r = [S.live.main || "auto"].concat(S.live.pages || []), i = r.indexOf(o);
      if (i >= 0 && n) { r[i] = n; setLive(r[0], r.slice(1)); } }
    else if (a === "live_del") { const r = [S.live.main || "auto"].concat(S.live.pages || []); if (r.length > 1) { r.splice(Math.min(S.page, r.length - 1), 1); setLive(r[0], r.slice(1)); S.page = Math.max(0, Math.min(S.page, nPages() - 1)); } }
    else if (a.startsWith("page:")) { const w = Math.max(0, (parseInt(a.slice(5)) || 1) - 1) % nPages(); S.page = S.page === w && w ? 0 : w; }
    else if (a.startsWith("ctr:")) {
      const pr = a.split(":"), name = pr[1], op = pr[2];
      if (op === "toggle") S.ctr[name] = S.ctr[name] ? 0 : 1;
      else if (op === "cycle") S.ctr[name] = ((S.ctr[name] | 0) + 1) % Math.max(1, parseInt(pr[3]) || 1);
      else if (op === "set") S.ctr[name] = parseFloat(pr[3]) || 0;
      else { const lo = +pr[3], hi = +pr[4], st = pr.length > 5 ? +pr[5] : lo; let v = (S.ctr[name] != null ? +S.ctr[name] : st) + (+op);
        v = Math.max(lo, Math.min(hi, v)); S.ctr[name] = Math.round(v * 100) / 100; }
    } else return false;
    save(); return true;
  }

  /* ---------- simulation (= telemetry.Demo + State.publish) ---------- */
  const t0 = performance.now() / 1000;
  const NAMES = ["M. Rossi", "L. Hamilton", "K. Estre", "TOI", "A. Fuoco", "S. Bourdais", "N. Lapierre", "E. Bamber", "R. Rast", "T. Vautier", "J. Gounon", "M. Martin",
    "D. Vanthoor", "C. Ledogar", "F. Habsburg", "P. Pilet"];
  const CLS = ["Hypercar", "Hypercar", "Hypercar", "LMGT3", "LMGT3", "LMP2", "LMP2", "LMGT3", "LMGT3", "LMGT3", "LMP2", "LMGT3", "LMGT3", "LMGT3", "LMGT3", "LMGT3"];
  const xy = f => { const a = f * 2 * Math.PI; return [900 * Math.cos(a) + 220 * Math.cos(3 * a), 520 * Math.sin(a) + 160 * Math.sin(2 * a)]; };
  function frame() {
    let [game, car, maxRpm] = demoCar();
    if (S.live.cur) {                                         /* hors-ligne : la demo roule dans le jeu choisi (menu ☰) */
      const rl = /rally|dirt|wrc|rbr|burns/i.test(S.live.cur), c = (CARS[rl ? "rally" : "gt3"] || [])[Math.max(0, LS.get("rsimDemoCar:" + (rl ? "rally" : "gt3"), 0) | 0)] || [];
      game = S.live.cur; car = c[1] || car; maxRpm = c[2] || maxRpm; }
    const rally = /rally|dirt|wrc|rbr|burns/i.test(game);
    const t = performance.now() / 1000 - t0, lapT = t % 90, m24 = t % 24, cyc = (t % 6) / 6, gear = 1 + Math.floor(m24 / 4), frac = Math.min(1, cyc * 1.15);
    const lap = Math.floor(t / 90) + 1, ctr = S.ctr;
    const d = { game, car, carClass: rally ? "Rally2" : "LMGT3", track: rally ? "Spéciale démo" : "Circuit démo", lapPct: lapT / 90,
      steer: 0.6 * Math.sin(lapT / 4) * (1 - Math.min(1, m24 / 20) * 0.5), gear: m24 < 22 ? gear : 2, maxRpm, shiftRpm: maxRpm * 0.96,
      rpm: maxRpm * (0.55 + 0.45 * frac), speed: (60 + gear * 30 * (0.6 + 0.4 * frac)) * (1 + 0.03 * Math.sin(Math.floor(t / 90) * 1.7 + lapT / 13)),
      throttle: m24 < 20 ? 1 : 0, brake: m24 < 20 ? 0 : 0.9, clutch: 0, fuel: Math.max(5, 80 - t * 0.04), fuelCap: 100, fuelPerLap: 3.1,
      tc: rally ? null : 3, abs: rally ? null : 2, map: 1, bb: 52.4, water: 88 + 4 * Math.sin(t / 9), oil: 105, turbo: 1.4,
      tyreT: [0, 1, 2, 3].map(i => 82 + 6 * Math.sin(t / 5 + i)), tyreP: [0, 1, 2, 3].map(i => 1.72 + 0.05 * Math.sin(t / 7 + i)),
      brakeT: [0, 1, 2, 3].map(i => 420 + 150 * Math.sin(t / 3 + i)), tyreWear: [0, 1, 2, 3].map(i => 0.95 - i * 0.01),
      lap, pos: rally ? 1 : 4, cur: lapT, last: 89.412, best: 88.903, delta: 0.6 * Math.sin(t / 11), sessionLeft: Math.max(0, 3600 - t),
      limiter: false, absActive: false, tcActive: frac > 0.9 && gear < 3, lights: !!(ctr.lights ?? 1), inPit: false, paused: false,
      trackLen: rally ? 8000 : 5000, exhaustT: null, lightsStage: ctr.lights ? 1 : 0, engineOn: true, heading: null,
      numCars: rally ? 1 : NAMES.length, lapsDone: lap - 1, session: rally ? "Stage" : "Race", airT: 21, roadT: 29 };
    [d.posX, d.posZ] = xy(d.lapPct);
    d.board = rally ? [] : NAMES.map((n, k) => { const f = (d.lapPct + 0.045 * (3 - k) + 1) % 1, p = xy(f);
      return { p: k + 1, n, c: CLS[k], l: lap - (k > 12 ? 1 : 0), g: k <= 12 ? Math.round((k * 3.7 + (t % 3)) * 10) / 10 : null, gl: k > 12 ? 1 : 0, i: 3.7, il: 0,
        last: 88.9 + k * 0.31, pit: k === 9, me: n === "TOI", ld: Math.round(f * 50000) / 10, x: Math.round(p[0] * 10) / 10, z: Math.round(p[1] * 10) / 10 }; });
    if (rally) { const st = pnStage(); if (st && st.len) {                 /* hors-ligne : la voiture "roule" la speciale synchronisee */
      d.track = st.track; const dist = d.lapPct * st.len;
      const wx = wxNow(), ns = wxNotes(st.notes, wx);
      d.pn = { d: Math.round(dist), len: st.len, learn: false, wx, next: ns.filter(n => n.at >= dist - 5).slice(0, 3).map(n => Object.assign({ t: n.text, in: Math.round(n.at - dist), id: n.id }, n.wxc ? { wxc: 1 } : {})) };
      if (st.trk && st.trk.length) { const q = st.trk[Math.min(st.trk.length - 1, Math.round(dist / 5))]; d.posX = q[0]; d.posZ = q[1]; } } }
    const auto = S.lastAuto = resolve(game, car, d.carClass);
    S.page = S.page % nPages();
    Object.assign(d, { connected: true, profile: "custom:__live", how: liveDash().main === "auto" ? "auto · démo" : "bloqué", autoProfile: auto,
      liveMain: liveDash().main, fuelLaps: d.fuel / 3.1, fps: 144, fpsLow: 121, fpsStatus: null, keysBlocked: null, ts: Date.now() / 1000,
      page: S.page, dashRev: rev, ctr: Object.assign({}, ctr), absLvl: d.abs || ctr.abs, tcLvl: d.tc || ctr.tc, wiper: ctr.wiper || 0,
      blinkL: ctr.blinkL || 0, blinkR: ctr.blinkR || 0, offline: true });
    return d;
  }
  /* pacenotes : copie du PC (pack) + tes modifications faites hors-ligne */
  const pnKey = (g, t) => ((g || "") + "_" + (t || "")).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 80);
  const pnGet = k => (S.pn && S.pn[k]) || P["api/pacenotes/stage?k=" + encodeURIComponent(k)] || null;
  /* meteo : memes regles que le PC (analysis.wx_adjust) */
  const WXDOWN = { damp: [5, 6], wet: [4, 5, 6], snow: [3, 4, 5, 6] }, WXRISK = ["compression", "crête", "saut", "bosse", "glissant", "eau", "pierres", "ornières", "flaque", "boue", "verglas"];
  const wxSel = () => (S.wx && S.wx.sel) || "auto", wxNow = () => ["dry", "damp", "wet", "snow"].includes(wxSel()) ? wxSel() : "dry";
  function wxAdjust(t, wx) { if (!WXDOWN[wx]) return t;
    t = String(t || "").split(/\s+/).map(x => /^\d$/.test(x) && WXDOWN[wx].includes(+x) ? String(+x - 1) : x).join(" ");
    if ((WXRISK.some(r => t.includes(r)) || (wx === "snow" && t.startsWith("attention"))) && !t.includes("prudence"))
      t = t.startsWith("attention") ? t.replace("attention", "attention prudence") : t + " prudence";
    return t; }
  const wxText = (n, wx) => wx === "dry" ? n.text : ((n.wx || {})[wx] != null ? n.wx[wx] : wxAdjust(n.text, wx));
  const wxNotes = (ns, wx) => ns.filter(n => !n.only || n.only === wx).map(n => { const t = wxText(n, wx); return Object.assign({}, n, { text: t, wxc: !!n.only || t !== n.text }); });
  const pnStage = () => { const l = P["api/pacenotes"] || []; return l.length ? pnGet(l[0].key) : null; };
  function pnEdit(b) {
    const j0 = pnGet(b.k); if (!j0) return null;
    const j = JSON.parse(JSON.stringify(j0)), ns = j.notes;
    const wx = ["damp", "wet", "snow"].includes(b.wx) ? b.wx : null;
    if (b.add) ns.push(Object.assign({ at: Math.round(+b.add.at || 0), text: b.add.text || "", orig: "", src: "toi", edited: true, added: true }, wx ? { only: wx } : {}));
    const n = ns.find(x => x.id === b.id);
    if (n && wx && !n.only && !b.delete) { n.wx = n.wx || {}; if (b.restore) delete n.wx[wx]; else if (b.text != null) n.wx[wx] = String(b.text).trim(); }
    else if (n && b.delete) ns.splice(ns.indexOf(n), 1);
    else if (n && b.restore) { n.text = n.orig || n.text; n.edited = false; }
    else if (n && b.text != null) { n.text = String(b.text).trim(); n.edited = n.text !== n.orig; }
    ns.sort((a, c) => a.at - c.at); ns.forEach((x, i) => x.id = i + 1);
    S.pn = S.pn || {}; S.pn[b.k] = j; save(); return j;
  }
  /* voix de copilote enregistrees sur le telephone (IndexedDB, sons en data: URL) */
  let VOX = null;
  const voxLoad = async () => VOX || (VOX = (await IDB.get("voices")) || { presets: {}, cfg: { on: false, active: {}, lead: 3.5, gap: 20, rate: 1 } });
  const voxSave = () => IDB.set("voices", VOX);
  const voxMeta = p => { const ks = Object.keys(p.clips || {}), np = ks.filter(k => k.startsWith("p_")).length;
    if (p.kind === "ing") return { id: p.id, name: p.name, game: p.game || "", author: p.author || "", kind: "ing", n: ks.filter(k => k.startsWith("i_")).length, phrases: 0, total: 227, updated: p.updated };
    return { id: p.id, name: p.name, game: p.game || "", author: p.author || "", kind: "copilote", n: ks.length - np, phrases: np, total: 88, updated: p.updated }; };
  async function voxRoute(path, method, q, body) {
    await voxLoad();
    if (method === "GET" && path === "api/voices") return { presets: Object.values(VOX.presets).map(voxMeta), cfg: VOX.cfg, offline: true };
    if (method === "GET" && path === "api/voices/preset") { const p = VOX.presets[q.get("id")]; return p ? Object.assign({}, p) : null; }
    if (path === "api/voices/preset") { const id = String(body.id || "voix_" + Date.now()).replace(/[^a-z0-9_-]/gi, "").toLowerCase().slice(0, 40);
      const p = VOX.presets[id] = Object.assign(VOX.presets[id] || { id, clips: {}, created: Date.now() }, { updated: Date.now() });
      ["name", "game", "author"].forEach(k => { if (k in body) p[k] = String(body[k]).slice(0, 80); });
      if (body.kind === "ing" || body.kind === "copilote") p.kind = body.kind;
      if (Array.isArray(body.phrases)) p.phrases = body.phrases.filter(k => /^p_[a-z0-9_]+$/.test(k)).slice(0, 500); await voxSave(); return p; }
    if (path === "api/voices/clip") { const p = VOX.presets[body.id]; if (!p) return null;
      if (body.delete) delete p.clips[body.key]; else if (body.wav) p.clips[body.key] = body.wav; p.updated = Date.now(); await voxSave(); return p; }
    if (path === "api/voices/delete") { delete VOX.presets[body.id]; await voxSave(); return { ok: true }; }
    if (path === "api/voices/cfg") { Object.assign(VOX.cfg, body.active || body.start ? {} : body); if (body.active) Object.assign(VOX.cfg.active, body.active);
      if (body.start) VOX.cfg.start = Object.assign(VOX.cfg.start || {}, body.start); await voxSave(); return VOX.cfg; }
    return undefined;
  }
  const DEMO_TRACK = { pts: Array.from({ length: 600 }, (_, i) => xy(i / 600).map(v => Math.round(v * 10) / 10)), done: 1 };

  /* ---------- telemetrie demo : 2 tours sur un circuit fictif (trajectoires differentes) ---------- */
  function teleDemo() {
    if (teleDemo.c) return teleDemo.c;
    const V = [[1000, 0, 60], [1060, 340, 32], [820, 430, 90], [720, 720, 24], [420, 640, 130], [320, 820, 34], [0, 830, 75], [-160, 610, 55],
      [-40, 470, 38], [-190, 330, 38], [-120, 0, 85]], raw = [], K = V.length;
    for (let k = 0; k < K; k++) {                     /* lignes droites + arcs (rayon donne a chaque sommet) */
      const A = V[(k - 1 + K) % K], B = V[k], C = V[(k + 1) % K], u1 = [B[0] - A[0], B[1] - A[1]], u2 = [C[0] - B[0], C[1] - B[1]];
      const l1 = Math.hypot(...u1), l2 = Math.hypot(...u2); u1[0] /= l1; u1[1] /= l1; u2[0] /= l2; u2[1] /= l2;
      const cr = u1[0] * u2[1] - u1[1] * u2[0], phi = Math.acos(Math.max(-1, Math.min(1, u1[0] * u2[0] + u1[1] * u2[1]))), r = B[2], t = r * Math.tan(phi / 2);
      const P1 = [B[0] - u1[0] * t, B[1] - u1[1] * t], s = Math.sign(cr), cen = [P1[0] - u1[1] * r * s, P1[1] + u1[0] * r * s];
      const a0 = Math.atan2(P1[1] - cen[1], P1[0] - cen[0]), na = Math.max(4, Math.round(phi * r / 2));
      for (let j = 0; j <= na; j++) { const a = a0 + s * phi * j / na; raw.push([cen[0] + r * Math.cos(a), cen[1] + r * Math.sin(a)]); }
    }
    const M = 1800, src = raw.concat([raw[0]]), cum = [0];        /* re-echantillonnage regulier */
    for (let i = 1; i < src.length; i++) cum.push(cum[i - 1] + Math.hypot(src[i][0] - src[i - 1][0], src[i][1] - src[i - 1][1]));
    const tot = cum[cum.length - 1], ctr = []; let j = 0;
    for (let i = 0; i < M; i++) { const d = i / M * tot; while (cum[j + 1] < d) j++; const f = (d - cum[j]) / ((cum[j + 1] - cum[j]) || 1);
      ctr.push([src[j][0] + (src[j + 1][0] - src[j][0]) * f, src[j][1] + (src[j + 1][1] - src[j][1]) * f]); }
    raw.length = 0; raw.push(...ctr);
    const lap = (w, grip, brake, n, t0, k) => {
      const nr = raw.map((_, i) => { const a = raw[(i - 1 + M) % M], b = raw[(i + 1) % M], dx = b[0] - a[0], dz = b[1] - a[1], m = Math.hypot(dx, dz) || 1; return [-dz / m, dx / m]; });
      const at = i => [raw[i][0] + nr[i][0] * o[i], raw[i][1] + nr[i][1] * o[i]], sm = (f, r) => Array.from({ length: M }, (_, i) => { let x = 0; for (let j = -r; j <= r; j++) x += f((i + j + M) % M); return x / (2 * r + 1); });
      const gx = sm(i => raw[i][0], w), gz = sm(i => raw[i][1], w);       /* trajectoire : ligne lissee (coupe les virages), bornee a la largeur de piste */
      let o = raw.map((c, i) => Math.max(-5.2, Math.min(5.2, (gx[i] - c[0]) * nr[i][0] + (gz[i] - c[1]) * nr[i][1])));
      for (let r = 0; r < 3; r++) o = sm(i => o[i], 8);
      if (k) for (let i = 0; i < M; i++) o[i] *= k;    /* tour moins bien place : reste plus au milieu de la piste */
      const P = raw.map((_, i) => at(i));
      const seg = P.map((p, i) => Math.hypot(P[(i + 1) % M][0] - p[0], P[(i + 1) % M][1] - p[1]));
      const R = P.map((_, i) => { const a = P[(i - 6 + M) % M], b = P[i], c = P[(i + 6) % M];
        const ab = Math.hypot(b[0] - a[0], b[1] - a[1]), bc = Math.hypot(c[0] - b[0], c[1] - b[1]), ca = Math.hypot(a[0] - c[0], a[1] - c[1]);
        const cr = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); return Math.abs(cr) < 1e-6 ? 1e5 : ab * bc * ca / (2 * Math.abs(cr)) * Math.sign(cr); });
      const v = R.map(r => Math.min(76, Math.sqrt(21 * grip * Math.abs(r))));
      for (let pass = 0; pass < 3; pass++) {
        for (let i = 0; i < M; i++) { const j = (i + 1) % M; v[j] = Math.min(v[j], Math.sqrt(v[i] * v[i] + 2 * 6.5 * seg[i])); }
        for (let i = M - 1; i >= 0; i--) { const j = (i + 1) % M; v[i] = Math.min(v[i], Math.sqrt(v[j] * v[j] + 2 * brake * seg[i])); }
      }
      const ch = { t: [], x: [], d: [], spd: [], thr: [], brk: [], clu: [], str: [], gear: [], rpm: [], px: [], pz: [], hd: [] };
      let t = 0, d = 0;
      for (let i = 0; i < M; i++) {
        const j = (i + 1) % M, acc = (v[j] * v[j] - v[i] * v[i]) / (2 * seg[i] || 1), kmh = v[i] * 3.6, g = Math.max(1, Math.min(6, Math.ceil(kmh / 48)));
        if (i % 2 === 0) {
          ch.t.push(+t.toFixed(3)); ch.x.push(+(i / M).toFixed(5)); ch.d.push(+d.toFixed(1)); ch.spd.push(+kmh.toFixed(1));
          ch.thr.push(acc > 0.3 || v[i] > 75.5 ? 1 : acc < -1 ? 0 : 0.35); ch.brk.push(acc < -1 ? +Math.min(1, -acc / brake + 0.1).toFixed(2) : 0); ch.clu.push(0);
          ch.str.push(+Math.max(-1, Math.min(1, 25 / R[i])).toFixed(3)); ch.gear.push(g); ch.rpm.push(Math.round(4200 + (kmh - (g - 1) * 48) / 48 * 4300));
          ch.px.push(+P[i][0].toFixed(2)); ch.pz.push(+P[i][1].toFixed(2)); ch.hd.push(+Math.atan2(P[j][0] - P[i][0], P[j][1] - P[i][1]).toFixed(3));
        }
        t += seg[i] / Math.max(1, (v[i] + v[j]) / 2); d += seg[i];
      }
      return { n, gameLap: n, time: +t.toFixed(3), pit: false, valid: true, len: Math.round(d), file: "lap_00" + n + ".json", at: t0, game: "Assetto Corsa Competizione",
        car: "Porsche 911 GT3 R (démo)", track: "Circuit démo", ch };
    };
    const now = Math.floor(Date.now() / 1000), a = lap(45, 1, 15, 2, now - 3600), b = lap(45, 0.98, 13, 1, now - 90000, 0.4);
    const ses = (id, l, st, own) => ({ id, game: l.game, car: l.car, track: l.track, start: st, owner: own, best: l.time, laps: [{ n: l.n, file: l.file, time: l.time, valid: true, pit: false }] });
    return teleDemo.c = { sessions: [ses("demo-aujourdhui", a, now - 3600, "Démo"), ses("demo-hier", b, now - 90000, "Démo")], laps: { ["demo-aujourdhui/" + a.file]: a, ["demo-hier/" + b.file]: b } };
  }

  /* ---------- routes ---------- */
  const J = (o, st) => new Response(JSON.stringify(o), { status: st || 200, headers: { "Content-Type": "application/json" } });
  const NEED_PC = { ok: false, offline: true, error: "Hors-ligne : cette action a besoin du PC." };
  /* ---------- file d'envoi : modifications faites sans le PC, envoyees des qu'il revient (api.js) ---------- */
  const NOQ = /^api\/(bindings$|live$|live\/games$|action|winfs|screencap|app\/quit|demo|input|ping|optimize|pcscan|sub|device|macros\/run|ing\/ask|voices\/test|voices\/clip|pacenotes\/(learn|clip|build|game\/scan|game\/import)|capture\/(probe|install|diag|audio)|photo\/upload|video\/upload|tele\/import|carphoto|training\/photo|trackshape)/;
  const LIVE_DO = /^(start|stop|play|next|prev|test|snap|place|firewall|launch|run|rec|fire|clip|buffer|ask|speak|volume)$/i;
  let OUT = null, pendingN = 0;
  async function queue(url, body) {
    if (!OUT) OUT = (await IDB.get("outbox")) || [];
    const raw = typeof body === "string" ? body : JSON.stringify(body || {}); let b = {}; try { b = JSON.parse(raw); } catch (e) {}
    /* un dash enregistre plusieurs fois : seule la derniere version part */
    if (url === "api/live/games") { const k = Object.keys(b.games || {})[0];          /* pages d'un jeu : seule la derniere version part */
      OUT = OUT.filter(o => !(o.url === url && (() => { try { return Object.keys(JSON.parse(o.body).games || {})[0] === k; } catch (e) { return false; } })())); }
    if (url === "api/live") OUT = OUT.filter(o => o.url !== url);
    if (url === "api/dashboard" && b.id) OUT = OUT.filter(o => !(o.url === url && (() => { try { return JSON.parse(o.body).id === b.id; } catch (e) { return false; } })()));
    OUT.push({ url, body: raw, t: Date.now() }); pendingN = OUT.length; await IDB.set("outbox", OUT); badge();
  }
  let saveP = 0;
  const persistP = () => { clearTimeout(saveP); saveP = setTimeout(() => IDB.set("pack", P), 400); };     /* le reglage change reste apres fermeture */
  const DEFAULTS = { "api/videos": [], "api/photos": [], "api/launchers": [], "api/tele/sessions": [], "api/analysis/list": [], "api/stages": [], "api/pacenotes": [], "api/overlay": { on: false, locked: true, style: "classic", scale: 1, opacity: 0.85, count: 3, pos: "top", app: false, offline: true },
    "api/idle/all": { dir: "", games: [] }, "api/joy": { devices: [], last: null }, "api/capture": { offline: true, ffmpeg: false },
    "api/devices": { devices: [], phoneUrl: "", sims: [], game: "" }, "api/ffb": { profiles: [], offline: true } };
  async function route(url, opt) {
    await OFF.ready;
    const u = new URL(url, "http://x/"), path = u.pathname.replace(/^\//, ""), q = u.searchParams, key = path + u.search;
    const method = ((opt && opt.method) || "GET").toUpperCase();
    let body = {}; try { body = opt && typeof opt.body === "string" ? JSON.parse(opt.body) : {}; } catch (e) {}
    if (/^api\/voices/.test(path)) { const r = await voxRoute(path, method, q, body); if (r !== undefined) return r ? J(r) : J({ error: "introuvable" }, 404); }
    if (method === "POST") {
      const rawB = opt && typeof opt.body === "string" ? opt.body : "{}";
      if (!NOQ.test(path) && !(body && LIVE_DO.test(String(body.do || body.act || ""))) && path !== "api/action") queue(key, rawB);
      if (path === "api/action") { const ok = action(body.action); return J({ ok, page: S.page, override: null, offline: true }); }
      if (path === "api/live") { setLive(body.main, body.pages); return J(liveDash()); }
      if (path === "api/assign") { const k = (body.game || "") + "|" + (body.car || ""); if (body.profile) S.assign[k] = body.profile; else delete S.assign[k]; save(); return J({ ok: true }); }
      if (path === "api/dashboard") { const d = Object.assign({}, body); d.id = String(d.id || "dash_" + Date.now()).replace(/[^a-zA-Z0-9_-]/g, "_");
        S.dashes[d.id] = d; rev++; save(); return J({ ok: true, id: d.id }); }
      if (path === "api/overlay") { const o = S.ov = Object.assign({}, S.ov || {});            /* reglages des notes gardes sur le telephone */
        ["on", "locked", "style", "scale", "opacity", "count", "pos", "warn"].forEach(k => { if (k in body) o[k] = body[k]; }); save();
        return J(Object.assign({}, DEFAULTS["api/overlay"], o, { saved: true })); }
      if (path === "api/pacenotes/wx") { S.wx = { sel: ["auto", "dry", "damp", "wet", "snow"].includes(body.sel) ? body.sel : "auto" }; save(); return J({ sel: wxSel(), wx: wxNow(), game: null }); }
      if (path === "api/pacenotes/edit") { const j = pnEdit(body); return j ? J(j) : J({ error: "introuvable" }, 404); }
      if (path === "api/dashboard/delete") { delete S.dashes[body.id]; rev++; save(); return J({ ok: true }); }
      if (NOQ.test(path) || (body && LIVE_DO.test(String(body.do || body.act || "")))) return J(NEED_PC);
      /* reglage quelconque : applique tout de suite a la copie du telephone (la page relit la bonne valeur) */
      if (path === "api/overlays" && P["api/overlays"]) {
        const O = P["api/overlays"], L = O.list = O.list || [];
        if (body.do === "add") L.push(Object.assign({ id: "ov_" + Date.now(), on: true, scale: 1, opacity: 1, transparent: true, pos: "bottomright", x: null, y: null, games: ["*"], cars: [] }, body, { do: undefined }));
        else { const o = L.find(x => x.id === body.id);
          if (o && body.do === "del") L.splice(L.indexOf(o), 1);
          else if (o && (body.do === "up" || body.do === "down")) { const i = L.indexOf(o), j = body.do === "up" ? i - 1 : i + 1; if (j >= 0 && j < L.length) [L[i], L[j]] = [L[j], L[i]]; }
          else if (o) Object.keys(body).forEach(k => { if (k !== "do" && k !== "id") o[k] = body[k]; }); }
        persistP(); return J(Object.assign({ ok: true, offline: true, queued: true }, O));
      }
      const cur = P[path];
      if (cur && typeof cur === "object" && !Array.isArray(cur) && body && typeof body === "object" && !("do" in body)) {
        const tgt = cur.cfg && typeof cur.cfg === "object" && Object.keys(body).every(k => k in cur.cfg || !(k in cur)) ? cur.cfg : cur;
        Object.assign(tgt, body); persistP();
        return J(Object.assign({ ok: true, offline: true, queued: true }, cur));
      }
      return J({ ok: true, offline: true, queued: true });
    }
    if (/^api\/coach/.test(path)) {            /* coaching : derniere synchro du PC (planning, jour, bilans, analyses) */
      const CO = P.coaching;
      if (!CO) return J({ error: "Hors-ligne : coaching pas encore synchronisé. Reconnecte le PC puis Paramètres › Synchroniser." }, 404);
      const k = [q.get("game"), q.get("tk"), q.get("ck")].join("|"), has = q.get("game");
      if (path === "api/coach") return J({ groups: CO.groups || [], cfg: CO.cfg, offline: true, made: CO.made });
      if (path === "api/coach/today") return J(Object.assign({ offline: true }, (has && CO.today[k]) || CO.today[""] || {}));
      if (path === "api/coach/analyse") return J((CO.analyse || {})[k] || { error: "Hors-ligne : ce circuit n'a pas été synchronisé." });
      if (path === "api/coach/friday" || path === "api/coach/sunday") return J(CO[path.slice(10)] || { error: "hors-ligne" });
      return J({ error: "hors-ligne" }, 404);
    }
    if (/^api\/training/.test(path)) {         /* entrainement : derniere synchro du PC (filtres jeu / voiture faits ici) */
      const TR = P.training, d = q.get("disc") || "gt3", g = q.get("game") || "";
      if (!TR) return J({ offline: true, empty: true });
      if (path === "api/training") return J(Object.assign({ offline: true }, TR.info));
      if (path === "api/training/times") return J(((TR.times || {})[d] || {})[g] || { tracks: [], cars: [] });
      if (path === "api/training/curves") return J({ sessions: ((TR.curves || {})[d] || {})[g] || [] });
      if (path === "api/training/laps") { const c = q.get("car"); let L = (TR.laps || {})[d + "|" + (q.get("track") || "")] || [];
        L = L.filter(l => (!c || l.ck === c) && (!g || l.game === g)); const b = L.length ? L[0].time : 0;
        return J({ laps: L.map(l => Object.assign({}, l, { gap: Math.round((l.time - b) * 1000) / 1000 })) }); }
      return J({ error: "hors-ligne" }, 404);
    }
    if (path === "cars.json") return J(Object.assign({}, carsJson(), { profiles: profiles() }));
    if (path === "api/live/games") return J(liveGames());
    if (path === "api/live" || (path === "api/dashboard" && q.get("id") === "__live")) return J(liveDash());
    if (path === "api/dashboard") { const d = dashById(q.get("id") || ""); return d ? J(d) : J({ error: "introuvable" }, 404); }
    if (path === "api/dashboards") return J(dashList());
    if (path === "api/state") { const f = frame(); return J({ frame: f, seen: CARS[modeNow()].map(c => ({ game: c[0], car: c[1], cls: "", last: 0 })),
      assign: S.assign, demo: true, offline: true, phoneUrl: "", mode: RSIMAPI.modeOfGame(f.game) }); }
    if (path === "api/trackmap") { const k = ((q.get("game") || "") + "_" + (q.get("track") || "")).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
      const c = (P.circuits || {})[k]; return J(c && c.pts ? { pts: c.pts, done: c.pts.filter(Boolean).length / c.pts.length } : /d.mo/.test(q.get("track") || "") ? DEMO_TRACK : { pts: [], done: 0 }); }
    if (path === "api/device") {               /* hors-ligne : l'appareil garde son role / ses pages (derniere fois vu avec le PC), jamais « n'existe plus » */
      const id = (q.get("id") || "").replace(/\W/g, ""); let j = null; try { j = JSON.parse(localStorage.getItem("rsimDevInfo:" + id) || "null"); } catch (e) {}
      return J(Object.assign({ id, name: "Appareil " + id, role: "dash", sync: true }, j || {}, { offline: true })); }
    if (path === "api/overlay") return J(Object.assign({}, DEFAULTS["api/overlay"], S.ov || {}, S.ov ? { saved: true } : {}));
    if (path === "api/pacenotes/wx") return J({ sel: wxSel(), wx: wxNow(), game: null });
    if (path === "api/pacenotes/status") return J({ offline: true, learn: false, ok: false, why: "PC nécessaire pour écouter le copilote" });
    if (path === "api/pacenotes/stage") { const k = q.get("k") || pnKey(q.get("game"), q.get("track")), j = pnGet(k);
      return j ? J(Object.assign({}, j, { key: k })) : J({ error: "Hors-ligne : pas de notes synchronisées pour cette spéciale. Reconnecte le PC puis Paramètres › Synchroniser." }); }
    if (path === "api/idle") return J({ game: q.get("game") || "", images: [], logo: null });
    if (path === "api/tele/sessions" && !(P[key] && P[key].length)) return J(teleDemo().sessions);      /* rien de synchronise : 2 tours de demo */
    if (path === "api/tele/lap" && /^demo-/.test(q.get("s") || "")) { const l = teleDemo().laps[q.get("s") + "/" + q.get("f")]; return l ? J(l) : J({ error: "introuvable" }, 404); }
    if (key in P) return J(P[key]);
    if (path === "api/analysis") {             /* analyse deja calculee par le PC (synchro), quel que soit le reglage du volant */
      const pre = "api/analysis?a=" + encodeURIComponent(q.get("a") || "") + "&b=" + encodeURIComponent(q.get("b") || "") + "&";
      const k = Object.keys(P).find(x => x.startsWith(pre));
      return J(k ? P[k] : { error: "Hors-ligne : cette comparaison n'a pas été synchronisée. Reconnecte le PC puis Paramètres › Synchroniser." }); }
    if (path in P) return J(P[path]);
    if (path in DEFAULTS) return J(DEFAULTS[path]);
    return J(Object.assign({ offline: true }, NEED_PC), 503);
  }
  OFF.route = route;
  /* dashs SimHub en un fichier par dash (apercu web : pack._shb) -> { "dash.json": {...}, "img_0.png": "data:..." } */
  const SHB = {};
  /* + dashs SimHub recopies du PC sur le telephone (IndexedDB "shb:<id>", voir RSIMAPI.shCache) : prioritaires */
  OFF.simhub = id => OFF.ready.then(() => SHB[id] || (SHB[id] = IDB.get("shb:" + id).then(F => F || (!P._shb ? null :
    of("shb/" + encodeURIComponent(id) + ".json").then(r => r.ok ? r.json() : null).catch(() => null)))));

  /* ---------- branchement : fetch + EventSource ---------- */
  const isApi = u => typeof u === "string" && /^\/?(api\/|cars\.json)/.test(u);
  const of = window.__rsimFetch = window.fetch.bind(window);
  /* logos / images du PC copies sur le telephone (RSIMAPI.imgCache) : img/logos/..., img/sd/... */
  const IMGU = {}, IMGW = {};
  const imgKey = u => { const m = /(?:^|\/)img\/((?:logos|sd)\/[^?#]+)/.exec(String(u || "")); return m ? decodeURIComponent(m[1]) : null; };
  OFF.imgURL = src => { const k = imgKey(src); if (!k) return null; if (IMGU[k]) return IMGU[k];
    if (!IMGW[k]) IMGW[k] = IDB.get("img:" + k).then(b => { if (b) IMGU[k] = URL.createObjectURL(b); }); return null; };
  OFF.ready.then(async () => { const sg = await IDB.get("img:sigs"); if (!sg) return;              /* en fond : tout pret pour le catalogue */
    for (const k of Object.keys(sg)) { if (!IMGU[k]) { const b = await IDB.get("img:" + k); if (b) IMGU[k] = URL.createObjectURL(b); } } });
  window.fetch = (u, o) => { const k = imgKey(typeof u === "string" ? u : u && u.url);
    if (k) return IDB.get("img:" + k).then(b => b ? new Response(b, { status: 200, headers: { "Content-Type": b.type || (/json$/.test(k) ? "application/json" : "application/octet-stream") } }) : of(u, o));
    return isApi(u) ? route(u, o) : of(u, o); };
  const OE = window.EventSource;
  function FakeES(url) {
    if (!isApi(url)) return new OE(url);
    this.url = url; this.readyState = 0; this.onmessage = this.onerror = this.onopen = null; this._l = [];
    OFF.ready.then(() => { if (this.readyState === 2) return; this.readyState = 1; if (this.onopen) this.onopen({});
      this._t = setInterval(() => { const ev = { data: JSON.stringify(frame()) }; if (this.onmessage) this.onmessage(ev); this._l.forEach(f => f(ev)); }, 1000 / 30); });
  }
  FakeES.prototype.addEventListener = function (n, f) { if (n === "message") this._l.push(f); else if (n === "open" && this.readyState === 1) f({}); };
  FakeES.prototype.removeEventListener = function (n, f) { this._l = this._l.filter(x => x !== f); };
  FakeES.prototype.close = function () { this.readyState = 2; clearInterval(this._t); };
  window.EventSource = FakeES;

  function badge() {
    const b = document.getElementById("offBadge"); if (!b) return;
    b.textContent = pendingN ? "● Hors-ligne · " + pendingN + " modif(s) à envoyer au PC" : "● Hors-ligne" + (OFF.source === "synchro PC" ? " · données du PC" : " · démo");
  }
  IDB.get("outbox").then(o => { if (!OUT) OUT = o || []; pendingN = (OUT || []).length; badge(); });
  /* ---------- bandeau discret (sauf afficheur plein ecran) ---------- */
  addEventListener("DOMContentLoaded", () => {
    if (/live\.html|remote\.html/.test(location.pathname)) return;
    const b = document.createElement("div");
    b.style.cssText = "position:fixed;right:8px;bottom:8px;z-index:999;font:700 11px/1.2 system-ui,sans-serif;letter-spacing:.5px;text-transform:uppercase;" +
      "padding:5px 10px;background:rgba(0,0,0,.75);color:#ffd58a;border:1px solid #6a4a10;pointer-events:none";
    b.id = "offBadge"; document.body.appendChild(b); badge();
  });
})();
