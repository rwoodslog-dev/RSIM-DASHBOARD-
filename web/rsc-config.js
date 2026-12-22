/* RSC Dashboard : adresse du service des dashs en ligne (Supabase).
   Remplir avec Supabase > Project Settings > API : « Project URL » et la clé « anon public » (cette clé est faite pour être publique). */
window.RSC_ONLINE = {
  url: "https://pyhdqyetmnnafmhyreyn.supabase.co",
  key: "sb_publishable_OPxDtL_3LAUw51pw1CHTwg_inzEtb55",   // clé publique (publishable / anon) : faite pour être dans le site
  site: "https://rwoodslog-dev.github.io/RSC-Dashboard/"
};

/* d289 : la connexion au compte ne doit plus se perdre.
   - Telephone (appli) : la session est aussi gardee dans l'appli (commune a toutes les pages, meme si l'adresse du PC change).
   - PC : la session est aussi gardee sur ce PC (fichier local), pour survivre a un changement de fenetre ou de port.
   - Un seul onglet rafraichit la session a la fois (verrou) : deux rafraichissements en meme temps deconnectaient le compte. */
(function () {
  const N = window.RSIMNative, LOCAL_PC = /^(localhost|127\.0\.0\.1)$/.test(location.hostname) && location.port !== "";
  const nat = { get: k => { try { return N && N.getPref ? N.getPref("sb:" + k) || null : null; } catch (e) { return null; } },
    set: (k, v) => { try { if (N && N.setPref) N.setPref("sb:" + k, v || ""); } catch (e) {} } };
  const pc = { get: async k => { try { const r = await fetch("api/acc_store?k=" + encodeURIComponent(k), { cache: "no-store" }); const j = await r.json(); return j && j.v || null; } catch (e) { return null; } },
    set: (k, v) => { try { fetch("api/acc_store", { method: "POST", body: JSON.stringify({ k, v: v || "" }) }).catch(() => {}); } catch (e) {} } };
  window.RSC_STORAGE = {
    async getItem(k) { let v = null; try { v = localStorage.getItem(k); } catch (e) {}
      if (!v && N) { v = nat.get(k); if (v) try { localStorage.setItem(k, v); } catch (e) {} }
      if (!v && LOCAL_PC) { v = await pc.get(k); if (v) try { localStorage.setItem(k, v); } catch (e) {} }
      return v; },
    async setItem(k, v) { try { localStorage.setItem(k, v); } catch (e) {} if (N) nat.set(k, v); if (LOCAL_PC) pc.set(k, v); },
    async removeItem(k) { try { localStorage.removeItem(k); } catch (e) {} if (N) nat.set(k, ""); if (LOCAL_PC) pc.set(k, ""); } };
  /* options communes a toutes les pages : stockage durable + verrou entre onglets pour le rafraichissement */
  window.RSC_AUTH = extra => Object.assign({ persistSession: true, autoRefreshToken: true, storage: window.RSC_STORAGE,
    lock: (navigator.locks ? (name, t, fn) => navigator.locks.request(name, fn) : undefined) }, extra || {});
})();
