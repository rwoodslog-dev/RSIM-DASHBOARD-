/* RSIM - connexion a l'agent PC.
   - Page servie par l'agent (http://IP:8888) : appels relatifs, rien a faire.
   - Appli Android (APK) : les appels "api/..." et "cars.json" partent vers l'adresse du PC
     enregistree dans Parametres (localStorage "rsimPC", ex. http://192.168.1.20:8888/).
   A charger en PREMIER dans chaque page. */
"use strict";
/* stockage indisponible (cadre protege, navigation privee) -> stockage en memoire pour que l'appli tourne quand meme */
["localStorage", "sessionStorage"].forEach(n => { try { window[n].getItem("_"); } catch (e) {
  const m = {}; try { Object.defineProperty(window, n, { configurable: true, value: { getItem: k => k in m ? m[k] : null,
    setItem: (k, v) => { m[k] = String(v); }, removeItem: k => { delete m[k]; }, clear: () => { for (const k in m) delete m[k]; }, key: i => Object.keys(m)[i] || null,
    get length() { return Object.keys(m).length; } } }); } catch (e2) {} } });
/* vieux Safari iPhone (< iOS 16) : pas de roundRect sur le canvas -> on le fournit (sinon le dash plante) */
if (typeof CanvasRenderingContext2D !== "undefined" && !CanvasRenderingContext2D.prototype.roundRect)
  CanvasRenderingContext2D.prototype.roundRect = function (x, y, w, h, r) {
    r = Array.isArray(r) ? (r[0] || 0) : (+r || 0); r = Math.max(0, Math.min(r, Math.abs(w) / 2, Math.abs(h) / 2));
    this.moveTo(x + r, y); this.arcTo(x + w, y, x + w, y + h, r); this.arcTo(x + w, y + h, x, y + h, r);
    this.arcTo(x, y + h, x, y, r); this.arcTo(x, y, x + w, y, r); this.closePath(); return this;
  };
/* orientation libre partout sauf dans le dash et la telecommande (qui verrouillent eux-memes) :
   un verrou laisse par le dash (APK / appli installee) ne doit pas bloquer le reste de l'appli en paysage */
if (!/(live|remote)\.html/.test(location.pathname)) addEventListener("load", () => {
  try { if (window.RSIMNative && RSIMNative.orient) RSIMNative.orient("off"); } catch (e) {}
  try { const P = window.Capacitor && window.Capacitor.Plugins; if (P && P.ScreenOrientation) P.ScreenOrientation.unlock(); } catch (e) {}
  try { if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock(); } catch (e) {}
});
/* images : dans l'appli Android, tout <input type=file accept=image> ouvre la GALERIE du telephone (selecteur natif),
   meme cree a la volee (input.click()) ou ouvert par un <label>. Les fichiers arrivent dans input.files + evenement "change",
   donc les pages n'ont rien a changer. Ailleurs (PC, navigateur) : selecteur de fichiers normal. */
