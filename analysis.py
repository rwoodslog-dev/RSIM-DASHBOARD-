# RSIM - analyse de pilotage (facon RaceData) : compare ton tour / ta speciale a une reference, virage par virage,
# montre ou le temps se perd et dit quoi changer. Tout est calcule sur le PC, sans internet.
import math
import os
import re

import recorder

STEP = 5.0          # metres entre deux points de comparaison


# ------------------------------------------------------------------ chargement en un format commun
def _geo(p, px, pz, hd):
    """Position (x, z) et cap (en sinus / cosinus pour pouvoir interpoler) ; None si le jeu ne les donne pas."""
    p["px"], p["pz"] = px, pz
    p["hs"], p["hc"] = (math.sin(hd), math.cos(hd)) if hd is not None else (None, None)
    return p


def _from_lap(j):
    ch = j.get("ch") or {}
    n = len(ch.get("t") or [])
    g = lambda k, i: (ch.get(k) or [None] * n)[i] if len(ch.get(k) or []) == n else None
    pts = []
    for i in range(n):
        pts.append(_geo({"t": ch["t"][i], "d": ch["d"][i], "spd": ch["spd"][i] or 0, "thr": ch["thr"][i] or 0, "brk": ch["brk"][i] or 0,
                         "str": ch["str"][i] or 0, "gear": ch["gear"][i] or 0}, g("px", i), g("pz", i), g("hd", i)))
    return pts


def _from_run(j):
    tele = j.get("tele") or []
    pts, dist, prev = [], 0.0, None
    started = False
    for t, f in tele:
        spd = f.get("speed") or 0
        if not started:
            if spd < 2:
                continue
            started, t0 = True, t
        if prev is not None:
            dist += max(0.0, (spd + prev[1]) / 2 / 3.6) * max(0.0, t - prev[0])
        prev = (t, spd)
        pts.append(_geo({"t": t - t0, "d": dist, "spd": spd, "thr": f.get("throttle") or 0, "brk": f.get("brake") or 0,
                         "str": f.get("steer") or 0, "gear": f.get("gear") or 0}, f.get("posX"), f.get("posZ"), f.get("heading")))
    while pts and pts[-1]["spd"] < 2:          # arret apres l'arrivee
        pts.pop()
    return pts


def load(folder, ref):
    """ref = "lap:<session>/<fichier>" ou "run:<fichier>". Renvoie (infos, points)."""
    if ref.startswith("lap:"):
        sid, fn = ref[4:].split("/", 1)
        if ".." in sid or "/" in sid or "\\" in sid or not re.match(r"^lap_\d+\.json$", fn):
            return None, None
        j = recorder.load_json(os.path.join(folder, sid, fn))
        if not j:
            return None, None
        info = {"id": ref, "kind": "Tour", "car": j.get("car", ""), "track": j.get("track", ""), "game": j.get("game", ""), "time": j.get("time"), "label": "Tour %s" % j.get("n", "")}
        return info, _from_lap(j)
    if ref.startswith("run:"):
        fn = ref[4:]
        if not re.match(r"^[\w\-. ]+\.json$", fn) or ".." in fn:
            return None, None
        j = recorder.load_json(os.path.join(folder, "runs", fn))
        if not j:
            return None, None
        pts = _from_run(j)
        info = {"id": ref, "kind": "Spéciale", "car": j.get("car", ""), "track": j.get("track", ""), "game": j.get("game", ""),
                "time": round(pts[-1]["t"], 3) if pts else None, "label": fn[:16].replace("_", " ")}
        return info, pts
    return None, None


def listing(folder):
    out = []
    for sid in sorted(os.listdir(folder), reverse=True) if os.path.isdir(folder) else []:
        s = recorder.load_json(os.path.join(folder, sid, "session.json"))
        if not s:
            continue
        for l in s.get("laps", []):
            out.append({"id": "lap:%s/%s" % (sid, l["file"]), "kind": "Tour", "car": s.get("car", ""), "track": s.get("track", ""),
                        "time": l.get("time"), "valid": l.get("valid", True), "at": l.get("at"), "owner": s.get("owner")})
    rdir = os.path.join(folder, "runs")
    if os.path.isdir(rdir):
        for fn in sorted(os.listdir(rdir), reverse=True):
            if not fn.endswith(".json"):
                continue
            inf = run_info(folder, fn) or {}                  # chrono depart lance -> arrivee (pas le temps a l'arret)
            out.append({"id": "run:" + fn, "kind": "Spéciale", "car": inf.get("car", ""), "track": inf.get("track", ""), "game": inf.get("game", ""),
                        "time": inf.get("time"), "valid": True, "at": inf.get("at", 0)})
    return out


_RUN_CACHE = {}


def run_info(folder, fn):
    """Temps (depart lance -> arrivee) et distance d'un run ; garde en memoire tant que le fichier ne change pas."""
    p = os.path.join(folder, "runs", fn)
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return None
    c = _RUN_CACHE.get(fn)
    if c and c[0] == mt:
        return c[1]
    j = recorder.load_json(p) or {}
    if j.get("dist") is not None and j.get("time") is not None:
        inf = {"time": j["time"], "dist": j["dist"]}
    else:
        pts = _from_run(j)
        inf = {"time": round(pts[-1]["t"], 3) if pts else None, "dist": round(pts[-1]["d"]) if pts else 0}
    inf.update(game=j.get("game", ""), car=j.get("car", ""), track=j.get("track", ""), at=int(j.get("start") or 0))
    _RUN_CACHE[fn] = (mt, inf)
    return inf


def stages(folder):
    """Mode Rally : speciales -> voitures -> runs (complet = >= 97 % de la plus longue distance faite sur cette speciale)."""
    rdir = os.path.join(folder, "runs")
    runs = []
    for fn in sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []:
        if fn.endswith(".json"):
            inf = run_info(folder, fn)
            if inf and inf["time"]:
                runs.append(dict(inf, id="run:" + fn))
    out = {}
    for r_ in runs:
        out.setdefault((r_["game"], r_["track"]), []).append(r_)
    res = []
    for (game, track), lst in out.items():
        full = max(x["dist"] for x in lst) or 1
        cars = {}
        for x in lst:
            x["complete"] = x["dist"] >= full * 0.97
            cars.setdefault(x["car"], []).append(x)
        cl = []
        for car, rs in cars.items():
            rs.sort(key=lambda x: x["at"])
            ok = [x for x in rs if x["complete"]]
            best = min(ok, key=lambda x: x["time"]) if ok else None
            last = ok[-1] if ok else None
            cl.append({"car": car, "runs": rs[::-1], "best": best["id"] if best else None, "last": last["id"] if last else None,
                       "bestTime": best["time"] if best else None, "lastTime": last["time"] if last else None, "n": len(ok)})
        cl.sort(key=lambda c: -max(x["at"] for x in c["runs"]))
        res.append({"game": game, "track": track or "Spéciale", "dist": round(full), "cars": cl, "at": max(x["at"] for x in lst)})
    res.sort(key=lambda s_: -s_["at"])
    return res


# ------------------------------------------------------------------ outils
def _resample(pts, total, step=STEP):
    """Points tous les `step` metres sur une distance ramenee a `total` (corrige les petites differences de longueur)."""
    if len(pts) < 5:
        return []
    L = pts[-1]["d"] or 1
    k = total / L
    out, j = [], 0
    n = int(total // step)
    for i in range(n + 1):
        x = i * step
        while j < len(pts) - 2 and pts[j + 1]["d"] * k < x:
            j += 1
        a, b = pts[j], pts[j + 1]
        da, db = a["d"] * k, b["d"] * k
        f = 0.0 if db <= da else min(1.0, max(0.0, (x - da) / (db - da)))
        q = {key: a[key] + (b[key] - a[key]) * f for key in ("t", "spd", "thr", "brk", "str")}
        for key in ("px", "pz", "hs", "hc"):
            va, vb = a.get(key), b.get(key)
            q[key] = None if va is None or vb is None else va + (vb - va) * f
        q.update(gear=b["gear"] if f > 0.5 else a["gear"], x=x)
        out.append(q)
    return out


def _track(P, step=STEP):
    """Trace de la piste : vraies coordonnees du jeu si dispo, sinon reconstruite avec le cap et la distance (5 m par point)."""
    ok = [p for p in P if p.get("px") is not None and p.get("pz") is not None]
    if len(ok) > len(P) * 0.8:
        xs, zs = [p["px"] for p in ok], [p["pz"] for p in ok]
        if max(xs) - min(xs) > 50 or max(zs) - min(zs) > 50:
            last, out = (ok[0]["px"], ok[0]["pz"]), []
            for p in P:
                if p.get("px") is not None:
                    last = (p["px"], p["pz"])
                out.append(last)
            return out, "jeu"
    hs = [p for p in P if p.get("hs") is not None]
    if len(hs) > len(P) * 0.8 and any(abs(p["hs"]) > 0.05 for p in hs):
        x = z = 0.0
        out, s_, c_ = [], 0.0, 1.0
        for p in P:
            if p.get("hs") is not None:
                s_, c_ = p["hs"], p["hc"]
                nrm = math.hypot(s_, c_) or 1
                s_, c_ = s_ / nrm, c_ / nrm
            x += step * s_
            z += step * c_
            out.append((x, z))
        return out, "reconstruite"
    return None, None


def _smooth(v, w=3):
    out = []
    for i in range(len(v)):
        s = v[max(0, i - w):i + w + 1]
        out.append(sum(s) / len(s))
    return out


def _corners(ref):
    """Virages = creux de vitesse marques sur la reference : entree (fin de la ligne droite), corde (vitesse mini), sortie."""
    spd = _smooth([p["spd"] for p in ref], 5)
    n, W, R = len(spd), 10, 60                     # creux sur +-50 m ; entree/sortie cherchees sur 300 m
    raw = [i for i in range(1, n - 1) if spd[i] == min(spd[max(0, i - W):i + W + 1]) and spd[i] < spd[i - 1] + 0.01]
    mins = []                                       # virage a rayon constant = plateau de vitesse : un seul creux par plateau
    for i in raw:
        if mins and i - mins[-1] <= 2 * W and max(spd[mins[-1]:i + 1]) - max(spd[mins[-1]], spd[i]) < 5:
            continue
        mins.append(i)
    res = []
    for k, ap in enumerate(mins):
        lo = mins[k - 1] if k > 0 else 0
        hi = mins[k + 1] if k + 1 < len(mins) else n - 1
        a0 = max(lo, ap - R)
        e = max(range(a0, ap + 1), key=lambda i: spd[i])
        b1 = min(hi, ap + R)
        x = max(range(ap, b1 + 1), key=lambda i: spd[i])
        if min(spd[e], spd[x]) - spd[ap] >= 10:
            res.append({"entry": e, "apex": ap, "exit": x})
    merged = []
    for c in res:
        if merged and c["entry"] < merged[-1]["exit"]:          # creux qui se chevauchent : un seul virage
            m = merged[-1]
            if spd[c["apex"]] < spd[m["apex"]]:
                m["apex"] = c["apex"]
            m["exit"] = max(m["exit"], c["exit"])
        else:
            merged.append(dict(c))
    return merged


def _first(arr, i0, i1, cond):
    for i in range(max(0, i0), min(len(arr), i1)):
        if cond(arr[i]):
            return i
    return None


def _dir(ref, c):
    s = sum(p["str"] for p in ref[c["entry"]:c["exit"] + 1])
    return "gauche" if s < 0 else "droite"


# ------------------------------------------------------------------ analyse
def _circ(p, q, r):
    """Rayon du cercle passant par 3 points (m) ; None si alignes."""
    a, b, c = math.dist(p, q), math.dist(q, r), math.dist(p, r)
    cr = abs((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0]))
    return None if cr < 1e-6 else a * b * c / (2 * cr)


def _radius(trk, i, half=3):
    if not trk or i - half < 0 or i + half >= len(trk):
        return None
    return _circ(trk[i - half], trk[i], trk[i + half])


NOTE_R = ((150, "6"), (100, "5"), (65, "4"), (40, "3"), (22, "2"), (12, "1"))      # rayon mini (m) -> note de copilote
NOTE_V = ((120, "6"), (95, "5"), (75, "4"), (58, "3"), (42, "2"), (28, "1"))       # sans trace : vitesse de corde (km/h)


def pacenote(direction, radius=None, v_apex=None, r_in=None, r_out=None, length=0, turn=None):
    """Note estimee du virage, facon copilote : 'gauche 4 serre', 'droite épingle'..."""
    if radius and turn is not None and turn >= 140 and radius < 25:
        lvl = "épingle"
    elif radius:
        lvl = next((n for lim, n in NOTE_R if radius >= lim), "épingle")
    elif v_apex is not None:
        lvl = next((n for lim, n in NOTE_V if v_apex >= lim), "épingle")
    else:
        return None
    mods = []
    if r_in and r_out:
        if r_out < r_in * 0.7:
            mods.append("serre")
        elif r_out > r_in * 1.45:
            mods.append("s'ouvre")
    if length >= 60 and lvl not in ("épingle",):
        mods.append("long")
    return " ".join([direction, lvl] + mods)


