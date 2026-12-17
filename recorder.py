"""RSIM - enregistrement de la telemetrie.
- LapRecorder : decoupe automatiquement chaque tour (20 Hz) et le range par session
  (jeu + voiture + piste) dans le dossier telemetry/. Sert a comparer les tours.
- Ring : garde les 5 dernieres minutes de telemetrie (30 Hz) pour les videos / replays.
- VidRing : telemetrie compacte 60 Hz pour les videos de RSIM-TOOLS.
"""
import json
import os
import re
import threading
import time
from collections import deque

LAP_HZ = 20
RING_HZ = 30
OVERLAY_KEYS = ("gear", "rpm", "maxRpm", "speed", "throttle", "brake", "clutch", "steer", "lap", "pos", "cur", "last",
                "best", "delta", "fuel", "fuelLaps", "tc", "abs", "bb", "tyreT", "lapPct", "limiter", "absActive", "tcActive",
                "water", "oil", "turbo", "lights", "trackLen", "fuelCap", "shiftRpm",
                "exhaustT", "lightsStage", "blinkL", "blinkR", "map", "posX", "posZ", "heading", "ffb", "gLat", "gLon")
CH = ("t", "x", "d", "spd", "thr", "brk", "clu", "str", "gear", "rpm", "px", "pz", "hd", "ffb", "glat", "glon")


def slug(s):
    s = re.sub(r"[^A-Za-z0-9]+", "-", s or "").strip("-")
    return s[:40] or "x"


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def load_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def r(v, n=2):
    return None if v is None else round(float(v), n)


class Ring:
    def __init__(self, seconds=300):
        self.buf = deque(maxlen=RING_HZ * seconds)
        self.last = 0.0
        self.lock = threading.Lock()
        self.taps = []                                  # enregistrements « telemetrie seule » en cours (sans limite de duree)

    def tap_start(self):
        t = []
        with self.lock:
            self.taps.append(t)
        return t

    def tap_stop(self, t):
        with self.lock:
            if t in self.taps:
                self.taps.remove(t)
        return t

    def feed(self, d, now):
        if now - self.last < 1.0 / RING_HZ - 0.002:
            return
        self.last = now
        f = {k: d.get(k) for k in OVERLAY_KEYS}
        with self.lock:
            self.buf.append((now, f))
            for t in self.taps:
                t.append((now, f))

    def window(self, t0, t1):
        """Echantillons entre t0 et t1 (heure murale) -> [[t relatif, frame], ...]"""
        with self.lock:
            return [[round(w - t0, 3), f] for w, f in self.buf if t0 <= w <= t1]


VID_HZ = 60
VID_KEYS = ("cur", "gear", "steer", "speed", "throttle", "brake", "clutch", "tc", "abs", "tcActive", "absActive")


class VidRing:
    """Telemetrie des videos (RSIM-TOOLS) : seulement ce que la video affiche (chrono speciale / tour, rapport,
    angle volant, vitesse, TC, ABS, pedales), 60 Hz, 10 min en memoire. Lue par RSIM-TOOLS via /api/tele/video."""

    def __init__(self, seconds=600):
        self.buf = deque(maxlen=VID_HZ * seconds)
        self.last = 0.0
        self.meta = {}
        self.lock = threading.Lock()

    def feed(self, d, now):
        if now - self.last < 1.0 / VID_HZ - 0.002:
            return
        self.last = now
        self.meta = {"game": d.get("game") or "", "car": d.get("car") or "", "track": d.get("track") or "", "fps": d.get("fps")}
        row = [round(now, 3)]
        for k in VID_KEYS:
            v = d.get(k)
            row.append(round(v, 3) if isinstance(v, float) else v)
        with self.lock:
            self.buf.append(row)

    def since(self, t, limit=VID_HZ * 120):
        """Points apres l'heure t (heure murale) : {keys, pts: [[heure, v1, v2...]], meta}"""
        with self.lock:
            pts = [r for r in self.buf if r[0] > t]
        return {"keys": list(VID_KEYS), "hz": VID_HZ, "now": round(time.time(), 3), "meta": self.meta, "pts": pts[-limit:]}


