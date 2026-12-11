/* RSIM - hors connexion pour le site GitHub Pages (iPhone sans PC ni internet).
   1re visite : copie toute l'appli (liste sw-files.json) ; ensuite : s'ouvre depuis le telephone et se met a jour en fond quand internet revient. */
const CACHE = "rsim-app";
self.addEventListener("install", e => { self.skipWaiting();
  e.waitUntil(caches.open(CACHE).then(async c => { let L = [];
    try { L = await (await fetch("sw-files.json", { cache: "no-store" })).json(); } catch (x) { }
    for (let i = 0; i < L.length; i += 8) await Promise.all(L.slice(i, i + 8).map(f => c.add(new Request(f, { cache: "reload" })).catch(() => {}))); })); });
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const r = e.request; if (r.method !== "GET" || new URL(r.url).origin !== location.origin) return;
  e.respondWith(caches.open(CACHE).then(async c => {
    const hit = await c.match(r, { ignoreSearch: true });
    const net = fetch(r).then(res => { if (res && res.ok) c.put(r, res.clone()); return res; }).catch(() => null);
    return hit || (await net) || new Response("Hors connexion", { status: 503 }); }));
});