def compare(folder, a_id, b_id, lock=540):
    """a = ton passage, b = la reference (plus rapide). lock = rotation du volant en degres (angle affiche)."""
    half_lock = max(90, min(1440, float(lock or 540))) / 2
    ia, pa = load(folder, a_id)
    ib, pb = load(folder, b_id)
    if not pa or not pb:
        return {"error": "Passage introuvable ou vide"}
    total = (pa[-1]["d"] + pb[-1]["d"]) / 2
    A, B = _resample(pa, total), _resample(pb, total)
    n = min(len(A), len(B))
    A, B = A[:n], B[:n]
    if n < 20:
        return {"error": "Pas assez de donnees pour comparer"}
    t0a, t0b = A[0]["t"], B[0]["t"]
    delta = [round((A[i]["t"] - t0a) - (B[i]["t"] - t0b), 3) for i in range(n)]
    corners = _corners(B)
    trk, src = _track(B)
    if not trk:
        trk, src = _track(A)
    out_c = []
    for k, c in enumerate(corners, 1):
        e, ap, x = c["entry"], c["apex"], c["exit"]
        z0, z1 = max(0, e - 6), min(n - 1, x + 20)                      # zone : 30 m avant le freinage -> 100 m apres la sortie
        lost = round(delta[z1] - delta[z0], 3)
        prev_ap = corners[k - 2]["apex"] if k > 1 else 0
        win = (max(prev_ap, e - 40), ap + 1)
        bA = _first(A, *win, cond=lambda p: p["brk"] > 0.15)
        bB = _first(B, *win, cond=lambda p: p["brk"] > 0.15)
        apA = min(range(max(0, ap - 10), min(n, ap + 11)), key=lambda i: A[i]["spd"])
        thA = _first(A, apA, min(n, x + 40), lambda p: p["thr"] > 0.6)
        thB = _first(B, ap, min(n, x + 40), lambda p: p["thr"] > 0.6)
        vA, vB = A[apA]["spd"], B[ap]["spd"]
        exA, exB = A[min(n - 1, x + 20)]["spd"], B[min(n - 1, x + 20)]["spd"]
        coastA = sum(1 for p in A[e:x + 1] if p["brk"] < 0.05 and p["thr"] < 0.1) * STEP
        coastB = sum(1 for p in B[e:x + 1] if p["brk"] < 0.05 and p["thr"] < 0.1) * STEP
        gA, gB = A[apA]["gear"], B[ap]["gear"]
        sA = round(max((abs(p["str"]) for p in A[e:x + 1]), default=0) * half_lock)      # braquage maxi (degres volant)
        sB = round(max((abs(p["str"]) for p in B[e:x + 1]), default=0) * half_lock)
        dirc = _dir(B, c)
        rad = _radius(trk, ap)
        turn = None                                                    # angle total du virage (cap), pour reperer les epingles
        if trk and x + 1 < len(trk) and e >= 1:
            a1 = math.atan2(trk[e][0] - trk[e - 1][0], trk[e][1] - trk[e - 1][1])
            a2 = math.atan2(trk[x + 1][0] - trk[x][0], trk[x + 1][1] - trk[x][1])
            turn = abs(math.degrees((a2 - a1 + math.pi) % (2 * math.pi) - math.pi))
        a0 = a1_ = ap                                                  # arc du virage = vitesse proche de celle de la corde
        while a0 > e and B[a0 - 1]["spd"] < vB + 8:
            a0 -= 1
        while a1_ < x and B[a1_ + 1]["spd"] < vB + 8:
            a1_ += 1
        arc = a1_ - a0
        r_in = _radius(trk, a0 + arc // 4) if arc >= 6 else None
        r_out = _radius(trk, a1_ - arc // 4) if arc >= 6 else None
        note = pacenote(dirc, rad, vB, r_in, r_out, arc * STEP, turn)
        hints = []
        if vA < vB - 3 and gB > gA:
            hints.append(("rapport", "La référence passe en %de à %d km/h (volant %d°), toi en %de à %d km/h (volant %d°) : garde le rapport "
                                     "supérieur et porte plus de vitesse au point de corde." % (gB, vB, sB, gA, vA, sA)))
        elif gA > gB and exA < exB - 3:
            hints.append(("rapport", "Tu sors en %de, la référence en %de : rétrograde d'un rapport pour mieux relancer." % (gA, gB)))
        if sA > sB + 10 and vA < vB - 2:
            hints.append(("volant", "Tu braques %d° contre %d° pour la référence : trop de volant, la voiture frotte et ralentit. "
                                    "Ouvre la trajectoire et braque moins." % (sA, sB)))
        if bA is not None and bB is not None:
            db = (bB - bA) * STEP                                     # > 0 : tu freines plus tot
            if db > 12 and vA <= vB + 2:
                hints.append(("frein", "Tu freines %d m plus tôt que la référence : retarde ton freinage, tu as de la marge." % db))
            elif db < -12 and vA < vB - 3:
                hints.append(("frein", "Tu freines %d m trop tard : tu arrives trop vite et tu sacrifies la vitesse au point de corde. Freine plus tôt, relâche plus progressivement." % -db))
        elif bA is not None and bB is None:
            hints.append(("frein", "La référence passe ce virage sans freiner (juste un lever de pied) : essaie moins de frein ici."))
        if vA < vB - 3:
            hints.append(("corde", "Vitesse au point de corde plus basse de %d km/h (%d contre %d) : garde plus d'élan, relâche le frein plus tôt." % (vB - vA, vA, vB)))
        elif vA > vB + 4 and lost > 0.05:
            hints.append(("corde", "Tu entres plus vite (+%d km/h) mais tu perds en sortie : vise une entrée plus calme pour mieux sortir." % (vA - vB)))
        if thA is not None and thB is not None and (thA - thB) * STEP > 12:
            hints.append(("gaz", "Tu remets les gaz %d m plus tard : accélère plus tôt dès que la voiture est placée." % ((thA - thB) * STEP)))
        if exA < exB - 3:
            hints.append(("sortie", "Sortie plus lente de %d km/h : c'est elle qui coûte du temps dans la ligne droite suivante." % (exB - exA)))
        if coastA - coastB > 20:
            hints.append(("roue", "%d m en roue libre de plus que la référence : enchaîne frein et accélération sans temps mort." % (coastA - coastB)))
        if not hints and lost > 0.05:
            hints.append(("ligne", "Même freinage et mêmes vitesses mais du temps perdu : regarde ta trajectoire (corde, largeur en sortie)."))
        out_c.append({"n": k, "dir": dirc, "note": note, "radius": round(rad) if rad else None, "gearA": gA, "gearB": gB, "steerA": sA, "steerB": sB,
                      "i": ap, "x0": round(A[z0]["x"]), "x1": round(A[z1]["x"]), "apex": round(B[ap]["x"]),
                      "lost": lost, "vA": round(vA), "vB": round(vB), "exA": round(exA), "exB": round(exB),
                      "brakeA": round(A[bA]["x"]) if bA is not None else None, "brakeB": round(B[bB]["x"]) if bB is not None else None,
                      "thrA": round(A[thA]["x"]) if thA is not None else None, "thrB": round(B[thB]["x"]) if thB is not None else None,
                      "hints": [h[1] for h in hints], "tags": [h[0] for h in hints]})
    # lignes droites : vitesse de pointe et levers de pied
    straights = []
    for i in range(len(corners) + 1):
        s0 = corners[i - 1]["exit"] if i > 0 else 0
        s1 = corners[i]["entry"] if i < len(corners) else n - 1
        if s1 - s0 < 30:
            continue
        lost = round(delta[s1] - delta[s0], 3)
        mA, mB = max(p["spd"] for p in A[s0:s1 + 1]), max(p["spd"] for p in B[s0:s1 + 1])
        liftA = sum(1 for p in A[s0:s1 + 1] if p["thr"] < 0.7) * STEP
        liftB = sum(1 for p in B[s0:s1 + 1] if p["thr"] < 0.7) * STEP
        h = []
        if liftA - liftB > 25:
            h.append("Tu lèves le pied sur %d m de plus dans cette ligne droite : reste à fond." % (liftA - liftB))
        if mA < mB - 4 and not h:
            h.append("Vitesse de pointe plus basse de %d km/h : ça vient de ta sortie du virage précédent." % (mB - mA))
        if lost > 0.08 or h:
            straights.append({"x0": round(A[s0]["x"]), "x1": round(A[s1]["x"]), "lost": lost, "vmaxA": round(mA), "vmaxB": round(mB), "hints": h})
    tot = round(delta[-1], 3)
    worst = sorted([c for c in out_c if c["lost"] > 0.02], key=lambda c: -c["lost"])[:3]
    summary = []
    if tot > 0:
        summary.append("Tu es %.3f s plus lent que la référence." % tot)
    else:
        summary.append("Tu es %.3f s plus rapide que la référence !" % -tot)
    if worst:
        summary.append("Le plus de temps se perd au virage %s." % ", ".join("%d (%+.2f s)" % (c["n"], c["lost"]) for c in worst))
    tags = {}
    for c in out_c:
        if c["lost"] > 0.03:
            for tg in c["tags"]:
                tags[tg] = tags.get(tg, 0) + c["lost"]
    if tags:
        top = max(tags, key=tags.get)
        summary.append({"frein": "Ton point faible : le freinage (trop tôt ou trop tard).", "corde": "Ton point faible : la vitesse au point de corde.",
                        "gaz": "Ton point faible : tu réaccélères trop tard.", "sortie": "Ton point faible : les sorties de virage.",
                        "roue": "Ton point faible : les temps morts entre frein et gaz.", "ligne": "Ton point faible : la trajectoire.",
                        "rapport": "Ton point faible : le choix du rapport en virage.", "volant": "Ton point faible : trop de volant (tu frottes)."}[top])
    step = max(1, n // 900)
    tmap = None
    if trk:
        tmap = {"x": [round(trk[i][0], 1) for i in range(0, n, step)], "z": [round(trk[i][1], 1) for i in range(0, n, step)], "src": src}
        if src == "jeu":                           # contour du circuit enregistre (page Circuit des button box)
            try:
                inf = ib if ib.get("track") else ia
                sv = TrackMaps(os.path.join(folder, "circuits")).get(inf.get("game", ""), inf.get("track", ""))
                if sv["done"] > 0.3:
                    tmap["outline"] = sv["pts"]
            except Exception:
                pass
    return {"map": tmap, "a": ia, "b": ib, "len": round(total), "gap": tot, "summary": summary, "corners": out_c, "straights": straights,
            "x": [round(A[i]["x"]) for i in range(0, n, step)], "delta": delta[::step],
            "spdA": [round(A[i]["spd"], 1) for i in range(0, n, step)], "spdB": [round(B[i]["spd"], 1) for i in range(0, n, step)],
            "thrA": [round(A[i]["thr"], 2) for i in range(0, n, step)], "thrB": [round(B[i]["thr"], 2) for i in range(0, n, step)],
            "brkA": [round(A[i]["brk"], 2) for i in range(0, n, step)], "brkB": [round(B[i]["brk"], 2) for i in range(0, n, step)],
            "gearA": [A[i]["gear"] for i in range(0, n, step)], "gearB": [B[i]["gear"] for i in range(0, n, step)],
            "strA": [round(A[i]["str"] * half_lock) for i in range(0, n, step)], "strB": [round(B[i]["str"] * half_lock) for i in range(0, n, step)],
            "lock": round(half_lock * 2), "step": step}


# ======================================================================
# TRACE DES CIRCUITS (ex trackmap.py)
# ======================================================================
# RSIM - trace du circuit en direct : construit a partir des positions des voitures (joueur + adversaires)
# rangees par distance parcourue dans le tour -> un contour ordonne, garde dans telemetry/circuits/.
import json
import time

N = 600          # points par tour


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")[:80] or "inconnu"


class TrackMaps:
    def __init__(self, folder):
        self.dir = folder
        self.cur_key, self.pts, self.dirty, self.saved_at, self.complete = None, None, False, 0, False

    def _path(self, key):
        return os.path.join(self.dir, key + ".json")

    def _load(self, key):
        try:
            p = json.load(open(self._path(key), encoding="utf-8"))
            pts = p.get("pts") or []
            return pts if len(pts) == N else [None] * N
        except Exception:
            return [None] * N

    def _put(self, frac, x, z):
        if frac is None or x is None or z is None or not (0 <= frac < 1):
            return
        i = int(frac * N) % N
        if self.pts[i] is None:
            self.pts[i] = [round(x, 1), round(z, 1)]
            self.dirty = True
        elif not self.complete:                 # moyenne glissante (lisse les trajectoires) ; figee une fois le circuit complet
            px, pz = self.pts[i]
            if abs(px - x) < 30 and abs(pz - z) < 30:
                self.pts[i] = [round(px * 0.9 + x * 0.1, 1), round(pz * 0.9 + z * 0.1, 1)]

    def feed(self, d, now):
        if not d.get("track"):
            return
        key = _slug(d.get("game", "") + "_" + d["track"])
        if key != self.cur_key:
            self.save()
            self.cur_key, self.pts = key, self._load(key)
            self.complete = sum(1 for p in self.pts if p) >= N * 0.97
        tl = d.get("trackLen") or 0
        self._put(d.get("lapPct"), d.get("posX"), d.get("posZ"))
        if tl > 100:
            for r in d.get("board") or []:
                if r.get("ld") is not None:
                    self._put(r["ld"] / tl, r.get("x"), r.get("z"))
        if not self.complete and sum(1 for p in self.pts if p) >= N * 0.97:
            self.complete, self.dirty = True, True          # circuit termine : enregistre tout de suite
            self.saved_at = 0
        if self.dirty and now - self.saved_at > 20:
            self.save()

    def save(self):
        if not (self.cur_key and self.dirty):
            return
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(self._path(self.cur_key), "w", encoding="utf-8") as f:
                json.dump({"pts": self.pts, "at": int(time.time()), "complete": self.complete}, f, separators=(",", ":"))
            self.dirty, self.saved_at = False, time.time()
        except OSError:
            pass

    def get(self, game, track):
        key = _slug((game or "") + "_" + (track or ""))
        pts = self.pts if key == self.cur_key else self._load(key)
        done = sum(1 for p in pts if p)
        return {"pts": pts, "done": round(done / N, 3)}


# ======================================================================
# PACENOTES (Mode Rally) : notes de copilote par speciale
#   - apprises en roulant : son du jeu (Loopback) -> Vosk (vocabulaire du copilote) -> notes calees a la distance
#   - estimees depuis le trace (rayon des virages) quand le jeu ne les donne pas
#   - modifiables virage par virage, note d'origine toujours restaurable
#   - en course : distance dans la speciale (calage sur le trace) + prochaines notes dans la trame (d["pn"])
# Fichiers : telemetry/pacenotes/<jeu_speciale>.json
# ======================================================================
import queue
import threading

PN_NUM = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}
PN_DIST = {"trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60, "quatre-vingts": 80, "cent": 100, "cents": 100, "mille": 1000}
PN_MOD = {"serre": "serre", "serré": "serre", "serrée": "serre", "ouvre": "s'ouvre", "s'ouvre": "s'ouvre", "long": "long", "longue": "long",
          "très": "très", "épingle": "épingle", "courte": "court", "court": "court"}
PN_HAZ = {"attention": "attention", "prudence": "prudence", "danger": "danger", "bosse": "bosse", "saut": "saut", "crête": "crête",
          "compression": "compression", "coupe": "coupe", "gravier": "gravier", "pont": "pont", "arrivée": "arrivée", "jonction": "jonction",
          "sur": "sur", "jusqu'à": "jusqu'à", "intérieur": "intérieur", "extérieur": "extérieur", "glissant": "glissant", "pierres": "pierres",
          "ornières": "ornières", "eau": "eau", "mètres": "mètres", "dans": "dans"}
PN_WORDS = sorted(set(list(PN_NUM) + list(PN_DIST) + list(PN_MOD) + list(PN_HAZ) +
                      ["gauche", "droite", "ne", "pas", "et", "puis", "dans", "jusqu'à", "virage", "pied", "à", "fond", "tient", "garde"]))


def parse_calls(words, gap=0.9):
    """Mots reconnus [(t, mot)] -> annonces [(t, "gauche 4 serre")]. Une annonce = direction + chiffre + precisions."""
    out, cur, t0, last_t = [], [], None, None

    def flush():
        if cur:
            out.append((t0, " ".join(cur)))
    for t, w in words:
        w = w.lower().strip()
        isdist = lambda x: x.isdigit() and len(x) > 1          # "100", "50" = distance jusqu'a la note suivante
        new = cur and (t - last_t > gap or (w in ("gauche", "droite") and any(x in ("gauche", "droite") for x in cur))
                       or w in PN_DIST or isdist(cur[-1]))
        if new:
            flush()
            cur, t0 = [], None
        tok = ("%s" % PN_NUM[w]) if w in PN_NUM else w if w in ("gauche", "droite") else PN_MOD.get(w) or PN_HAZ.get(w) or \
              (("%d" % PN_DIST[w]) if w in PN_DIST else None)
        if w == "pas" and cur and cur[-1] == "coupe":
            cur[-1] = "ne coupe pas"
            tok = None
        if tok:
            if t0 is None:
                t0 = t
            cur.append(tok)
        last_t = t
    flush()
    res = []
    for t, txt in out:                                  # "4 gauche" -> "gauche 4" (forme RSIM) ; "100" seul = colle a la note d'avant
        if txt.isdigit() and len(txt) > 1:
            if res:
                res[-1] = (res[-1][0], res[-1][1] + " · " + txt)
            continue
        p = txt.split()
        dirs = [x for x in p if x in ("gauche", "droite")]
        if dirs and p[0] != dirs[0] and p[0].isdigit() and len(p[0]) == 1:
            p.remove(dirs[0])
            p.insert(0, dirs[0])
        res.append((t, " ".join(p)))
    return res


class Learner:
    """Ecoute le copilote du jeu (son du PC) et le transcrit avec Vosk, vocabulaire limite = beaucoup plus fiable.
    Optionnel : pip install vosk + modele francais dans tools/ (ex tools/vosk-model-small-fr-0.22)."""

    def __init__(self, base, loopback=None, mic=None):
        self.base, self.lb = base, loopback
        self.lb_game, self.lb_mic = loopback, mic        # source : son du jeu (copilote du jeu) ou micro (ta reconnaissance)
        self.src = "game"
        self.pcm = bytearray()                           # micro : audio 16 kHz garde pendant la reco (ta voix par note)
        self.heard = []                                  # dernieres annonces reconnues (affichage en direct)
        self.on, self.status, self.words = False, "", []
        self.q = queue.Queue(maxsize=400)
        self.rec = None
        self.fed = 0.0                                   # secondes d'audio donnees a Vosk
        self.t_audio0 = None                             # heure (PC) du 1er echantillon donne a Vosk

    def model_dir(self):
        tools = os.path.join(self.base, "tools")
        if os.path.isdir(tools):
            for fn in sorted(os.listdir(tools)):
                if fn.lower().startswith("vosk-model") and os.path.isdir(os.path.join(tools, fn)):
                    return os.path.join(tools, fn)
        return None

    def available(self):
        try:
            import vosk  # noqa: F401
        except Exception:
            return False, "Vosk absent : python -m pip install vosk"
        if not self.model_dir():
            return False, "Modèle Vosk absent : dézippe vosk-model-small-fr-0.22 dans tools/"
        if not (self.lb_mic if self.src == "mic" else self.lb_game):
            return False, "Micro indisponible" if self.src == "mic" else "Son du PC indisponible"
        return True, "prêt"

    def start(self):
        ok, why = self.available()
        self.status = why
        if not ok or self.on:
            return ok
        import json as _j
        import vosk
        vosk.SetLogLevel(-1)
        self.rec = vosk.KaldiRecognizer(vosk.Model(self.model_dir()), 16000, _j.dumps(PN_WORDS + ["[unk]"], ensure_ascii=False))
        self.rec.SetWords(True)
        self.words, self.fed, self.t_audio0 = [], 0.0, None
        self.pcm, self.heard = bytearray(), []
        self.lb = self.lb_mic if self.src == "mic" else self.lb_game
        self.on = True
        self.lb.listeners.append(self._audio)
        self.lb.acquire()
        threading.Thread(target=self._work, daemon=True).start()
        self.status = "écoute ta voix (micro)" if self.src == "mic" else "écoute le copilote"
        return True

    def stop(self):
        if not self.on:
            return
        self.on = False
        try:
            self.lb.listeners.remove(self._audio)
        except ValueError:
            pass
        self.lb.release()

    def _audio(self, t, buf, fmt):                       # appele par la capture : on ne fait que deposer
        try:
            self.q.put_nowait((t, buf, fmt))
        except queue.Full:
            pass

    @staticmethod
    def to16k(buf, fmt):
        """PCM du PC (float32 ou int16, n canaux, 48/44,1 kHz) -> mono 16 kHz int16."""
        import array
        tag, ch, rate, bits, ba = fmt
        a = array.array("f" if tag == 3 else "h")
        a.frombytes(buf[:len(buf) - len(buf) % (4 if tag == 3 else 2)])
        step = max(1, round(rate / 16000)) * ch
        sc = 32767.0 if tag == 3 else 1.0
        out = array.array("h", (max(-32768, min(32767, int(sum(a[i:i + ch]) / ch * sc))) for i in range(0, len(a) - ch + 1, step)))
        return out.tobytes()

    def _work(self):
        import json as _j
        while self.on or not self.q.empty():
            try:
                t, buf, fmt = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            if self.t_audio0 is None:
                self.t_audio0 = t - self.fed
            pcm = self.to16k(buf, fmt)
            self.fed += len(pcm) / 32000.0
            if self.src == "mic" and len(self.pcm) < 32000 * 60 * 40:    # 40 min max
                self.pcm += pcm
            try:
                if self.rec.AcceptWaveform(pcm):
                    self._take(_j.loads(self.rec.Result()))
            except Exception as e:
                self.status = "erreur Vosk : %s" % e
        try:
            self._take(_j.loads(self.rec.FinalResult()))
        except Exception:
            pass

    def _take(self, res):
        for w in res.get("result") or []:
            if w.get("conf", 1) >= 0.5 and w.get("word") != "[unk]":
                self.words.append((self.t_audio0 + w["start"], w["word"]))
        try:
            self.heard = [txt for _t, txt in parse_calls(self.words[-40:])][-4:]
        except Exception:
            pass

    def clip(self, t0, t1):
        """Micro : morceau de ta voix entre t0 et t1 (heure du PC) -> octets WAV 16 kHz (silences du bord coupes)."""
        import array
        if self.t_audio0 is None or not self.pcm:
            return None
        a0 = max(0, int((t0 - self.t_audio0) * 16000)) * 2
        a1 = min(len(self.pcm), int((t1 - self.t_audio0) * 16000) * 2)
        if a1 - a0 < 3200:
            return None
        a = array.array("h", bytes(self.pcm[a0:a1]))
        a = Voice.trim(a, thr=0.06, keep=0.04, sr=16000)
        if len(a) < 1600:
            return None
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(a.tobytes())
        return buf.getvalue()

    def full_wav(self):
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(bytes(self.pcm))
        return buf.getvalue()

    def pop_calls(self):
        """Annonces reconnues depuis le dernier appel, en heure du PC."""
        ws, self.words = self.words, []
        return parse_calls(ws)


# ---------------------------------------------------------------- meteo : les notes s'adaptent (sec / humide / pluie / neige)
WX = ("dry", "damp", "wet", "snow")
WX_LEAD = {"dry": 1.0, "damp": 1.3, "wet": 1.3, "snow": 1.6}          # avance de la voix
WX_DOWN = {"damp": (5, 6), "wet": (4, 5, 6), "snow": (3, 4, 5, 6)}     # niveaux baisses d'un cran
WX_RISK = ("compression", "crête", "saut", "bosse", "glissant", "eau", "pierres", "ornières", "flaque", "boue", "verglas")


def wx_adjust(text, wx):
    """Note du sec -> note ajustee pour la meteo (niveau baisse d'un cran sur les rapides, 'prudence' sur les pieges)."""
    if wx not in WX_DOWN:
        return text
    w = (text or "").split()
    lv = WX_DOWN[wx]
    w = [str(int(x) - 1) if x.isdigit() and int(x) in lv else x for x in w]
    t = " ".join(w)
    risky = any(r in t for r in WX_RISK) or (wx == "snow" and t.startswith("attention"))
    if risky and "prudence" not in t:
        t = t.replace("attention", "attention prudence", 1) if t.startswith("attention") else t + " prudence"
    return t


def wx_text(n, wx):
    """Texte d'une note pour la meteo : ta correction pour cette meteo, sinon l'ajustement automatique."""
    if wx == "dry" or wx not in WX:
        return n["text"]
    o = (n.get("wx") or {}).get(wx)
    return o if o is not None else wx_adjust(n["text"], wx)


def wx_notes(notes, wx):
    """Notes de la speciale pour la meteo (sans les notes ajoutees pour une autre meteo)."""
    out = []
    for n in notes:
        only = n.get("only")
        if only and only != wx:
            continue
        t = wx_text(n, wx)
        out.append(dict(n, text=t, wxc=bool(only) or t != n["text"]))
    return out



# ---------------------------------------------------------------- AC Rally : vraies notes du jeu (tables DT_Pacenote... exportees avec FModel)
#   Fichier .uasset "Export Raw Data" (format zen UE5, proprietes non versionnees) -> lignes (distance, longueur, mots, liee a la suivante)
#   Rien n'est livre avec RSIM : chacun exporte les tables de SON jeu, elles restent sur son PC (telemetry/pacenotes/_jeu).
import struct

ACR_TOK = {"And": "et", "Into": "dans", "Brake": "freine", "Caution": "attention", "AfterJunction": "jonction", "Junction": "jonction",
           "DontCut": "ne coupe pas", "Cut": "coupe", "Finish": "arrivée", "KeepIn": "garde intérieur", "KeepOut": "garde extérieur",
           "KeepLeft": "garde gauche", "KeepRight": "garde droite", "Late": "tard", "Long": "long", "Short": "court", "VeryLong": "très long",
           "Narrows": "étroit", "Opens": "s'ouvre", "OpensLate": "s'ouvre tard", "Tightens": "serre", "TightensLate": "serre tard",
           "OverCrest": "sur crête", "Crest": "crête", "Jump": "saut", "OverJump": "sur saut", "Bump": "bosse", "OverBump": "sur bosse",
           "Bumps": "bosses", "Compression": "compression", "Dip": "creux", "Bridge": "pont", "OverBridge": "sur pont", "ThroughTunnel": "tunnel",
           "Tunnel": "tunnel", "Gravel": "gravier", "Slippy": "glissant", "Rocks": "pierres", "Ruts": "ornières", "Water": "eau", "Ford": "gué",
           "Uphill": "montée", "Downhill": "descente", "Gate": "portail", "Square": "équerre", "Maybe": "peut-être", "Blind": "aveugle",
           "Camber": "dévers", "Handbrake": "frein à main", "Danger": "danger", "DoubleCaution": "prudence", "TripleCaution": "danger",
           "StopAtMarshals": "stop commissaires", "Flat": "à fond", "KinksStartingRight": "enchaînement droite", "KinksStartingLeft": "enchaînement gauche"}


def acr_word(t):
    """'Left3' -> 'gauche 3', 'RightOpenHP' -> 'droite épingle s'ouvre', 'Dist150' -> '150', 'Pause1s' -> ''."""
    if t.startswith("Pause"):
        return ""
    m = re.fullmatch(r"Dist(\d+)", t)
    if m:
        return m.group(1)
    m = re.fullmatch(r"(Left|Right)(\d|HP|OpenHP|Square|Kink|Flat|Acute)?", t)
    if m:
        d = "gauche" if m.group(1) == "Left" else "droite"
        x = m.group(2) or ""
        return d + {"": "", "HP": " épingle", "OpenHP": " épingle s'ouvre", "Square": " équerre", "Kink": " 6", "Flat": " à fond",
                    "Acute": " épingle serre"}.get(x, " " + x)
    m = re.fullmatch(r"Tighten(\d)", t)
    if m:
        return "serre " + m.group(1)
    if t in ACR_TOK:
        return ACR_TOK[t]
    return " ".join(re.findall(r"[A-Z][a-z]*|\d+", t)).lower()          # mot inconnu : lisible quand meme


def acr_table(data):
    """Octets d'un DT_Pacenote*.uasset -> {"name", "rows": [{"d", "l", "w": [mots du jeu], "j": liee a la suivante}]}."""
    n, _nb = struct.unpack_from("<ii", data, 60)                        # zen : carte des noms juste apres l'entete
    if not 0 < n < 20000:
        raise ValueError("pas un .uasset UE5 (export brut FModel)")
    o = 60 + 16 + 8 * n
    lens = [struct.unpack_from(">h", data, o + 2 * k)[0] for k in range(n)]
    o += 2 * n
    names = []
    for x in lens:
        names.append(data[o:o + x].decode("latin-1"))
        o += x
    tname = next((x for x in names if x.startswith("DT_Pacenote")), None)
    if not tname:
        raise ValueError("ce n'est pas une table DT_Pacenote")
    ri = [i for i, x in enumerate(names) if re.fullmatch(r"R\d{4}", x)]
    if not ri:
        raise ValueError("table vide")
    ri.sort(key=lambda i: names[i])
    p = data.find(struct.pack("<ii", len(ri), ri[0]), o)
    if p < 0:
        raise ValueError("lignes introuvables")
    p += 4
    rows = []
    for k in range(len(ri)):
        q = p + 8
        nxt = data.find(struct.pack("<ii", ri[k + 1], 0), q) if k + 1 < len(ri) else len(data)
        r = data[q:nxt]
        dist, ln = struct.unpack_from("<ff", r, 3)                      # 3 o d'entete (proprietes presentes), distance, longueur
        cnt = struct.unpack_from("<i", r, 13)[0]
        if not 0 <= cnt < 64:
            raise ValueError("ligne %d illisible" % k)
        ws = [names[struct.unpack_from("<i", r, 17 + 8 * i)[0]] for i in range(cnt)]
        tail = r[17 + 8 * cnt:17 + 8 * cnt + 4]
        rows.append({"d": round(dist, 1), "l": round(ln, 1), "w": ws, "j": len(tail) == 4 and tail[0] == 1 and (r[2] & 0x08) == 0})
        p = nxt
    return {"name": tname, "rows": rows}


def acr_calls(rows):
    """Lignes du jeu -> annonces RSIM {"gd": distance jeu, "text": "gauche 3 jonction · 70"} (lignes liees = une seule annonce)."""
    out, cur = [], None
    for r in rows:
        txt = " ".join(x for x in (acr_word(w) for w in r["w"]) if x)
        if cur is None:
            cur = {"gd": r["d"], "parts": [], "w": []}
        if txt:
            if txt.isdigit() and cur["parts"]:
                cur["parts"][-1] += " · " + txt
            else:
                cur["parts"].append(txt)
        cur["w"] += r["w"]
        if not r["j"]:
            if cur["parts"]:
                out.append({"gd": cur["gd"], "text": " ".join(cur["parts"]), "w": cur["w"]})
            cur = None
    if cur and cur["parts"]:
        out.append({"gd": cur["gd"], "text": " ".join(cur["parts"]), "w": cur["w"]})
    return out


def acr_label(name):
    """'DT_PacenoteBolleneCut1Reverse' -> ('Bollene', 'Cut1', 'Reverse')."""
    m = re.fullmatch(r"DT_Pacenote([A-Za-z]+?)(Cut\d|Full|Short\d|Long\d?)?(Forward|Reverse)?", name)
    return (m.group(1), m.group(2) or "", m.group(3) or "") if m else (name, "", "")


def _plain(s):
    import unicodedata
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())


# Nom affiche par le jeu (francais) -> table de notes. Source : textes du jeu (ST_Track) + DT_TracksVariants.
ACR_LOC = {"ALSACE": "Alsace", "GREECE": "Grèce", "MONTECARLO": "Monte-Carlo", "SWEDEN": "Suède", "WALES": "Pays de Galles"}
ACR_STG = {"MUNSTER": ("ALSACE", "Munster"), "SAVERNE": ("ALSACE", "Saverne"), "ELATIA": ("GREECE", "Elatia"), "LOUTRAKI": ("GREECE", "Loutraki"),
           "COLDETURINI": ("MONTECARLO", "Bollene"), "SISTERON": ("MONTECARLO", "Sisteron"), "FREDRIKSBERG": ("SWEDEN", "Fredriksberg"),
           "VARGASEN": ("SWEDEN", "Vargasen"), "HAFRENNORTH": ("WALES", "HafrenNorth"), "HAFRENSOUTH": ("WALES", "HafrenSouth")}
ACR_NAMES = """COLDETURINI FULL F|La Bollène-Vésubie - Peïra Cava|La Bollène
COLDETURINI FULL R|Peïra Cava - La Bollène-Vésubie|Peïra Cava
COLDETURINI SHORT1 F|La Bollène-Vésubie - Turini|Turini Montée
COLDETURINI SHORT1 R|Turini - La Bollène-Vésubie|Turini Descente
COLDETURINI SHORT2 F|Turini - Peïra Cava
COLDETURINI SHORT2 R|Peïra Cava - Turini
COLDETURINI SHORT3 F|Pra d'Alart
COLDETURINI SHORT3 R|Sommet de Turini
ELATIA CUT1 F|Elatia
ELATIA CUT1 R|Elatia inversé
ELATIA CUT2 F|Zeli
ELATIA CUT2 R|Zeli inversé
ELATIA FULL F|Elatia - Zeli
ELATIA FULL R|Zeli - Elatia
FREDRIKSBERG CUT1 F|Yxtjärnshöjden Ouest
FREDRIKSBERG CUT1 R|Gravendal Ouest
FREDRIKSBERG CUT2 F|Yxtjärnshöjden Est
FREDRIKSBERG CUT2 R|Gravendal Est
FREDRIKSBERG FULL F|Yxtjärnshöjden
FREDRIKSBERG FULL R|Gravendal
HAFRENNORTH CUT1 F|Cwmbiga - Fedw Fain|Hafren Forest
HAFRENNORTH CUT1 R|Fedw Fain - Cwmbiga|Fedw Fain
HAFRENNORTH CUT2 F|Banc Gwyn - Afon Biga|Banc Gwyn
HAFRENNORTH CUT2 R|Afon Biga - Banc Gwyn|Ospreys
HAFRENNORTH FULL F|Cwmbiga - Afon Biga|Cwmbiga
HAFRENNORTH FULL R|Afon Biga - Cwmbiga|Afon Biga
HAFRENSOUTH FULL F|Afon Bidno - Severn|Afon Bidno
HAFRENSOUTH FULL R|Severn - Afon Bidno|Severn
LOUTRAKI CUT1 F|Nouveau Loutraki
LOUTRAKI CUT1 R|Nouveau Loutraki inversé
LOUTRAKI CUT2 F|Aghii Theodori
LOUTRAKI CUT2 R|Aghii Theodori inversé
LOUTRAKI FULL F|Loutraki - Aghii Theodori
LOUTRAKI FULL R|Aghii Theodori - Loutraki
MUNSTER FULL F|Vallée de Munster Montée|Montée
MUNSTER FULL R|Vallée de Munster Descente|Descente
MUNSTER SHORT1 F|Luttenbach près Munster|Luttenbach
MUNSTER SHORT1 R|Forêt de Munster|Forêt
MUNSTER SHORT2 F|Sommet de Munster|Sommet
MUNSTER SHORT2 R|Col du petit Ballon|Petit Ballon
SAVERNE FULL F|Forêt de Saverne|Forêt
SAVERNE FULL R|Steigenbach
SAVERNE SHORT1 F|Obersteigen
SAVERNE SHORT1 R|La traversée de La Mossig|La Mossig
SISTERON CUT1 F|Sisteron - Mézien
SISTERON CUT1 R|Mézien - Sisteron
SISTERON CUT2 F|Mézien - St. Geniez
SISTERON CUT2 R|St. Geniez - Mézien
SISTERON FULL F|Sisteron - St. Geniez
SISTERON FULL R|St. Geniez - Sisteron
VARGASEN CUT1 F|Vargåsvägen Est
VARGASEN CUT1 R|Ransbysätter Est
VARGASEN CUT2 F|Vargåsvägen Ouest
VARGASEN CUT2 R|Ransbysätter Ouest
VARGASEN CUT3 F|Vargåsvägen Sud
VARGASEN CUT3 R|Ransbysätter Sud
VARGASEN FULL F|Vargåsvägen
VARGASEN FULL R|Ransbysätter"""


ACR_FIX = {"DT_PacenoteHafrenNorthCut1Forward": "DT_PacenoteHafrenNorthForwardCut1", "DT_PacenoteHafrenNorthCut1Reverse": "DT_PacenoteHafrenNorthReverseCut1",
           "DT_PacenoteHafrenNorthCut2Forward": "DT_PacenoteHafrenNorthForwardCut2", "DT_PacenoteHafrenNorthCut2Reverse": "DT_PacenoteHafrenNorthReverseCut2",
           "DT_PacenoteHafrenSouthFullForward": "DT_PacenoteHafrenSouthForward", "DT_PacenoteHafrenSouthFullReverse": "DT_PacenoteHafrenSouthReverse",
           "DT_PacenoteSaverneShort1Forward": "DT_PacenoteSaverneCut1Forward", "DT_PacenoteSaverneShort1Reverse": "DT_PacenoteSaverneCut1Reverse"}   # noms irreguliers du jeu


def _acr_map():
    out = {}
    for ln in ACR_NAMES.splitlines():
        key, *names = ln.split("|")
        stg, var, dr = key.split()
        loc, base = ACR_STG[stg]
        if stg == "COLDETURINI":
            var = var.replace("SHORT", "CUT")                          # Col de Turini = tables "Bollene" Cut1..3
        tbl = "DT_Pacenote%s%s%s" % (base, var.capitalize(), "Forward" if dr == "F" else "Reverse")
        tbl = ACR_FIX.get(tbl, tbl)
        out[tbl] = {"name": names[0], "short": names[1] if len(names) > 1 else "", "loc": ACR_LOC[loc]}
    return out


ACR_MAP = _acr_map()


def acr_table_for(track):
    """'Suède Gravendal Ouest' -> 'DT_PacenoteFredriksbergCut1Reverse' (nom le plus long qui termine le nom de la speciale)."""
    tp = _plain(track)
    if not tp:
        return None
    best, bl = None, 0
    for tbl, m in ACR_MAP.items():
        lp = _plain(m["loc"])
        for nm in (m["name"], m["short"]):
            npl = _plain(nm)
            if not npl or not tp.endswith(npl):
                continue
            rest = tp[:-len(npl)]
            if rest and rest not in (lp, "") and not lp.startswith(rest) and not rest.startswith(lp):
                continue                                                # autre pays devant le nom : pas celle-ci
            sc = len(npl) + (100 if rest == lp else 0) + (5 if nm == m["name"] else 0)
            if sc > bl:
                best, bl = tbl, sc
    return best


class Pacenotes:
    def __init__(self, tele_dir, learner=None):
        self.tele = tele_dir
        self.dir = os.path.join(tele_dir, "pacenotes")
        os.makedirs(self.dir, exist_ok=True)
        self.learner = learner
        self.voice = None                               # Voice (voix perso), branche par server.py
        self.learn = False                              # mode apprentissage demande (Parametres / bouton)
        self.cache = {}                                 # cle -> (mtime, donnees)
        self.live = {"key": None, "i": 0, "dist": 0.0, "t": None, "timeline": [], "calls": []}
        self.lock = threading.Lock()
        self.wx_path = os.path.join(self.dir, "_meteo.json")
        self.wx_sel = (recorder.load_json(self.wx_path, {}) or {}).get("sel", "auto")      # auto = donnee par le jeu, sinon choix du pilote
        self.wx_game = None
        self._gtried = set()
        self.route_of = None                            # (jeu, speciale) -> trace exact {"pts"} (stageroutes, branche par server.py)
        self.real = None                                # realnotes.RealNotes : vraies notes du pack AC Rally (branche par server.py)
        self._geotried = {}
        self.geo_path = os.path.join(self.dir, "_geo.json")
        self.geo = recorder.load_json(self.geo_path, {}) or {}       # {"flip": {jeu: bool}} : sens gauche/droite cale sur le volant
        self._vote = {}

    def wx(self):
        return self.wx_sel if self.wx_sel in WX else (self.wx_game if self.wx_game in WX else "dry")

    def set_wx(self, sel):
        self.wx_sel = sel if sel in WX + ("auto",) else "auto"
        recorder.save_json(self.wx_path, {"sel": self.wx_sel})
        return {"sel": self.wx_sel, "wx": self.wx(), "game": self.wx_game}

    @staticmethod
    def key(game, track):
        return _slug((game or "") + "_" + (track or ""))

    def path(self, k):
        return os.path.join(self.dir, re.sub(r"[^a-z0-9_]", "", k) + ".json")

    def get(self, k):
        p = self.path(k)
        try:
            mt = os.path.getmtime(p)
        except OSError:
            return None
        c = self.cache.get(k)
        if c and c[0] == mt:
            return c[1]
        j = recorder.load_json(p)
        self.cache[k] = (mt, j)
        return j

    def save(self, k, j):
        j["updated"] = int(time.time())
        recorder.save_json(self.path(k), j)
        self.cache.pop(k, None)

    def listing(self):
        out = []
        for fn in sorted(os.listdir(self.dir)):
            if fn.endswith(".json") and not fn.startswith("_"):
                j = recorder.load_json(os.path.join(self.dir, fn)) or {}
                ns = j.get("notes") or []
                out.append({"key": fn[:-5], "game": j.get("game"), "track": j.get("track"), "name": j.get("name") or "", "n": len(ns),
                            "mine": sum(1 for x in ns if x.get("clip")),
                            "jeu": sum(1 for x in ns if x.get("src") == "jeu"), "edited": sum(1 for x in ns if x.get("edited")), "updated": j.get("updated")})
        return out

    # ---------------------------------------------------------------- construction depuis le meilleur run complet
    def reference(self, game, track):
        st = next((s_ for s_ in stages(self.tele) if s_["game"] == game and s_["track"] == (track or "Spéciale")), None)
        if not st:
            return None
        best = min((c for c in st["cars"] if c["best"]), key=lambda c: c["bestTime"], default=None)
        if not best:
            return None
        _, pts = load(self.tele, best["best"])
        if not pts:
            return None
        B = _resample(pts, pts[-1]["d"])
        trk, src = _track(B)
        cmp_ = compare(self.tele, best["best"], best["best"])
        return {"run": best["best"], "len": round(pts[-1]["d"]), "trk": [[round(p[0], 1), round(p[1], 1)] for p in trk] if trk else None,
                "src": src, "corners": [{"n": c["n"], "dir": c["dir"], "apex": c["apex"], "x0": c["x0"], "x1": c["x1"], "note": c["note"]}
                                       for c in cmp_.get("corners", [])]}

    def build(self, game, track, calls=None, keep_edits=True):
        """(Re)fait les notes d'une speciale : annonces du jeu calees sur les virages, sinon notes estimees."""
        k = self.key(game, track)
        ref = self.reference(game, track)
        if not ref:
            return None
        old = self.get(k) or {}
        calls = calls if calls is not None else old.get("calls", [])
        notes, used = [], set()
        for cd in sorted(calls, key=lambda c: c["d"]):              # annonce du jeu -> 1er virage de meme sens dans les 450 m
            txt = cd["text"]
            dr = next((w for w in txt.split() if w in ("gauche", "droite")), None)
            cand = [c for c in ref["corners"] if dr and c["n"] not in used and cd["d"] - 20 <= c["apex"] <= cd["d"] + 450 and c["dir"] == dr]
            c = min(cand, key=lambda c: c["apex"], default=None)        # sans direction (attention, bosse...) : pas de virage
            if c:
                used.add(c["n"])
            notes.append(dict({"at": c["apex"] if c else round(cd["d"] + (80 if dr else 60)), "x0": c["x0"] if c else None, "x1": c["x1"] if c else None,
                               "corner": c["n"] if c else None, "text": txt, "orig": txt, "src": cd.get("src", "jeu"), "call": round(cd["d"])},
                              **({"clip": cd["clip"]} if cd.get("clip") else {})))
        mine = any(cd.get("src") == "toi" for cd in calls)            # ta reco : seulement tes notes, pas de notes estimees en plus
        for c in ([] if mine else ref["corners"]):
            if c["n"] not in used and c["note"]:
                notes.append({"at": c["apex"], "x0": c["x0"], "x1": c["x1"], "corner": c["n"], "text": c["note"], "orig": c["note"], "src": "auto"})
        notes.sort(key=lambda n: n["at"])
        if keep_edits:                                              # garde tes corrections (meme virage ou meme endroit)
            for o in old.get("notes", []):
                if o.get("edited"):
                    m = next((n for n in notes if (o.get("corner") and n.get("corner") == o["corner"]) or abs(n["at"] - o["at"]) < 25), None)
                    if m:
                        m.update(text=o["text"], edited=True)
                    elif o.get("added"):
                        notes.append(o)
            notes.sort(key=lambda n: n["at"])
        for i, n in enumerate(notes):
            n["id"] = i + 1
        j = {"game": game, "track": track, "len": ref["len"], "run": ref["run"], "trk": ref["trk"], "src": ref["src"], "calls": calls, "notes": notes}
        self.save(k, j)
        return j

    def real_apply(self, game, track, force=False):
        """Speciale du jeu -> ses vraies notes (pack). Le trace exact (s'il est connu) sert a caler la distance sur la position."""
        name = self.real.match(track) if self.real else None
        if not name:
            return None
        k = self.key(game, track)
        old = self.get(k) or {}
        if old.get("pack") == name and not force:
            return old
        trk = old.get("trk") if old.get("geo") else None
        if not trk and self.route_of:
            r = self.route_of(game, track) or {}
            if r.get("pts"):
                trk = [[round(p[0], 1), round(p[1], 1)] for p in self._resample_pts(r["pts"])]
        notes = self.real.notes(name)
        j = {"game": game, "track": track, "name": old.get("name") or name, "pack": name, "len": round(self.real.stages[name][-1]["d"]),
             "trk": trk, "src": "pack", "calls": [], "notes": notes}
        self.save(k, j)
        print("  > Vraies notes (pack) :", track, "->", name, "(%d notes)" % len(notes))
        return j

    def real_install(self):
        """Pack installe : les anciennes notes (apprises, estimees, tracé) partent dans _archive (rien n'est efface)."""
        flag = os.path.join(self.dir, "_pack_installe.json")
        if not (self.real and self.real.ok) or os.path.isfile(flag):
            return 0
        arc = os.path.join(self.dir, "_archive_%s" % time.strftime("%Y%m%d_%H%M"))
        n = 0
        for fn in os.listdir(self.dir):
            if fn.endswith(".json") and not fn.startswith("_"):
                os.makedirs(arc, exist_ok=True)
                try:
                    os.replace(os.path.join(self.dir, fn), os.path.join(arc, fn))
                    n += 1
                except OSError:
                    pass
        self.cache = {}
        self._gtried = set()
        recorder.save_json(flag, {"at": time.time(), "archive": arc if n else None, "n": n})
        print("  > Pack de notes installe : %d anciennes spéciales rangées dans %s" % (n, arc))
        return n

    @staticmethod
    def _resample_pts(pts, step=STEP):
        pts = [(float(p[0]), float(p[1])) for p in pts if p and len(p) >= 2]
        if len(pts) < 3:
            return []
        out, acc = [pts[0]], 0.0
        for i in range(1, len(pts)):
            a, b_ = pts[i - 1], pts[i]
            seg = math.dist(a, b_)
            while seg > 0 and acc + seg >= step:
                k = (step - acc) / seg
                a = (a[0] + (b_[0] - a[0]) * k, a[1] + (b_[1] - a[1]) * k)
                out.append(a)
                seg = math.dist(a, b_)
                acc = 0.0
            acc += seg
        return out

    def geo_notes(self, pts, flip=False):
        """Notes de copilote calculees sur le trace exact de la speciale (sans avoir roule) : sens, rayon, serre / s'ouvre, long, distances."""
        trk = self._resample_pts(pts)
        n = len(trk)
        if n < 30:
            return [], trk
        hd = [math.atan2(trk[i + 1][0] - trk[i][0], trk[i + 1][1] - trk[i][1]) for i in range(n - 1)] + [0.0]
        wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi
        rad = [_radius(trk, i, 4) or 1e9 for i in range(n)]
        sg = [0.0] * n
        for i in range(3, n - 4):
            sg[i] = wrap(hd[i + 2] - hd[i - 2])
        cor, i = [], 4
        while i < n - 5:
            if rad[i] >= 170 or abs(sg[i]) < 0.02:
                i += 1
                continue
            sgn, j, miss = 1 if sg[i] > 0 else -1, i, 0
            while j < n - 5 and miss <= 2:
                ok = rad[j] < 170 and sg[j] * sgn > 0.005
                miss = 0 if ok else miss + 1
                j += 1
            j -= miss + 1
            turn = abs(math.degrees(sum(wrap(hd[k + 1] - hd[k]) for k in range(i, j + 1))))
            if turn >= 14:
                cor.append((i, j, sgn, turn))
            i = j + 1
        notes = []
        for (a, b_, sgn, turn) in cor:
            ap = min(range(a, b_ + 1), key=lambda k: rad[k])
            arc = b_ - a
            r_in = rad[a + arc // 4] if arc >= 6 else None
            r_out = rad[b_ - arc // 4] if arc >= 6 else None
            dr = ("droite" if sgn > 0 else "gauche")
            if flip:
                dr = "gauche" if dr == "droite" else "droite"
            txt = pacenote(dr, min(rad[ap], 400), None, r_in if r_in and r_in < 1e8 else None, r_out if r_out and r_out < 1e8 else None, arc * STEP, turn)
            if txt:
                notes.append({"at": round(ap * STEP), "x0": round(a * STEP), "x1": round(b_ * STEP), "text": txt, "sgn": sgn})
        for k in range(len(notes) - 1):                         # distance jusqu'au virage suivant : « · 100 » / enchaine « et »
            gap = notes[k + 1]["x0"] - notes[k]["x1"]
            if gap >= 80:
                notes[k]["text"] += " · %d" % (min(1000, int(round(gap / 50.0)) * 50) if gap < 300 else min(1000, int(round(gap / 100.0)) * 100))
        return notes, trk

    def build_geo(self, game, track, pts=None, keep_edits=True):
        """Pacenotes RSIM a partir du trace exact (AC Rally : acrdaily / trace enregistre) : nos propres notes, modifiables."""
        k = self.key(game, track)
        old = self.get(k) or {}
        if not pts:
            r = self.route_of(game, track) if self.route_of else None
            pts = (r or {}).get("pts")
        if not pts:
            return None
        flip = bool((self.geo.get("flip") or {}).get(game))
        notes, trk = self.geo_notes(pts, flip)
        if not notes:
            return None
        for n in notes:
            n.update(orig=n["text"], src="auto", corner=None)
        if keep_edits:
            for o in old.get("notes", []):
                if o.get("edited"):
                    m = next((n for n in notes if abs(n["at"] - o["at"]) < 25), None)
                    if m:
                        m.update(text=o["text"], edited=True)
                    elif o.get("added"):
                        notes.append(o)
            notes.sort(key=lambda n: n["at"])
        for i, n in enumerate(notes):
            n["id"] = i + 1
        j = dict(old, game=game, track=track, len=round((len(trk) - 1) * STEP), run=None, trk=[[round(p[0], 1), round(p[1], 1)] for p in trk],
                 src="trace", geo=True, calls=old.get("calls", []), notes=notes)
        self.save(k, j)
        return j

    def _geo_check(self, d, j, L):
        """Cale le sens gauche/droite du trace sur le volant (une fois par jeu) : si ca ne colle pas, on inverse et on refait."""
        g = d.get("game")
        st_ = d.get("steer")
        if g in (self.geo.get("fixed") or {}) or st_ is None or (d.get("speed") or 0) < 30 or abs(st_) < 0.12:
            return
        trk, i = j.get("trk") or [], L["i"]
        if i < 3 or i + 4 >= len(trk):
            return
        a1 = math.atan2(trk[i][0] - trk[i - 3][0], trk[i][1] - trk[i - 3][1])
        a2 = math.atan2(trk[i + 3][0] - trk[i][0], trk[i + 3][1] - trk[i][1])
        dh = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        if abs(dh) < 0.08:
            return
        flip = bool((self.geo.get("flip") or {}).get(g))
        geo_right = (dh > 0) != flip
        v = self._vote.setdefault(g, [0, 0])
        v[0 if geo_right == (st_ > 0) else 1] += 1
        if sum(v) >= 40:
            if v[1] > v[0] * 2:
                self.geo.setdefault("flip", {})[g] = not flip
                print("  > Pacenotes trace : sens gauche/droite inverse pour", g)
                for it in self.listing():
                    jj = self.get(it["key"])
                    if jj and jj.get("geo") and jj.get("game") == g:
                        self.build_geo(g, jj["track"], jj["trk"])
            self.geo.setdefault("fixed", {})[g] = True
            try:
                recorder.save_json(self.geo_path, self.geo)
            except Exception:
                pass

    def build_raw(self, game, track, calls, length=None):
        """Pas encore de run de reference : les notes restent a l'endroit ou tu les as dites (+60 m)."""
        k = self.key(game, track)
        notes = []
        for i, cd in enumerate(sorted(calls, key=lambda c: c["d"])):
            notes.append(dict({"at": round(cd["d"] + 60), "x0": None, "x1": None, "corner": None, "text": cd["text"], "orig": cd["text"],
                               "src": cd.get("src", "jeu"), "call": round(cd["d"]), "id": i + 1}, **({"clip": cd["clip"]} if cd.get("clip") else {})))
        old = self.get(k) or {}
        j = dict(old, game=game, track=track, len=round(length or (notes[-1]["at"] + 100 if notes else 0)), calls=calls, notes=notes)
        j.setdefault("trk", None)
        self.save(k, j)
        return j

    def clip_path(self, k, fn):
        fn = os.path.basename(fn or "")
        p = os.path.join(self.dir, "_clips", re.sub(r"[^A-Za-z0-9_]", "", k or ""), fn)
        return p if fn and os.path.isfile(p) else None

    def set_clip(self, k, nid, wav):
        """Ta voix re-enregistree pour une note (page Pacenotes)."""
        j = self.get(k)
        n = next((x for x in (j or {}).get("notes", []) if x.get("id") == nid), None)
        if not n or not wav:
            return None
        try:                                                          # silences du debut / de la fin coupes
            import array
            with wave.open(io.BytesIO(wav)) as w:
                sr, a = w.getframerate(), array.array("h", w.readframes(w.getnframes()))
            a = Voice.trim(a, thr=0.06, keep=0.04, sr=sr)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(a.tobytes())
            wav = buf.getvalue()
        except Exception:
            return None
        cdir = os.path.join(self.dir, "_clips", re.sub(r"[^A-Za-z0-9_]", "", k))
        os.makedirs(cdir, exist_ok=True)
        fn = "n%d_%d.wav" % (int(time.time()), nid)
        with open(os.path.join(cdir, fn), "wb") as f:
            f.write(wav)
        n["clip"] = fn
        self.save(k, j)
        return j

    def rename(self, k, name):
        j = self.get(k)
        if not j:
            return None
        j["name"] = (name or "").strip()[:80]
        self.save(k, j)
        return j

    def edit(self, k, nid, text=None, restore=False, delete=False, add=None, wx=None):
        j = self.get(k)
        if not j:
            return None
        ns = j["notes"]
        wx = wx if wx in WX[1:] else None                            # correction pour une meteo (le sec reste la base)
        if add:                                                      # note ajoutee a la main (ex : "attention bosse")
            ns.append(dict({"at": round(float(add.get("at", 0))), "text": add.get("text", ""), "orig": "", "src": "toi", "edited": True, "added": True},
                           **({"only": wx} if wx else {})))
        n = next((x for x in ns if x.get("id") == nid), None)
        if n and wx and not n.get("only") and not delete:
            o = n.setdefault("wx", {})
            if restore:
                o.pop(wx, None)
            elif text is not None:
                o[wx] = text.strip()
        elif n and delete:
            ns.remove(n)
        elif n and restore:
            n["text"], n["edited"] = n.get("orig") or n["text"], False
        elif n and text is not None:
            n["text"], n["edited"] = text.strip(), text.strip() != n.get("orig")
        ns.sort(key=lambda x: x["at"])
        for i, x in enumerate(ns):
            x["id"] = i + 1
        self.save(k, j)
        return j

    # ---------------------------------------------------------------- notes du jeu (AC Rally, tables exportees)
    def gdir(self):
        d = os.path.join(self.dir, "_jeu")
        os.makedirs(d, exist_ok=True)
        return d

    def game_import(self, files):
        """[(nom, octets)] -> tables lues et rangees ; renvoie {"ok": [...], "err": [...]}."""
        ok, err = [], []
        for fn, raw in files:
            try:
                t = acr_table(raw)
                calls = acr_calls(t["rows"])
                if not calls:
                    raise ValueError("aucune annonce")
                st_, var, dr = acr_label(t["name"])
                fin = next((r["d"] for r in t["rows"] if "Finish" in r["w"]), None)          # ligne d'arrivee
                j = {"name": t["name"], "stage": st_, "variant": var, "dir": dr, "first": calls[0]["gd"], "finish": fin,
                     "calls": [{"gd": c["gd"], "text": c["text"]} for c in calls]}
                recorder.save_json(os.path.join(self.gdir(), re.sub(r"[^A-Za-z0-9_]", "", t["name"]) + ".json"), j)
                ok.append({"name": t["name"], "n": len(calls)})
            except Exception as e:
                err.append({"file": fn, "error": str(e)})
        res = {"ok": ok, "err": err}
        if ok:
            res["linked"] = self.game_auto_all()
        return res

    def game_scan(self, roots=None):
        """Cherche les exports FModel (...\\Pacenote\\Tables\\DT_Pacenote*.uasset) sur le PC et les importe."""
        home = os.path.expanduser("~")
        roots = roots or [os.path.join(home, x) for x in ("Desktop", "Downloads", "Documents", "Téléchargements", "OneDrive")] + [home]
        seen, files = set(), []
        for r0 in roots:
            if not os.path.isdir(r0):
                continue
            base_depth = r0.rstrip("\\/").count(os.sep)
            for dp, dns, fns in os.walk(r0):
                if dp.count(os.sep) - base_depth >= 9 or os.path.basename(dp).startswith((".", "$")) or "AppData" in dp:
                    dns[:] = []
                    continue
                for fn in fns:
                    if fn.startswith("DT_Pacenote") and fn.endswith(".uasset") and fn not in seen:
                        seen.add(fn)
                        try:
                            files.append((fn, open(os.path.join(dp, fn), "rb").read()))
                        except OSError:
                            pass
                if len(files) > 400:
                    break
        res = self.game_import(files)
        res["found"] = len(files)
        return res

    def game_list(self):
        out = []
        for fn in sorted(os.listdir(self.gdir())):
            if fn.endswith(".json"):
                j = recorder.load_json(os.path.join(self.gdir(), fn)) or {}
                if j.get("calls"):
                    mp = ACR_MAP.get(j["name"]) or {}
                    out.append({"name": j["name"], "stage": j.get("stage"), "variant": j.get("variant"), "dir": j.get("dir"), "n": len(j["calls"]),
                                "label": ("%s %s" % (mp["loc"], mp["name"])) if mp else None,
                                "span": round((j.get("finish") or j["calls"][-1]["gd"]) - j["first"])})
        return out

    def game_suggest(self, track, length=None):
        """Tables classees pour une speciale : meme nom d'abord, puis longueur la plus proche."""
        tp = _plain(track)
        exact = acr_table_for(track)
        lst = self.game_list()
        for t in lst:
            t["match"] = t["name"] == exact or (not exact and bool(t["stage"] and _plain(t["stage"]) in tp))
            t["gap"] = abs(t["span"] + 60 - length) if length else None
        lst.sort(key=lambda t: (not t["match"], t["gap"] if t["gap"] is not None else 0, t["name"]))
        return lst

    def _gat(self, j):
        for n in j["notes"]:
            if n.get("gd") is not None:
                n["at"] = max(0, round(n["gd"] - j["g0"]))

    def game_apply(self, game, track, table):
        """Remplace les notes d'une speciale par les vraies notes du jeu (tes corrections a la main sont gardees)."""
        t = recorder.load_json(os.path.join(self.gdir(), re.sub(r"[^A-Za-z0-9_]", "", table or "") + ".json"))
        if not t:
            return None
        k = self.key(game, track)
        old = self.get(k) or {}
        ref = None
        try:
            ref = self.reference(game, track)
        except Exception:
            pass
        ln = (ref or {}).get("len") or old.get("len")
        if t.get("finish") and ln and abs((t["finish"] - t["first"]) - ln) < max(400, ln * 0.25):
            g0, cal = t["finish"] - ln, "longueur du run"                    # l'annonce "arrivée" = la ligne d'arrivee
        else:
            g0, cal = t["first"] - 60, "estimé"                                # 1er virage ~60 m apres le depart, recale a la 1re arrivee
        notes = [{"gd": c["gd"], "text": c["text"], "orig": c["text"], "src": "jeu", "x0": None, "x1": None, "corner": None} for c in t["calls"]]
        for o in old.get("notes", []):                                         # garde tes corrections / ajouts
            if o.get("edited"):
                m = next((n for n in notes if o.get("gd") is not None and abs(n["gd"] - o["gd"]) < 1), None)
                if m:
                    m.update(text=o["text"], edited=True)
                elif o.get("added"):
                    notes.append(o)
        j = {"game": game, "track": track, "len": ln or round((t.get("finish") or t["calls"][-1]["gd"]) - g0), "run": (ref or {}).get("run"),
             "trk": (ref or {}).get("trk") or old.get("trk"), "src": (ref or {}).get("src"), "calls": [], "notes": notes,
             "gtable": t["name"], "g0": round(g0, 1), "cal": cal, "gfinish": t.get("finish")}
        self._gat(j)
        notes.sort(key=lambda n: n["at"])
        for i, n in enumerate(notes):
            n["id"] = i + 1
        self.save(k, j)
        return j

    def game_auto(self, game, track, force=False):
        """Associe tout seul la bonne table (nom de la speciale du jeu) si elle est importee. Garde tes corrections."""
        if "rally" not in (game or "").lower():
            return None
        tbl = acr_table_for(track)
        if not tbl or not os.path.isfile(os.path.join(self.gdir(), tbl + ".json")):
            return None
        j = self.get(self.key(game, track))
        if j and j.get("gtable") == tbl and not force:
            return None
        return self.game_apply(game, track, tbl)

    def game_auto_all(self):
        """Apres un import : toutes les speciales deja connues prennent leurs vraies notes."""
        n = 0
        for it in self.listing():
            try:
                if self.game_auto(it.get("game"), it.get("track")):
                    n += 1
            except Exception as e:
                print("  ! Notes du jeu :", e)
        return n

    def game_shift(self, k, m):
        """Decale toutes les notes du jeu de m metres (+ = plus tard)."""
        j = self.get(k)
        if not j or "g0" not in j:
            return None
        j["g0"] = round(j["g0"] - float(m), 1)
        j["cal"] = "réglé à la main"
        self._gat(j)
        j["notes"].sort(key=lambda n: n["at"])
        self.save(k, j)
        return j

    # ---------------------------------------------------------------- en course
    def feed(self, d, now):
        """Distance dans la speciale (calage sur le trace de reference, sinon vitesse integree) + 3 prochaines notes."""
        k = self.key(d.get("game"), d.get("track"))
        L = self.live
        with self.lock:
            if L["key"] != k:
                self._finish()
                L.update(key=k, i=0, dist=0.0, t=None, timeline=[], game=d.get("game"), track=d.get("track"))
                if d.get("track") and self.real and self.real.ok and k not in self._gtried:   # pack de vraies notes : la speciale prend ses notes
                    try:
                        if self.real_apply(d.get("game"), d.get("track")):
                            self._gtried.add(k)
                    except Exception as e:
                        print("  ! Notes du pack :", e)
                if d.get("track") and k not in self._gtried:            # nouvelle speciale : vraies notes du jeu si importees
                    self._gtried.add(k)
                    try:
                        if self.game_auto(d.get("game"), d.get("track")):
                            print("  > Notes du jeu associées :", d.get("track"))
                    except Exception as e:
                        print("  ! Notes du jeu :", e)
            j = self.get(k)
            if not j and d.get("track") and self.route_of and not (self.real and self.real.ok) and time.time() - self._geotried.get(k, 0) > 20:   # pas de notes : les notres, depuis le trace exact
                self._geotried[k] = time.time()
                try:
                    j = self.build_geo(d.get("game"), d.get("track"))
                    if j:
                        print("  > Pacenotes RSIM generees depuis le trace :", d.get("track"), "(%d notes)" % len(j["notes"]))
                except Exception as e:
                    print("  ! Pacenotes trace :", e)
            spd = d.get("speed") or 0
            if L["t"] is not None and not d.get("paused"):
                L["dist"] += max(0.0, spd / 3.6) * max(0.0, min(0.5, now - L["t"]))
            L["t"] = now
            trk = j and j.get("trk")
            if trk and d.get("posX") is not None and d.get("posZ") is not None:
                px, pz = d["posX"], d["posZ"]
                i0 = L["i"]
                win = range(max(0, i0 - 10), min(len(trk), i0 + 40))
                bi = min(win, key=lambda i: (trk[i][0] - px) ** 2 + (trk[i][1] - pz) ** 2, default=0)
                if (trk[bi][0] - px) ** 2 + (trk[bi][1] - pz) ** 2 > 40 ** 2:      # perdu (restart, reprise) : recherche sur tout le trace
                    bi = min(range(len(trk)), key=lambda i: (trk[i][0] - px) ** 2 + (trk[i][1] - pz) ** 2)
                L["i"], L["dist"] = bi, bi * STEP
            if j and j.get("geo") and trk:
                try:
                    self._geo_check(d, j, L)
                except Exception:
                    pass
            if spd < 1 and L["dist"] < 30:
                L["dist"] = 0.0
            if self.learn and spd > 2 and len(L["timeline"]) < 20000 and (not L["timeline"] or now - L["timeline"][-1][0] > 0.1):
                L["timeline"].append((now, L["dist"]))
            if self.learn and self.learner and not self.learner.on:
                self.learner.start()
            if not j:
                d["pn"] = {"d": round(L["dist"]), "next": [], "learn": self.learn}
                return
            if d.get("wx") in WX:                           # meteo donnee par le jeu (si l'adaptateur la connait)
                self.wx_game = d["wx"]
            wx = self.wx()
            notes = wx_notes(j["notes"], wx)
            if self.voice:                                   # ta voix de copilote (voix.html), synchro avec la distance
                self.voice.tick(d.get("game"), k, L["dist"], spd * WX_LEAD.get(wx, 1.0), notes)
            nx = [n for n in notes if n["at"] >= L["dist"] - 5][:3]
            d["pn"] = {"d": round(L["dist"]), "len": j.get("len"), "learn": self.learn, "wx": wx,
                       "next": [dict({"t": n["text"], "in": round(n["at"] - L["dist"]), "id": n["id"]}, **({"wxc": 1} if n["wxc"] else {})) for n in nx]}

    def _finish(self):
        """Fin d'une speciale en apprentissage : annonces du jeu -> distance -> notes de la speciale."""
        L = self.live
        if not (self.learner and L.get("key") and L["timeline"]):
            return
        calls = []
        tl = L["timeline"]
        mic = self.learner.src == "mic"
        k = self.key(L["game"], L["track"])
        cdir = os.path.join(self.dir, "_clips", k)
        raw = self.learner.pop_calls()
        for i, (t, txt) in enumerate(raw):
            j_ = next((k_ for k_ in range(len(tl)) if tl[k_][0] >= t), None)
            if j_ is None:
                continue
            c = {"d": round(tl[j_][1]), "text": txt, "src": "toi" if mic else "jeu"}
            if mic:                                                   # ta voix pour cette note (jusqu'a l'annonce suivante, 5 s max)
                t1 = min(raw[i + 1][0] - 0.05 if i + 1 < len(raw) else t + 5, t + 5)
                wav = self.learner.clip(t - 0.25, t1)
                if wav:
                    os.makedirs(cdir, exist_ok=True)
                    fn = "r%d_%d.wav" % (int(time.time()), i)
                    with open(os.path.join(cdir, fn), "wb") as f:
                        f.write(wav)
                    c["clip"] = fn
            calls.append(c)
        if mic and self.learner.pcm:                                  # toute la reco, pour la reecouter
            try:
                os.makedirs(cdir, exist_ok=True)
                with open(os.path.join(cdir, "reco.wav"), "wb") as f:
                    f.write(self.learner.full_wav())
            except OSError:
                pass
        if len(calls) >= (1 if mic else 3):
            try:
                if not self.build(L["game"], L["track"], calls, keep_edits=not mic):
                    self.build_raw(L["game"], L["track"], calls, L["dist"])
                if mic:
                    j = self.get(k)
                    if j:
                        j["reco"] = {"at": time.time(), "n": len(calls)}
                        self.save(k, j)
                print("  > Pacenotes %s : %s (%d annonces)" % ("de ta reco" if mic else "apprises", L["track"], len(calls)))
            except Exception as e:
                print("  ! Pacenotes :", e)

    def idle(self):
        with self.lock:
            self._finish()
            self.live.update(key=None, timeline=[])

    def learn_stop(self):
        """Fin de la reco / de l'apprentissage demandee : on fabrique les notes tout de suite."""
        with self.lock:
            self._finish()
            self.live.update(timeline=[])
        self.learn = False
        if self.learner:
            self.learner.stop()


# ======================================================================
# VOIX DE COPILOTE PERSO (Mode Rally) : presets enregistres au micro, lus en synchro avec les pacenotes
#   voices/<preset>/preset.json + <cle>.wav (mono 16 bits, decoupe/normalise par web/voix.html)
#   voices.json : {on, active: {jeu: preset}, lead (s d'avance), minlead (m)}
# ======================================================================
import base64
import io
import shutil
import tempfile
import wave
import zipfile

# (cle, texte a dire, rubrique) : liste unique utilisee par le prompteur, l'export et la lecture
VOICE_VOCAB = [
    ("gauche", "gauche", "Sens"), ("droite", "droite", "Sens"),
    ("n1", "un", "Chiffres"), ("n2", "deux", "Chiffres"), ("n3", "trois", "Chiffres"), ("n4", "quatre", "Chiffres"),
    ("n5", "cinq", "Chiffres"), ("n6", "six", "Chiffres"), ("epingle", "épingle", "Chiffres"),
    ("serre", "serre", "Précisions"), ("ouvre", "s'ouvre", "Précisions"), ("long", "long", "Précisions"),
    ("court", "court", "Précisions"), ("tres", "très", "Précisions"),
    ("attention", "attention", "Dangers"), ("prudence", "prudence", "Dangers"), ("danger", "danger", "Dangers"),
    ("bosse", "bosse", "Dangers"), ("saut", "saut", "Dangers"), ("crete", "crête", "Dangers"), ("compression", "compression", "Dangers"),
    ("ncp", "ne coupe pas", "Dangers"), ("coupe", "coupe", "Dangers"), ("gravier", "gravier", "Dangers"), ("pont", "pont", "Dangers"),
    ("jonction", "jonction", "Dangers"),
    ("d30", "trente", "Distances"), ("d40", "quarante", "Distances"), ("d50", "cinquante", "Distances"), ("d60", "soixante", "Distances"),
    ("d80", "quatre-vingts", "Distances"), ("d100", "cent", "Distances"), ("d150", "cent cinquante", "Distances"),
    ("d200", "deux cents", "Distances"), ("d300", "trois cents", "Distances"), ("d400", "quatre cents", "Distances"),
    ("d500", "cinq cents", "Distances"), ("metres", "mètres", "Liaisons"),
    ("sur", "sur", "Liaisons"), ("jusqua", "jusqu'à", "Liaisons"),
    ("interieur", "intérieur", "Précisions"), ("exterieur", "extérieur", "Précisions"),
    ("glissant", "glissant", "Dangers"), ("pierres", "pierres", "Dangers"), ("ornieres", "ornières", "Dangers"), ("eau", "eau", "Dangers"),
    ("et", "et", "Liaisons"), ("puis", "puis", "Liaisons"), ("dans", "dans", "Liaisons"),
    ("depart", "Départ dans cinq secondes", "Spéciale"), ("compte", "Trois, deux, un, partez !", "Spéciale"),
    ("arrivee", "Arrivée !", "Spéciale"), ("bravo", "Bien joué, belle spéciale !", "Spéciale"), ("restart", "On recommence.", "Spéciale"),
]
VOICE_VOCAB += [(k, t, "Météo") for k, t in (("flaque", "flaque"), ("boue", "boue"), ("verglas", "verglas"), ("neige", "neige"),
                                              ("humide", "humide"), ("mouille", "mouillé"))]
VOICE_VOCAB += [("equerre", "équerre", "AC Rally"), ("peutetre", "peut-être", "AC Rally"), ("devers", "dévers", "AC Rally"), ("aveugle", "aveugle", "AC Rally"), ("garde", "garde", "AC Rally"), ("freine", "freine", "AC Rally"), ("fam", "frein à main", "AC Rally")]
VOICE_VOCAB += [("referme", "se referme", "DiRT Rally 2.0"), ("continue", "continue", "DiRT Rally 2.0"), ("soudain", "soudain", "DiRT Rally 2.0"), ("etroit", "étroit", "DiRT Rally 2.0"), ("portail", "portail", "DiRT Rally 2.0"), ("tunnel", "tunnel", "DiRT Rally 2.0"), ("creux", "creux", "DiRT Rally 2.0"), ("montee", "montée", "DiRT Rally 2.0"), ("descente", "descente", "DiRT Rally 2.0"), ("paves", "pavés", "DiRT Rally 2.0"), ("asphalte", "asphalte", "DiRT Rally 2.0"), ("terre", "terre", "DiRT Rally 2.0"), ("bottes", "bottes de paille", "DiRT Rally 2.0"), ("gue", "gué", "DiRT Rally 2.0"), ("travers", "à travers", "DiRT Rally 2.0")]
VOICE_VOCAB += [("cd5", "Cinq", "Départ"), ("cd4", "Quatre", "Départ"), ("cd3", "Trois", "Départ"), ("cd2", "Deux", "Départ"), ("cd1", "Un", "Départ"), ("go", "Partez !", "Départ")]          # compte a rebours, cale sur le depart de chaque jeu
VOICE_KEYS = {k for k, _, _ in VOICE_VOCAB}
_TOK = {"gauche": "gauche", "droite": "droite", "épingle": "epingle", "serre": "serre", "s'ouvre": "ouvre", "long": "long", "court": "court",
        "très": "tres", "attention": "attention", "prudence": "prudence", "danger": "danger", "bosse": "bosse", "saut": "saut", "crête": "crete",
        "compression": "compression", "coupe": "coupe", "gravier": "gravier", "pont": "pont", "jonction": "jonction", "et": "et", "puis": "puis",
        "dans": "dans", "arrivée": "arrivee", "mètres": "metres", "metres": "metres", "mètre": "metres",
        "sur": "sur", "jusqu'à": "jusqua", "intérieur": "interieur", "extérieur": "exterieur", "glissant": "glissant", "pierres": "pierres",
        "ornières": "ornieres", "eau": "eau", "flaque": "flaque", "boue": "boue", "verglas": "verglas", "neige": "neige", "humide": "humide",
        "mouillé": "mouille", "équerre": "equerre", "peut-être": "peutetre", "dévers": "devers", "aveugle": "aveugle", "garde": "garde", "freine": "freine", "referme": "referme", "continue": "continue", "soudain": "soudain", "étroit": "etroit", "portail": "portail", "tunnel": "tunnel", "creux": "creux", "montée": "montee", "descente": "descente", "pavés": "paves", "asphalte": "asphalte", "terre": "terre", "gué": "gue"}


_SAY = {k: t for k, t, _ in VOICE_VOCAB}
PHRASE_RE = re.compile(r"^p_[a-z0-9_]{1,120}$")


def phrase_key(keys):
    """['droite', 'n3', 'serre', 'd100'] -> 'p_droite_n3_serre_d100' (une phrase enregistree d'une traite)."""
    return "p_" + "_".join(keys)


def phrase_say(keys):
    """Texte a lire pour une phrase : 'droite trois serre, cent' ; 'épingle droite'."""
    ks = list(keys)
    if len(ks) >= 2 and ks[0] in ("gauche", "droite") and ks[1] == "epingle":
        ks[0], ks[1] = ks[1], ks[0]
    out = []
    for k in ks:
        w = _SAY.get(k, k)
        out.append((", " + w) if k.startswith("d") and k[1:].isdigit() and out and ks[len(out) - 1] != "dans" else w)
    return " ".join(out).replace(" ,", ",")


ING_RE = re.compile(r"^i_[a-z0-9_]{1,60}$")        # voix ingenieur (Mode GT3) : cles du catalogue web/ingenieur.json


def ing_total():
    try:
        j = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "ingenieur.json"), encoding="utf-8"))
        return len(j["words"]) + len(j["msgs"]) + len(j["links"])
    except Exception:
        return 0


def valid_clip_key(k):
    return bool(ING_RE.match(k or "")) or k in VOICE_KEYS or bool(PHRASE_RE.match(k or "") and all(x in VOICE_KEYS for x in _split_phrase(k)))


def _split_phrase(k):
    """'p_droite_n3_serre' -> ['droite', 'n3', 'serre'] (les cles de mots n'ont pas de '_')."""
    return [x for x in k[2:].split("_") if x]


def note_keys(text):
    """Texte d'une note ('droite 3 serre · 100') -> cles des enregistrements a enchainer."""
    t = (text or "").lower().replace("ne coupe pas", " __ncp__ ")
    out = []
    for w in t.replace("·", " ").split():
        k = "ncp" if w == "__ncp__" else ("n" + w) if w in "123456" and len(w) == 1 else ("d" + w) if w.isdigit() else _TOK.get(w)
        if k in VOICE_KEYS:
            out.append(k)
    return out


def spoken(text):
    """'gauche 4 serre · 100' -> 'gauche quatre serre, cent' (lu par la voix de synthese)."""
    nb = {"1": "un", "2": "deux", "3": "trois", "4": "quatre", "5": "cinq", "6": "six"}
    w = [nb.get(x, x) for x in (text or "").replace("·", " , ").split()]
    return " ".join(w).replace(" ,", ",")


class Voice:
    def __init__(self, base):
        self.tom_say = None                             # voix de Tom (synthese de l'ingenieur), branchee par server.py
        self.phrase_files = None                        # vraies notes : [ids de phrases] -> fichiers wav (realnotes), branche par server.py
        self.dir = os.path.join(base, "voices")
        self.cfg_path = os.path.join(base, "voices.json")
        os.makedirs(self.dir, exist_ok=True)
        self.cfg = dict({"on": False, "active": {}, "lead": 3.5, "minlead": 45, "gap": 20, "rate": 1.0},
                        **(recorder.load_json(self.cfg_path, {}) or {}))
        self.q = queue.Queue(maxsize=8)
        self.clip_of = None                              # (cle speciale, fichier) -> chemin de ta voix pour une note (Pacenotes)
        self.said, self.last = set(), (None, 0.0)
        self.playing = False
        threading.Thread(target=self._work, daemon=True).start()
        threading.Thread(target=self.repair_all, daemon=True).start()

    # ------------------------------------------- reparation des voix "au ralenti"
    @staticmethod
    def dedup(a, sr=24000):
        """Enregistrement double (micro ouvert deux fois) : chaque bloc de son est recopie -> voix lente et robotique.
        On retire les morceaux qui sont la copie exacte d'un morceau 8-60 ms plus tot."""
        import numpy as np
        a = np.asarray(a, dtype=np.float64)
        for _ in range(6):
            n = len(a); W, step = 160, 32
            lo, hi = int(sr * 0.008), int(sr * 0.06)
            keep = np.ones(n, bool); pk = float(np.abs(a).max()) if n else 0.0
            if not pk:
                return a
            tol = (pk * 0.006 + 20) * 3
            i = hi
            while i + W < n:
                x = a[i:i + W]; ex = float((x * x).sum())
                if ex < (pk * 0.008) ** 2 * W:
                    i += step; continue
                seg = a[i - hi:i - lo + W]
                num = np.correlate(seg, x, "valid"); e2 = np.convolve(seg * seg, np.ones(W), "valid")
                c = num / np.sqrt(ex * e2 + 1e-9); k = int(np.argmax(c)); bl = hi - k
                if c[k] > 0.995 and np.abs(x - a[i - bl:i - bl + W]).max() < tol:
                    j = i
                    while j + W < n and np.abs(a[j:j + W] - a[j - bl:j - bl + W]).max() < tol:
                        j += step
                    j = max(j, i + step); keep[i:j] = False; i = j
                else:
                    i += step
            b = a[keep]
            if len(b) >= len(a) - sr * 0.005:
                return b
            a = b
        return a

    def repair(self, pid):
        """Repare les enregistrements doubles d'une voix (originaux gardes dans _avant_reparation). -> nb de fichiers repares"""
        d, n = self.pdir(pid), 0
        try:
            import numpy as np
        except Exception:
            return 0
        bak = os.path.join(d, "_avant_reparation")
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".wav"):
                continue
            p = os.path.join(d, fn)
            try:
                with wave.open(p) as w:
                    if w.getsampwidth() != 2 or w.getnchannels() != 1:
                        continue
                    sr, raw = w.getframerate(), w.readframes(w.getnframes())
                a = np.frombuffer(raw, dtype=np.int16)
                b = self.dedup(a, sr)
                if len(b) > len(a) * 0.85:                # rien (ou presque) de double : on ne touche pas
                    continue
                os.makedirs(bak, exist_ok=True)
                if not os.path.exists(os.path.join(bak, fn)):
                    shutil.copy2(p, os.path.join(bak, fn))
                with wave.open(p, "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
                    w.writeframes(np.clip(b, -32768, 32767).astype(np.int16).tobytes())
                n += 1
            except Exception:
                pass
        return n

    def repair_all(self):
        """Au demarrage : chaque voix est verifiee une fois (marqueur .verifiee)."""
        try:
            for pid in os.listdir(self.dir):
                d = os.path.join(self.dir, pid)
                mk = os.path.join(d, ".verifiee")
                if os.path.isdir(d) and not os.path.exists(mk):
                    self.repair(pid)
                    open(mk, "w").close()
        except Exception:
            pass

    # ---------------------------------------------------------------- presets
    @staticmethod
    def _id(s):
        return re.sub(r"[^a-z0-9_-]", "", (s or "").lower())[:40]

    def pdir(self, pid):
        return os.path.join(self.dir, self._id(pid))

    def preset(self, pid):
        j = recorder.load_json(os.path.join(self.pdir(pid), "preset.json"))
        if not j:
            return None
        d = self.pdir(pid)
        j["clips"] = {fn[:-4]: "voices/%s/%s?v=%d" % (self._id(pid), fn, int(os.path.getmtime(os.path.join(d, fn))))
                      for fn in sorted(os.listdir(d)) if fn.endswith(".wav") and valid_clip_key(fn[:-4])}
        j.setdefault("phrases", [])
        return j

    def listing(self):
        out = []
        for pid in sorted(os.listdir(self.dir)):
            j = self.preset(pid)
            if j:
                if j.get("kind") == "ing":
                    out.append({"id": pid, "name": j.get("name", pid), "game": j.get("game", ""), "author": j.get("author", ""), "kind": "ing",
                                "n": sum(1 for k in j["clips"] if k.startswith("i_")), "total": ing_total(), "phrases": 0, "updated": j.get("updated")})
                    continue
                nw = sum(1 for k in j["clips"] if k in VOICE_KEYS)
                out.append({"id": pid, "name": j.get("name", pid), "game": j.get("game", ""), "author": j.get("author", ""), "kind": "copilote",
                            "n": nw, "total": len(VOICE_VOCAB), "phrases": len(j["clips"]) - nw, "updated": j.get("updated")})
        return out

    def save_preset(self, data):
        pid = self._id(data.get("id")) or self._id("voix_%d" % time.time())
        d = self.pdir(pid)
        os.makedirs(d, exist_ok=True)
        j = recorder.load_json(os.path.join(d, "preset.json"), {}) or {}
        if data.get("kind") in ("ing", "copilote"):
            j["kind"] = data["kind"]
        for k in ("name", "game", "author", "lang"):
            if k in data:
                j[k] = str(data[k])[:80]
        if isinstance(data.get("phrases"), list):         # mes phrases en plus (cles p_...)
            j["phrases"] = [p for p in data["phrases"] if isinstance(p, str) and valid_clip_key(p) and p.startswith("p_")][:500]
        j.update(id=pid, updated=int(time.time()), version=1)
        j.setdefault("created", int(time.time()))
        recorder.save_json(os.path.join(d, "preset.json"), j)
        return self.preset(pid)

    def save_clip(self, pid, key, b64):
        if not valid_clip_key(key) or not self.preset(pid):
            return None
        raw = base64.b64decode(b64.split(",", 1)[-1])
        with wave.open(io.BytesIO(raw)) as w:           # verifie que c'est bien un WAV lisible
            if w.getnframes() <= 0:
                return None
        with open(os.path.join(self.pdir(pid), key + ".wav"), "wb") as f:
            f.write(raw)
        return self.save_preset({"id": pid})

    def del_clip(self, pid, key):
        p = os.path.join(self.pdir(pid), (key if valid_clip_key(key) else "_") + ".wav")
        if os.path.isfile(p):
            os.remove(p)
        return self.preset(pid)

    def delete(self, pid):
        d = self.pdir(pid)
        if os.path.isdir(d) and self._id(pid):
            shutil.rmtree(d)
        for g, v in list(self.cfg["active"].items()):
            if v == self._id(pid):
                del self.cfg["active"][g]
        self.save_cfg({})

    def export(self, pid):
        """Preset -> .zip a partager (preset.json + les .wav)."""
        d = self.pdir(pid)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for fn in sorted(os.listdir(d)):
                if fn == "preset.json" or (fn.endswith(".wav") and valid_clip_key(fn[:-4])):
                    z.write(os.path.join(d, fn), fn)
        return buf.getvalue()

    def import_zip(self, raw, name=None):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = z.namelist()
            info = json.loads(z.read("preset.json")) if "preset.json" in names else {}
            pid = self._id(info.get("id") or "voix")
            base, k = pid, 2
            while os.path.isdir(self.pdir(pid)):         # deja un preset de ce nom : on ne l'ecrase pas
                pid, k = "%s_%d" % (base, k), k + 1
            os.makedirs(self.pdir(pid))
            for fn in names:
                b = os.path.basename(fn)
                if b.endswith(".wav") and valid_clip_key(b[:-4]):
                    with open(os.path.join(self.pdir(pid), b), "wb") as f:
                        f.write(z.read(fn))
        return self.save_preset({"id": pid, "name": name or info.get("name") or pid, "game": info.get("game", ""), "author": info.get("author", ""), "kind": info.get("kind", "copilote"),
                                 "phrases": info.get("phrases", [])})

    def save_cfg(self, data):
        if isinstance(data.get("start"), dict):                       # calage du "partez" par jeu (secondes)
            self.cfg.setdefault("start", {}).update({str(g)[:40]: max(-3.0, min(3.0, float(v))) for g, v in data["start"].items()})
        if isinstance(data.get("ingBriefItems"), dict):                  # briefing : quelles infos dire
            self.cfg["ingBriefItems"] = {str(k)[:20]: bool(v) for k, v in data["ingBriefItems"].items()}
        if isinstance(data.get("ingDashes"), list):                     # dashs a appeler a la voix : [{say, id}]
            self.cfg["ingDashes"] = [{"say": " ".join(str(x.get("say") or "").lower().split())[:40], "id": str(x.get("id") or "")[:120]}
                                     for x in data["ingDashes"][:30] if isinstance(x, dict) and x.get("say") and x.get("id")]
        if "ingWake" in data:
            self.cfg["ingWake"] = " ".join(str(data["ingWake"] or "").lower().split())[:30]
        for k in ("ingOn", "ingAuto", "ingBrief"):                      # ingenieur en direct
            if k in data:
                self.cfg[k] = bool(data[k])
        if "micName" in data:
            self.cfg["micName"] = str(data["micName"] or "")[:80]
        if data.get("ingVoice") in ("auto", "mine", "tts"):                 # voix de l'ingenieur : la tienne / Windows / les deux
            self.cfg["ingVoice"] = data["ingVoice"]
        if data.get("ttsEngine") in ("windows", "piper"):
            self.cfg["ttsEngine"] = data["ttsEngine"]
        if "ttsPiper" in data:
            self.cfg["ttsPiper"] = str(data["ttsPiper"] or "tom")[:20]
        if "ttsRadio" in data:
            self.cfg["ttsRadio"] = bool(data["ttsRadio"])
        if "ingVolume" in data:
            try:
                self.cfg["ingVolume"] = max(0.2, min(3.0, float(data["ingVolume"])))
            except (TypeError, ValueError):
                pass
        if "ttsVoice" in data:
            self.cfg["ttsVoice"] = str(data["ttsVoice"] or "")[:80]
        if "ttsRate" in data:
            self.cfg["ttsRate"] = max(-10, min(10, int(data["ttsRate"] or 0)))
        if "ingPid" in data:
            self.cfg["ingPid"] = self._id(data["ingPid"]) if data["ingPid"] else ""
        if "tom" in data:
            self.cfg["tom"] = bool(data["tom"])
        if "packOn" in data:
            self.cfg["packOn"] = bool(data["packOn"])
        if "packOff" in data:
            self.cfg["packOff"] = bool(data["packOff"])
        for k in ("on", "lead", "minlead", "gap", "rate"):
            if k in data:
                v = data[k]
                self.cfg[k] = bool(v) if k == "on" else max(1.0, min(8.0, float(v))) if k == "lead" else \
                    max(-80, min(200, int(v))) if k == "gap" else max(0.8, min(1.6, float(v))) if k == "rate" else max(10, min(200, int(v)))
        if isinstance(data.get("active"), dict):
            for g, v in data["active"].items():
                if v:
                    self.cfg["active"][str(g)] = self._id(v)
                else:
                    self.cfg["active"].pop(str(g), None)
        recorder.save_json(self.cfg_path, self.cfg)
        return self.cfg

    # ---------------------------------------------------------------- lecture
    def clips(self, pid, keys):
        """Cles d'une note -> fichiers a enchainer : la plus longue phrase enregistree d'abord (voix naturelle), sinon les mots."""
        d, out, i, n = self.pdir(pid), [], 0, len(keys)
        while i < n:
            for j in range(n, i + 1, -1):
                p = os.path.join(d, phrase_key(keys[i:j]) + ".wav")
                if os.path.isfile(p):
                    out.append(p)
                    i = j
                    break
            else:
                p = self.pick(d, keys[i])
                if p:
                    out.append(p)
                i += 1
        return out

    def pick(self, d, k):
        """Une cle -> un de ses enregistrements : l'original ou une variante (k__v2, k__v3...), jamais la meme deux fois de suite."""
        import random
        c = [f for f in [os.path.join(d, k + ".wav")] + [os.path.join(d, "%s__v%d.wav" % (k, n)) for n in range(2, 7)] if os.path.isfile(f)]
        if not c:
            return None
        last = getattr(self, "_lastpick", {})
        f = random.choice([x for x in c if x != last.get(k)] or c)
        last[k] = f
        self._lastpick = last
        return f

    def say(self, pid, keys):
        files = self.clips(pid, keys)
        if files:
            try:
                self.q.put_nowait((files, int(self.cfg.get("gap", 20)), float(self.cfg.get("rate", 1.0)), float(self.cfg.get("ingVolume", 1.0))))
            except queue.Full:
                pass
        return len(files)

    @staticmethod
    def trim(a, thr=0.04, keep=0.012, sr=24000):
        """Coupe le silence avant / apres un enregistrement (mono 16 bits) en gardant 12 ms."""
        pk = max((abs(v) for v in a), default=0)
        if not pk:
            return a
        lim = pk * thr
        i0 = next((i for i, v in enumerate(a) if abs(v) > lim), 0)
        i1 = len(a) - next((i for i, v in enumerate(reversed(a)) if abs(v) > lim), 0)
        k = int(sr * keep)
        return a[max(0, i0 - k):min(len(a), i1 + k)]

    @staticmethod
    def squeeze(a, sr=24000, max_pause=0.12, keep=0.06):
        """Raccourcit les blancs a l'interieur d'un enregistrement (pauses > 120 ms ramenees a 60 ms)."""
        import array
        pk = max((abs(v) for v in a), default=0)
        if not pk:
            return a
        fr = max(1, int(sr * 0.01)); lim = pk * 0.05
        loud = [max((abs(v) for v in a[i:i + fr]), default=0) > lim for i in range(0, len(a), fr)]
        out, i, n = array.array("h"), 0, len(loud)
        mp, kp = int(max_pause / 0.01), int(keep / 0.01)
        while i < n:
            if not loud[i]:
                j = i
                while j < n and not loud[j]:
                    j += 1
                if j - i > mp and i > 0 and j < n:                 # pause au milieu : on n'en garde qu'un bout
                    h = kp // 2
                    out.extend(a[i * fr:(i + h) * fr]); out.extend(a[(j - h) * fr:j * fr])
                else:
                    out.extend(a[i * fr:j * fr])
                i = j
            else:
                out.extend(a[i * fr:(i + 1) * fr]); i += 1
        return out

    @staticmethod
    def stretch(a, rate, sr=24000):
        """Vitesse sans changer la hauteur de la voix (WSOLA). rate 1.2 = 20 % plus rapide."""
        import array
        if abs(rate - 1.0) < 0.02 or len(a) < sr // 10:
            return a
        W = int(sr * 0.03); H = W // 2; tol = int(sr * 0.006); Ha = H * rate
        win = [0.5 - 0.5 * math.cos(2 * math.pi * i / W) for i in range(W)]
        n_out = int(len(a) / rate) + W
        out = [0.0] * (n_out + W); wsum = [0.0] * (n_out + W)
        try:
            import numpy as np
            A = np.asarray(a, dtype=np.float64); NP = True
        except Exception:
            NP = False
        prev = 0; k = 0
        while True:
            nom = int(k * Ha)
            if nom + W + tol >= len(a):
                break
            if k == 0:
                pos = nom
            else:                                             # morceau qui colle le mieux a la suite naturelle du precedent
                ref0 = prev + H
                lo, hi = max(0, nom - tol), min(len(a) - W, nom + tol)
                if NP:
                    ref = A[ref0:ref0 + W:3]
                    best, pos = -1e30, nom
                    for c in range(lo, hi + 1, 2):
                        v = float(np.dot(ref, A[c:c + W:3]))
                        if v > best:
                            best, pos = v, c
                else:
                    best, pos = -1e30, nom
                    ref = a[ref0:ref0 + W:4]
                    for c in range(lo, hi + 1, 3):
                        seg = a[c:c + W:4]
                        v = sum(x * y for x, y in zip(ref, seg))
                        if v > best:
                            best, pos = v, c
            o = k * H
            for i in range(W):
                out[o + i] += a[pos + i] * win[i]; wsum[o + i] += win[i]
            prev = pos; k += 1
        m = k * H + H
        return array.array("h", (max(-32768, min(32767, int(out[i] / wsum[i]))) if wsum[i] > 1e-3 else 0 for i in range(m)))

    _ST = {}

    @classmethod
    def prep(cls, path, a, sr, rate):
        """Enregistrement pret a jouer : blancs coupes + vitesse (garde en memoire)."""
        try:
            key = (path, os.path.getmtime(path), round(rate, 2), sr)
        except OSError:
            key = None
        if key and key in cls._ST:
            return cls._ST[key]
        b = cls.stretch(cls.squeeze(cls.trim(a, sr=sr), sr=sr), rate, sr=sr)
        if key:
            if len(cls._ST) > 600:
                cls._ST.clear()
            cls._ST[key] = b
        return b

    @classmethod
    def join(cls, files, gap=20, rate=1.0):
        """Enchaine des WAV mono 16 bits : silences coupes, 'gap' ms entre deux (negatif = ils se chevauchent en fondu),
        'rate' = vitesse de lecture (1.1 = 10 % plus rapide). -> octets d'un WAV."""
        try:                                             # deja prepare (notes prechauffees au depart de la speciale) : instantane
            jk = (tuple(files), tuple(os.path.getmtime(f) for f in files), gap, round(rate, 2))
        except OSError:
            jk = None
        jc = cls.__dict__.get("_JC")
        if jc is None:
            jc = cls._JC = {}
        if jk and jk in jc:
            return jc[jk]
        out_ = cls._join(files, gap, rate)
        if jk and out_:
            if len(jc) > 1500:
                jc.clear()
            jc[jk] = out_
        return out_

    @classmethod
    def _join(cls, files, gap=20, rate=1.0):
        import array
        sr, parts = None, []
        for p in files:
            with wave.open(p) as w:
                if w.getsampwidth() != 2:
                    continue
                r_, ch = w.getframerate(), w.getnchannels()
                a = array.array("h", w.readframes(w.getnframes()))
                if ch > 1:
                    a = array.array("h", a[::ch])
                sr = sr or r_
                if r_ != sr and len(a) > 1:                  # autre frequence (ta voix 24 kHz / voix du pack 44,1 kHz) : reechantillonnee
                    n2, k = max(1, int(len(a) * sr / r_)), r_ / float(sr)
                    a = array.array("h", (a[min(len(a) - 1, int(i * k))] for i in range(n2)))
                parts.append(cls.prep(p, a, sr, max(0.8, min(1.6, rate))))
        if not parts:
            return None
        g = int(sr * gap / 1000.0)
        out = array.array("h", parts[0])
        for a in parts[1:]:
            if g >= 0:
                out.extend(array.array("h", bytes(2 * g)))
                out.extend(a)
            else:                                        # chevauchement : fondu croise sur -gap ms
                n = min(-g, len(out), len(a))
                st = len(out) - n
                for i in range(n):
                    k = i / max(1, n)
                    out[st + i] = max(-32768, min(32767, int(out[st + i] * (1 - k) + a[i] * k)))
                out.extend(a[n:])
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)                                       # vitesse deja appliquee sans changer la voix
            w.writeframes(out.tobytes())
        return buf.getvalue()

    def _work(self):
        tmp = os.path.join(tempfile.gettempdir(), "rsim_voix.wav")
        while True:
            item = self.q.get()
            files, gap, rate = item[:3]
            vol = item[3] if len(item) > 3 else 1.0              # ingenieur : volume regle dans son menu
            if len(item) > 4 and time.time() - item[4] > 2.5:    # note en retard (file d'attente) : on la saute plutot que la dire trop tard
                continue
            data = self.join(files, gap, rate)
            if not data:
                continue
            self.playing = True
            try:
                import winsound
                with open(tmp, "wb") as f:
                    f.write(data)
                play = tmp
                if abs(vol - 1.0) > 0.03:
                    import tts as _tts
                    play = _tts.gain(tmp, vol)
                winsound.PlaySound(play, winsound.SND_FILENAME | winsound.SND_NODEFAULT)   # bloquant : les notes s'enchainent
            except Exception:
                time.sleep(0.2)                         # pas sous Windows (tests) : on ne joue rien
            self.playing = False

    def tick(self, game, stage_key, dist, speed, notes):
        """Appele a chaque trame (speciale en cours) : annonce chaque note une fois, avec 'lead' secondes d'avance."""
        tom = bool(self.cfg.get("tom")) and self.tom_say is not None     # Tom (voix de l'ingenieur) lit les notes quand pas de voix enregistree
        pk = bool(self.cfg.get("packOn")) and self.phrase_files is not None   # vraies notes : ta voix phrase par phrase, sinon la voix du pack
        if not self.cfg.get("on") and not tom and not pk:
            return
        pid = (self.cfg["active"].get(game) or self.cfg["active"].get("*")) if self.cfg.get("on") else None
        own = self.cfg.get("on") and any(n.get("clip") for n in notes)    # ta reco : ta voix enregistree note par note
        if not pid and not own and not tom and not pk:
            return
        k, d0 = self.last
        if k != stage_key or dist < d0 - 60:            # autre speciale ou restart : on reprend depuis le debut
            self.said = set()
            if pk and k != stage_key:                    # prechauffe toutes les notes de la speciale : plus de retard a l'annonce
                gap_, rate_ = int(self.cfg.get("gap", 20)), float(self.cfg.get("rate", 1.0))
                lst = [self.phrase_files(n["ph"]) for n in notes if n.get("ph")]

                def warm(lst=lst):
                    for fs in lst:
                        try:
                            if fs:
                                self.join(fs, gap_, rate_)
                        except Exception:
                            pass
                threading.Thread(target=warm, daemon=True).start()
        self.last = (stage_key, dist)
        ahead = max(float(self.cfg.get("minlead", 45)), (speed or 0) / 3.6 * float(self.cfg.get("lead", 3.5)))
        for n in notes:
            if n["at"] < dist - 5 or n["at"] - dist > ahead:
                continue
            if n["id"] in self.said:
                continue
            self.said.add(n["id"])
            if pk and n.get("ph"):
                fs = self.phrase_files(n["ph"])
                if fs:
                    try:
                        self.q.put_nowait((fs, int(self.cfg.get("gap", 20)), float(self.cfg.get("rate", 1.0)), 1.0, time.time()))
                    except queue.Full:
                        pass
                    continue
            cp = self.clip_of and n.get("clip") and self.clip_of(stage_key, n["clip"])
            if cp:
                try:
                    self.q.put_nowait(([cp], int(self.cfg.get("gap", 20)), float(self.cfg.get("rate", 1.0))))
                except queue.Full:
                    pass
            elif pid:
                self.say(pid, note_keys(n["text"]))
            elif tom:
                try:
                    self.tom_say(spoken(n["text"]))
                except Exception:
                    pass
