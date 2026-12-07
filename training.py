# RSIM - entrainement : planning (1 semaine = Circuit ou Rallye, choisi en debut de semaine), objectifs mesures
# automatiquement, courbes de progres (regularite, freinage degressif, sortie de virage, douceur volant),
# temps ranges par circuit / speciale et par voiture (sans doublon), trace propre du circuit.
import datetime
import json
import math
import os
import re
import threading
import time
import unicodedata

import analysis
import recorder

RALLY_RE = re.compile(r"rally|wrc|dirt|rbr|burns", re.I)

# ------------------------------------------------------------------ programmes (8 semaines par discipline)
# objectifs : (cle, seuil, libelle). Cles mesurees : laps, runs, gap (s), trail, exit, steer (scores /100), pb (records)
PROGRAM = {
    "gt3": [
        {"t": "Régularité", "s": ["10 tours à 90 %", "3 relais de 10 tours", "10 tours sans sortie", "Test : 5 tours chrono"],
         "o": [("laps", 40, "40 tours valides"), ("gap", 1.0, "Écart meilleur / pire < 1 s")]},
        {"t": "Freinage dégressif", "s": ["Freiner 10 m plus tôt, relâcher en tournant", "Repères : -5 m par tour", "3 tours ABS au minimum", "Test : 5 tours chrono"],
         "o": [("trail", 55, "Freinage dégressif ≥ 55"), ("laps", 30, "30 tours valides")]},
        {"t": "Regard et trajectoire", "s": ["Regarder la corde dès le freinage", "Regarder la sortie avant d'y être", "Une trajectoire, répétée", "Test : 5 tours chrono"],
         "o": [("gap", 0.8, "Écart meilleur / pire < 0,8 s"), ("steer", 60, "Douceur volant ≥ 60")]},
        {"t": "Sortie de virage", "s": ["Gaz plus tôt, progressifs", "TC -1 cran par relais", "Virages lents seulement", "Test : 5 tours chrono"],
         "o": [("exit", 65, "Sortie de virage ≥ 65"), ("laps", 30, "30 tours valides")]},
        {"t": "Réglages", "s": ["Pressions pneus", "Répartiteur de frein", "Aileron", "Test : setup perso"],
         "o": [("pb", 1, "1 record battu")]},
        {"t": "Course", "s": ["Départs et 1er tour", "Dépassements propres", "Course IA 20 min", "Course IA 20 min"],
         "o": [("laps", 25, "25 tours valides"), ("gap", 1.2, "Écart meilleur / pire < 1,2 s")]},
        {"t": "Analyse", "s": ["Meilleur tour vs tour moyen", "Virage où je perds le plus", "2e virage où je perds le plus", "Test : 5 tours chrono"],
         "o": [("pb", 1, "1 record battu"), ("trail", 65, "Freinage dégressif ≥ 65")]},
        {"t": "Endurance", "s": ["Relais 20 min", "Relais 30 min", "Course 40 min", "Bilan"],
         "o": [("laps", 40, "40 tours valides"), ("gap", 1.0, "Écart meilleur / pire < 1 s")]},
    ],
    "rally": [
        {"t": "Finir propre", "s": ["5 passages asphalte, sans chrono", "5 passages terre, sans chrono", "Spéciale asphalte sans sortie", "Test : 2 passages chrono"],
         "o": [("runs", 12, "12 spéciales finies"), ("gap", 3.0, "Écart entre passages < 3 s")]},
        {"t": "Freinage", "s": ["Freiner fort en ligne droite", "Relâcher en entrant", "Épingles seulement", "Test : 2 passages chrono"],
         "o": [("trail", 50, "Freinage dégressif ≥ 50"), ("runs", 10, "10 spéciales finies")]},
        {"t": "Notes et regard", "s": ["Écouter chaque note", "Regarder loin", "Spéciale terre, 4 passages", "Test : 2 passages chrono"],
         "o": [("gap", 2.0, "Écart entre passages < 2 s"), ("steer", 55, "Douceur volant ≥ 55")]},
        {"t": "Transferts de charge", "s": ["Frein léger pour placer l'avant", "Gaz pour tirer la voiture", "Enchaînements rapides", "Test : 2 passages chrono"],
         "o": [("exit", 60, "Sortie de virage ≥ 60"), ("pb", 1, "1 record battu")]},
        {"t": "Frein à main", "s": ["Épingles serrées seulement", "10 épingles propres", "Spéciale terre complète", "Test : 2 passages chrono"],
         "o": [("runs", 10, "10 spéciales finies"), ("pb", 1, "1 record battu")]},
        {"t": "Conditions difficiles", "s": ["Pluie", "Nuit", "Neige ou gravier", "Test : 2 passages chrono"],
         "o": [("runs", 10, "10 spéciales finies"), ("gap", 3.0, "Écart entre passages < 3 s")]},
        {"t": "Mes notes", "s": ["Nouvelle spéciale : reco au micro", "Rouler avec mes notes", "Corriger les notes", "Test : 2 passages chrono"],
         "o": [("runs", 8, "8 spéciales finies"), ("trail", 60, "Freinage dégressif ≥ 60")]},
        {"t": "Rallye complet", "s": ["2 spéciales enchaînées", "3 spéciales enchaînées", "4 spéciales sans restart", "Bilan"],
         "o": [("runs", 12, "12 spéciales finies"), ("pb", 1, "1 record battu")]},
    ],
}
DISC = {"gt3": "Circuit", "rally": "Rallye"}
MVER = 2


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_") or "inconnu"


