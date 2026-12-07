"""Overlays de course : briefing au depart (rallye + circuit) et barre de progression de speciale (rallye).

Le serveur appelle feed(d, now) a chaque trame. Un nouveau depart (autre jeu / speciale / voiture / session,
ou speciale relancee) ouvre le briefing ; un clic (ou la voiture qui part, si « auto ») le ferme.
Les fenetres sur le PC sont gerees par rsim_app.py (APP["course"]) ; sur le telephone : course.html?w=brief|bar.
"""
import json
import os
import re
import time

DEFAULT = {
    "brief": True,          # briefing au depart
    "briefAuto": True,      # se ferme tout seul quand la voiture part (> 30 km/h)
    "briefScale": 1.0,
    "bar": True,            # barre de progression (rallye)
    "barStyle": "wrc",      # wrc | epure | neon | jauge
    "barColor": "#e10600",
    "barLen": 0.8,          # part de la hauteur de l'ecran
    "barSide": "right",     # left | right
    "barScale": 1.0,
    "marker": "car",        # car (voiture detouree) | arrow | icon | png (image perso, ex. logo de marque)
    "icon": "helmet",       # icone de la planche RS Dash
    # personnalisation fine de la barre
    "barWidth": 16,         # largeur du rail (px)
    "tickW": 2,             # epaisseur des traits (graduations, contour)
    "ticks": True,          # graduations au km
    "labels": True,         # DEPART / ARRIVEE
    "rest": True,           # distance restante
    "font": "Segoe UI",     # police des chiffres
    "fontSize": 12,
    "railColor": "#0a0c10", # fond du rail
    "textColor": "#ffffff",
    "arrowColor": "#e10600",# couleur de la fleche (separee de la jauge)
    "markerSize": 44,
    "topPng": False,        # image perso (logo) en haut de la barre
    "v": 0,
    "x": None, "y": None,
}
STYLES = ("wrc", "epure", "neon", "jauge")
FONTS = ("Segoe UI", "Rajdhani", "Russo One", "Barlow Condensed", "Orbitron", "Consolas", "Impact")
NUMS = {"barWidth": (2, 60), "tickW": (0, 8), "fontSize": (8, 30), "markerSize": (20, 120), "v": (0, 1e13)}   # v = version des images perso
COLORS = ("barColor", "railColor", "textColor", "arrowColor")
ICONS = ("helmet", "flag", "car", "wheel", "chevron", "star", "bolt", "number")


def norm(s):
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