class RunRecorder:
    """Enregistre chaque "run" (une speciale de rallye, une session de roulage) en entier a 30 Hz dans telemetry/runs/.
    Le jeu n'envoie rien pendant ses replays : on recale ensuite cette telemetrie sur la video du replay (montage TikTok)."""

    def __init__(self, folder):
        self.folder = os.path.join(folder, "runs")
        os.makedirs(self.folder, exist_ok=True)
        self.lock = threading.Lock()
        self.run = None
        self.last = 0.0

    def feed(self, d, now):
        if d.get("paused") or not (d.get("rpm") or 0) > 0:
            self.idle(now)
            return
        key = (d.get("car"), d.get("track"))
        with self.lock:
            if self.run and (self.run["key"] != key or now - self.run["seen"] > 3):
                self._save()
            if not self.run:
                self.run = {"key": key, "game": d.get("game"), "car": d.get("car"), "track": d.get("track"), "start": now, "seen": now, "tele": []}
            self.run["seen"] = now
            if now - self.last >= 1.0 / RING_HZ - 0.002:
                self.last = now
                self.run["tele"].append([round(now - self.run["start"], 3), {k: d.get(k) for k in OVERLAY_KEYS}])

    def idle(self, now=None):
        now = now or time.time()
        with self.lock:
            if self.run and now - self.run["seen"] > 3:
                self._save()

    def _save(self):
        r_, self.run = self.run, None
        if not r_ or len(r_["tele"]) < RING_HZ * 20:          # moins de 20 s : pas un vrai run
            return
        name = time.strftime("%Y-%m-%d_%H-%M-%S", time.localtime(r_["start"])) + "_" + slug(r_["car"])
        dist, t_go, t_end, prev = 0.0, None, None, None          # chrono depuis le depart (voiture en mouvement) + distance parcourue
        for t, f in r_["tele"]:
            v = f.get("speed") or 0
            if t_go is None and v >= 2:
                t_go = t
            if prev is not None and t_go is not None:
                dist += max(0.0, (v + prev[1]) / 2 / 3.6) * max(0.0, t - prev[0])
            if v >= 2:
                t_end = t
            prev = (t, v)
        save_json(os.path.join(self.folder, name + ".json"), {"game": r_["game"], "car": r_["car"], "track": r_["track"],
                                                              "start": round(r_["start"], 3), "end": round(r_["seen"], 3),
                                                              "time": round(t_end - t_go, 3) if t_go is not None and t_end else None,
                                                              "dist": round(dist), "tele": r_["tele"]})
        print("  > Run enregistre : %s (%d s)" % (name, r_["seen"] - r_["start"]))


_RUNS = {}