def pretty(s):
    s = re.sub(r"^(ks_|acr_)", "", str(s or "").strip(), flags=re.I)
    if ("_" in s and " " not in s) or s == s.lower():
        s = s.replace("_", " ")
        s = " ".join(w.upper() if re.search(r"\d", w) and len(w) <= 5 else w if w.isupper() else w.capitalize() for w in s.split())
    return s or "?"


def monday(ts=None):
    d = datetime.date.fromtimestamp(ts or time.time())
    return (d - datetime.timedelta(days=d.weekday())).isoformat()


# ------------------------------------------------------------------ mesures sur un tour / une speciale
def _events(pts, key, thr):
    """Segments ou pts[key] > thr (trous < 0.2 s fusionnes) -> [(i0, i1)]."""
    out, i0, last = [], None, None
    for i, p in enumerate(pts):
        if p[key] > thr:
            if i0 is None:
                i0 = i
            last = i
        elif i0 is not None and p["t"] - pts[last]["t"] > 0.2:
            out.append((i0, last))
            i0 = None
    if i0 is not None:
        out.append((i0, last))
    return out


def metrics(pts):
    """Scores /100 : trail (freinage degressif), exit (sortie de virage), steer (douceur volant)."""
    if len(pts) < 50:
        return {}
    r = {}
    # -- freinage degressif : relachement progressif du frein en tournant
    sc = []
    for i0, i1 in _events(pts, "brk", 0.08):
        seg = pts[i0:i1 + 1]
        pk = max(p["brk"] for p in seg)
        if pk < 0.35 or seg[-1]["t"] - seg[0]["t"] < 0.35:
            continue
        ip = max(j for j, p in enumerate(seg) if p["brk"] >= pk * 0.9)
        rel = seg[-1]["t"] - seg[ip]["t"]
        turn = sum(abs(p["str"]) for p in seg[ip:]) / max(1, len(seg) - ip)
        s = min(1.0, rel / 1.0) * (1.0 if turn > 0.03 else 0.6)
        sc.append(s)
    if sc:
        r["trail"] = round(100 * sum(sc) / len(sc))
    # -- sortie de virage : du point le plus lent au plein gaz, sans relever le pied
    sc = []
    n = len(pts)
    for i in range(5, n - 5):
        v = pts[i]["spd"]
        if not (v < pts[i - 5]["spd"] and v <= pts[i + 5]["spd"] and v == min(p["spd"] for p in pts[max(0, i - 15):i + 16])):
            continue
        if max(p["spd"] for p in pts[max(0, i - 40):i]) - v < 15:
            continue
        lifts, prev, peak, tf = 0, pts[i]["thr"], pts[i]["thr"], None
        for p in pts[i:i + 150]:
            if p["t"] - pts[i]["t"] > 6:
                break
            if p["thr"] < peak - 0.15:
                lifts += 1
                peak = p["thr"]
            peak = max(peak, p["thr"])
            if p["thr"] >= 0.95:
                tf = p["t"] - pts[i]["t"]
                break
        s = 100 - 25 * lifts
        if tf is None:
            s -= 30
        elif tf < 0.25 and prev < 0.2:
            s -= 20                                           # coup de gaz brutal
        sc.append(max(0, s))
    if sc:
        r["exit"] = round(sum(sc) / len(sc))
    # -- douceur volant : corrections (changements de sens de plus de 1,5 % du volant) par minute, signal lisse
    sm = [sum(p["str"] for p in pts[max(0, i - 2):i + 3]) / len(pts[max(0, i - 2):i + 3]) for i in range(n)]
    rev, ext, up = 0, sm[0], None
    for v in sm[1:]:
        if up is None:
            if abs(v - ext) > 0.015:
                up, ext = v > ext, v
        elif (v > ext) == up:
            ext = v
        elif abs(v - ext) > 0.015:
            rev += 1
            up, ext = not up, v
    mins = max(0.2, (pts[-1]["t"] - pts[0]["t"]) / 60)
    r["steer"] = max(0, min(100, round(100 - rev / mins * 0.8)))
    return r