class Course:
    def __init__(self, base, train=None, rally_fn=None, notify=None):
        self.base, self.train, self.rally_fn, self.notify = base, train, rally_fn, notify
        self.file = os.path.join(base, "course_overlay.json")
        try:
            c = json.load(open(self.file, encoding="utf-8"))
        except Exception:
            c = {}
        self.cfg = dict(DEFAULT, **(c if isinstance(c, dict) else {}))
        self.brief = None          # briefing en cours (None = ferme)
        self.n = 0
        self.key = None
        self.maxpct = 0.0
        self.go = 0.0              # depuis quand la voiture roule
        self.last = 0.0

    # ------------------------------------------------------------------ reglages
    def save(self):
        try:
            json.dump(self.cfg, open(self.file, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass

    def set(self, data):
        c = self.cfg
        for k in ("brief", "briefAuto", "bar", "ticks", "labels", "rest", "topPng"):
            if k in data:
                c[k] = bool(data[k])
        if data.get("barStyle") in STYLES:
            c["barStyle"] = data["barStyle"]
        if data.get("barSide") in ("left", "right"):
            c["barSide"] = data["barSide"]
        if data.get("font") in FONTS:
            c["font"] = data["font"]
        for k, (lo, hi) in NUMS.items():
            if k in data:
                try:
                    c[k] = max(lo, min(hi, float(data[k])))
                except (TypeError, ValueError):
                    pass
        if data.get("marker") in ("car", "arrow", "icon", "png"):
            c["marker"] = data["marker"]
        if data.get("icon") in ICONS:
            c["icon"] = data["icon"]
        for k in COLORS:
            if isinstance(data.get(k), str) and re.match(r"^#[0-9a-fA-F]{6}$", data[k]):
                c[k] = data[k]
        for k, lo, hi in (("barLen", 0.3, 1.0), ("barScale", 0.5, 2.0), ("briefScale", 0.5, 1.6)):
            if k in data:
                try:
                    c[k] = max(lo, min(hi, float(data[k])))
                except (TypeError, ValueError):
                    pass
        for k in ("x", "y"):
            if k in data:
                c[k] = None if data[k] is None else int(data[k])
        self.save()
        if data.get("test"):
            self.open_brief(data.get("frame") or {}, test=True)
        elif data.get("dismiss"):
            self.close_brief()
        else:
            self._notify()
        return self.out({})

    def _notify(self):
        if self.notify:
            try:
                self.notify(dict(self.cfg), bool(self.brief))
            except Exception as e:
                print("  ! Overlay course :", e)

    # ------------------------------------------------------------------ depart
    def feed(self, d, now):
        if not d.get("connected"):
            return
        rally = bool(self.rally_fn and self.rally_fn(d.get("game")))
        key = (d.get("game"), norm(d.get("track")), norm(d.get("car")), "" if rally else norm(d.get("sessionName")))
        pct = d.get("lapPct")
        restart = rally and pct is not None and pct < 0.01 and self.maxpct > 0.15     # speciale relancee
        if pct is not None:
            self.maxpct = 0.0 if restart else max(self.maxpct, pct)
        if (key != self.key and key[1]) or restart:
            self.key = key
            if self.cfg.get("brief") and now - self.last > 20:
                self.open_brief(d)
        if self.brief and self.cfg.get("briefAuto") and not self.brief.get("test"):
            if (d.get("speed") or 0) > 30:
                self.go = self.go or now
                if now - self.go > 1.5:
                    self.close_brief()
            else:
                self.go = 0.0

    def open_brief(self, d, test=False):
        self.n += 1
        self.last = time.time()
        self.go = 0.0
        rally = bool(self.rally_fn and self.rally_fn(d.get("game")))
        car = d.get("carName") or d.get("car") or ""
        if self.train:
            try:
                car = self.train.car_name(car)
            except Exception:
                pass
        b = {"id": self.n, "at": self.last, "test": test, "rally": rally, "game": d.get("game") or "",
             "track": d.get("track") or "", "len": d.get("trackLen"), "car": car, "carRaw": d.get("car") or "",
             "session": d.get("sessionName") or "", "numCars": d.get("numCars"), "laps": d.get("lapsTotal"),
             "left": d.get("sessionLeft"), "airT": d.get("airT"), "roadT": d.get("roadT")}
        b.update(self.bests(b))
        if test and not b["track"]:
            b.update(rally=True, game="AC Rally", track="Alsace Forêt de Munster", len=6000, car="Subaru Impreza S3", carRaw="", best=None)
        self.brief = b
        self._notify()

    def close_brief(self):
        if self.brief:
            self.brief = None
            self._notify()

    def bests(self, b):
        """meilleur temps perso : sur cette speciale / ce circuit avec cette voiture, et tous chronos confondus"""
        out = {"best": None, "bestAll": None, "bestCar": None, "runs": 0}
        if not self.train or not b["track"]:
            return out
        try:
            disc, tk, ck = ("rally" if b["rally"] else "gt3"), norm(b["track"]), norm(b["car"])
            its = [x for x in self.train.items() if x["disc"] == disc and (x["tk"] == tk or tk in x["tk"] or x["tk"] in tk)]
            if its:
                a = min(its, key=lambda x: x["time"])
                out.update(bestAll=a["time"], bestCar=a["car"], runs=len(its))
                mine = [x["time"] for x in its if x["ck"] == ck or (ck and (ck in x["ck"] or x["ck"] in ck))]
                out["best"] = min(mine) if mine else None
        except Exception as e:
            print("  ! Briefing (temps) :", e)
        return out

    # ------------------------------------------------------------------ etat pour les pages
    def out(self, f):
        keys = ("connected", "game", "track", "car", "carName", "lapPct", "trackLen", "speed", "tyreT", "airT", "roadT",
                "numCars", "sessionName", "sessionLeft", "lapsTotal", "lap", "pos", "best", "last", "flag")
        d = {k: f.get(k) for k in keys if f.get(k) is not None}
        d["rally"] = bool(self.rally_fn and self.rally_fn(f.get("game")))
        if d.get("lapPct") is not None and d.get("trackLen"):
            d["dist"] = round(d["lapPct"] * d["trackLen"])
        return {"cfg": dict(self.cfg), "brief": self.brief, "d": d}
