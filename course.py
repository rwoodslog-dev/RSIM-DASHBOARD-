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
    "briefSec": 0,          # fermeture auto apres N secondes (0 = au clic / au depart seulement)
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
    # overlay GPS : juste le trace, fond transparent
    "gps": False, "gpsSize": 1.0, "gpsPos": "topright", "gpsColor": "#ffffff", "gpsDone": "#e10600", "gpsW": 4,
    "gpsCar": "#ffcc00", "gpsCarSize": 10, "gpsShadow": True, "gpsOpacity": 1.0,
    "x": None, "y": None,
}
STYLES = ("wrc", "epure", "neon", "jauge")
FONTS = ("Segoe UI", "Rajdhani", "Russo One", "Barlow Condensed", "Orbitron", "Consolas", "Impact")
NUMS = {"barWidth": (2, 60), "tickW": (0, 8), "fontSize": (8, 30), "markerSize": (20, 120), "v": (0, 1e13),
        "briefSec": (0, 120), "gpsSize": (0.4, 3), "gpsW": (1, 20), "gpsCarSize": (3, 40), "gpsOpacity": (0.2, 1)}   # v = version des images perso
COLORS = ("barColor", "railColor", "textColor", "arrowColor", "gpsColor", "gpsDone", "gpsCar")
ICONS = ("helmet", "flag", "car", "wheel", "chevron", "star", "bolt", "number")


def norm(s):
    import unicodedata
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


