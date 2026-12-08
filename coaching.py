# RSIM - coaching en boucle fermee (RaceRoom, Le Mans Ultimate, AC Rally).
# Analyse virage par virage sur les 5-10 derniers tours / passages : freinage (point, distance, relachement),
# vitesses entree / corde / sortie, rapport, roue libre, micro-levers, volant (degres + deplacement de la jante),
# corrections, sous / survirage, trajectoire. Regularite (ecarts-types), detection des erreurs, UNE correction
# prioritaire par bloc, theme du jour + objectif mesurable valide automatiquement, planning de la semaine,
# bilan du vendredi et suivi du dimanche soir. Tout est calcule sur le PC, sans internet.
import datetime
import json
import math
import os
import re
import statistics
import threading
import time

import analysis
from training import norm, pretty

GAMES = {"RaceRoom": "RaceRoom", "Le Mans Ultimate": "LMU", "AC Rally": "AC Rally"}
STEP = analysis.STEP

# ------------------------------------------------------------------ erreurs detectees -> correction
# code : (libelle court, theme, consigne prioritaire, exercice du bloc)
ERR = {
    "frein_irr": ("Freinage irrégulier", "frein", "Même repère visuel à chaque tour : choisis un panneau / une marque et freine dessus, pas « au feeling ».",
                  "5 tours à 95 % : même point de freinage à ±5 m sur les virages cibles"),
    "frein_tot": ("Freinage trop tôt", "frein", "Avance le freinage de 5 m par tour jusqu'à ce que la vitesse mini baisse, puis recule de 5 m.",
                  "5 tours : -5 m par tour sur le point de freinage, garde la même vitesse mini"),
    "frein_tard": ("Freinage trop tard", "frein", "Tu freines tard mais tu perds la corde : freine 5-10 m plus tôt et soigne la vitesse mini.",
                   "5 tours : freinage 5 m plus tôt, objectif corde propre"),
    "relache": ("Relâchement brutal", "relache", "Relâche le frein progressivement en tournant (0,5 s minimum) : laisse l'avant chargé jusqu'à la corde.",
                "5 tours : relâcher le frein en comptant « un-et-deux » jusqu'à la corde"),
    "hesite": ("Roue libre / hésitation", "gaz", "Pas de temps mort entre frein et gaz : dès que le frein est relâché, un filet de gaz qui maintient la voiture.",
               "5 tours : zéro roue libre, gaz d'entretien dès la fin du freinage"),
    "levee": ("Micro-levers en sortie", "gaz", "Gaz progressifs mais jamais en arrière : si tu dois lever, c'est que tu as ouvert trop tôt ou trop fort.",
              "5 tours : ouverture plus lente mais continue jusqu'au plein gaz"),
    "corrections": ("Corrections volant", "volant", "Un seul geste d'entrée, puis on tient : regarde la sortie plus tôt, mains calmes.",
                    "5 tours : un seul mouvement de volant par virage cible"),
    "survirage": ("Survirage / contre-braquage", "volant", "L'arrière décroche : relâche le frein plus tôt en entrée, gaz plus doux en sortie.",
                  "5 tours : entrée plus calme, gaz progressifs, zéro contre-braquage"),
    "sousvirage": ("Sous-virage", "volant", "Tu braques plus pour aller moins vite : entre 2-3 km/h moins vite et garde un peu de frein jusqu'à la corde.",
                   "5 tours : -3 km/h en entrée, moins d'angle volant à la corde"),
    "rapport": ("Mauvais rapport", "rapport", "Même rapport que ton meilleur tour à la corde : vérifie au compte-tours, rétrograde complètement avant la corde.",
                "5 tours : rapport de référence à la corde sur les virages cibles"),
}
THEMES = {
    "frein": ("Régularité du freinage", ("frein_irr", "frein_tot", "frein_tard")),
    "relache": ("Relâchement du frein", ("relache",)),
    "gaz": ("Gaz : roue libre et sorties", ("hesite", "levee")),
    "volant": ("Volant et trajectoire", ("corrections", "survirage", "sousvirage")),
    "rapport": ("Rapports et sortie de virage", ("rapport",)),
}
# planning : lundi -> vendredi progressif, week-end = courses / speciales
WEEK = ["frein", "relache", "gaz", "volant", "rapport", "race", "race"]
DAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]

