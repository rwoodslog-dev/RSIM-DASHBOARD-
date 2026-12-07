/* RSIM · Ingénieur de course (tous les jeux : circuit et rallye) : ce que l'ingénieur dit, composé avec les enregistrements de la voix.
   Catalogue : ingenieur.json (phrases entières, débuts de phrases, nombres, unités, questions du pilote).
   RSIMING.answer(id, D) -> liste de clés à enchaîner ; RSIMING.watch(D) -> messages automatiques (drapeaux, spotter, course...). */
"use strict";
(function () {
  const ING = { cat: null };
  ING.load = async () => ING.cat || (ING.cat = await (await fetch("ingenieur.json", { cache: "no-cache" })).json());
  ING.lines = () => { const c = ING.cat; return c ? c.msgs.concat(c.links, c.words) : []; };      /* ordre du prompteur */
  ING.text = k => { const l = ING.lines().find(x => x.key === k); return l ? l.text : k; };

  /* ---------- nombres, temps, ecarts ---------- */
  const num = (n, fem) => { n = Math.round(Math.abs(n)); if (fem && n === 1) return ["i_x1f"];
    if (n <= 100) return ["i_x" + n]; if (n < 200) return ["i_x100"].concat(num(n - 100));
    if (n < 1000) return ["i_x" + Math.floor(n / 100) * 100].concat(n % 100 ? num(n % 100) : []); if (n === 1000) return ["i_x1000"];
    return (Math.floor(n / 1000) === 1 ? [] : num(Math.floor(n / 1000))).concat(["i_x1000"], n % 1000 ? num(n % 1000) : []); };
  const dec = (v, nd = 1) => { const a = Math.abs(v), i = Math.floor(a), f = Math.round((a - i) * Math.pow(10, nd));
    return num(i).concat(f ? ["i_u_virgule"].concat(num(f)) : []); };
  function time(s) {                                  /* 112.38 -> une minute cinquante-deux virgule quatre */
    if (!(s > 0)) return []; const m = Math.floor(s / 60), r = s - m * 60, sec = Math.floor(r), t = Math.round((r - sec) * 10) % 10;
    return (m ? num(m, true).concat([m > 1 ? "i_u_minutes" : "i_u_minute"]) : []).concat(num(sec, true), t ? ["i_u_virgule"].concat(num(t)) : []);
  }
  function gap(s) {                                   /* 0.8 -> huit dixiemes ; 1.2 -> une seconde deux ; 14.3 -> quatorze secondes */
    s = Math.abs(s || 0); if (s < 1) return num(Math.max(1, Math.round(s * 10))).concat(["i_u_dixiemes"]);
    if (s >= 60) return time(s); const i = Math.floor(s), t = Math.round((s - i) * 10) % 10;
    return num(i, true).concat([i > 1 ? "i_u_secondes" : "i_u_seconde"], s < 10 && t ? num(t) : []);
  }
  const pl = (n, one, many) => [Math.round(n) > 1 ? many : one];
  ING.num = num; ING.time = time; ING.gap = gap;

  /* ---------- donnees de course utiles (depuis la trame du PC) ---------- */
  function info(D) {
    const b = D.board || [], i = b.findIndex(r => r.me), me = b[i] || null, ah = i > 0 ? b[i - 1] : null, bh = i >= 0 ? b[i + 1] : null;
    const lapT = D.best > 0 ? D.best : D.last > 0 ? D.last : null;
    let left = D.lapsLeft != null ? D.lapsLeft : D.lapsTotal ? D.lapsTotal - (D.lapsDone || 0) : D.sessionLeft != null && lapT ? Math.ceil(D.sessionLeft / lapT) : null;
    const fuelLaps = D.fuelLaps != null ? D.fuelLaps : D.fuel != null && D.fuelPerLap > 0 ? D.fuel / D.fuelPerLap : null;
    const bestRace = b.reduce((a, r) => r.b > 0 && (!a || r.b < a.b) ? r : a, null);
    return { me, ah, bh, left, fuelLaps, bestRace, n: D.numCars || b.length || null,
      gapAhead: me && me.i != null && i > 0 ? me.i : null, gapBehind: bh && bh.i != null ? bh.i : null, gapLeader: me && me.g != null && i > 0 ? me.g : null };
  }
  const WHL = ["i_l_avg", "i_l_avd", "i_l_arg", "i_l_ard"];
  const wheels = (a, fmt) => a && a.length >= 4 && a.slice(0, 4).every(v => v != null) ? a.slice(0, 4).reduce((o, v, k) => o.concat([WHL[k]], fmt(v)), []) : null;
  const avg = (a, i, j) => a && a[i] != null && a[j] != null ? (a[i] + a[j]) / 2 : null;
  const NA = ["i_m_pas_dispo"];

  /* ---------- reponses aux questions ---------- */
  function answer(id, D, st) {
    const I = info(D);
    switch (id) {
      case "tours": if (I.left == null) return NA; if (I.left >= 1 && I.left <= 5) return ["i_l_reste_" + Math.round(I.left)];
        return ["i_l_il_te_reste"].concat(num(I.left), pl(I.left, "i_u_tour", "i_u_tours"));
      case "temps": if (D.sessionLeft == null) return NA; { const m = Math.round(D.sessionLeft / 60);
        return m >= 1 ? ["i_l_il_reste"].concat(num(m, true), pl(m, "i_u_minute", "i_u_minutes")) : ["i_l_il_reste"].concat(num(Math.round(D.sessionLeft), true), ["i_u_secondes"]); }
      case "best": return D.best > 0 ? ["i_l_ton_meilleur"].concat(time(D.best)) : NA;
      case "last": if (!(D.last > 0)) return NA; { const out = ["i_l_ton_dernier"].concat(time(D.last));
        if (D.best > 0 && D.last - D.best > 0.05) out.push("i_u_plus", ...gap(D.last - D.best)); return out; }
      case "lap": if (!D.lap) return NA; return ["i_l_tu_es_dans_tour"].concat(num(D.lap), D.lapsTotal ? ["i_u_sur"].concat(num(D.lapsTotal)) : []);
      case "pos": if (!D.pos) return NA; if (D.pos === 1) return ["i_m_tete"];
        return ["i_l_tu_es", "i_u_p"].concat(num(D.pos), I.n ? ["i_u_sur"].concat(num(I.n)) : []);
      case "ahead": if (D.pos === 1) return ["i_m_tete"]; return I.gapAhead != null ? ["i_l_devant_a"].concat(gap(I.gapAhead)) : NA;
      case "behind": return I.gapBehind != null ? ["i_l_derriere_a"].concat(gap(I.gapBehind)) : NA;
      case "leader": if (D.pos === 1) return ["i_m_tete"]; return I.gapLeader != null ? ["i_l_leader_a"].concat(gap(I.gapLeader)) : NA;
      case "bestrace": return I.bestRace ? ["i_l_meilleur_course"].concat(time(I.bestRace.b)) : NA;
      case "fuel": if (D.fuel == null) return NA;
        return ["i_l_il_te_reste"].concat(num(D.fuel), pl(D.fuel, "i_u_litre", "i_u_litres"), I.fuelLaps != null ? ["i_l_environ"].concat(num(Math.floor(I.fuelLaps)), pl(I.fuelLaps, "i_u_tour", "i_u_tours")) : []);
      case "conso": return D.fuelPerLap > 0 ? ["i_l_tu_consommes"].concat(dec(D.fuelPerLap), ["i_u_litres", "i_l_par_tour"]) : NA;
      case "finish": { if (I.fuelLaps == null || I.left == null) return NA; const m = I.fuelLaps - I.left;
        if (m >= 0.3) return ["i_m_fuel_ok", "i_l_avec"].concat(num(Math.max(1, Math.floor(m)) ), pl(m, "i_u_tour", "i_u_tours"), ["i_l_de_marge"]);
        if (m >= 0) return ["i_m_fuel_juste"];
        return ["i_m_fuel_manque", "i_l_il_manque"].concat(num(Math.ceil(-m * (D.fuelPerLap || 0))), ["i_u_litres"]); }
      case "tyret": { const w = wheels(D.tyreT, num); return w ? ["i_l_temp"].concat(w, ["i_u_degres"]) : NA; }
      case "tyrep": { const w = wheels(D.tyreP, dec); return w ? ["i_l_pressions"].concat(w, [D.tyreP[0] > 10 ? "i_u_psi" : "i_u_bar"]) : NA; }
      case "wear": { const w = wheels(D.tyreWear, v => num(Math.max(0, v <= 1 ? (1 - v) * 100 : 100 - v)).concat(["i_u_pct"])); return w ? ["i_l_usure"].concat(w) : NA; }
      case "delta": return D.delta != null ? [D.delta < 0 ? "i_l_tu_reprends" : "i_l_tu_perds"].concat(gap(D.delta)) : NA;
      case "dmg": { const v = [D.dmgEngine, D.dmgTrans, D.dmgAero]; if (v.every(x => x == null)) return NA; if (v.every(x => !(x >= 2))) return ["i_m_aucun_degat"];
        return ["i_l_moteur", "i_l_transmission", "i_l_aero"].reduce((o, k, i) => v[i] == null ? o : o.concat([k], num(v[i]), ["i_u_pct"]), []); }
      case "brakes": { const f = avg(D.brakeT, 0, 1), r = avg(D.brakeT, 2, 3); if (f == null) return NA;
        return ["i_l_freins_avant"].concat(num(f), ["i_u_degres", "i_l_arriere"], num(r), ["i_u_degres"]); }
      case "engine": if (D.water == null) return NA; return ["i_l_eau"].concat(num(D.water), ["i_u_degres"], D.oil != null ? ["i_l_huile"].concat(num(D.oil), ["i_u_degres"]) : []);
      case "tc": return D.tc != null ? ["i_l_tc"].concat(num(D.tc)) : NA;
      case "abs": return D.abs != null ? ["i_l_abs"].concat(num(D.abs)) : NA;
      case "bb": return D.bb != null ? ["i_l_repartition"].concat(dec(D.bb)) : NA;
      case "weather": return D.rain != null ? [D.rain > 0.05 ? "i_m_pluie" : "i_m_pas_pluie"].concat(D.roadT != null ? answer("track", D) : []) : D.roadT != null ? answer("track", D) : NA;
      case "track": return D.roadT != null ? ["i_l_piste"].concat(num(D.roadT), ["i_u_degres"], D.airT != null ? ["i_l_air"].concat(num(D.airT), ["i_u_degres"]) : []) : NA;
      case "point": { const out = ["i_m_point"]; ["pos", "ahead", "behind", "tours", "fuel"].forEach(q => { const a = answer(q, D); if (a !== NA && a[0] !== "i_m_pas_dispo") out.push(...a); }); return out; }
      case "chrono": return D.cur > 0 ? ["i_l_ton_chrono"].concat(time(D.cur)) : NA;
      case "distleft": { const L = D.trackLen, p = D.lapPct; if (!(L > 0) || p == null) return NA; const m = L * (1 - p);
        return m >= 1000 ? ["i_l_il_reste"].concat(dec(m / 1000), ["i_u_km"]) : ["i_l_il_reste"].concat(num(Math.round(m / 10) * 10), ["i_u_metres"]); }
      case "progress": return D.lapPct != null ? ["i_l_tu_as_fait"].concat(num(D.lapPct * 100), ["i_u_pct"]) : NA;
      case "speed": return D.speed != null ? ["i_l_vitesse"].concat(num(D.speed), ["i_u_kmh"]) : NA;
      /* --- questions ajoutees (meme logique que ingenieur.py) --- */
      case "lapsdone": { const n = D.lapsDone != null ? D.lapsDone : D.lap ? D.lap - 1 : null; return n != null ? ["i_l_tu_as_fait"].concat(num(n), pl(n, "i_u_tour", "i_u_tours")) : NA; }
      case "fuelneed": { const pt = D.fuelPerLap || 0; if (!pt || I.left == null || D.fuel == null) return NA; const need = (I.left + 1) * pt - D.fuel;
        return need <= 0 ? ["i_m_fuel_ok"] : ["i_l_il_faut_mettre"].concat(num(Math.ceil(need)), pl(need, "i_u_litre", "i_u_litres"), ["i_l_pour_finir"]); }
      case "pitwindow": { const fl = I.fuelLaps; if (fl == null) return NA; if (I.left != null && fl >= I.left + 0.3) return ["i_m_fuel_ok"];
        return ["i_l_tu_peux_tenir"].concat(num(Math.max(0, Math.floor(fl))), pl(fl, "i_u_tour", "i_u_tours"), D.lap ? ["i_l_rentre_au_tour"].concat(num(D.lap + Math.max(0, Math.floor(fl) - 1))) : []); }
      case "avg": { const L = ((st && st.laps) || []).slice(-5).filter(t => t > 0); return L.length >= 2 ? ["i_l_ta_moyenne"].concat(time(L.reduce((a, b) => a + b, 0) / L.length)) : NA; }
      case "vsprev": { const L = ((st && st.laps) || []).filter(t => t > 0); if (L.length < 2) return NA; const d = L[L.length - 1] - L[L.length - 2];
        return [d < 0 ? "i_l_plus_rapide_que" : "i_l_plus_lent_que"].concat(gap(d)); }
      case "pace": { const out = []; ["pos", "delta"].forEach(q => { const a = answer(q, D, st); if (a !== NA) out.push(...a); }); return out.length ? out : NA; }
      case "trendahead": return answer("ahead", D, st);
      case "trendbehind": return answer("behind", D, st);
      case "clock": { const t = new Date(), h = t.getHours(), m = t.getMinutes(); return ["i_l_il_est"].concat(num(h, true), pl(h, "i_u_heure", "i_u_heures"), m ? num(m, true) : []); }
      case "cars": return I.n ? ["i_l_vous_etes"].concat(num(I.n), ["i_u_voitures"]) : NA;
      case "fps": return D.fps ? ["i_l_fps"].concat(num(D.fps), ["i_u_ips"]) : NA;
      case "ffb": return D.ffbPct != null ? ["i_l_ffb"].concat(num(D.ffbPct), ["i_u_pct"]) : NA;
      case "topspeed": return st && st.top ? ["i_l_vmax"].concat(num(st.top), ["i_u_kmh"]) : NA;
      case "map": return D.map != null ? ["i_l_carto"].concat(num(D.map)) : NA;
      case "session": { const n = norm(D.sessionName || D.session || ""); if (!n) return NA;
        return [/race|course/.test(n) ? "i_m_session_course" : /qual/.test(n) ? "i_m_session_qualif" : "i_m_session_essais"]; }
      case "brief": { const P = [D.sessionName ? D.sessionName + (D.track ? " à " + D.track : "") : D.track ? "On roule à " + D.track : "",
          D.numCars > 1 ? D.numCars + " pilotes en piste" : "", D.airT != null && D.roadT != null ? "Air " + Math.round(D.airT) + " degrés, piste " + Math.round(D.roadT) + " degrés" : ""].filter(Boolean);
        return P.length ? ["#" + P.join(". ")] : NA; }
      case "trackname": return D.track ? ["#Tu es sur " + D.track] : NA;
      case "carname": { const n = D.carName || D.car; return n && !/^model_/.test(n) ? ["#Tu pilotes la " + n] : NA; }
      case "thanks": return ["i_m_de_rien"];
      case "hello": return ["i_m_salut"];
      case "help": return ["i_m_aide"];
      case "repeat": return st && st.lastSaid ? st.lastSaid : ["i_m_pas_compris"];
      case "mute": return ["i_m_silence"];
      case "unmute": return ["i_m_reparle"];
    }
    return ["i_m_pas_compris"];
  }
  ING.answer = answer; ING.info = info;

  /* ---------- reconnaissance (texte -> question) : utilise par le PC (Vosk) et par le test au clavier ---------- */
  const norm = t => String(t || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9 ]/g, " ").replace(/\s+/g, " ").trim();
  ING.match = text => { const t = norm(text); let best = null, bl = 0;
    (ING.cat ? ING.cat.questions : []).forEach(q => q.says.forEach(s => { const n = norm(s); if (n && t.includes(n) && n.length > bl) { best = q.id; bl = n.length; } }));
    return best; };

  /* ---------- messages automatiques : compare la trame a la precedente ---------- */
  ING.watcher = () => {
    const S = { prev: null, said: {}, spot: "", spotAt: 0 };
    const once = (k, ms) => { const now = Date.now(); if (S.said[k] && now - S.said[k] < ms) return false; S.said[k] = now; return true; };
    return D => {
      const out = [], P = S.prev; S.prev = Object.assign({}, D, { board: D.board });
      if (!P || D.paused) return out;
      const I = info(D);
      // drapeaux
      const sf = D.sectorFlags || [];
      sf.forEach((f, k) => { if (f && !(P.sectorFlags || [])[k] && once("y" + k, 20000)) out.push({ p: 3, keys: ["i_m_jaune_s" + (k + 1)] }); });
      if (D.flagYellow && !P.flagYellow && !sf.some(Boolean) && once("y", 20000)) out.push({ p: 3, keys: ["i_m_jaune"] });
      if (!D.flagYellow && P.flagYellow && once("g", 15000)) out.push({ p: 2, keys: ["i_m_vert"] });
      if (D.flagBlue && !P.flagBlue && once("b", 25000)) out.push({ p: 3, keys: ["i_m_bleu"] });
      if (D.flagBlack && !P.flagBlack) out.push({ p: 3, keys: ["i_m_noir"] });
      if (D.flagWhite && !P.flagWhite && once("w", 30000)) out.push({ p: 2, keys: ["i_m_blanc"] });
      if (D.flagChecker && !P.flagChecker) out.push({ p: 3, keys: ["i_m_damier"] });
      if (D.safetyCar && !P.safetyCar) out.push({ p: 3, keys: ["i_m_sc"] });
      // spotter (gauche / droite / degage)
      if ((D.spotNearId || 0) !== (P.spotNearId || 0) && D.spotNearId && !D.spot) out.push({ p: 4, keys: [D.spotNear === "left" ? "i_m_approche_g" : "i_m_approche_d"] });
      if ((D.spotPassId || 0) !== (P.spotPassId || 0) && D.spotPassId) out.push({ p: 4, keys: [D.spotPass === "left" ? "i_m_double_g" : "i_m_double_d"] });
      const sp = D.spot || "";
      if (sp !== S.spot) { const was = S.spot; S.spot = sp;
        if (sp === "left") { if (once("sp_l", 5000)) out.push({ p: 4, keys: ["i_m_gauche"] }); } else if (sp === "right") { if (once("sp_r", 5000)) out.push({ p: 4, keys: ["i_m_droite"] }); }
        else if (sp === "both") { if (once("sp_b", 5000)) out.push({ p: 4, keys: ["i_m_gauche_droite"] }); } else if (!sp && was && once("sp_c", 5000)) out.push({ p: 4, keys: [was === "left" ? "i_m_degage_g" : was === "right" ? "i_m_degage_d" : "i_m_degage"] }); }
      // course
      if (D.lap !== P.lap && D.lap) {
        if (I.left === 1 && once("last", 60000)) out.push({ p: 3, keys: ["i_m_dernier_tour"] });
        else if (I.left === 2 && once("two", 60000)) out.push({ p: 2, keys: ["i_m_deux_tours"] });
        if (D.last > 0 && D.best > 0 && Math.abs(D.last - D.best) < 0.002 && (!P.best || D.best < P.best)) out.push({ p: 2, keys: ["i_l_meilleur_perso"].concat(time(D.best)) });
      }
      const race = /^(race|formation)$/.test(D.sessionType || "") || (!D.sessionType && /race|course/i.test(D.session || ""));
      if (race && D.pos && P.pos && D.pos !== P.pos && once("pos", 4000)) out.push({ p: 2, keys: [D.pos < P.pos ? "i_l_tu_gagnes_p" : "i_l_tu_perds_p", "i_u_p"].concat(num(D.pos)) });
      if (D.sessionLeft != null && P.sessionLeft != null) {
        if (P.sessionLeft > 300 && D.sessionLeft <= 300) out.push({ p: 2, keys: ["i_m_cinq_min"] });
        if (P.sessionLeft > 60 && D.sessionLeft <= 60) out.push({ p: 2, keys: ["i_m_une_min"] });
      }
      // essence / voiture / stands
      if (I.fuelLaps != null && I.left != null && D.lap !== P.lap) {
        if (I.fuelLaps < 1.3 && I.left > I.fuelLaps && once("fuelin", 120000)) out.push({ p: 3, keys: ["i_m_fuel_rentrer"] });
        else if (I.fuelLaps < 3.5 && I.left > I.fuelLaps && once("fuel3", 300000)) out.push({ p: 2, keys: ["i_l_essence_pour"].concat(num(Math.floor(I.fuelLaps)), pl(I.fuelLaps, "i_u_tour", "i_u_tours")) });
      }
      if (D.inPit && !P.inPit && !D.limiter && once("lim", 30000)) out.push({ p: 3, keys: ["i_m_limiteur"] });
      if (!D.inPit && P.inPit && once("out", 30000)) out.push({ p: 2, keys: ["i_m_sortie"] });
      // rallye : depart, mi-speciale, dernier kilometre, arrivee (progression dans la speciale)
      if (D.lapPct != null && P.lapPct != null && !D.board) {
        if (P.lapPct < 0.01 && D.lapPct >= 0.01 && D.speed > 5 && once("rs", 60000)) out.push({ p: 2, keys: ["i_m_bonne_speciale"] });
        if (P.lapPct < 0.5 && D.lapPct >= 0.5 && once("rmid", 60000)) out.push({ p: 2, keys: ["i_m_mi_speciale"] });
        if (D.trackLen > 3000 && P.lapPct < 1 - 1000 / D.trackLen && D.lapPct >= 1 - 1000 / D.trackLen && once("rkm", 60000)) out.push({ p: 2, keys: ["i_m_dernier_km"] });
        if (P.lapPct < 0.995 && D.lapPct >= 0.995 && once("rfin", 60000)) out.push({ p: 2, keys: ["i_m_fin_speciale"] });
      }
      const tf = avg(D.tyreT, 0, 1); if (tf != null && tf > 105 && once("tyreh", 120000)) out.push({ p: 1, keys: ["i_m_pneus_av_chauds"] });
      if (D.water != null && D.water > 110 && once("eng", 180000)) out.push({ p: 2, keys: ["i_m_moteur_chaud"] });
      return out;
    };
  };

  /* ---------- course de demo (test sur le telephone, sans PC) ---------- */
  ING.demo = () => ({ game: "Le Mans Ultimate", lap: 14, lapsTotal: 20, lapsDone: 13, pos: 5, numCars: 22, best: 112.384, last: 113.071, sessionLeft: 735,
    fuel: 23.4, fuelPerLap: 3.8, tyreT: [86, 84, 79, 77], tyreP: [27.4, 27.6, 26.9, 27.1], tyreWear: [0.72, 0.75, 0.81, 0.83], brakeT: [520, 515, 380, 372],
    water: 92, oil: 104, tc: 3, abs: 2, bb: 56.5, roadT: 31, airT: 22, rain: 0,
    board: [{ p: 1, n: "#7", g: null, i: null, b: 111.902 }, { p: 2, n: "#33", g: 4.1, i: 4.1, b: 112.1 }, { p: 3, n: "#51", g: 8.6, i: 4.5, b: 112.3 },
      { p: 4, n: "#92", g: 12.8, i: 4.2, b: 112.5 }, { p: 5, n: "TOI", g: 14.0, i: 1.2, b: 112.384, me: true }, { p: 6, n: "#46", g: 14.8, i: 0.8, b: 112.6 }] });

  window.RSIMING = ING;
})();
