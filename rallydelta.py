# RSIM - chrono et delta en speciale (AC Rally et autres jeux de rallye) sans le module d'enregistrement complet.
# Garde ton meilleur passage de chaque speciale (rally_best/<jeu>__<speciale>.json : temps tous les 5 m)
# et donne le delta en direct (en avance / en retard sur ce meilleur passage) + le meilleur temps de la speciale.
import json
import os
import re
import time

RALLY = ("AC Rally", "ACC / AC Rally", "EA WRC", "DiRT Rally", "DiRT Rally 2.0", "WRC Generations", "Richard Burns Rally")
STEP = 5.0


def safe(s):
    return re.sub(r"[^\w\- ]", "_", s or "?").strip()[:80] or "speciale"


class StageDelta:
    def __init__(self, base):
        self.dir = os.path.join(base, "rally_best")
        self.key, self.ref, self.run, self.d0 = None, None, [], None
        self.t_prev, self.frozen_at, self.done = None, None, False

    def _path(self, key):
        g, t = key
        return os.path.join(self.dir, safe(g) + "__" + safe(t) + ".json")

    def _load(self, key):
        try:
            with open(self._path(key), encoding="utf-8") as f:
                r = json.load(f)
            return r if r.get("pts") else None
        except Exception:
            return None

    def _finish(self, complete):
        """Fin d'un passage : garde-le s'il est complet et meilleur que le precedent."""
        run, self.run, self.d0, self.done = self.run, [], None, False
        if not complete or len(run) < 20 or not self.key:
            return
        total, length = run[-1][1], run[-1][0]
        if self.ref and (length < self.ref["len"] * 0.97 or total >= self.ref["time"]):
            return
        self.ref = {"len": length, "time": total, "pts": run, "at": time.time()}
        try:
            os.makedirs(self.dir, exist_ok=True)
            with open(self._path(self.key), "w", encoding="utf-8") as f:
                json.dump(self.ref, f)
            print("  > Meilleur passage %s : %.3f s" % (self.key[1], total), flush=True)
        except OSError:
            pass

    def _ref_time(self, rel):
        p = self.ref["pts"]
        if rel <= p[0][0]:
            return p[0][1] * rel / p[0][0] if p[0][0] > 0 else 0.0
        if rel >= p[-1][0]:
            return None
        i = min(len(p) - 1, max(1, int(rel / STEP)))
        while i > 1 and p[i - 1][0] > rel:
            i -= 1
        while i < len(p) - 1 and p[i][0] < rel:
            i += 1
        a, b = p[i - 1], p[i]
        k = (rel - a[0]) / ((b[0] - a[0]) or 1)
        return a[1] + (b[1] - a[1]) * k

    def feed(self, d):
        g = d.get("game") or ""
        if g not in RALLY and "rally" not in g.lower():
            return
        cur, dist = d.get("cur"), d.get("distTrav")
        if cur is None or dist is None:
            return
        key = (g, d.get("track") or "?")
        if key != self.key:
            self._finish(False)
            self.key, self.ref = key, self._load(key)
            self.t_prev = None
        now = time.time()
        if self.t_prev is not None and cur + 0.3 < self.t_prev:      # chrono qui repart de 0 : depart (ou restart)
            self._finish(False)
        if self.t_prev is not None and abs(cur - self.t_prev) < 1e-6:  # chrono fige alors que la voiture roule = ligne d'arrivee
            if (d.get("speed") or 0) > 5 and self.run and not self.done:
                self.frozen_at = self.frozen_at or now
                if now - self.frozen_at > 1.5:
                    self.done = True
                    self._finish(True)
                    self.done = True
        else:
            self.frozen_at = None
        self.t_prev = cur
        if self.done:
            return
        if self.d0 is None:
            self.d0 = dist
        rel = dist - self.d0
        if rel < -50:                                               # recule de loin (spawn) : nouveau depart
            self.d0, self.run, rel = dist, [], 0.0
        if rel >= 0 and (not self.run or rel >= self.run[-1][0] + STEP):
            self.run.append([round(rel, 1), round(cur, 3)])
        if self.ref:
            if d.get("best") is None:
                d["best"] = self.ref["time"]
            tr = self._ref_time(rel)
            if tr is not None and d.get("delta") is None and cur > 0.5:
                d["delta"] = round(cur - tr, 3)