(function () {
  const N = window.RSIMNative;
  if (!N || !N.pickImage || typeof DataTransfer === "undefined") return;
  const isImg = i => i && i.tagName === "INPUT" && i.type === "file" && /image/i.test(i.accept || "");
  const waits = {};
  window.__rsimPick = (id, list) => { const f = waits[id]; delete waits[id]; if (f) f(list || []); };
  const toFile = (d, k) => { const m = /^data:([^;]+);base64,(.*)$/.exec(d); if (!m) return null; const b = atob(m[2]), u = new Uint8Array(b.length);
    for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return new File([u], "photo" + (k || "") + "." + (m[1].split("/")[1] || "jpg"), { type: m[1] }); };
  function pick(input) {
    const id = "p" + Date.now() + Math.random().toString(36).slice(2, 6);
    waits[id] = list => { const files = list.map(toFile).filter(Boolean); if (!files.length) return;
      try { const dt = new DataTransfer(); files.forEach(f => dt.items.add(f)); input.files = dt.files; } catch (e) { return; }
      input.dispatchEvent(new Event("input", { bubbles: true })); input.dispatchEvent(new Event("change", { bubbles: true })); };
    try { N.pickImage(id, !!input.multiple); } catch (e) { delete waits[id]; HTMLInputElement.prototype.__rsimClick.call(input); }
  }
  const P = HTMLInputElement.prototype; P.__rsimClick = P.click;
  P.click = function () { if (isImg(this)) return pick(this); return P.__rsimClick.call(this); };
  document.addEventListener("click", e => { const t = e.target; if (isImg(t)) { e.preventDefault(); pick(t); } }, true);   /* <label> autour de l'input */
})();
(function () {
  /* vibration : passe par l'appli Android (plus fiable que navigator.vibrate dans l'APK) */
  if (window.RSIMNative && window.RSIMNative.vibrate) {
    try { navigator.vibrate = p => { try { const ms = Array.isArray(p) ? p[0] : p; if (ms > 0) window.RSIMNative.vibrate(Math.round(ms)); } catch (e) {} return true; }; } catch (e) {}
  }
  /* d289 : l'adresse du PC est aussi gardee dans l'appli (commune a toutes les pages) -> une fois synchronise, toujours synchronise */
  const NP = { get: k => { try { return window.RSIMNative && RSIMNative.getPref ? RSIMNative.getPref(k) || "" : ""; } catch (e) { return ""; } },
    set: (k, v) => { try { if (window.RSIMNative && RSIMNative.setPref) RSIMNative.setPref(k, v); } catch (e) {} } };
  let saved = (localStorage.getItem("rsimPC") || "").trim();
  if (!saved && NP.get("rsimPC")) { saved = NP.get("rsimPC"); try { localStorage.setItem("rsimPC", saved); } catch (e) {} }
  const norm = u => u ? (/^https?:\/\//i.test(u) ? u : "http://" + u).replace(/\/?$/, "/") : "";
  const servedByAgent = location.protocol === "http:" && location.port !== "";
  const remember = u => { u = norm(u); if (!u) return; try { localStorage.setItem("rsimPC", u); } catch (e) {} NP.set("rsimPC", u);
    let L = []; try { L = JSON.parse(NP.get("rsimPCs") || localStorage.getItem("rsimPCs") || "[]"); } catch (e) {}
    L = [u].concat(L.filter(x => x !== u)).slice(0, 6); const s = JSON.stringify(L); NP.set("rsimPCs", s); try { localStorage.setItem("rsimPCs", s); } catch (e) {} };
  if (servedByAgent && window.RSIMNative) remember(location.origin + "/");        /* page servie par le PC dans l'appli : on retient ce PC */
  const base = servedByAgent ? "" : norm(saved);
  const isApp = !!(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform());
  /* hors-ligne : pas de PC enregistre, PC injoignable (note pour la session) ou ?offline -> web/offline.js simule le PC */
  if (/[?&]online\b/.test(location.search)) sessionStorage.removeItem("rsimOff");
  if (/[?&]offline\b/.test(location.search)) sessionStorage.setItem("rsimOff", "1");
  const offline = sessionStorage.getItem("rsimOff") === "1" || (!servedByAgent && !base);   /* ?offline marche aussi sur le PC (test) */
  window.RSIMAPI = {
    base, servedByAgent, isApp, norm, offline,
    needsSetup: false,
    url: p => base + p,
    setPC(u) { remember(u); },
    /* recherche rapide : PC deja connus, puis tout le reseau Wi-Fi du dernier PC (254 adresses, ~2 s) */
    async quickFind(port = 8890) { let L = []; try { L = JSON.parse(NP.get("rsimPCs") || localStorage.getItem("rsimPCs") || "[]"); } catch (e) {}
      if (saved && !L.includes(norm(saved))) L.unshift(norm(saved));
      for (const u of L) if (await this.ping(u, 1200)) return u;
      const m = (L[0] || saved || "").match(/(\d+\.\d+\.\d+)\.(\d+)/); if (!m) return null;
      const hosts = []; for (let i = 1; i < 255; i++) hosts.push(m[1] + "." + i + ":" + port);
      let found = null; for (let k = 0; k < hosts.length && !found; k += 128) await Promise.all(hosts.slice(k, k + 128).map(async h => { if (!found && await this.ping(h, 1100) && !found) found = norm(h); }));
      return found; },
    /* Recherche automatique du PC sur le Wi-Fi : teste les adresses courantes des box (port 8890 ; 8888 = ancien port / SimHub). */
    async scan(onProgress, port = 8890) {
      const nets = ["192.168.1", "192.168.0", "192.168.2", "192.168.3", "192.168.10", "192.168.100", "192.168.178", "10.0.0", "10.0.1", "172.16.0"];
      const last = (localStorage.getItem("rsimPC") || "").match(/\d+\.\d+\.\d+\.\d+/);
      const hosts = [];
      if (last) hosts.push(last[0]);
      nets.forEach(n => { for (let i = 1; i < 255; i++) hosts.push(n + "." + i); });
      let found = null, done = 0;
      const tryHost = async h => { if (found) return; const j = await this.ping(h + ":" + port, 900); done++;
        if (j && !found) found = h + ":" + port; };
      for (let k = 0; k < hosts.length && !found; k += 128) {
        await Promise.all(hosts.slice(k, k + 128).map(tryHost));
        if (onProgress) onProgress(Math.min(1, done / hosts.length));
      }
      return found;
    },
    async ping(u, ms = 2500) {
      const ctl = new AbortController(), to = setTimeout(() => ctl.abort(), ms);
      try { const r = await fetch(norm(u) + "api/ping", { signal: ctl.signal, cache: "no-store" }); clearTimeout(to);
        const j = await r.json(); return j.app === "rsim-agent" ? j : null; }
      catch (e) { clearTimeout(to); return null; }
    },
  };
  /* APK : si le PC repond, on bascule sur les pages servies par le PC -> chaque mise a jour copiee sur le PC
     arrive toute seule sur le telephone (plus besoin de GitHub ni de reinstaller l'APK). PC eteint = pages integrees + hors-ligne. */
  if (!servedByAgent && base && /:8888\/?$/.test(base)) {   /* ancien port 8888 (pris par SimHub) -> RSIM est maintenant sur 8890 */
    window.RSIMAPI.ping(base.replace(/:8888\/?$/, ":8890/"), 1500).then(j => { if (j) { localStorage.setItem("rsimPC", norm(base.replace(/:8888\/?$/, ":8890/"))); location.reload(); } });
  }
  if (!servedByAgent && base) {
    const goPC = async () => {
      let sent = 0;
      try {                                                    /* synchro : modifs du telephone -> PC, puis PC -> telephone (au plus toutes les 10 min) */
        const pend = await window.RSIMAPI.pending(), old = Date.now() - (+localStorage.getItem("rsimSyncAt") || 0) > 600000;
        if (pend || old) { const pk = await window.RSIMAPI.sync(base, true); sent = pk._sent || 0; if (sent) sessionStorage.setItem("rsimSent", String(sent)); }
      } catch (e) {}
      try {                                                    /* dashs SimHub pour le hors-ligne (seulement les nouveaux / modifies) */
        let bar = null;
        await window.RSIMAPI.shCache(base, (i, n) => { if (!n || i >= n) { bar && bar.remove(); return; }
          if (!bar && document.body) { bar = document.createElement("div"); document.body.appendChild(bar);
            bar.style.cssText = "position:fixed;left:50%;top:40%;transform:translateX(-50%);z-index:99999;font:700 15px system-ui,sans-serif;padding:14px 20px;border-radius:12px;background:#111;color:#fff;border:1px solid #E10600"; }
          if (bar) bar.textContent = "Copie des dashs pour le hors-ligne… " + (i + 1) + " / " + n; });
      } catch (e) {}
      try {                                                    /* logos du PC (voitures, marques, stickers) pour le hors-ligne */
        let bar = null;
        await window.RSIMAPI.imgCache(base, (i, n) => { if (!n || i >= n) { bar && bar.remove(); return; }
          if (!bar && document.body) { bar = document.createElement("div"); document.body.appendChild(bar);
            bar.style.cssText = "position:fixed;left:50%;top:40%;transform:translateX(-50%);z-index:99999;font:700 15px system-ui,sans-serif;padding:14px 20px;border-radius:12px;background:#111;color:#fff;border:1px solid #E10600"; }
          if (bar) bar.textContent = "Copie des logos pour le hors-ligne… " + i + " / " + n; });
      } catch (e) {}
      const qs = location.search + (sent ? (location.search ? "&" : "?") + "synced=" + sent : "");
      if (isApp && !/[?&]local\b/.test(location.search)) location.replace(base + location.pathname.replace(/^\//, "") + qs);
      else if (offline) { sessionStorage.removeItem("rsimOff"); location.reload(); } };
    const relocate = async () => { const u = await window.RSIMAPI.quickFind(); if (u && u !== base) { remember(u); sessionStorage.removeItem("rsimOff"); location.reload(); return true; } return !!u; };
    if (!offline) window.RSIMAPI.ping(base, 1500).then(async j => {          /* PC eteint -> hors-ligne pour la session (le dash aussi) */
      if (!j && /live\.html/.test(location.pathname)) j = await window.RSIMAPI.ping(base, 3000);   /* dash : 2e essai avant de basculer */
      if (j) goPC(); else if (!(await relocate())) { sessionStorage.setItem("rsimOff", "1"); location.reload(); } });   /* d289 : le PC a change d'adresse -> retrouve tout seul */
    else { setInterval(() => window.RSIMAPI.ping(base, 1500).then(j => { if (j) goPC(); }), 8000);   /* PC revenu -> on rebascule */
      setTimeout(relocate, 1500); setInterval(relocate, 30000); }
  }
  /* ---------- synchro telephone <-> PC ----------
     - hors-ligne, chaque modification (dash, reglage, overlay, radio, macros...) est gardee sur le telephone ET mise dans une file d'envoi
     - des que le PC repond : la file est envoyee au PC (dans l'ordre), puis tout ce que le PC sait est recopie sur le telephone */
  const KV = {
    db: null,
    open() { return this.db || (this.db = new Promise(res => { setTimeout(() => res(null), 3000);
      try { const r = indexedDB.open("rsim", 1); r.onupgradeneeded = () => r.result.createObjectStore("kv"); r.onsuccess = () => res(r.result); r.onerror = () => res(null); } catch (e) { res(null); } })); },
    async get(k) { const db = await this.open(); if (!db) return null; return new Promise(res => { try { const q = db.transaction("kv").objectStore("kv").get(k); q.onsuccess = () => res(q.result ?? null); q.onerror = () => res(null); } catch (e) { res(null); } }); },
    async set(k, v) { const db = await this.open(); if (!db) return false; return new Promise(res => { try { const t = db.transaction("kv", "readwrite"); t.objectStore("kv").put(v, k); t.oncomplete = () => res(true); t.onerror = () => res(false); } catch (e) { res(false); } }); },
  };
  window.RSIMAPI.KV = KV;
  const rawFetch = window.fetch.bind(window);
  /* reglages lus en plus du paquet du PC (pages ajoutees depuis : overlays, radio, ingenieur, serveur AC, capture...) */
  const EXTRA = ["api/live/games", "api/ac", "api/ac/cars", "api/ac/keys", "api/acserver", "api/capture/config", "api/cars/list", "api/course", "api/ffbpresets", "api/ing", "api/macros", "api/macros/cfg",
    "api/overlay", "api/overlays", "api/radio", "api/rigs", "api/voices", "api/voices/cfg", "api/photos", "api/videos", "api/launchers", "api/idle/all", "api/stages", "api/pacenotes",
    "api/pacenotes/wx", "api/training", "api/coach", "api/trackshapes", "api/joy", "api/devices"];
  /* dashs SimHub copies sur le telephone (IndexedDB "shb:<id>" = { "dash.json", "rsim.json", fichiers en data: }) pour le hors-ligne.
     Le PC donne une empreinte par dash (api/simhub/sigs) : seuls les dashs nouveaux ou modifies sont recopies. */
  window.RSIMAPI.shCache = async (pc, onProg) => {
    pc = pc != null ? pc : base;
    let sigs = null; try { const r = await rawFetch(pc + "api/simhub/sigs", { cache: "no-store" }); if (r.ok) sigs = await r.json(); } catch (e) {}
    if (!sigs) return 0;
    const have = (await KV.get("shb:sigs")) || {}, ids = Object.keys(sigs), todo = ids.filter(id => have[id] !== sigs[id]);
    const data = u => rawFetch(u, { cache: "no-store" }).then(r => r.ok ? r.blob() : null).then(b => !b ? null : new Promise(ok => {
      const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.onerror = () => ok(null); fr.readAsDataURL(b); })).catch(() => null);
    let n = 0;
    for (const id of todo) {
      onProg && onProg(n, todo.length);
      try {
        const b0 = pc + "simhub/" + encodeURIComponent(id) + "/", ds = await (await rawFetch(b0 + "dash.json", { cache: "no-store" })).json(), F = { "dash.json": ds };
        try { const r = await rawFetch(b0 + "rsim.json", { cache: "no-store" }); if (r.ok) F["rsim.json"] = await r.json(); } catch (e) {}
        const files = [...new Set(Object.values(ds.images || {}).concat(Object.values(ds.fonts || {})))];
        for (let i = 0; i < files.length; i += 6) await Promise.all(files.slice(i, i + 6).map(async f => { const d = await data(b0 + f); if (d) F[f] = d; }));
        if (await KV.set("shb:" + id, F)) { have[id] = sigs[id]; n++; }
      } catch (e) {}
    }
    Object.keys(have).forEach(id => { if (!(id in sigs)) { delete have[id]; KV.set("shb:" + id, null); } });   /* dash supprime sur le PC */
    await KV.set("shb:sigs", have);
    onProg && onProg(todo.length, todo.length);
    return n;
  };
  /* logos / images du PC (web/img/logos, web/img/sd) copies sur le telephone : IndexedDB "img:<chemin>" (fichier), "img:sigs" (empreintes) */
  window.RSIMAPI.imgCache = async (pc, onProg) => {
    pc = pc != null ? pc : base;
    let sigs = null; try { const r = await rawFetch(pc + "api/imgs/sigs", { cache: "no-store" }); if (r.ok) sigs = await r.json(); } catch (e) {}
    if (!sigs) return 0;
    const have = (await KV.get("img:sigs")) || {}, todo = Object.keys(sigs).filter(k => have[k] !== sigs[k]);
    let n = 0, i = 0;
    const one = async k => { try { const r = await rawFetch(pc + "img/" + k.split("/").map(encodeURIComponent).join("/"), { cache: "no-store" });
      if (r.ok && await KV.set("img:" + k, await r.blob())) { have[k] = sigs[k]; n++; } } catch (e) {} onProg && onProg(++i, todo.length); };
    for (let j = 0; j < todo.length; j += 8) { await Promise.all(todo.slice(j, j + 8).map(one)); if (j % 80 === 0) await KV.set("img:sigs", have); }
    Object.keys(have).forEach(k => { if (!(k in sigs)) { delete have[k]; KV.set("img:" + k, null); } });
    await KV.set("img:sigs", have); onProg && onProg(todo.length, todo.length);
    return n;
  };
  window.RSIMAPI.pending = async () => ((await KV.get("outbox")) || []).length;
  window.RSIMAPI.flush = async pc => {                    /* envoie au PC les modifications faites hors-ligne */
    const ob = (await KV.get("outbox")) || []; let n = 0;
    for (const it of ob) {
      try { const r = await rawFetch(pc + it.url, { method: "POST", body: it.body, headers: { "Content-Type": "application/json" } }); if (r.status >= 500) break; n++; }
      catch (e) { break; }
    }
    if (n) { await KV.set("outbox", ob.slice(n));
      try { const st = JSON.parse(localStorage.getItem("rsimOffState") || "{}"); if (n === ob.length) { delete st.dashes; localStorage.setItem("rsimOffState", JSON.stringify(st)); } } catch (e) {} }
    return n;
  };
  window.RSIMAPI.sync = async (pc, extra = true) => {       /* tout le PC -> telephone (apres avoir envoye les modifs du telephone) */
    pc = pc != null ? pc : base;
    if (offline && !pc) throw new Error("PC non connecté");
    const sent = await window.RSIMAPI.flush(pc);
    const pk = await (await rawFetch(pc + "api/offline/pack", { cache: "no-store" })).json();
    if (extra) await Promise.all(EXTRA.map(k => rawFetch(pc + k, { cache: "no-store" }).then(r => r.ok ? r.json() : null).then(j => { if (j != null && !(k in pk)) pk[k] = j; }).catch(() => {})));
    pk._syncAt = Date.now();
    await KV.set("pack", pk);
    try { if (!((await KV.get("outbox")) || []).length) { const st = JSON.parse(localStorage.getItem("rsimOffState") || "{}"); delete st.live;   /* pages par jeu : on repart de celles du PC */
      localStorage.setItem("rsimOffState", JSON.stringify(st)); } } catch (e) {}
    localStorage.setItem("rsimSyncAt", String(Date.now()));
    pk._sent = sent;
    return pk;
  };
  /* petit message en bas de l'ecran */
  const note = (m, ms = 3500) => addEventListener("DOMContentLoaded", () => { const b = document.createElement("div");
    b.style.cssText = "position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:9999;font:700 13px system-ui,sans-serif;padding:8px 14px;border-radius:10px;background:#111;color:#fff;border:1px solid #E10600;box-shadow:0 4px 18px rgba(0,0,0,.5)";
    b.textContent = m; document.body.appendChild(b); setTimeout(() => b.remove(), ms); }, { once: true });
  window.RSIMAPI.note = note;
  /* ---- modules MODE RALLY / MODE GT3 : ?mode=rally|gt3 (ou memorise), "" = menu principal */
  const qm = new URLSearchParams(location.search).get("mode");
  const isMain = /(^|\/)(index\.html)?$/.test(location.pathname);      /* menu principal = hors module */
  if (isMain) { try { localStorage.setItem("rsimMode", ""); } catch (e) {} }
  else if (qm === "rally" || qm === "gt3" || qm === "") { try { localStorage.setItem("rsimMode", qm); } catch (e) {} }
  let mode = "";                                                          /* RSIM Dash : plus de modules Rally / GT3 -> tous les dashs, partout */
  try { localStorage.removeItem("rsimMode"); } catch (e) {}
  const RALLY = /rally|rallye|dirt|wrc|rbr|richard.?burns/i;
  Object.assign(window.RSIMAPI, {
    mode,
    modeOfGame: g => !g ? "" : RALLY.test(g) ? "rally" : "gt3",
    inMode: p => !mode || !p || !p.mode || p.mode === "both" || p.mode === mode,
    setMode(m) { try { localStorage.setItem("rsimMode", m || ""); } catch (e) {} },
  });
  if (mode) {
    document.documentElement.dataset.mode = mode;
    /* dans un module, les boutons "Menu" ramenent a l'accueil du module */
    addEventListener("DOMContentLoaded", () => document.querySelectorAll('a[href^="index.html"]').forEach(a => {
      if (!a.hasAttribute("data-main")) a.setAttribute("href", "mode.html?m=" + mode); }));
  }
  /* style F : barre du haut RSIM + sous-menu du module sur les pages interieures (les dashs ne changent pas) */
  const PG = (location.pathname.match(/([a-z]+)\.html/) || [])[1] || "";
  /* d289 : les pages de l'ancienne interface ne s'affichent plus jamais : on part sur la nouvelle */
  if (/^(hub|dash_home|custom|cars|buttonbox|notes|buttons)$/.test(PG) && !(PG === "buttons" && window.top !== window)) {
    const touch = !!window.RSIMNative || matchMedia("(pointer:coarse)").matches; location.replace(touch ? "live.html" : "pc.html"); return; }
  if (/^(analyse|buttons|ffb|hub|montage|pacenotes|photos|settings|telemetry|videos|voix)$/.test(PG)) {
    document.write('<link rel="stylesheet" href="rsim-ui.css"><link rel="stylesheet" href="skin-f.css"><link rel="stylesheet" href="theme.css"><link rel="stylesheet" href="rsc.css">');   /* rsc.css tout a la fin : DA RSC (polices du logo, damiers) */   // theme.css en dernier : style de l'accueil partout
    addEventListener("DOMContentLoaded", () => {
      const md = (PG === "pacenotes" || PG === "analyse") ? "rally" : PG === "telemetry" ? "gt3" : PG === "voix" ? (mode || "rally") : "";
      const acc = "#E10600";                                                          // noir / blanc / rouge partout
      const back = document.querySelector('header > a[href^="index.html"], header > a[href^="mode.html"], header > a.homeb');      /* un seul bouton : retour */
      if (back && !md && PG !== "hub") back.setAttribute("href", "index.html?home");                               /* pages generales : retour a l'accueil */
      if (back) { back.textContent = "‹ Retour"; back.classList.add("ui-back"); }
      if (PG === "ffb" && back) { const a = document.createElement("a"); a.href = "buttons.html"; a.textContent = "Boutons du volant ›"; a.className = "ui-back";
        a.style.cssText = "margin-left:auto"; back.parentNode.appendChild(a); }
      if (PG === "buttons" && back) back.setAttribute("href", "index.html?home");
      const IMG = { pacenotes: "notes", voix: md === "gt3" ? "ingenieur" : "voix", analyse: "temps", telemetry: "telemetrie", settings: "reglages", hub: "dashs",
        ffb: "ffb", buttons: "ffb", videos: "galerie", photos: "galerie", montage: "galerie" }[PG], hd = document.querySelector("header");
      if (false && IMG && hd) { hd.style.setProperty("background", `linear-gradient(90deg, rgba(23,25,29,.96) 0%, rgba(23,25,29,.75) 45%, rgba(23,25,29,.35) 100%), url(img/${IMG}.jpg) 70% 40% / cover`, "important");
        hd.style.setProperty("min-height", "96px"); hd.style.setProperty("align-items", "flex-end"); }
    });
  }
  /* appli telephone : le « retour / menu » des pages ramene au dash (la page d'accueil du telephone = le dash, facon SIM Dashboard) */
  if (window.RSIMNative && !/^(index|dash_home|live|remote|editor)$/.test(PG)) addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll('a[href^="index.html"], a[href^="mode.html"]').forEach(a => {
      if (/[?&](offline|online)\b/.test(a.getAttribute("href"))) return;
      a.setAttribute("href", "live.html"); if (/menu|retour|⌂/i.test(a.textContent)) a.textContent = "‹ Dash"; });
  });
  { const n = +sessionStorage.getItem("rsimSent") || +((location.search.match(/[?&]synced=(\d+)/) || [])[1] || 0); if (n) { sessionStorage.removeItem("rsimSent"); note("✓ PC relié : " + n + " modification(s) du téléphone envoyée(s) et tout est synchronisé"); } }
  if (offline) { document.write('<script src="offline.js"><\/script>'); return; }
  if (!base) return;
  const rewrite = u => (typeof u === "string" && /^(api\/|cars\.json|simhub\/)/.test(u)) ? base + u : u;
  const of = window.fetch.bind(window);
  window.fetch = (u, o) => of(rewrite(u), o);
  const OE = window.EventSource;
  window.EventSource = function (u, c) { return new OE(rewrite(u), c); };
  window.EventSource.prototype = OE.prototype;
})();

/* Partager / garder un fichier cree dans l'appli (photo, video montee) : TikTok, galerie, WhatsApp...
   APK : ecrit le fichier dans le cache de l'appli puis ouvre le menu de partage Android.
   Navigateur : partage natif si possible, sinon telechargement. */
window.RSIMAPI = window.RSIMAPI || {};
RSIMAPI.shareFile = async function (blob, name, title) {
  const P = window.Capacitor && window.Capacitor.Plugins;
  if (P && P.Filesystem && P.Share) {
    try {
      const b64 = b => new Promise((ok, ko) => { const r = new FileReader(); r.onload = () => ok(String(r.result).split(",")[1] || ""); r.onerror = ko; r.readAsDataURL(b); });
      const CH = 3 * 1024 * 1024;                     /* par morceaux : pas de chaine geante en memoire */
      for (let i = 0; i < blob.size; i += CH) {
        const part = await b64(blob.slice(i, i + CH));
        if (i === 0) await P.Filesystem.writeFile({ path: name, data: part, directory: "CACHE" });
        else await P.Filesystem.appendFile({ path: name, data: part, directory: "CACHE" });
      }
      const { uri } = await P.Filesystem.getUri({ path: name, directory: "CACHE" });
      await P.Share.share({ title: title || name, files: [uri], dialogTitle: "Partager (TikTok, galerie…)" });
      return "share";
    } catch (e) { if (/cancel/i.test(String(e && e.message))) return "cancel"; console.warn("partage :", e); }
  }
  try {
    const f = new File([blob], name, { type: blob.type });
    if (navigator.canShare && navigator.canShare({ files: [f] })) { await navigator.share({ files: [f], title: title || name }); return "share"; }
  } catch (e) { if (e && e.name === "AbortError") return "cancel"; }
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 4000);
  return "download";
};
/* site en https (GitHub Pages) : garde l'appli dans le telephone -> s'ouvre meme sans internet (iPhone sans PC) */
try { if (location.protocol === "https:" && /github\.io$/.test(location.hostname) && navigator.serviceWorker) navigator.serviceWorker.register("sw.js").catch(() => {}); } catch (e) { }
/* taille de l'interface choisie dans le dash (⋮ › Mise a l'echelle) : appliquee aux autres pages (pas au dash ni a l'editeur, qui ont leur toile) */
try { const u = +localStorage.getItem("rsimUiScale"); if (u && Math.abs(u - 1) > 0.02 && !/(live|editor|device|capbar)\.html/.test(location.pathname))
  document.documentElement.style.zoom = u; } catch (e) { }