# ------------------------------------------------------------------ axes d'amelioration (textes)
AXES_GLOBAL = [
    "Régularité avant la limite : 5 tours à ±0,3 s valent mieux qu'un tour record isolé.",
    "Transitions propres : frein → gaz sans roue libre, sans à-coup, volant calme.",
    "Chercher l'origine de la perte : souvent 50 m avant le virage où l'écart apparaît (freinage, rapport, placement).",
]
AXES_CAT = {
    "gt3": ["Freinage fort en ligne droite puis relâchement dégressif : l'ABS aide, ne pas rester à 100 % jusqu'à la corde.",
            "Voiture lourde : privilégier la sortie (V lent → ligne droite) plutôt que la vitesse d'entrée.",
            "TC/ABS : régler pour sortir fort sans patiner, baisser d'un cran quand la sortie est propre."],
    "dtm": ["Freinage très fort et court : attaque franche, relâchement rapide mais pas brutal.",
            "Beaucoup de motricité à gérer : gaz progressifs, l'arrière bouge facilement en sortie lente.",
            "Rotation au lever de pied / frein léger en entrée pour placer la voiture."],
    "proto": ["Appuis aéro : le freinage le plus fort est au début (vitesse haute), relâchement plus rapide en fin de freinage.",
              "Virages rapides : vitesse mini plus haute, confiance dans l'appui, volant très fin.",
              "Virages lents : peu d'appui, la voiture glisse plus — freiner plus tôt, rotation propre, gaz doux."],
}
CAT_NAME = {"gt3": "GT3 / GT", "dtm": "DTM / Touring", "proto": "Proto / monoplace / fort appui", "rally": "Rallye"}
AXES_TRACK = {
    "stop": ("Stop-and-go", ["Freinages en ligne droite, gros écart de vitesse : régularité du point de freinage.",
                             "Tout se joue en sortie : rapport bas correct, gaz tôt et progressifs.", "Ne pas sur-ralentir : vise la vitesse mini du meilleur tour."]),
    "fast": ("Rapide et fluide", ["Vitesse mini élevée : lever / frein léger plutôt que gros freinage.",
                                 "Volant très calme : chaque correction coûte de l'appui.", "Enchaîner : la sortie d'un virage prépare l'entrée du suivant."]),
    "tech": ("Séquences techniques", ["Sacrifier le premier virage pour bien sortir du dernier de la séquence.",
                                     "Placement latéral : regarder deux virages devant.", "Rythme régulier plutôt que vitesse maxi dans chaque virage."]),
}
RALLY_AXES = [
    "Découper la spéciale en sections (~1 km) et répéter la section la plus lente 3 fois avant de refaire la spéciale complète.",
    "Placement du freinage : freine en ligne droite, voiture stable, avant de tourner — surtout sur terre.",
    "Ne pas dérouler trop tôt : garder l'angle jusqu'à voir la sortie, sinon tu élargis et tu lèves.",
    "Rapport de sortie : un rapport plus bas en épingle, ne pas rester en sous-régime.",
    "Épingles : vitesse d'entrée basse, rotation (frein à main si nécessaire), sortie en ligne droite.",
]
RALLY_CARS = {   # pistes de pilotage par voiture (Rally2 / R5 4 roues motrices)
    "i20": ("Hyundai i20 N Rally2", ["Avant précis : on peut porter du frein en entrée pour la faire tourner.",
                                     "Sortie : gaz franc dès la corde, laisser les 4 roues tirer sans lever."]),
    "polo": ("VW Polo GTI R5", ["Voiture stable : profiter de la motricité en sortie, éviter de sur-ralentir.",
                               "Sur terre, transfert de charge net (frein léger) pour faire pivoter avant le virage."]),
    "fabia": ("Škoda Fabia RS Rally2", ["Châssis équilibré : freinage en ligne droite, relâchement progressif jusqu'à la corde.",
                                        "Chercher la régularité : trajectoire identique d'un passage à l'autre."]),
}


def category(car, game):
    c = str(car or "").lower()
    if game == "AC Rally" or re.search(r"rally|r5\b|wrc|rally2", c):
        return "rally"
    if re.search(r"dtm|touring|tcr|btcc|wtcr|class 1", c):
        return "dtm"
    if re.search(r"lmp|lmh|lmdh|hypercar|proto|formula|f1|f2|f3|fr\b|tatuus|dallara|oreca|499p|963|gr010|v-series|valkyrie|monoposto|open wheel", c):
        return "proto"
    return "gt3"


def rally_car(car):
    c = str(car or "").lower()
    for k in RALLY_CARS:
        if k in c:
            return k
    return None


# ------------------------------------------------------------------ outils
def _sd(v):
    v = [x for x in v if x is not None]
    return round(statistics.pstdev(v), 1) if len(v) >= 2 else None


def _mean(v):
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else None


def _at(seg, x):
    """Point de seg (trie par x) le plus proche de la distance x."""
    if not seg:
        return None
    lo, hi = 0, len(seg) - 1
    while lo < hi:
        m = (lo + hi) // 2
        if seg[m]["x"] < x:
            lo = m + 1
        else:
            hi = m
    return seg[lo]


def _prep(pts, total):
    """Points bruts avec x = distance ramenee a la longueur de reference."""
    L = pts[-1]["d"] or 1
    k = total / L
    for p in pts:
        p["x"] = p["d"] * k
    return pts