class Course:
    def __init__(self, base, train=None, rally_fn=None, notify=None, len_fn=None):
        self.base, self.train, self.rally_fn, self.notify, self.len_fn = base, train, rally_fn, notify, len_fn
        self._len = {}             # longueur des speciales (trace connu), par jeu|speciale
        self.file = os.path.join(base, "course_overlay.json")
        try:
            c = json.load(open(self.file, encoding="utf-8"))
        except Exception:
            c = {}
        self.cfg = dict(DEFAULT, **(c if isinstance(c, dict) else {}))
        self.cfg["unlock"] = False             # le mode « placer » ne survit pas a un redemarrage
        self.brief = None          # briefing en cours (None = ferme)
        self.n = 0
        self.key = None
        self.maxpct = 0.0
        self.go = 0.0              # depuis quand la voiture roule
        self.last = 0.0
        self.live = {"on": False, "rally": False}
        self.prog = None   # en jeu sur une speciale / un circuit -> fenetres montrees

    # ------------------------------------------------------------------ reglages
    def save(self):
        try:
            json.dump(self.cfg, open(self.file, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass

    def set(self, data):
        c = self.cfg
        for k in ("brief", "briefAuto", "bar", "ticks", "labels", "rest", "topPng", "gps", "gpsShadow"):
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
        if data.get("gpsPos") in ("topleft", "topright", "bottomleft", "bottomright", "left", "right"):
            c["gpsPos"] = data["gpsPos"]
        for k in ("barX", "barY", "gpsX", "gpsY", "briefX", "briefY"):     # positions libres (deplacees a la souris), None = position auto
            if k in data:
                try:
                    c[k] = None if data[k] is None else int(data[k])
                except (TypeError, ValueError):
                    pass
        if "unlock" in data:
            c["unlock"] = bool(data["unlock"])
        for k, v in data.items():      # reglages futurs ajoutes par la page (sans recompiler) : valeurs simples seulement
            if k not in DEFAULT and k not in ("test", "dismiss", "frame", "quiet", "unlock") and not k.endswith(("X", "Y")) and re.match(r"^[a-zA-Z]\w{0,30}$", k) \
                    and (isinstance(v, (bool, int, float)) or isinstance(v, str) and len(v) <= 200):
                c[k] = v
        for k in ("x", "y"):
            if k in data:
                c[k] = None if data[k] is None else int(data[k])
        self.save()
        if data.get("test"):
            self.open_brief(data.get("frame") or {}, test=True)
        elif data.get("dismiss"):
            self.close_brief()
        elif not data.get("quiet"):
            self._notify()
        return self.out({})

    def _notify(self):
        if self.notify:
            try:
                self.notify(dict(self.cfg), bool(self.brief), dict(self.live))
            except Exception as e:
                print("  ! Overlay course :", e)

    # ------------------------------------------------------------------ depart
    def progress(self, d):
        """AC Rally : ni distance ni longueur dans la telemetrie -> position de la voiture sur le vrai trace de la speciale
        (se remet a zero tout seul quand on recommence). Sinon distance des notes, sinon rien."""
        g, t = d.get("game"), d.get("track")
        if not t:
            return None
        k = "%s|%s" % (g, t)
        R = self._len.get(k)
        if R is None and self.len_fn and time.time() - self._len.get(k + "|t", 0) > 3:
            self._len[k + "|t"] = time.time()
            try:
                r = self.len_fn(g, t) or {}
            except Exception:
                r = {}
            pts = [p for p in (r.get("pts") or []) if p]
            if len(pts) > 10:
                cum = [0.0]
                for i in range(1, len(pts)):
                    cum.append(cum[-1] + ((pts[i][0] - pts[i - 1][0]) ** 2 + (pts[i][1] - pts[i - 1][1]) ** 2) ** 0.5)
                R = self._len[k] = {"pts": pts, "cum": cum, "i": 0, "len": r.get("len") or cum[-1]}
            elif r.get("len"):
                R = self._len[k] = {"pts": None, "len": r["len"]}
        x, z = d.get("posX"), d.get("posZ")
        if R and R.get("pts") and x is not None and z is not None:
            pts, i0 = R["pts"], R["i"]
            dd = lambda i: (pts[i][0] - x) ** 2 + (pts[i][1] - z) ** 2
            bi = min(range(max(0, i0 - 20), min(len(pts), i0 + 60)), key=dd)
            if dd(bi) > 40 ** 2:                                   # restart / saut : tout le trace
                bi = min(range(len(pts)), key=dd)
            R["i"] = bi
            return R["cum"][bi], R["cum"][-1]
        pn = d.get("pn") or {}
        ln = pn.get("len") or (R or {}).get("len")
        if pn.get("d") is not None and ln:
            return float(pn["d"]), float(ln)
        return None

    def feed(self, d, now):
        rally = bool(self.rally_fn and self.rally_fn(d.get("game")))
        if not rally or (d.get("lapPct") and d.get("trackLen")):
            self.prog = None
        elif now - getattr(self, "_pt", 0) > 0.066:              # 15 fois / s suffit
            self._pt = now
            self.prog = self.progress(d)
        if self.prog:
            d = dict(d, lapPct=max(0.0, min(1.0, self.prog[0] / (self.prog[1] or 1))), trackLen=self.prog[1])
        on = bool(d.get("connected") and d.get("track"))
        lv = {"on": on, "rally": on and rally}
        if lv != self.live:
            self.live = lv
            self._notify()
        if not d.get("connected"):
            return
        key = (d.get("game"), norm(d.get("track")), norm(d.get("car")), "" if rally else norm(d.get("sessionName")))
        pct = d.get("lapPct")
        restart = rally and pct is not None and pct < 0.01 and self.maxpct > 0.15     # speciale relancee
        if pct is not None:
            self.maxpct = 0.0 if restart else max(self.maxpct, pct)
        if (key != self.key and key[1]) or restart:
            self.key = key
            if self.cfg.get("brief") and now - self.last > 20:
                self.open_brief(d)
        sec = float(self.cfg.get("briefSec") or 0)
        if self.brief and sec > 0 and now - self.brief.get("at", now) > sec:
            self.close_brief()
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
        if test and not b["track"]:
            b.update(rally=True, game="AC Rally", track="Alsace Forêt de Munster", len=6000, car="Subaru Impreza S3", carRaw="", best=None)
        self.brief = b
        self._notify()
        import threading                       # meilleurs temps : lecture des sessions = lent -> jamais dans la boucle de telemetrie
        def fill():
            r = self.bests(b)
            if self.brief is b:
                b.update(r)
                b["id"] = self.n = self.n + 1  # la page redessine avec les temps
        threading.Thread(target=fill, daemon=True).start()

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
                "numCars", "sessionName", "sessionLeft", "lapsTotal", "lap", "pos", "best", "last", "flag", "posX", "posZ", "heading")
        d = {k: f.get(k) for k in keys if f.get(k) is not None}
        d["rally"] = bool(self.rally_fn and self.rally_fn(f.get("game")))
        pr = getattr(self, "prog", None)
        if d["rally"] and pr and not (d.get("lapPct") and d.get("trackLen")):
            d["trackLen"] = round(pr[1])
            d["lapPct"] = max(0.0, min(1.0, pr[0] / (pr[1] or 1)))
        if d.get("lapPct") is not None and d.get("trackLen"):
            d["dist"] = round(d["lapPct"] * d["trackLen"])
        return {"cfg": dict(self.cfg), "brief": self.brief, "d": d}