def trace(pts, game, n=160):
    """Trace normalise 0..1000 (orientation des cartes RSIM), sans doublons ni points aberrants."""
    P = [(p["px"], p["pz"]) for p in pts if p.get("px") is not None and p.get("pz") is not None]
    if len(P) < 20:
        return []
    flip = -1 if (re.search(r"rally", game or "", re.I) and not re.search(r"dirt|wrc", game or "", re.I)) else 1
    P = [(x, -flip * z) for x, z in P]
    step = max(1, len(P) // n)
    P = P[::step]
    xs, zs = [p[0] for p in P], [p[1] for p in P]
    w, h = (max(xs) - min(xs)) or 1, (max(zs) - min(zs)) or 1
    k = 1000 / max(w, h)
    ox, oz = (1000 - w * k) / 2, (1000 - h * k) / 2
    return [[round((x - min(xs)) * k + ox), round((z - min(zs)) * k + oz)] for x, z in P]


# ------------------------------------------------------------------ index des temps
class Training:
    def __init__(self, base, ac_dir=None):
        self.base, self.ac_dir = base, ac_dir
        self.folder = os.path.join(base, "telemetry")
        self.path = os.path.join(base, "entrainement.json")
        self.mpath = os.path.join(base, "entrainement_mesures.json")
        self.lock = threading.Lock()
        self.state = recorder.load_json(self.path, {}) or {}
        self.state.setdefault("weeks", {})
        self.mcache = recorder.load_json(self.mpath, {}) or {}
        if self.mcache.get("_v") != MVER:                     # calcul des mesures change : on recalcule tout
            self.mcache = {"_v": MVER}
        self._idx = {"t": 0, "items": []}

    def _save(self):
        try:
            json.dump(self.state, open(self.path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass

    def items(self):
        """Tous les tours valides + speciales finies, sans doublon : {kind, disc, game, track, car, tk, ck, time, at, ref, sess}."""
        if time.time() - self._idx["t"] < 20:
            return self._idx["items"]
        out, seen = [], set()
        f = self.folder
        for sid in sorted(os.listdir(f)) if os.path.isdir(f) else []:
            s = recorder.load_json(os.path.join(f, sid, "session.json"))
            if not isinstance(s, dict):
                continue
            game = s.get("game", "")
            if game == "ACC / AC Rally":                     # tours sur circuit = ACC (le rallye se fait en speciales)
                game = "ACC"
            if RALLY_RE.search(game):
                continue                                     # rallye : seulement les speciales Assetto Corsa Rally
            car = self.car_name(s.get("car", ""))
            laps = [l for l in s.get("laps", []) if l.get("time") and l.get("valid", True) and not l.get("pit")]
            ts = sorted(float(l["time"]) for l in laps)
            med = ts[len(ts) // 2] if ts else 0
            for l in laps:
                t = float(l["time"])
                if len(ts) >= 3 and t < med * 0.93:
                    continue                                 # tour incomplet (depart en cours de tour, retour au stand...)
                key = (norm(game), norm(s.get("track")), norm(car), round(t, 3), int(l.get("at") or 0))
                if key in seen:
                    continue
                seen.add(key)
                out.append({"kind": "lap", "disc": "gt3", "game": game,
                            "track": s.get("track", ""), "car": car, "tk": norm(s.get("track")), "ck": norm(car),
                            "time": float(t), "at": int(l.get("at") or s.get("start") or 0), "ref": "lap:%s/%s" % (sid, l["file"]), "sess": sid})
        for st in analysis.stages(f):
            if st["game"] not in ("AC Rally", "ACC / AC Rally", "Assetto Corsa Rally"):
                continue
            st = dict(st, game="AC Rally")
            for c in st["cars"]:
                for r in c["runs"]:
                    if not r.get("complete") or not r.get("time"):
                        continue
                    key = (norm(st["game"]), norm(st["track"]), norm(c["car"]), round(float(r["time"]), 3), int(r.get("at") or 0))
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append({"kind": "run", "disc": "rally", "game": st["game"], "track": st["track"], "car": c["car"],
                                "tk": norm(st["track"]), "ck": norm(c["car"]), "time": float(r["time"]), "at": int(r.get("at") or 0),
                                "ref": r["id"], "sess": "%s_%s" % (datetime.date.fromtimestamp(r.get("at") or 0).isoformat(), norm(st["track"]))})
        out.sort(key=lambda x: x["at"])
        self._idx.update(t=time.time(), items=out)
        return out

    def car_name(self, car):
        """RaceRoom envoie « Model 13323 » : nom officiel depuis web/catalogue_r3e.json."""
        m = re.match(r"^\s*Model\s+(\d+)\s*$", car or "")
        if not m:
            return car
        if not hasattr(self, "_r3e"):
            try:
                cat = json.load(open(os.path.join(self.base, "web", "catalogue_r3e.json"), encoding="utf-8"))
                self._r3e = {str(c["id"]): c["n"] for c in cat.get("cars", [])}
            except Exception:
                self._r3e = {}
        return self._r3e.get(m.group(1), car)

    def _pts(self, ref):
        try:
            return analysis.load(self.folder, ref)[1] or []
        except Exception:
            return []

    def mesures(self, it):
        ref = it["ref"]
        m = self.mcache.get(ref)
        if m is None:
            m = metrics(self._pts(ref))
            with self.lock:
                self.mcache[ref] = m
                self._dirty = True
        return m

    def _flush(self):
        if getattr(self, "_dirty", False):
            self._dirty = False
            try:
                json.dump(self.mcache, open(self.mpath, "w", encoding="utf-8"))
            except Exception:
                pass

    # ------------------------------------------------------------------ temps
    def games(self):
        g = {}
        for x in self.items():
            g.setdefault(x["disc"], {}).setdefault(x["game"], 0)
            g[x["disc"]][x["game"]] += 1
        return {d: sorted(v, key=lambda k: -v[k]) for d, v in g.items()}

    def times(self, disc=None, game=None):
        its = [x for x in self.items() if (not disc or x["disc"] == disc) and (not game or x["game"] == game)]
        tracks, cars = {}, {}
        for x in its:
            tk = (x["disc"], x["tk"])
            t = tracks.setdefault(tk, {"key": x["tk"], "disc": x["disc"], "game": x["game"], "games": set(), "names": {}, "cars": {}, "n": 0, "best": None, "last": 0})
            t["games"].add(x["game"])
            t["names"][x["track"]] = t["names"].get(x["track"], 0) + 1
            t["n"] += 1
            t["last"] = max(t["last"], x["at"])
            if t["best"] is None or x["time"] < t["best"]["time"]:
                t["best"] = x
            c = t["cars"].setdefault(x["ck"], {"key": x["ck"], "name": x["car"], "n": 0, "best": None})
            c["n"] += 1
            c["best"] = x["time"] if c["best"] is None else min(c["best"], x["time"])
            cc = cars.setdefault(x["ck"], {"key": x["ck"], "names": {}, "n": 0, "dist": 0.0, "tracks": {}, "disc": {}})
            cc["names"][x["car"]] = cc["names"].get(x["car"], 0) + 1
            cc["n"] += 1
            cc["disc"][x["disc"]] = cc["disc"].get(x["disc"], 0) + 1
            ct = cc["tracks"].setdefault(tk, {"key": x["tk"], "disc": x["disc"], "name": x["track"], "n": 0, "best": None})
            ct["n"] += 1
            ct["best"] = x["time"] if ct["best"] is None else min(ct["best"], x["time"])
        T = []
        for t in tracks.values():
            T.append({"key": t["key"], "disc": t["disc"], "game": t["game"], "name": pretty(max(t["names"], key=t["names"].get)), "n": t["n"],
                      "best": t["best"]["time"], "bestCar": pretty(t["best"]["car"]), "last": t["last"],
                      "cars": sorted(({"key": c["key"], "name": pretty(c["name"]), "n": c["n"], "best": c["best"]} for c in t["cars"].values()), key=lambda c: c["best"]),
                      "trace": self.trace_for(t["disc"], t["key"]), "games": sorted(t["games"]),
                      "photo": self.photo_info(t["disc"], t["key"])})
        T.sort(key=lambda t: -t["last"])
        C = []
        for c in cars.values():
            C.append({"key": c["key"], "name": pretty(max(c["names"], key=c["names"].get)), "n": c["n"], "disc": max(c["disc"], key=c["disc"].get),
                      "tracks": sorted(({"key": t["key"], "disc": t["disc"], "name": pretty(t["name"]), "n": t["n"], "best": t["best"]} for t in c["tracks"].values()), key=lambda t: -t["n"])})
        C.sort(key=lambda c: -c["n"])
        self._flush()
        self._fetch_photos([(t["disc"], t["key"]) for t in T])
        return {"tracks": T, "cars": C}

    def trace_for(self, disc, tk):
        """Trace du meilleur tour / passage ayant des positions (mis en cache)."""
        ck = "trace:%s:%s" % (disc, tk)
        if ck in self.mcache:
            return self.mcache[ck]
        its = sorted((x for x in self.items() if x["disc"] == disc and x["tk"] == tk), key=lambda x: x["time"])
        tr = []
        for x in its[:6]:
            tr = trace(self._pts(x["ref"]), x["game"])
            if tr:
                break
        if tr:
            with self.lock:
                self.mcache[ck] = tr
                self._dirty = True
        return tr

    def laps(self, disc, tk, ck=None, game=None):
        its = [x for x in self.items() if x["disc"] == disc and x["tk"] == tk and (not ck or x["ck"] == ck) and (not game or x["game"] == game)]
        its.sort(key=lambda x: x["time"])
        best = its[0]["time"] if its else 0
        return [{"time": x["time"], "at": x["at"], "car": pretty(x["car"]), "ck": x["ck"], "game": x["game"], "gap": round(x["time"] - best, 3), "ref": x["ref"]} for x in its[:200]]

    def pack(self):
        """Tout l'entrainement pour le telephone hors-ligne (synchro) : semaine, temps, courbes, tours par circuit."""
        G = self.games()
        out = {"info": {"week": self.week(), "car": self.most_car(), "carGt3": self.most_car("gt3"), "carRally": self.most_car("rally"), "games": G},
               "times": {}, "curves": {}, "laps": {}}
        for d in PROGRAM:
            out["times"][d], out["curves"][d] = {}, {}
            for g in [""] + G.get(d, []):
                out["times"][d][g] = self.times(d, g or None)
                out["curves"][d][g] = self.sessions(d, g or None)
            for t in out["times"][d][""]["tracks"]:
                out["laps"][d + "|" + t["key"]] = self.laps(d, t["key"])
        return out

    # ------------------------------------------------------------------ photos des circuits
    # 1) l'image officielle fournie par le jeu installe (Assetto Corsa : content/tracks/<piste>/ui/preview.png)
    # 2) sinon le plan du circuit de son article Wikipedia (licence libre, credit affiche). Rien n'est dans le depot :
    #    les images sont lues / telechargees sur le PC de l'utilisateur et gardees dans photos_circuits/.
    def _pdir(self):
        p = os.path.join(self.base, "photos_circuits")
        os.makedirs(p, exist_ok=True)
        return p

    def photo_info(self, disc, tk):
        m = self.mcache.get("photo:%s:%s" % (disc, tk))
        if m and m.get("file") and os.path.isfile(os.path.join(self._pdir(), m["file"])):
            return {"src": m.get("src"), "credit": m.get("credit", ""), "page": m.get("page", "")}
        return None

    def photo_file(self, disc, tk):
        m = self.mcache.get("photo:%s:%s" % (disc, tk)) or {}
        f = os.path.join(self._pdir(), os.path.basename(m.get("file") or ""))
        return f if m.get("file") and os.path.isfile(f) else None

    def _fetch_photos(self, keys):
        todo = [k for k in keys if "photo:%s:%s" % k not in self.mcache or
                (not self.mcache["photo:%s:%s" % k].get("file") and time.time() - self.mcache["photo:%s:%s" % k].get("t", 0) > 7 * 86400)]
        if not todo or getattr(self, "_fetching", False):
            return
        self._fetching = True

        def run():
            try:
                for disc, tk in todo:
                    try:
                        r = self._find_photo(disc, tk) or {}
                    except Exception:
                        r = {}
                    r["t"] = time.time()
                    with self.lock:
                        self.mcache["photo:%s:%s" % (disc, tk)] = r
                        self._dirty = True
                self._flush()
            finally:
                self._fetching = False
        threading.Thread(target=run, daemon=True).start()

    def _find_photo(self, disc, tk):
        its = [x for x in self.items() if x["disc"] == disc and x["tk"] == tk]
        if not its:
            return None
        raw = sorted({x["track"] for x in its})
        games = {x["game"] for x in its}
        name = "%s_%s" % (disc, tk)
        acd = self.ac_dir() if self.ac_dir and "Assetto Corsa" in games else ""
        if acd:                                                   # image officielle du jeu installe
            for r in raw:
                for cand in (r, r.split("/")[0], re.sub(r"[-_ ]?(gp|indy|national|layout.*)$", "", r, flags=re.I)):
                    d = os.path.join(acd, "content", "tracks", cand, "ui")
                    if not os.path.isdir(d):
                        continue
                    hits = [os.path.join(d, "preview.png")] + sorted(os.path.join(d, x, "preview.png") for x in os.listdir(d))
                    hit = next((h for h in hits if os.path.isfile(h)), None)
                    if hit:
                        import shutil
                        shutil.copy2(hit, os.path.join(self._pdir(), name + ".png"))
                        return {"file": name + ".png", "src": "jeu", "credit": "Assetto Corsa"}
        if disc != "gt3":
            return None                                           # speciales de rallye : pas d'article, le trace suffit
        return self._wiki(pretty(max(raw, key=len)), name)

    def _wiki(self, title, name):
        import urllib.parse
        import urllib.request
        if not title or re.search(r"demo|test", norm(title)):
            return None
        q = "https://fr.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrsearch": title + " circuit automobile", "gsrlimit": 3,
            "prop": "pageimages|info", "piprop": "thumbnail|name", "pithumbsize": 900, "inprop": "url"})
        req = urllib.request.Request(q, headers={"User-Agent": "RSIM-Dash/1.0 (sim racing dashboard)"})
        js = json.loads(urllib.request.urlopen(req, timeout=8).read().decode())
        pages = sorted((js.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
        words = [w for w in norm(title).split("_") if len(w) > 2]
        ok = lambda p: p.get("thumbnail") and re.search(r"circuit|ring|raceway|autodrom|speedway|park|motorsport|hatch|international", norm(p.get("title")))
        named = [p for p in pages if ok(p) and words and any(w in norm(p.get("title")) for w in words)]
        first = [p for p in pages[:1] if ok(p)]                  # ex. « Imola » -> « Autodromo Enzo e Dino Ferrari »
        for p in (named or first)[:1]:
            url = p["thumbnail"]["source"]
            ext = ".png" if url.lower().endswith(".png") else ".jpg"
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "RSIM-Dash/1.0"}), timeout=10).read()
            open(os.path.join(self._pdir(), name + ext), "wb").write(data)
            return {"file": name + ext, "src": "wikipedia", "credit": "Wikipédia · " + p.get("title", ""), "page": p.get("fullurl", "")}
        return None

    # ------------------------------------------------------------------ progres
    def sessions(self, disc, game=None):
        """Une valeur par seance : regularite (ecart entre tours), scores moyens. Pour les courbes."""
        groups = {}
        for x in self.items():
            if x["disc"] == disc and (not game or x["game"] == game):
                groups.setdefault((x["sess"], x["ck"], x["tk"]), []).append(x)
        out = []
        for (sid, ck, tk), xs in groups.items():
            ts = sorted(x["time"] for x in xs)
            keep = [t for t in ts if t <= ts[0] * 1.07]          # sans tours de sortie / gros tout-droit
            ms = [self.mesures(x) for x in xs[-12:]]
            avg = lambda k: round(sum(m[k] for m in ms if k in m) / max(1, sum(1 for m in ms if k in m))) if any(k in m for m in ms) else None
            out.append({"at": max(x["at"] for x in xs), "car": pretty(xs[0]["car"]), "track": pretty(xs[0]["track"]), "n": len(xs),
                        "best": ts[0], "gap": round(keep[-1] - keep[0], 3) if len(keep) >= 3 else None,
                        "reg": max(0, round(100 - (keep[-1] - keep[0]) / keep[0] * 100 * 25)) if len(keep) >= 3 else None,
                        "trail": avg("trail"), "exit": avg("exit"), "steer": avg("steer")})
        out.sort(key=lambda s: s["at"])
        self._flush()
        return out

    def most_car(self, disc=None):
        c = {}
        for x in self.items():
            if not disc or x["disc"] == disc:
                k = x["ck"]
                c.setdefault(k, [pretty(x["car"]), 0])[1] += 1
        if not c:
            return None
        k = max(c, key=lambda k: c[k][1])
        return {"name": c[k][0], "n": c[k][1]}

    # ------------------------------------------------------------------ semaine
    def week(self):
        wk = monday()
        W = self.state["weeks"].get(wk)
        hist = sorted(self.state["weeks"].items())
        res = {"key": wk, "disc": None, "hist": [{"key": k, "disc": v["disc"], "n": v["n"]} for k, v in hist[-12:]],
               "next": {d: self._next_n(d) for d in PROGRAM}, "titles": {d: [w["t"] for w in PROGRAM[d]] for d in PROGRAM}}
        if not W:
            return res
        d, n = W["disc"], W["n"]
        P = PROGRAM[d][(n - 1) % len(PROGRAM[d])]
        t0 = time.mktime(datetime.date.fromisoformat(wk).timetuple())
        its = [x for x in self.items() if x["disc"] == d and t0 <= x["at"] < t0 + 7 * 86400]
        res.update(disc=d, n=n, title=P["t"], sessions=P["s"], done=W.get("done", []), objs=[self._obj(o, its, d, t0) for o in P["o"]],
                   count=len(its))
        self._flush()
        return res

    def _next_n(self, disc):
        return sum(1 for k, v in self.state["weeks"].items() if v["disc"] == disc and k < monday()) + 1

    def choose(self, disc):
        if disc not in PROGRAM:
            return {"ok": False}
        wk = monday()
        old = self.state["weeks"].get(wk)
        if not old or old["disc"] != disc:
            self.state["weeks"][wk] = {"disc": disc, "n": self._next_n(disc), "done": []}
            self._save()
        return {"ok": True}

    def tick(self, i):
        W = self.state["weeks"].get(monday())
        if not W:
            return {"ok": False}
        d = set(W.get("done", []))
        d ^= {int(i)}
        W["done"] = sorted(d)
        self._save()
        return {"ok": True}

    def _obj(self, o, its, disc, t0):
        key, goal, label = o
        val, ok = None, False
        if key in ("laps", "runs"):
            val = len(its)
            ok = val >= goal
        elif key == "gap":
            g = {}
            for x in its:
                g.setdefault((x["sess"], x["ck"], x["tk"]), []).append(x["time"])
            gaps = []
            for ts in g.values():
                ts.sort()
                keep = [t for t in ts if t <= ts[0] * 1.07]
                if len(keep) >= 3:
                    gaps.append(keep[-1] - keep[0] if disc == "rally" else (sorted(keep)[min(len(keep), 10) - 1] - keep[0]))
            val = round(min(gaps), 2) if gaps else None
            ok = val is not None and val <= goal
        elif key in ("trail", "exit", "steer"):
            ms = [self.mesures(x).get(key) for x in its[-40:]]
            ms = [m for m in ms if m is not None]
            val = round(sum(ms) / len(ms)) if ms else None
            ok = val is not None and val >= goal
        elif key == "pb":
            before = {}
            for x in self.items():
                if x["disc"] == disc and x["at"] < t0:
                    k = (x["tk"], x["ck"])
                    before[k] = min(before.get(k, 1e9), x["time"])
            val = sum(1 for k in {(x["tk"], x["ck"]) for x in its}
                      if k in before and min(x["time"] for x in its if (x["tk"], x["ck"]) == k) < before[k])
            ok = val >= goal
        return {"key": key, "label": label, "goal": goal, "val": val, "ok": ok}