class LapRecorder:
    def __init__(self, folder):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)
        self.lock = threading.Lock()
        self.sess = None            # dict session en cours
        self.key = None
        self.last_seen = 0
        self.reset_lap()

    # ------------------------------------------------------------ enregistrement
    def reset_lap(self):
        self.buf = {k: [] for k in CH}
        self.lap_no = None
        self.prev_cur = None
        self.dist = 0.0
        self.t_wall = None
        self.last_sample = 0
        self.pit = False
        self.start_ok = False

    def feed(self, d, now):
        if d.get("paused"):
            return
        key = (d.get("game"), d.get("car"), d.get("track"))
        with self.lock:
            if key != self.key or now - self.last_seen > 900:
                self.new_session(key, now)
            self.last_seen = now
            cur, lap = d.get("cur"), d.get("lap")
            wrapped = self.lap_no is not None and lap != self.lap_no
            if self.prev_cur is not None and cur is not None and self.prev_cur - cur > 5:
                wrapped = True
            if wrapped:
                self.finish_lap(d)
                self.reset_lap()
            if self.lap_no is None:
                self.lap_no = lap
                self.start_ok = (cur is not None and cur < 1.5) or (d.get("lapPct") is not None and d["lapPct"] < 0.02)
            # distance parcourue (integration de la vitesse)
            if self.t_wall is not None:
                self.dist += max(0.0, d.get("speed") or 0) / 3.6 * min(0.2, now - self.t_wall)
            self.t_wall = now
            if d.get("inPit"):
                self.pit = True
            if cur is not None:
                self.prev_cur = cur
            if now - self.last_sample >= 1.0 / LAP_HZ - 0.002:
                self.last_sample = now
                b = self.buf
                b["t"].append(r(cur if cur is not None else (b["t"][-1] + 1.0 / LAP_HZ if b["t"] else 0), 3))
                b["x"].append(r(d.get("lapPct"), 5))
                b["d"].append(r(self.dist, 1))
                b["spd"].append(r(d.get("speed"), 1))
                b["thr"].append(r(d.get("throttle"), 3))
                b["brk"].append(r(d.get("brake"), 3))
                b["clu"].append(r(d.get("clutch"), 3))
                b["str"].append(r(d.get("steer"), 3))
                b["gear"].append(d.get("gear"))
                b["rpm"].append(int(d.get("rpm") or 0))
                b["px"].append(r(d.get("posX"), 2))
                b["pz"].append(r(d.get("posZ"), 2))
                b["hd"].append(r(d.get("heading"), 4))
                b["ffb"].append(r(d.get("ffb"), 3))
                b["glat"].append(r(d.get("gLat"), 2))
                b["glon"].append(r(d.get("gLon"), 2))

    def finish_lap(self, d):
        b = self.buf
        if not self.start_ok or len(b["t"]) < 40 or not self.sess:
            return
        lap_time = self.prev_cur
        last = d.get("last")
        if last and (lap_time is None or abs(last - lap_time) < 1.0):
            lap_time = last
        if not lap_time or lap_time < 10:
            return
        # abscisse : % du tour donne par le jeu, sinon distance / distance totale
        if any(v is None for v in b["x"]):
            tot = b["d"][-1] or 1
            b["x"] = [r(v / tot, 5) for v in b["d"]]
        n = len(self.sess["laps"]) + 1
        fn = "lap_%03d.json" % n
        lap = {"n": n, "gameLap": self.lap_no, "time": round(lap_time, 3), "pit": self.pit, "valid": not self.pit,
               "len": round(b["d"][-1]), "file": fn, "at": int(time.time())}
        save_json(os.path.join(self.folder, self.sess["id"], fn), dict(lap, game=self.sess["game"], car=self.sess["car"],
                                                                       track=self.sess["track"], ch=b))
        self.sess["laps"].append(lap)
        valid = [l["time"] for l in self.sess["laps"] if l["valid"]]
        self.sess["best"] = min(valid) if valid else None
        save_json(os.path.join(self.folder, self.sess["id"], "session.json"), self.sess)
        print("  > Tour enregistre : %s  %s" % (fmt(lap_time), self.sess["car"]))

    def new_session(self, key, now):
        self.reset_lap()
        self.key = key
        game, car, track = key
        sid = time.strftime("%Y%m%d-%H%M%S", time.localtime(now)) + "_" + slug(car)
        self.sess = {"id": sid, "game": game, "car": car, "track": track or "", "start": int(now), "laps": [], "best": None}
        os.makedirs(os.path.join(self.folder, sid), exist_ok=True)

    def idle(self):
        with self.lock:
            self.reset_lap()

    # ------------------------------------------------------------ lecture
    def sessions(self):
        out = []
        for sid in sorted(os.listdir(self.folder), reverse=True):
            s = load_json(os.path.join(self.folder, sid, "session.json"))
            if s and s.get("laps"):
                out.append(s)
        return out

    def run_sessions(self):
        """Speciales de rallye (runs complets) groupees par jeu + speciale + voiture, au format des sessions de tours."""
        rdir, grp = os.path.join(self.folder, "runs"), {}
        for fn in sorted(os.listdir(rdir)) if os.path.isdir(rdir) else []:
            if not fn.endswith(".json"):
                continue
            pth = os.path.join(rdir, fn)
            try:
                mt = os.path.getmtime(pth)
            except OSError:
                continue
            c_ = _RUNS.get(fn)
            if not c_ or c_[0] != mt:                   # en-tete du run garde en memoire (les fichiers sont gros)
                j = load_json(pth) or {}
                c_ = _RUNS[fn] = (mt, {k: j.get(k) for k in ("game", "car", "track", "start", "time", "dist")})
            j = c_[1]
            if not j.get("time"):
                continue
            sid = "run-" + slug(j.get("game")) + "-" + slug(j.get("track")) + "-" + slug(j.get("car"))
            g = grp.setdefault(sid, {"id": sid, "kind": "stage", "game": j.get("game") or "", "car": j.get("car") or "", "track": j.get("track") or "Spéciale",
                                     "start": int(j.get("start") or 0), "laps": [], "best": None, "dist": 0})
            g["laps"].append({"n": len(g["laps"]) + 1, "time": j["time"], "len": j.get("dist") or 0, "file": fn, "at": int(j.get("start") or 0), "valid": True, "pit": False})
            g["start"] = max(g["start"], int(j.get("start") or 0))
            g["dist"] = max(g["dist"], j.get("dist") or 0)
        for g in grp.values():
            for l in g["laps"]:                          # incomplet (abandon, sortie au menu) = moins de 97 % de la plus longue
                l["valid"] = l["len"] >= g["dist"] * 0.97
            ok = [l["time"] for l in g["laps"] if l["valid"]]
            g["best"] = min(ok) if ok else None
        return sorted(grp.values(), key=lambda g: -g["start"])

    def run_lap(self, fn):
        """Un run (speciale) converti au format d'un tour : du depart lance a l'arrivee, abscisse = distance."""
        if "/" in fn or "\\" in fn or ".." in fn or not fn.endswith(".json"):
            return None
        j = load_json(os.path.join(self.folder, "runs", fn))
        if not j:
            return None
        b = {k: [] for k in CH}
        dist, prev, t0 = 0.0, None, None
        for t, f in j.get("tele") or []:
            v = f.get("speed") or 0
            if t0 is None:
                if v < 2:
                    continue
                t0 = t
            if prev is not None:
                dist += max(0.0, (v + prev[1]) / 2 / 3.6) * max(0.0, t - prev[0])
            prev = (t, v)
            for k, src, n in (("spd", "speed", 1), ("thr", "throttle", 3), ("brk", "brake", 3), ("clu", "clutch", 3), ("str", "steer", 3),
                              ("px", "posX", 2), ("pz", "posZ", 2), ("hd", "heading", 4), ("ffb", "ffb", 3), ("glat", "gLat", 2), ("glon", "gLon", 2)):
                b[k].append(r(f.get(src), n))
            b["t"].append(round(t - t0, 3))
            b["d"].append(round(dist, 1))
            b["gear"].append(f.get("gear"))
            b["rpm"].append(int(f.get("rpm") or 0))
        while b["spd"] and (b["spd"][-1] or 0) < 2:          # arret apres l'arrivee
            for k in CH:
                if b[k]:
                    b[k].pop()
        if len(b["t"]) < 20:
            return None
        tot = b["d"][-1] or 1
        b["x"] = [r(v / tot, 5) for v in b["d"]]
        return {"n": 0, "time": j.get("time") or b["t"][-1], "len": round(tot), "file": fn, "game": j.get("game"), "car": j.get("car"),
                "track": j.get("track"), "kind": "stage", "ch": b}

    def lap(self, sid, fn):
        if "/" in sid or "\\" in sid or ".." in sid or not re.match(r"^lap_\d+\.json$", fn or ""):
            return None
        return load_json(os.path.join(self.folder, sid, fn))

    def delete(self, sid, fn=None):
        if not sid or "/" in sid or "\\" in sid or ".." in sid:
            return False
        if sid.startswith("run-"):                       # speciale : on efface le(s) fichier(s) du run
            runs = [l["file"] for g in self.run_sessions() if g["id"] == sid for l in g["laps"] if not fn or l["file"] == fn]
            for f_ in runs:
                try:
                    os.remove(os.path.join(self.folder, "runs", f_))
                except OSError:
                    pass
            return bool(runs)
        path = os.path.join(self.folder, sid)
        s = load_json(os.path.join(path, "session.json"))
        if not s:
            return False
        if fn:
            s["laps"] = [l for l in s["laps"] if l["file"] != fn]
            try:
                os.remove(os.path.join(path, fn))
            except OSError:
                pass
            if s["laps"]:
                valid = [l["time"] for l in s["laps"] if l["valid"]]
                s["best"] = min(valid) if valid else None
                save_json(os.path.join(path, "session.json"), s)
                return True
        for f in os.listdir(path):
            os.remove(os.path.join(path, f))
        os.rmdir(path)
        with self.lock:
            if self.sess and self.sess["id"] == sid:
                self.sess, self.key = None, None
        return True

    def import_lap(self, lap, owner):
        """Tour partage par quelqu'un d'autre (fichier .json exporte depuis RSIM)."""
        if not isinstance(lap, dict) or "ch" not in lap or "time" not in lap:
            return None
        sid = "import_" + slug(owner or "ami") + "_" + slug(lap.get("car"))
        path = os.path.join(self.folder, sid)
        os.makedirs(path, exist_ok=True)
        s = load_json(os.path.join(path, "session.json")) or {"id": sid, "game": lap.get("game", ""), "car": lap.get("car", ""),
                                                             "track": lap.get("track", ""), "start": int(time.time()), "laps": [],
                                                             "best": None, "owner": owner or "importé"}
        n = len(s["laps"]) + 1
        fn = "lap_%03d.json" % n
        meta = {"n": n, "time": lap["time"], "pit": False, "valid": True, "len": lap.get("len"), "file": fn,
                "at": int(time.time()), "track": lap.get("track", "")}
        save_json(os.path.join(path, fn), dict(lap, **{k: meta[k] for k in ("n", "file")}))
        s["laps"].append(meta)
        s["best"] = min(l["time"] for l in s["laps"])
        save_json(os.path.join(path, "session.json"), s)
        return sid


def fmt(t):
    m = int(t // 60)
    return "%d:%06.3f" % (m, t - m * 60)
