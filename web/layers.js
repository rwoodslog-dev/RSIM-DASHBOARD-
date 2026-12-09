/* RSIM - calques (photo + video) : textes, images, stickers / logos, dashs et elements de telemetrie RSIM.
   Coordonnees normalisees (0..1 de l'image de sortie) -> meme rendu a toutes les tailles.
   Utilisation : const L = RSIMLayers({ onChange, video: true });  L.draw(ctx, W, H, frame, t, edit, time);  L.panel(el) */
"use strict";
window.RSIMLayers = function (opts) {
  opts = opts || {};
  const L = { list: [], sel: null }, IMC = {};
  const ch = () => { opts.onChange && opts.onChange(); L.renderPanel && L.renderPanel(); };
  const uid = () => "l" + Math.random().toString(36).slice(2, 9);
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  function im(src) {
    if (!src) return null;
    if (!IMC[src]) { const i = new Image(); i.crossOrigin = "anonymous"; i.onload = () => opts.onChange && opts.onChange(); i.src = src; IMC[src] = i; }
    return IMC[src].complete && IMC[src].naturalWidth ? IMC[src] : null;
  }
  /* ajout */
  L.addText = (text) => { const l = { id: uid(), kind: "text", text: text || "MON TEXTE", font: "Rajdhani", size: 0.07, color: "#ffffff", bg: "#E10600", box: true, italic: true,
    x: 0.06, y: 0.78, w: 0.3, h: 0.08, rot: 0, op: 1, t0: opts.time ? opts.time() : 0, t1: null }; L.list.push(l); L.sel = l.id; ch(); return l; };
  L.addImage = (src, iw, ih) => { const ar = (iw && ih) ? iw / ih : 1, w = 0.22; const l = { id: uid(), kind: "image", src, ar, x: 0.39, y: 0.35, w, h: w / ar * (opts.aspect ? opts.aspect() : 16 / 9),
    rot: 0, op: 1, t0: opts.time ? opts.time() : 0, t1: null }; L.list.push(l); L.sel = l.id; ch(); return l; };
  L.addWidget = (type, props, name) => {
    const D = (window.RSIMC && RSIMC.DEFAULTS && RSIMC.DEFAULTS[type]) || {}, p = Object.assign({}, D, props || {});
    if (type === "image" && p.src) return L.addImage(p.src, p.w, p.h);
    const dw = p.w || 300, dh = p.h || 150, A = opts.aspect ? opts.aspect() : 16 / 9, w = Math.min(0.5, dw / 1920 * 1.2);
    const l = { id: uid(), kind: "widget", type, props: p, name: name || type, dw, dh, x: 0.05, y: 0.05, w, h: w * (dh / dw) * A, rot: 0, op: 1, t0: opts.time ? opts.time() : 0, t1: null };
    if (type === "dashref" && p.dash && RSIMC.loadDash) RSIMC.loadDash(p.dash).then(Dd => { if (Dd) { l.dw = Dd.w || 1000; l.dh = Dd.h || 450; l.props.w = l.dw; l.props.h = l.dh; l.h = l.w * (l.dh / l.dw) * (opts.aspect ? opts.aspect() : 16 / 9); ch(); } });
    L.list.push(l); L.sel = l.id; ch(); return l;
  };
  const cur = () => L.list.find(l => l.id === L.sel);
  const active = (l, time) => time == null || ((l.t0 || 0) <= time && (l.t1 == null || time <= l.t1));
  /* rendu */
  L.draw = (c, W, H, d, t, edit, time) => {
    for (const l of L.list) {
      if (!active(l, time)) continue;
      const x = l.x * W, y = l.y * H, w = l.w * W, h = l.h * H;
      c.save(); c.globalAlpha = l.op ?? 1;
      if (l.rot) { c.translate(x + w / 2, y + h / 2); c.rotate(l.rot * Math.PI / 180); c.translate(-(x + w / 2), -(y + h / 2)); }
      if (l.kind === "text") {
        const fs = l.size * H; c.font = `${l.italic ? "italic " : ""}900 ${fs}px '${l.font}', Rajdhani, sans-serif`;
        const lines = String(l.text || "").split("\n"), tw = Math.max(...lines.map(s => c.measureText(s).width), 1), lh = fs * 1.12, th = lh * lines.length;
        l.w = (tw + fs * 0.8) / W; l.h = (th + fs * 0.3) / H;
        if (l.box && l.bg) { c.fillStyle = l.bg; const sk = l.italic ? fs * 0.25 : 0; c.beginPath(); c.moveTo(x + sk, y); c.lineTo(x + l.w * W, y); c.lineTo(x + l.w * W - sk, y + l.h * H); c.lineTo(x, y + l.h * H); c.closePath(); c.fill(); }
        c.fillStyle = l.color || "#fff"; c.textBaseline = "alphabetic";
        if (l.stroke) { c.lineWidth = fs * 0.08; c.strokeStyle = l.stroke; }
        lines.forEach((s, i) => { const yy = y + fs * 0.15 + lh * (i + 0.82); if (l.stroke) c.strokeText(s, x + fs * 0.4, yy); c.fillText(s, x + fs * 0.4, yy); });
      } else if (l.kind === "image") {
        const i = im(l.src); if (i) c.drawImage(i, x, y, w, h);
      } else if (l.kind === "widget" && window.RSIMC) {
        c.translate(x, y); c.scale(w / l.dw, h / l.dh);
        try { RSIMC.drawWidget(c, Object.assign({}, l.props, { type: l.type, x: 0, y: 0, w: l.dw, h: l.dh, rot: 0 }), d || {}, t || 0); } catch (e) {}
      }
      c.restore();
      if (edit && l.id === L.sel) {
        c.save(); c.strokeStyle = "#E10600"; c.lineWidth = Math.max(2, W / 700); c.setLineDash([10, 6]); c.strokeRect(x, y, l.w * W, l.h * H); c.setLineDash([]);
        const hs = Math.max(14, W / 90); c.fillStyle = "#E10600"; c.fillRect(x + l.w * W - hs / 2, y + l.h * H - hs / 2, hs, hs); c.restore();
      }
    }
  };
  /* souris : renvoie true si un calque est attrape (sinon l'appelant peut faire autre chose, ex : cadrer) */
  let drag = null;
  L.down = (nx, ny, W, H, time) => {
    const s = cur(), hs = Math.max(14, W / 90) / W, hv = Math.max(14, W / 90) / H;
    if (s && active(s, time) && Math.abs(nx - (s.x + s.w)) < hs && Math.abs(ny - (s.y + s.h)) < hv) { drag = { m: "size", l: s, x: nx, y: ny, w: s.w, h: s.h, sz: s.size }; return true; }
    for (let i = L.list.length - 1; i >= 0; i--) { const l = L.list[i];
      if (active(l, time) && nx >= l.x && nx <= l.x + l.w && ny >= l.y && ny <= l.y + l.h) { L.sel = l.id; drag = { m: "move", l, x: nx, y: ny, lx: l.x, ly: l.y }; ch(); return true; } }
    if (L.sel) { L.sel = null; ch(); }
    return false;
  };
  L.move = (nx, ny) => {
    if (!drag) return false; const l = drag.l;
    if (drag.m === "move") { l.x = drag.lx + nx - drag.x; l.y = drag.ly + ny - drag.y; }
    else if (l.kind === "text") { l.size = Math.max(0.01, drag.sz * Math.max(0.1, (drag.h + ny - drag.y) / drag.h)); }
    else { const k = Math.max(0.05, (drag.w + nx - drag.x) / drag.w); l.w = drag.w * k; l.h = drag.h * k; }
    opts.onChange && opts.onChange(); return true;
  };
  L.up = () => { const was = !!drag; drag = null; if (was) L.renderPanel && L.renderPanel(); return was; };
  /* sauvegarde */
  L.get = () => JSON.parse(JSON.stringify(L.list));
  L.set = a => { L.list = Array.isArray(a) ? a : []; L.sel = null; ch(); };

  /* ---------- panneau de reglages ---------- */
  let host = null;
  L.panel = el => { host = el; L.renderPanel(); };
  L.renderPanel = () => {
    if (!host) return;
    const s = cur(), V = !!opts.video;
    const fonts = (window.RSIMC && RSIMC.FONT_LIST) || ["Rajdhani", "Roboto"];
    host.innerHTML = `<div class="lyAdd" style="display:grid;grid-template-columns:1fr 1fr;gap:6px">
        <button data-a="text">＋ Texte</button><button data-a="file">＋ Image / photo</button>
        <button data-a="pick" style="grid-column:1/-1">＋ Sticker, logo, dash, élément télémétrie…</button></div>
      <input type="file" accept="image/*" hidden data-f>
      <div style="display:grid;gap:4px;margin-top:8px">${L.list.slice().reverse().map(l => `<div data-s="${l.id}" style="display:flex;gap:6px;align-items:center;padding:5px 8px;border-radius:8px;cursor:pointer;background:${l.id === L.sel ? "#3a0d0b" : "#15171c"};border:1px solid ${l.id === L.sel ? "#E10600" : "#262a31"}">
        <span>${l.kind === "text" ? "T" : l.kind === "image" ? "🖼" : "📟"}</span><span style="flex:1;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${esc(l.kind === "text" ? l.text : l.name || "Image")}</span>
        ${V ? `<small style="color:#9aa">${(+l.t0 || 0).toFixed(1)}–${l.t1 == null ? "fin" : (+l.t1).toFixed(1)} s</small>` : ""}</div>`).join("") || '<small style="color:#888">Aucun calque : ajoute un texte, un logo ou un dash.</small>'}</div>
      ${s ? `<div style="display:grid;gap:6px;margin-top:10px;border-top:1px solid #262a31;padding-top:10px">
        ${s.kind === "text" ? `<textarea data-k="text" rows="2" style="width:100%">${esc(s.text)}</textarea>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px"><select data-k="font">${fonts.map(f => `<option ${f === s.font ? "selected" : ""}>${esc(f)}</option>`).join("")}</select>
          <label style="display:flex;gap:6px;align-items:center">Texte <input type="color" data-k="color" value="${esc(s.color || "#ffffff")}"></label>
          <label style="display:flex;gap:6px;align-items:center"><input type="checkbox" data-k="box" ${s.box ? "checked" : ""}> Bandeau <input type="color" data-k="bg" value="${esc(s.bg || "#E10600")}"></label>
          <label style="display:flex;gap:6px;align-items:center"><input type="checkbox" data-k="italic" ${s.italic ? "checked" : ""}> Italique</label>
          <label style="display:flex;gap:6px;align-items:center"><input type="checkbox" data-k="strokeOn" ${s.stroke ? "checked" : ""}> Contour noir</label></div>
          <label>Taille <input type="range" min="0.015" max="0.3" step="0.005" value="${s.size}" data-k="size" style="width:100%"></label>` : ""}
        <label>Opacité <input type="range" min="0.1" max="1" step="0.05" value="${s.op ?? 1}" data-k="op" style="width:100%"></label>
        <label>Rotation <input type="range" min="-180" max="180" step="1" value="${s.rot || 0}" data-k="rot" style="width:100%"></label>
        ${s.kind !== "text" ? `<label>Taille <input type="range" min="0.03" max="1.2" step="0.005" value="${s.w}" data-k="w" style="width:100%"></label>` : ""}
        ${V ? `<div style="display:grid;grid-template-columns:1fr 1fr;gap:6px"><button data-a="t0">Début = ici</button><button data-a="t1">Fin = ici</button>
          <button data-a="tall" style="grid-column:1/-1">Toute la vidéo</button></div>` : ""}
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px"><button data-a="up" title="Devant">⬆</button><button data-a="down" title="Derrière">⬇</button><button data-a="dup" title="Dupliquer">⧉</button><button data-a="del" title="Supprimer">🗑</button></div>
      </div>` : ""}`;
    const q = sel => host.querySelector(sel);
    q('[data-a="text"]').onclick = () => L.addText();
    q('[data-a="file"]').onclick = () => q("[data-f]").click();
    q("[data-f]").onchange = e => { const f = e.target.files[0]; if (!f) return; const r = new FileReader(); r.onload = () => { const i = new Image(); i.onload = () => L.addImage(r.result, i.naturalWidth, i.naturalHeight); i.src = r.result; }; r.readAsDataURL(f); };
    q('[data-a="pick"]').onclick = () => L.picker();
    host.querySelectorAll("[data-s]").forEach(e => e.onclick = () => { L.sel = e.dataset.s; ch(); });
    if (!s) return;
    host.querySelectorAll("[data-k]").forEach(e => { const k = e.dataset.k;
      const set = () => { if (k === "strokeOn") s.stroke = e.checked ? "#000000" : null;
        else if (e.type === "checkbox") s[k] = e.checked; else if (e.type === "range") { const v = +e.value; if (k === "w") { const r = s.h / s.w; s.w = v; s.h = v * r; } else s[k] = v; } else s[k] = e.value;
        opts.onChange && opts.onChange(); };
      e.oninput = set; e.onchange = () => { set(); if (e.type === "checkbox" || e.tagName === "SELECT") L.renderPanel(); }; });
    const T = () => (opts.time ? opts.time() : 0);
    const A = { t0: () => { s.t0 = T(); }, t1: () => { s.t1 = T(); }, tall: () => { s.t0 = 0; s.t1 = null; },
      up: () => { const i = L.list.indexOf(s); if (i < L.list.length - 1) { L.list.splice(i, 1); L.list.splice(i + 1, 0, s); } },
      down: () => { const i = L.list.indexOf(s); if (i > 0) { L.list.splice(i, 1); L.list.splice(i - 1, 0, s); } },
      dup: () => { const n = JSON.parse(JSON.stringify(s)); n.id = uid(); n.x += 0.02; n.y += 0.02; L.list.push(n); L.sel = n.id; },
      del: () => { L.list = L.list.filter(l => l !== s); L.sel = null; } };
    host.querySelectorAll("[data-a]").forEach(b => { if (A[b.dataset.a]) b.onclick = () => { A[b.dataset.a](); ch(); }; });
  };
  /* ---------- choix d'un sticker / logo / dash / element (tout le catalogue de l'editeur de dash) ---------- */
  L.picker = () => {
    const C = (window.RSIMC && RSIMC.CATALOG) || [];
    let m = document.getElementById("lyPick");
    if (!m) { m = document.createElement("div"); m.id = "lyPick"; document.body.appendChild(m);
      m.style.cssText = "position:fixed;inset:0;z-index:50;background:rgba(0,0,0,.7);display:flex;align-items:center;justify-content:center"; }
    m.style.display = "flex";
    let ci = Math.max(0, C.findIndex(c => c[0] === "Stickers")), qq = "";
    const SAMPLE = { connected: true, gear: 4, rpm: 6800, maxRpm: 8000, rpmPct: 85, speed: 168, throttle: 0.8, brake: 0.2, clutch: 0, steer: 0.1, fuel: 40, fuelCap: 60, lap: 5, pos: 3, cur: 62.4, last: 88.9, best: 88.1, delta: -0.21, tyreT: [80, 85, 88, 90] };
    const draw = () => {
      const all = (C[ci] || [])[2] || [], items = qq ? all.filter(i => String(i[0]).toLowerCase().includes(qq)) : all;
      m.innerHTML = `<div style="background:#111318;border:1px solid #2a2e36;border-radius:14px;width:min(1100px,96vw);height:min(760px,92vh);display:grid;grid-template-columns:210px 1fr;grid-template-rows:auto 1fr;overflow:hidden">
        <div style="grid-column:1/-1;display:flex;gap:8px;align-items:center;padding:10px 12px;border-bottom:1px solid #262a31"><b style="flex:1">Ajouter un calque</b>
          <input id="lyQ" type="search" placeholder="Chercher (audi, red bull, gear, delta…)" value="${esc(qq)}" style="width:280px"><button id="lyX">✕</button></div>
        <div style="overflow:auto;padding:6px;border-right:1px solid #262a31">${C.map((c, i) => `<button data-c="${i}" style="display:block;width:100%;text-align:left;margin:2px 0;${i === ci ? "background:#E10600;border-color:#E10600;color:#fff" : ""}">${c[1]} ${esc(c[0])}</button>`).join("")}</div>
        <div style="overflow:auto;padding:10px;display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:8px;align-content:start">${items.slice(0, 400).map((it, i) => `<button data-i="${i}" style="padding:6px;display:grid;gap:4px;font-size:12px">${it[1] === "image" && it[2] && it[2].src ? `<img src="${esc(it[2].src)}" loading="lazy" style="width:100%;height:90px;object-fit:contain;background:#000">` : `<canvas width="300" height="170" style="width:100%;height:90px;background:#000"></canvas>`}${esc(it[0])}</button>`).join("")}</div></div>`;
      m.querySelector("#lyX").onclick = () => m.style.display = "none";
      m.onclick = e => { if (e.target === m) m.style.display = "none"; };
      const qi = m.querySelector("#lyQ"); qi.oninput = () => { qq = qi.value.toLowerCase(); clearTimeout(draw.t); draw.t = setTimeout(() => { draw(); const n = m.querySelector("#lyQ"); n.focus(); n.setSelectionRange(n.value.length, n.value.length); }, 250); };
      m.querySelectorAll("[data-c]").forEach(b => b.onclick = () => { ci = +b.dataset.c; draw(); });
      m.querySelectorAll("[data-i]").forEach(b => { const it = items[+b.dataset.i], cv = b.querySelector("canvas");
        if (cv) { const w = Object.assign({ type: it[1] }, (RSIMC.DEFAULTS || {})[it[1]] || {}, it[2] || {}); w.w = w.w || 300; w.h = w.h || 150;
          const paint = () => { const c = cv.getContext("2d"), k = Math.min(290 / w.w, 160 / w.h, 1.5); c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, 300, 170); c.save(); c.translate((300 - w.w * k) / 2, (170 - w.h * k) / 2); c.scale(k, k);
            try { RSIMC.drawWidget(c, Object.assign({}, w, { x: 0, y: 0 }), JSON.parse(JSON.stringify(SAMPLE)), 1); } catch (e) {} c.restore(); };
          paint(); if (it[1] === "dashref" && w.dash && RSIMC.loadDash) RSIMC.loadDash(w.dash).then(D => { if (D) { w.h = w.w * (D.h || 450) / (D.w || 1000); paint(); } }); }
        b.onclick = () => { m.style.display = "none"; L.addWidget(it[1], it[2], it[0]); }; });
    };
    draw();
  };
  return L;
};