def _lap_corner(P, c, half, prev_x, next_x):
    """Mesures d'un virage sur un tour (points bruts). c = {entry, apex, exit} en metres (reference)."""
    e, ap, ex = c["e"], c["a"], c["x"]
    lo, hi = max(prev_x, e - 150), min(next_x, ex + 60)
    seg = [p for p in P if lo <= p["x"] <= hi]
    if len(seg) < 6:
        return None
    r = {}
    br = next((p for p in seg if p["x"] <= ap and p["brk"] > 0.15), None)
    apz = [p for p in seg if e - 30 <= p["x"] <= ex + 10] or seg
    mn = min(apz, key=lambda p: p["spd"])
    r["vmin"] = round(mn["spd"], 1)
    r["apx"] = round(mn["x"] - ap, 1)
    r["gear"] = int(mn.get("gear") or 0)
    ve = _at(seg, ex)
    r["vex"] = round(ve["spd"], 1) if ve else None
    if br:
        i0 = seg.index(br)
        rel = next((p for p in seg[i0:] if p["brk"] < 0.05), seg[-1])
        pk = max(p["brk"] for p in seg[i0:seg.index(rel) + 1])
        last_hi = max((p for p in seg[i0:seg.index(rel) + 1] if p["brk"] >= pk * 0.9), key=lambda p: p["x"])
        r.update(bp=round(ap - br["x"], 1), bdist=round(rel["x"] - br["x"], 1), bpk=round(pk, 2),
                 rel=round(rel["t"] - last_hi["t"], 2), ven=round(br["spd"], 1))
    else:
        v0 = _at(seg, e)
        r.update(bp=None, bdist=0, bpk=0, rel=None, ven=round(v0["spd"], 1) if v0 else None)
    # roue libre (ni frein ni gaz) entre l'entree et la sortie
    zone = [p for p in seg if e - 20 <= p["x"] <= ex]
    coast = 0.0
    for a, b in zip(zone, zone[1:]):
        if a["brk"] < 0.05 and a["thr"] < 0.08 and a["spd"] > 15:
            coast += b["x"] - a["x"]
    r["coast"] = round(coast)
    # micro-levers apres la corde jusqu'au plein gaz
    after = [p for p in seg if p["x"] >= mn["x"]]
    lifts, peak, on = 0, 0.0, None
    for p in after:
        if on is None and p["thr"] > 0.5:
            on = p["x"] - mn["x"]
        if p["thr"] < peak - 0.15 and peak > 0.3:
            lifts += 1
            peak = p["thr"]
        peak = max(peak, p["thr"])
        if p["thr"] >= 0.95:
            break
    r["lifts"], r["thrOn"] = lifts, None if on is None else round(on)
    # volant (degres) : maxi, corrections (inversions de sens >= 3 deg), contre-braquage
    sw = [p for p in seg if e <= p["x"] <= ex + 20]
    deg = [p["str"] * half for p in sw]
    if deg:
        sgn = 1 if sum(deg) >= 0 else -1
        r["steer"] = round(max(abs(d) for d in deg))
        corr, ext, dirn = 0, deg[0], 0
        for d in deg[1:]:
            if dirn >= 0 and d < ext - 3:
                if dirn > 0:
                    corr += 1
                dirn, ext = -1, d
            elif dirn <= 0 and d > ext + 3:
                if dirn < 0:
                    corr += 1
                dirn, ext = 1, d
            else:
                ext = max(ext, d) if dirn >= 0 else min(ext, d)
        r["corr"] = max(0, corr - 1)                       # entree + deroule = normal
        r["counter"] = 1 if any(d * sgn < -8 for d in deg[len(deg) // 4:]) else 0
    else:
        r.update(steer=None, corr=0, counter=0)
    t0, t1 = _at(seg, lo), _at(seg, hi)
    r["time"] = round(t1["t"] - t0["t"], 3) if t0 and t1 else None
    r["pos"] = (mn["px"], mn["pz"]) if mn.get("px") is not None else None
    return r


# ------------------------------------------------------------------ coach
class Coaching:
    def __init__(self, base, train, folder=None, rigs_fn=None):
        self.base, self.train, self.rigs_fn = base, train, rigs_fn
        self.folder = folder or train.folder
        self.path = os.path.join(base, "coaching.json")
        self.lock = threading.Lock()
        self.cache = {}
        try:
            self.state = json.load(open(self.path, encoding="utf-8"))
        except Exception:
            self.state = {}
        self.state.setdefault("days", {})
        self.state.setdefault("cfg", {"lock": 540, "rim": 34.5, "n": 8})
        self.state["cfg"].setdefault("auto", True)          # rotation = celle du profil Pit House charge pour ce jeu
        self.state.setdefault("rig", {})

    def _save(self):
        try:
            with self.lock:
                json.dump(self.state, open(self.path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass

    def set_cfg(self, c):
        cfg = self.state["cfg"]
        for k, lo, hi in (("lock", 180, 2520), ("rim", 20, 45), ("n", 3, 15)):
            if k in c:
                try:
                    cfg[k] = max(lo, min(hi, float(c[k])))
                except (TypeError, ValueError):
                    pass
        cfg["n"] = int(cfg["n"])
        if "auto" in c:
            cfg["auto"] = bool(c["auto"])
        self.cache.clear()
        self._save()
        return {"ok": True, "cfg": cfg}

    def lock_for(self, game):
        """Rotation du volant pour ce jeu : celle du dernier profil Pit House charge (Profils volant), sinon le reglage manuel."""
        cfg = self.state["cfg"]
        if cfg.get("auto", True) and self.rigs_fn:
            try:
                R = self.rigs_fn()
                L = getattr(R, "last", None) if R else None
                if L and L.get("game") and self.state["rig"].get(L["game"]) != L.get("cat"):
                    self.state["rig"][L["game"]] = L["cat"]          # on retient le profil de chaque jeu
                    self._save()
                cat = self.state["rig"].get(game)
                if R and cat:
                    p = R.profile(game, cat)
                    ang = p.get("gameAngle") or p.get("angle")
                    if ang:
                        return float(ang), "Profil Pit House %s · %s" % (game, cat.upper())
            except Exception:
                pass
        return float(cfg["lock"]), "Réglage manuel"

    # -------------------------------------------------------------- donnees
    def _items(self, game=None):
        its = [x for x in self.train.items() if x["game"] in GAMES]
        return [x for x in its if not game or x["game"] == game]

    def groups(self):
        """Circuits / speciales x voitures disponibles (RaceRoom, LMU, AC Rally), le plus recent d'abord."""
        g = {}
        for x in self._items():
            k = (x["game"], x["tk"], x["ck"])
            o = g.setdefault(k, {"game": x["game"], "track": x["track"], "car": pretty(x["car"]), "tk": x["tk"], "ck": x["ck"],
                                 "disc": x["disc"], "n": 0, "best": None, "last": 0})
            o["n"] += 1
            o["best"] = x["time"] if o["best"] is None else min(o["best"], x["time"])
            o["last"] = max(o["last"], x["at"])
        out = sorted(g.values(), key=lambda o: -o["last"])
        for o in out:
            o["cat"] = category(o["car"], o["game"])
        return out

    def _group(self, game, tk, ck):
        return sorted([x for x in self._items(game) if x["tk"] == tk and x["ck"] == ck], key=lambda x: x["at"])

    def analyse(self, game, tk, ck, upto=None):
        """Analyse des N derniers tours / passages (jusqu'a `upto` = horodatage) contre le meilleur."""
        its = self._group(game, tk, ck)
        if upto:
            its = [x for x in its if x["at"] <= upto]
        if not its:
            return {"error": "Aucun tour pour ce circuit / cette voiture"}
        cfg = self.state["cfg"]
        rally = its[0]["disc"] == "rally"
        N = min(cfg["n"], 5) if rally else cfg["n"]
        last = its[-N:]
        best = min(its, key=lambda x: x["time"])
        lock, lsrc = self.lock_for(game)
        key = (best["ref"], tuple(x["ref"] for x in last), lock)
        if key in self.cache:
            return self.cache[key]
        half = lock / 2
        _, pb = analysis.load(self.folder, best["ref"])
        if not pb or len(pb) < 50:
            return {"error": "Tour de référence illisible"}
        total = pb[-1]["d"]
        B = analysis._resample(pb, total)
        cs = analysis._corners(B)
        if not cs:
            return {"error": "Pas de virage détecté"}
        trk, _src = analysis._track(B)
        C = [{"e": c["entry"] * STEP, "a": c["apex"] * STEP, "x": c["exit"] * STEP,
              "dir": analysis._dir(B, c), "vref": round(B[c["apex"]]["spd"])} for c in cs]
        laps = []
        refs = [best] + [x for x in last if x["ref"] != best["ref"]]
        for it in refs:
            _, P = analysis.load(self.folder, it["ref"]) if it is not best else (None, pb)
            if not P or len(P) < 50:
                continue
            P = _prep(P, total)
            row = []
            for k, c in enumerate(C):
                px = C[k - 1]["a"] if k else 0
                nx = C[k + 1]["e"] if k + 1 < len(C) else total
                row.append(_lap_corner(P, c, half, px, nx))
            laps.append({"ref": it["ref"], "time": it["time"], "at": it["at"], "best": it is best, "c": row,
                         "trace": self._trace(P, total, half) if (it is best or it is last[-1]) else None})
        ref = laps[0]
        recent = [l for l in laps if l["ref"] in {x["ref"] for x in last}]
        corners = []
        for k, c in enumerate(C):
            R = ref["c"][k] or {}
            rows = [l["c"][k] for l in recent if l["c"][k]]
            if not rows:
                continue
            bt = min((r["time"] for r in rows + [R] if r.get("time")), default=None)
            loss = round(_mean([r["time"] - bt for r in rows if r.get("time")]) or 0, 3) if bt else 0
            dev = []
            if R.get("pos"):
                dev = [math.dist(r["pos"], R["pos"]) for r in rows if r.get("pos")]
            o = {"n": k + 1, "dir": c["dir"], "e": round(c["e"]), "a": round(c["a"]), "x": round(c["x"]), "vref": c["vref"],
                 "ref": {kk: R.get(kk) for kk in ("bp", "bdist", "rel", "ven", "vmin", "vex", "gear", "coast", "lifts", "steer", "corr")},
                 "avg": {kk: (round(_mean([r.get(kk) for r in rows]), 1) if _mean([r.get(kk) for r in rows]) is not None else None)
                         for kk in ("bp", "bdist", "rel", "ven", "vmin", "vex", "coast", "lifts", "steer", "corr")},
                 "sd": {"bp": _sd([r.get("bp") for r in rows]), "vmin": _sd([r["vmin"] for r in rows]), "line": _sd(dev) if dev else None,
                        "apx": _sd([r["apx"] for r in rows])},
                 "lineDev": round(_mean(dev), 1) if dev else None, "loss": loss, "laps": len(rows)}
            o["errs"] = self._detect(o, rows, R, rally)
            if o["ref"]["steer"] is not None:
                o["ref"]["rim"] = round(o["ref"]["steer"] / 360 * math.pi * cfg["rim"], 1)
            if o["avg"]["steer"] is not None:
                o["avg"]["rim"] = round(o["avg"]["steer"] / 360 * math.pi * cfg["rim"], 1)
            corners.append(o)
        times = [x["time"] for x in last]
        res = {"game": game, "track": its[-1]["track"], "car": pretty(its[-1]["car"]), "disc": its[0]["disc"], "rally": rally,
               "cat": category(its[-1]["car"], game), "n": len(recent), "best": best["time"], "bestRef": best["ref"],
               "times": [{"t": x["time"], "at": x["at"], "ref": x["ref"]} for x in last],
               "reg": {"lap": _sd(times), "spread": round(max(times) - min(times), 3) if len(times) > 1 else None,
                       "bp": round(_mean([c["sd"]["bp"] for c in corners]) or 0, 1),
                       "vmin": round(_mean([c["sd"]["vmin"] for c in corners]) or 0, 1),
                       "line": round(_mean([c["sd"]["line"] for c in corners]) or 0, 1) if any(c["sd"]["line"] for c in corners) else None},
               "corners": corners, "map": [[round(p[0], 1), round(p[1], 1)] for p in trk[::2]] if trk else None, "mapStep": STEP * 2,
               "trace": {"best": ref["trace"], "last": laps[-1]["trace"] if len(laps) > 1 else None},
               "cfg": cfg, "lock": lock, "lockSrc": lsrc}
        res["track_type"] = self._track_type(corners, total)
        res["prio"] = self._priority(corners)
        res["axes"] = self._axes(res)
        if rally:
            res["sections"] = self._sections(corners, total)
        if len(self.cache) > 30:
            self.cache.clear()
        self.cache[key] = res
        return res

    @staticmethod
    def _trace(P, total, half, step=5.0):
        """Courbes sur la distance (tous les 5 m) : vitesse, gaz, frein, volant (deg), rapport, temps."""
        out = {"spd": [], "thr": [], "brk": [], "str": [], "gear": [], "t": []}
        j, n = 0, int(total // step)
        for i in range(n + 1):
            x = i * step
            while j < len(P) - 2 and P[j + 1]["x"] < x:
                j += 1
            p = P[j]
            out["spd"].append(round(p["spd"]))
            out["thr"].append(round(p["thr"] * 100))
            out["brk"].append(round(p["brk"] * 100))
            out["str"].append(round(p["str"] * half))
            out["gear"].append(int(p.get("gear") or 0))
            out["t"].append(round(p["t"] - P[0]["t"], 2))
        return out

    @staticmethod
    def _detect(o, rows, R, rally):
        """Erreurs de ce virage sur les derniers tours : [{code, n, txt}] (n = nombre de tours concernes)."""
        errs, L = [], len(rows)
        tol = 12 if rally else 6
        cnt = lambda f: sum(1 for r in rows if f(r))
        if o["sd"]["bp"] is not None and o["sd"]["bp"] > tol and cnt(lambda r: r.get("bp") is not None) >= 3:
            errs.append(("frein_irr", L, "écart-type %.0f m" % o["sd"]["bp"]))
        if R.get("bp") is not None and R.get("vmin"):
            n = cnt(lambda r: r.get("bp") is not None and r["bp"] > R["bp"] + 15 and r["vmin"] <= R["vmin"] + 1)
            if n:
                errs.append(("frein_tot", n, "freine %d m plus tôt que ton meilleur" % round(o["avg"]["bp"] - R["bp"])))
            n = cnt(lambda r: r.get("bp") is not None and r["bp"] < R["bp"] - 10 and r["vmin"] < R["vmin"] - 3)
            if n:
                errs.append(("frein_tard", n, "freinage tardif puis corde manquée"))
        n = cnt(lambda r: r.get("rel") is not None and r.get("bpk", 0) > 0.5 and r["rel"] < 0.25 and (not R.get("vmin") or r["vmin"] < R["vmin"]))
        if n:
            errs.append(("relache", n, "relâché en moins de 0,25 s"))
        n = cnt(lambda r: r["coast"] > (25 if rally else 15))
        if n:
            errs.append(("hesite", n, "%d m de roue libre en moyenne" % round(o["avg"]["coast"])))
        n = cnt(lambda r: r["lifts"] >= 1)
        if n:
            errs.append(("levee", n, "relevé du pied en sortie"))
        n = cnt(lambda r: r["counter"])
        if n:
            errs.append(("survirage", n, "contre-braquage"))
        n = cnt(lambda r: r["corr"] >= 2)
        if n:
            errs.append(("corrections", n, "%.1f corrections par passage" % o["avg"]["corr"]))
        if R.get("steer") and R.get("vmin"):
            n = cnt(lambda r: r.get("steer") and r["steer"] > R["steer"] * 1.18 + 5 and r["vmin"] <= R["vmin"] + 0.5 and not r["counter"])
            if n:
                errs.append(("sousvirage", n, "plus d'angle volant (%d° vs %d°) pour moins de vitesse" % (o["avg"]["steer"] or 0, R["steer"])))
        if R.get("gear"):
            n = cnt(lambda r: r["gear"] and r["gear"] != R["gear"] and (r.get("vex") or 0) < (R.get("vex") or 0) - 2)
            if n:
                errs.append(("rapport", n, "rapport %d au lieu de %d à la corde" % (
                    statistics.mode([r["gear"] for r in rows if r["gear"] != R["gear"]] or [0]), R["gear"])))
        out = []
        for code, n, txt in errs:
            if n * 2 >= L or code == "frein_irr":           # au moins 1 tour sur 2 : erreur recurrente
                out.append({"code": code, "n": n, "of": L, "lbl": ERR[code][0], "txt": txt})
        return out

    @staticmethod
    def _priority(corners):
        """Correction prioritaire = type d'erreur qui coute le plus de temps (perte des virages ou elle apparait)."""
        cost = {}
        for c in corners:
            for e in c["errs"]:
                w = max(0.02, c["loss"]) * e["n"] / max(1, e["of"])
                k = cost.setdefault(e["code"], {"cost": 0, "corners": []})
                k["cost"] += w
                k["corners"].append(c["n"])
        if not cost:
            return None
        code = max(cost, key=lambda k: cost[k]["cost"])
        lbl, theme, tip, block = ERR[code]
        cs = sorted(cost[code]["corners"], key=lambda n: -next(c["loss"] for c in corners if c["n"] == n))[:3]
        return {"code": code, "lbl": lbl, "theme": theme, "tip": tip, "block": block, "corners": cs, "cost": round(cost[code]["cost"], 2),
                "others": [{"code": k, "lbl": ERR[k][0], "cost": round(v["cost"], 2)} for k, v in sorted(cost.items(), key=lambda kv: -kv[1]["cost"]) if k != code][:3]}

    @staticmethod
    def _track_type(corners, total):
        if not corners:
            return None
        km = max(0.5, total / 1000)
        slow = sum(1 for c in corners if c["vref"] < 90) / len(corners)
        mean_v = sum(c["vref"] for c in corners) / len(corners)
        dens = len(corners) / km
        if dens > 4.5 and slow < 0.6:
            k = "tech"
        elif slow >= 0.45:
            k = "stop"
        elif mean_v >= 125:
            k = "fast"
        else:
            k = "tech" if dens > 3.5 else "stop"
        return {"key": k, "lbl": AXES_TRACK[k][0], "dens": round(dens, 1), "vmean": round(mean_v)}

    def _axes(self, res):
        out = {"global": AXES_GLOBAL}
        cat = res["cat"]
        if cat == "rally":
            out["cat"] = {"lbl": CAT_NAME["rally"], "tips": RALLY_AXES}
            rc = rally_car(res["car"])
            if rc:
                out["car"] = {"lbl": RALLY_CARS[rc][0], "tips": RALLY_CARS[rc][1]}
        else:
            out["cat"] = {"lbl": CAT_NAME[cat], "tips": AXES_CAT[cat]}
            if res.get("track_type"):
                k = res["track_type"]["key"]
                out["track"] = {"lbl": AXES_TRACK[k][0], "tips": AXES_TRACK[k][1]}
        return out

    @staticmethod
    def _sections(corners, total):
        """Speciale decoupee en sections d'environ 1 km : perte, profil (epingles / rapide / mixte), virages."""
        n = max(1, round(total / 1000))
        L = total / n
        out = []
        for i in range(n):
            cs = [c for c in corners if i * L <= c["a"] < (i + 1) * L]
            if not cs:
                out.append({"i": i + 1, "from": round(i * L), "to": round((i + 1) * L), "loss": 0, "prof": "ligne droite", "corners": []})
                continue
            hp = sum(1 for c in cs if c["vref"] < 50)
            fast = sum(1 for c in cs if c["vref"] >= 100)
            prof = "épingles" if hp >= max(1, len(cs) / 3) else "rapide" if fast > len(cs) / 2 else "mixte"
            errs = {}
            for c in cs:
                for e in c["errs"]:
                    errs[e["lbl"]] = errs.get(e["lbl"], 0) + 1
            out.append({"i": i + 1, "from": round(i * L), "to": round((i + 1) * L), "loss": round(sum(c["loss"] for c in cs), 2),
                        "prof": prof, "corners": [c["n"] for c in cs], "errs": sorted(errs, key=lambda k: -errs[k])[:2]})
        worst = max(out, key=lambda s: s["loss"]) if out else None
        if worst and worst["loss"] > 0:
            worst["repeat"] = True
        return out

    # -------------------------------------------------------------- boucle journaliere
    @staticmethod
    def _today():
        return datetime.date.today()

    def today(self, game=None, tk=None, ck=None):
        """Theme du jour, virages cibles, objectif mesurable, statut apres chaque tour, bloc correctif."""
        d = self._today()
        key = d.isoformat()
        theme = WEEK[d.weekday()]
        G = self.groups()
        week = [{"day": DAYS[i], "theme": WEEK[i], "lbl": THEMES[WEEK[i]][0] if WEEK[i] in THEMES else "Course / spéciales",
                 "today": i == d.weekday()} for i in range(7)]
        if not (game and tk and ck):
            if not G:
                return {"date": key, "day": DAYS[d.weekday()], "theme": theme, "week": week,
                        "lbl": week[d.weekday()]["lbl"], "error": "Aucun tour RaceRoom / LMU / AC Rally enregistré"}
            g0 = G[0]
            game, tk, ck = g0["game"], g0["tk"], g0["ck"]
        D = self.state["days"].get(key) or {}
        res = {"date": key, "day": DAYS[d.weekday()], "theme": theme, "game": game, "tk": tk, "ck": ck, "week": week}
        if theme == "race":
            res["lbl"] = "Course / spéciales"
            res["plan"] = ["Échauffement : 3 tours / 1 passage sans chrono", "Course ou rallye : applique la consigne du bilan de vendredi",
                           "Après : regarde l'analyse, une seule chose à retenir"]
            fri = self.friday()
            res["consigne"] = fri.get("weekend")
            if d.weekday() == 6:
                res["sunday"] = self.sunday()
            return res
        A = self.analyse(game, tk, ck)
        res["lbl"] = THEMES[theme][0]
        if A.get("error"):
            res["error"] = A["error"]
            return res
        codes = THEMES[theme][1]
        # virages cibles : ceux ou le theme du jour coute le plus (sinon les 3 plus grosses pertes)
        tgt = sorted([c for c in A["corners"] if any(e["code"] in codes for e in c["errs"])], key=lambda c: -c["loss"])[:3]
        if not tgt:
            tgt = sorted(A["corners"], key=lambda c: -c["loss"])[:3]
        if D.get("targets") and D.get("tk") == tk and D.get("ck") == ck:
            keep = [c for c in A["corners"] if c["n"] in D["targets"]]
            tgt = keep or tgt
        T = [c["n"] for c in tgt]
        obj = self._objective(theme, A, tgt)
        # statut sur les tours d'AUJOURD'HUI
        t0 = time.mktime(d.timetuple())
        its = [x for x in self._group(game, tk, ck) if x["at"] >= t0]
        need = 3 if A["rally"] else 5
        status = {"laps": len(its), "need": need}
        if len(its) >= 2:
            At = self._analyse_set(game, tk, ck, its[-need:])
            if At:
                ctg = [c for c in At["corners"] if c["n"] in T]
                status.update(self._check(theme, ctg, A, tgt))
                status["last"] = its[-1]["time"]
                status["ref"] = A["best"]
                status["gap"] = round(its[-1]["time"] - A["best"], 3)
                # bloc correctif : erreur prioritaire du theme sur les tours du jour
                pr = self._priority([c for c in At["corners"] if c["n"] in T])
                if pr and pr["theme"] == theme:
                    status["block"] = pr
        validated = status.get("ok") and len(its) >= need
        if validated and not D.get("validated"):
            D.update(validated=int(time.time()))
        D.update(theme=theme, game=game, tk=tk, ck=ck, targets=T, obj=obj["txt"], val=status.get("val"))
        self.state["days"][key] = D
        self._save()
        res.update(targets=[{"n": c["n"], "dir": c["dir"], "loss": c["loss"], "errs": [e["lbl"] for e in c["errs"]]} for c in tgt],
                   obj=obj, status=status, validated=bool(D.get("validated")), track=A["track"], car=A["car"],
                   plan=["Échauffement : %s" % ("1 passage sans chrono" if A["rally"] else "3 tours à 90 %"),
                         "Blocs de %s, UN réglage à la fois : %s" % ("1 passage" if A["rally"] else "5 tours", obj["block"]),
                         "Après chaque bloc : regarde le statut ci-dessous et le bloc correctif", "Objectif validé = on s'arrête, thème suivant demain"],
                   prio=A["prio"])
        return res

    def _analyse_set(self, game, tk, ck, its):
        """Analyse limitee a une liste de tours (ceux du jour) contre le meilleur de tous les temps."""
        cfg = self.state["cfg"]
        old = cfg["n"]
        try:
            cfg["n"] = len(its)
            return self.analyse(game, tk, ck, upto=its[-1]["at"]) if its else None
        finally:
            cfg["n"] = old

    @staticmethod
    def _objective(theme, A, tgt):
        r = A["rally"]
        names = ", ".join("V%d" % c["n"] for c in tgt)
        if theme == "frein":
            g = 10 if r else 5
            return {"key": "bp_sd", "goal": g, "txt": "Écart-type du point de freinage ≤ %d m sur %s" % (g, names), "block": ERR["frein_irr"][3]}
        if theme == "relache":
            return {"key": "rel", "goal": 0.4, "txt": "Relâchement du frein ≥ 0,4 s sur %s, 4 tours sur 5" % names, "block": ERR["relache"][3]}
        if theme == "gaz":
            g = 15 if r else 8
            return {"key": "coast", "goal": g, "txt": "Roue libre ≤ %d m et 0 micro-lever sur %s" % (g, names), "block": ERR["hesite"][3]}
        if theme == "volant":
            return {"key": "corr", "goal": 1, "txt": "≤ 1 correction volant et 0 contre-braquage sur %s" % names, "block": ERR["corrections"][3]}
        return {"key": "gear", "goal": 0, "txt": "Rapport de référence à la corde et vitesse de sortie ≥ référence - 2 km/h sur %s" % names,
                "block": ERR["rapport"][3]}

    @staticmethod
    def _check(theme, ctg, A, tgt):
        if not ctg:
            return {"ok": False, "val": None, "msg": "Roule sur ce circuit / cette spéciale pour mesurer"}
        if theme == "frein":
            v = _mean([c["sd"]["bp"] for c in ctg])
            g = 10 if A["rally"] else 5
            return {"ok": v is not None and v <= g, "val": None if v is None else round(v, 1), "unit": "m",
                    "msg": "Écart-type freinage %.1f m (objectif ≤ %d)" % (v or 0, g)}
        if theme == "relache":
            v = _mean([c["avg"]["rel"] for c in ctg])
            return {"ok": v is not None and v >= 0.4, "val": None if v is None else round(v, 2), "unit": "s",
                    "msg": "Relâchement moyen %.2f s (objectif ≥ 0,40)" % (v or 0)}
        if theme == "gaz":
            v = _mean([c["avg"]["coast"] for c in ctg])
            lifts = sum(c["avg"]["lifts"] or 0 for c in ctg)
            g = 15 if A["rally"] else 8
            return {"ok": v is not None and v <= g and lifts < 0.25, "val": None if v is None else round(v), "unit": "m",
                    "msg": "Roue libre %d m, micro-levers %.1f (objectif ≤ %d m, 0)" % (v or 0, lifts, g)}
        if theme == "volant":
            v = _mean([c["avg"]["corr"] for c in ctg])
            cs = sum(1 for c in ctg for e in c["errs"] if e["code"] == "survirage")
            return {"ok": v is not None and v <= 1 and not cs, "val": None if v is None else round(v, 1), "unit": "",
                    "msg": "%.1f correction(s) par virage, contre-braquages : %d (objectif ≤ 1, 0)" % (v or 0, cs)}
        bad = sum(1 for c in ctg for e in c["errs"] if e["code"] == "rapport")
        return {"ok": not bad, "val": bad, "unit": "", "msg": "Virages avec mauvais rapport : %d (objectif 0)" % bad}

    # -------------------------------------------------------------- bilans
    def _week_items(self, start, end):
        t0, t1 = time.mktime(start.timetuple()), time.mktime(end.timetuple())
        return [x for x in self._items() if t0 <= x["at"] < t1]

    def _summary(self, its):
        """Regularite + erreurs recurrentes par zone sur un lot de tours (groupes par circuit / voiture)."""
        g = {}
        for x in its:
            g.setdefault((x["game"], x["tk"], x["ck"]), []).append(x)
        regs, zones, codes, n = [], {}, {}, 0
        for (game, tk, ck), lst in sorted(g.items(), key=lambda kv: -len(kv[1])):
            if len(lst) < 2:
                continue
            A = self._analyse_set(game, tk, ck, lst[-10:])
            if not A or A.get("error"):
                continue
            n += len(lst)
            regs.append({"track": A["track"], "car": A["car"], "game": game, "laps": len(lst), "lap": A["reg"]["lap"], "spread": A["reg"]["spread"],
                         "bp": A["reg"]["bp"], "vmin": A["reg"]["vmin"], "best": min(x["time"] for x in lst)})
            for c in A["corners"]:
                for e in c["errs"]:
                    z = "%s · V%d" % (A["track"], c["n"])
                    zones.setdefault((z, e["lbl"]), 0)
                    zones[(z, e["lbl"])] += e["n"]
                    codes[e["code"]] = codes.get(e["code"], 0) + e["n"] * max(0.02, c["loss"])
        return {"laps": n, "reg": regs[:6], "zones": [{"zone": z, "err": l, "n": v} for (z, l), v in sorted(zones.items(), key=lambda kv: -kv[1])[:6]],
                "codes": codes}

    def friday(self):
        """Bilan du vendredi : regularite, erreurs recurrentes par zone, point fort valide, point a surveiller, consigne week-end."""
        d = self._today()
        mon = d - datetime.timedelta(days=d.weekday())
        fri = mon + datetime.timedelta(days=4)
        S = self._summary(self._week_items(mon, fri + datetime.timedelta(days=1)))
        days = [{"day": DAYS[i], "date": (mon + datetime.timedelta(days=i)).isoformat()} for i in range(5)]
        val = []
        for x in days:
            D = self.state["days"].get(x["date"]) or {}
            x.update(theme=D.get("theme") or WEEK[DAYS.index(x["day"])], lbl=THEMES.get(D.get("theme") or WEEK[DAYS.index(x["day"])], ("",))[0],
                     validated=bool(D.get("validated")), val=D.get("val"), obj=D.get("obj"))
            if x["validated"]:
                val.append(x["lbl"])
        th_cost = {}
        for code, v in S["codes"].items():
            th_cost[ERR[code][1]] = th_cost.get(ERR[code][1], 0) + v
        watch = max(S["codes"], key=lambda k: S["codes"][k]) if S["codes"] else None
        strong = val[0] if val else (THEMES[min(THEMES, key=lambda t: th_cost.get(t, 0))][0] if S["laps"] else None)
        res = {"from": mon.isoformat(), "to": fri.isoformat(), "days": days, "laps": S["laps"], "reg": S["reg"], "zones": S["zones"],
               "strong": strong, "strongWhy": "objectif validé dans la semaine" if val else "erreur la moins fréquente",
               "watch": ERR[watch][0] if watch else None, "watchTip": ERR[watch][2] if watch else None,
               "weekend": ("Week-end : %s — %s" % (ERR[watch][0].lower(), ERR[watch][2])) if watch else
                          "Week-end : roule à 95 %, vise la régularité plutôt que le chrono.",
               "isFriday": d.weekday() == 4}
        self.state.setdefault("friday", {})[mon.isoformat()] = {"watch": watch, "codes": S["codes"], "laps": S["laps"]}
        self._save()
        return res

    def sunday(self):
        """Suivi du dimanche soir : le point a surveiller du vendredi s'est-il ameliore ce week-end ?"""
        d = self._today()
        mon = d - datetime.timedelta(days=d.weekday())
        sat = mon + datetime.timedelta(days=5)
        F = (self.state.get("friday") or {}).get(mon.isoformat())
        if not F:
            self.friday()
            F = self.state["friday"][mon.isoformat()]
        S = self._summary(self._week_items(sat, sat + datetime.timedelta(days=2)))
        w = F.get("watch")
        if not S["laps"]:
            return {"laps": 0, "msg": "Pas de tour ce week-end sur RaceRoom / LMU / AC Rally."}
        rate_f = F["codes"].get(w, 0) / max(1, F["laps"]) if w else 0
        rate_w = S["codes"].get(w, 0) / max(1, S["laps"]) if w else 0
        better = w and rate_w < rate_f * 0.8
        return {"laps": S["laps"], "watch": ERR[w][0] if w else None, "before": round(rate_f, 3), "after": round(rate_w, 3), "better": bool(better),
                "msg": (("%s : en progrès ce week-end (moins fréquent)." if better else "%s : encore présent ce week-end — on le reprend lundi.") % ERR[w][0])
                if w else "Week-end propre, pas d'erreur récurrente.", "zones": S["zones"][:3]}

    def pack(self, top=8):
        """Coaching lisible sur le telephone sans le PC : planning, jour, bilans, analyses des derniers circuits / speciales."""
        G = self.groups()
        out = {"groups": G, "cfg": self.state["cfg"], "today": {}, "analyse": {}, "made": int(time.time())}
        out["today"][""] = self.today()
        for g in G[:top]:
            k = "%s|%s|%s" % (g["game"], g["tk"], g["ck"])
            try:
                out["analyse"][k] = self.analyse(g["game"], g["tk"], g["ck"])
                out["today"][k] = self.today(g["game"], g["tk"], g["ck"])
            except Exception as e:
                out["analyse"][k] = {"error": str(e)}
        for f in ("friday", "sunday"):
            try:
                out[f] = getattr(self, f)()
            except Exception:
                out[f] = None
        return out
