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
/* orientation libre partout sauf dans le dash et la telecommande (qui verrouillent eux-memes) :
   un verrou laisse par le dash (APK / appli installee) ne doit pas bloquer le reste de l'appli en paysage */
if (!/(live|remote)\.html/.test(location.pathname)) addEventListener("load", () => {
  try { if (window.RSIMNative && RSIMNative.orient) RSIMNative.orient("off"); } catch (e) {}
  try { const P = window.Capacitor && window.Capacitor.Plugins; if (P && P.ScreenOrientation) P.ScreenOrientation.unlock(); } catch (e) {}
  try { if (screen.orientation && screen.orientation.unlock) screen.orientation.unlock(); } catch (e) {}
});
(function () {
  /* vibration : passe par l'appli Android (plus fiable que navigator.vibrate dans l'APK) */
  if (window.RSIMNative && window.RSIMNative.vibrate) {
    try { navigator.vibrate = p => { try { const ms = Array.isArray(p) ? p[0] : p; if (ms > 0) window.RSIMNative.vibrate(Math.round(ms)); } catch (e) {} return true; }; } catch (e) {}
  }
  const saved = (localStorage.getItem("rsimPC") || "").trim();
  const norm = u => u ? (/^https?:\/\//i.test(u) ? u : "http://" + u).replace(/\/?$/, "/") : "";
  const servedByAgent = location.protocol === "http:" && location.port !== "";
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
    setPC(u) { localStorage.setItem("rsimPC", norm(u)); },
    /* Recherche automatique du PC sur le Wi-Fi : teste les adresses courantes des box (port 8888). */
    async scan(onProgress, port = 8888) {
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
  if (!servedByAgent && base) {
    const goPC = () => { if (isApp && !/[?&]local\b/.test(location.search)) location.replace(base + location.pathname.replace(/^\//, "") + location.search);
      else if (offline) { sessionStorage.removeItem("rsimOff"); location.reload(); } };
    if (!offline) window.RSIMAPI.ping(base, 1500).then(j => { if (j) goPC(); else if (!/live\.html/.test(location.pathname)) {
      sessionStorage.setItem("rsimOff", "1"); location.reload(); } });          /* PC eteint -> hors-ligne pour la session */
    else setInterval(() => window.RSIMAPI.ping(base, 1500).then(j => { if (j) goPC(); }), 15000);   /* PC revenu -> on rebascule */
  }
  /* synchro pour le hors-ligne : tout ce que le PC sait (dashs, box, reglages, tours) garde sur le telephone */
  window.RSIMAPI.sync = async () => {
    if (offline) throw new Error("PC non connecté");
    const pk = await (await fetch("api/offline/pack", { cache: "no-store" })).json();
    await new Promise((res, rej) => { const r = indexedDB.open("rsim", 1); r.onupgradeneeded = () => r.result.createObjectStore("kv");
      r.onerror = () => rej(r.error); r.onsuccess = () => { const tx = r.result.transaction("kv", "readwrite"); tx.objectStore("kv").put(pk, "pack");
        tx.oncomplete = res; tx.onerror = () => rej(tx.error); }; });
    localStorage.setItem("rsimSyncAt", String(Date.now()));
    return pk;
  };
  /* ---- modules MODE RALLY / MODE GT3 : ?mode=rally|gt3 (ou memorise), "" = menu principal */
  const qm = new URLSearchParams(location.search).get("mode");
  const isMain = /(^|\/)(index\.html)?$/.test(location.pathname);      /* menu principal = hors module */
  if (isMain) { try { localStorage.setItem("rsimMode", ""); } catch (e) {} }
  else if (qm === "rally" || qm === "gt3" || qm === "") { try { localStorage.setItem("rsimMode", qm); } catch (e) {} }
  let mode = ""; try { mode = localStorage.getItem("rsimMode") || ""; } catch (e) {}
  if (mode !== "rally" && mode !== "gt3") mode = "";
  if (/overlay\.html/.test(location.pathname)) mode = "rally";            /* ecran des notes = toujours Mode Rally */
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
  if (/^(analyse|buttons|ffb|hub|montage|pacenotes|photos|settings|telemetry|videos|voix)$/.test(PG)) {
    document.write('<link rel="stylesheet" href="rsim-ui.css"><link rel="stylesheet" href="skin-f.css">');
    addEventListener("DOMContentLoaded", () => {
      const md = (PG === "pacenotes" || PG === "analyse") ? "rally" : PG === "telemetry" ? "gt3" : PG === "voix" ? (mode || "rally") : "";
      const on = md ? (md === "rally" ? "RALLY" : "GT3") : { hub: "DASHS", videos: "GALERIE", photos: "GALERIE", montage: "GALERIE", settings: "RÉGLAGES" }[PG] || "";
      const acc = md === "gt3" ? "#8b3dff" : md === "rally" ? "#1f6bff" : "#e10600";
      const nav = document.createElement("nav"); nav.className = "ui-top"; nav.style.setProperty("--ui-acc", acc);
      nav.innerHTML = '<span class="ui-logo">RSIM</span>' + [["ACCUEIL", "index.html?home"], ["RALLY", "mode.html?m=rally"], ["GT3", "mode.html?m=gt3"], ["DASHS", "hub.html"],
        ["TÉLÉCOMMANDE", "remote.html"], ["GALERIE", "videos.html"], ["RÉGLAGES", "settings.html"]].map(([t, h]) => `<a class="t${t === on ? " on" : ""}" data-main href="${h}">${t}</a>`).join("");
      const sub = md ? (md === "rally" ? [["SPÉCIALE", "mode.html?m=rally", "mode"], ["NOTES", "pacenotes.html", "pacenotes"], ["VOIX", "voix.html", "voix"], ["TEMPS", "analyse.html", "analyse"],
          ["DASH", "live.html", "live"], ["BOX", "buttonbox.html", "buttonbox"], ["OVERLAY", "pacenotes.html#overlay", "-"]]
        : [["SESSION", "mode.html?m=gt3", "mode"], ["INGÉNIEUR", "voix.html", "voix"], ["TÉLÉMÉTRIE", "telemetry.html", "telemetry"], ["DASH", "live.html", "live"], ["BOX", "buttonbox.html", "buttonbox"]]) : null;
      const b = document.body; b.insertBefore(nav, b.firstChild);
      const IMG = { pacenotes: "notes", voix: md === "gt3" ? "ingenieur" : "voix", analyse: "temps", telemetry: "telemetrie", settings: "reglages", hub: "dashs",
        ffb: "volant", buttons: "volant", videos: "galerie", photos: "galerie", montage: "galerie" }[PG], hd = document.querySelector("header");
      if (IMG && hd) { hd.style.setProperty("background", `linear-gradient(90deg, rgba(23,25,29,.96) 0%, rgba(23,25,29,.75) 45%, rgba(23,25,29,.35) 100%), url(img/${IMG}.jpg) 70% 40% / cover`, "important");
        hd.style.setProperty("min-height", "96px"); hd.style.setProperty("align-items", "flex-end"); }
      if (sub) { const s2 = document.createElement("nav"); s2.className = "ui-sub2";
        s2.innerHTML = sub.map(([t, h, p]) => `<a data-main class="${p === PG && !(PG === "pacenotes" && location.hash === "#overlay") ? "on" : ""}" href="${h}">${t}</a>`).join(""); nav.after(s2); }
    });
  }
  if (offline) { document.write('<script src="offline.js"><\/script>'); return; }
  if (!base) return;
  const rewrite = u => (typeof u === "string" && /^(api\/|cars\.json)/.test(u)) ? base + u : u;
  const of = window.fetch.bind(window);
  window.fetch = (u, o) => of(rewrite(u), o);
  const OE = window.EventSource;
  window.EventSource = function (u, c) { return new OE(rewrite(u), c); };
  window.EventSource.prototype = OE.prototype;
})();
