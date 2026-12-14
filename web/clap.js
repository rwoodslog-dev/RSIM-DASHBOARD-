/* RSIM - bips de synchro (« clap ») : au debut et a la fin d'un enregistrement ⏺, l'ecran du dash fait 3 bips aigus
   + un flash blanc, a l'heure exacte demandee par le PC (horloge recalee sur le flux). Le telephone qui filme le setup
   les entend : le montage cale sa video dessus a l'image pres. */
(function () {
  if (/[?&]embed=1/.test(location.search)) return;            // page incrustee dans le dash : c'est le dash qui bipe
  let off = null, last = -1, ctx = null;
  const unlock = () => { try { ctx = ctx || new (window.AudioContext || window.webkitAudioContext)(); if (ctx.state !== "running") ctx.resume(); } catch (e) {} };
  ["pointerdown", "touchstart", "keydown"].forEach(ev => addEventListener(ev, unlock, { passive: true }));
  function flash() {
    let d = document.getElementById("rsimClap");
    if (!d) { d = document.createElement("div"); d.id = "rsimClap";
      d.style.cssText = "position:fixed;inset:0;background:#fff;z-index:99999;pointer-events:none;opacity:0;transition:none"; document.body.appendChild(d); }
    d.style.transition = "none"; d.style.opacity = "1";
    setTimeout(() => { d.style.transition = "opacity .25s"; d.style.opacity = "0"; }, 380);
  }
  function play(delay) {
    unlock();
    if (ctx) {
      const t0 = ctx.currentTime + delay;
      for (let i = 0; i < 3; i++) {                          // 3 bips de 80 ms a 3 kHz, toutes les 160 ms
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.type = "sine"; o.frequency.value = 3000; o.connect(g); g.connect(ctx.destination);
        const a = t0 + i * 0.16;
        g.gain.setValueAtTime(0, a); g.gain.linearRampToValueAtTime(0.95, a + 0.004);
        g.gain.setValueAtTime(0.95, a + 0.076); g.gain.linearRampToValueAtTime(0, a + 0.08);
        o.start(a); o.stop(a + 0.09);
      }
    }
    setTimeout(flash, delay * 1000);
  }
  window.RSIMClap = function (f) {
    const r = f && f.rec; if (!r || !r.srvT) return;
    const loc = Date.now() / 1000, o = loc - r.srvT;        // ecart d'horloge + delai reseau : on garde le plus petit (le plus juste)
    off = off === null ? o : Math.min(off + 0.001, o);
    if (last < 0) { last = r.clap || 0; return; }            // bip deja passe a l'ouverture de la page : ignore
    if (r.clap && r.clap !== last) { last = r.clap; const when = r.clap + off - loc; if (when > -0.2) play(Math.max(0, when)); }
  };
})();