/* retour haptique : Android = navigator.vibrate ; iPhone (Safari / ecran d'accueil, iOS 18+) = petit interrupteur qui fait vibrer.
   iPhone : la vibration n'est permise qu'au moment ou le doigt se leve (touchend), pas a l'appui -> on la met en attente jusque-la. */
try { if (!navigator.vibrate && /iP(hone|od|ad)|Macintosh/.test(navigator.userAgent) && "ontouchend" in document) {
  let pend = 0, lastT = 0;
  const tick = () => { try { const i = document.createElement("input"), lb = document.createElement("label"), id = "rsimHap" + Date.now();
      i.type = "checkbox"; i.setAttribute("switch", ""); i.id = id; lb.htmlFor = id; lb.textContent = "."; i.style.cssText = lb.style.cssText = "position:fixed;left:0;bottom:0;opacity:.01;width:1px;height:1px;pointer-events:none";
      document.body.append(i, lb); lb.click(); setTimeout(() => { i.remove(); lb.remove(); }, 50); } catch (e) { } };
  const fire = () => { if (pend && performance.now() - lastT < 1500) { const n = pend; pend = 0; tick(); if (n > 1) setTimeout(tick, 90); } };
  ["touchend", "pointerup", "click"].forEach(ev => document.addEventListener(ev, fire, { capture: true, passive: true }));
  navigator.vibrate = p => { pend = Array.isArray(p) && p.length > 2 ? 2 : 1; lastT = performance.now(); return true; };
  window.rsimHapTest = () => { pend = 1; lastT = performance.now(); };
} } catch (e) { }
