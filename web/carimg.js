/* RSIM - photo automatique d'une voiture, quel que soit le jeu : on cherche la meme voiture (ou la plus proche
   de la meme marque et de la meme categorie : une GT3 reste une GT3) dans le catalogue officiel RaceRoom,
   et on affiche sa photo depuis la boutique RaceRoom (en ligne). Rien n'est copie dans l'appli. */
(function () {
  "use strict";
  const norm = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase()
    .replace(/^(ks_|acr_|rss_)/, "").replace(/[^a-z0-9]+/g, " ").trim();
  const CLS = ["gt3", "gt4", "gt2", "gte", "lmp", "lmh", "dtm", "tcr", "gtr", "cup", "touring", "formula", "f3", "f4", "wrc", "rally"];
  let cat = null, load = null;
  function get() {
    if (cat) return Promise.resolve(cat);
    if (!load) load = fetch("catalogue_r3e.json").then(r => r.json()).then(j => {
      cat = j.cars.map(c => ({ c, t: new Set(norm(c.n + " " + c.c).split(" ")), b: norm(c.b), cls: norm(c.c) }));
      return cat;
    }).catch(() => (cat = []));
    return load;
  }
  function best(name) {
    const q = norm(name), qt = q.split(" ").filter(Boolean);
    if (!qt.length || !cat) return null;
    const qcls = CLS.filter(k => q.includes(k));
    const rally = /\b(rally\d?|wrc|r5|kit car|gr b|group b|s4|stratos|037|quattro|maxi)\b/.test(q);
    let top = null, ts = 0;
    for (const x of cat) {
      if (!x.b || !(" " + q + " ").includes(" " + x.b.split(" ")[0] + " ")) continue;     // meme marque obligatoire
      if (rally && !/rally|wrc/.test(x.cls)) continue;                                    // une voiture de rallye reste une voiture de rallye
      let s = 2;
      qt.forEach(w => { if (x.t.has(w)) s += /\d/.test(w) ? 3 : 1; });                   // modele (chiffres = fort)
      qcls.forEach(k => { if (x.cls.includes(k) || x.t.has(k)) s += 2; });                // meme categorie
      if (s > ts) { ts = s; top = x.c; }
    }
    return top;
  }
  const url = (l, size) => "https://game.raceroomracing.com/store/image_redirect?id=" + l + "&size=" + (size || "small");
  window.RSIMCarImg = {
    find: name => get().then(() => best(name)),
    url,
    /* <img onerror="RSIMCarImg.fallback(this, 'Porsche 911 GT3 R')"> : photo perso absente -> photo RaceRoom approchante */
    fallback(img, name, size) {
      if (img.dataset.r3e) { img.remove(); return; }
      img.dataset.r3e = "1";
      get().then(() => { const c = best(name); if (c && c.l) img.src = url(c.l, size); else img.remove(); });
    }
  };
})();
