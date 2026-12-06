"""RSIM - coach de pilotage de l'ingenieur : compare ton dernier tour a ton meilleur, virage par virage.
« Ingenieur... debrief / conseils / ou je perds du temps » -> les 2-3 virages ou tu perds le plus, avec quoi faire :
freiner plus tot / plus tard, garder plus de vitesse, rapport a utiliser, reaccelerer plus tot.
Le meilleur tour est garde par jeu + circuit + voiture (dossier coach/) : la reference reste d'une session a l'autre."""
import hashlib
import json
import os
import time

N = 500                                   # points par tour (1 point = 0,2 % du tour)


class Coach:
    def __init__(self, base):
        self.dir = os.path.join(base, "coach")
        self.key = None
        self.cur = None                   # tour en cours : listes de N valeurs
        self.lap = None
        self.bad = False                  # tour invalide / passage aux stands
        self.last = None                  # dernier tour complet {"t": temps, "s":[], "b":[], "g":[], "th":[], "tm":[], "len": m}
        self.best = None
        self.lastPct = None

    # ---------- enregistrement ----------
    def _file(self, key):
        return os.path.join(self.dir, hashlib.sha1(key.encode("utf-8")).hexdigest()[:16] + ".json")

    def _new(self):
        return {"s": [None] * N, "b": [None] * N, "th": [None] * N, "g": [None] * N, "tm": [None] * N}

    def feed(self, d):
        if d.get("sessionType") == "stage" or not d.get("connected", True) or d.get("paused"):
            return
        key = "%s|%s|%s" % (d.get("game"), d.get("track"), d.get("car"))
        if key != self.key:                                   # autre circuit / voiture : on recharge la reference
            self.key, self.cur, self.last, self.lap = key, self._new(), None, d.get("lap")
            try:
                with open(self._file(key), encoding="utf-8") as f:
                    self.best = json.load(f)
            except Exception:
                self.best = None
        p, lap = d.get("lapPct"), d.get("lap")
        if lap != self.lap:                                   # tour termine
            if self.lap is not None and lap == (self.lap or 0) + 1:
                self._finish(d)
            self.cur, self.lap, self.bad = self._new(), lap, False
        if d.get("lapInvalid") or d.get("inPit"):
            self.bad = True
        if p is None or not (0 <= p <= 1.01) or d.get("cur") is None:
            return
        i = min(N - 1, int(p * N))
        c = self.cur
        c["s"][i], c["b"][i], c["th"][i] = d.get("speed") or 0, d.get("brake") or 0, d.get("throttle") or 0
        c["g"][i], c["tm"][i] = d.get("gear"), d.get("cur")

    def _finish(self, d):
        c, t = self.cur, d.get("last") or 0
        if t <= 0 or sum(1 for v in c["s"] if v is not None) < N * 0.8:
            return
        for k in c:                                           # trous : on recopie le point precedent
            for i in range(1, N):
                if c[k][i] is None:
                    c[k][i] = c[k][i - 1]
        c["t"], c["len"] = t, d.get("trackLen") or (t * (sum(v for v in c["s"] if v) / max(1, sum(1 for v in c["s"] if v))) / 3.6)
        c["bad"] = self.bad
        self.last = c
        if not self.bad and (not self.best or t < self.best["t"]):
            self.best = c
            try:
                os.makedirs(self.dir, exist_ok=True)
                with open(self._file(self.key), "w", encoding="utf-8") as f:
                    json.dump(c, f)
            except Exception:
                pass

    # ---------- analyse ----------
    @staticmethod
    def corners(r):
        """Virages de la reference : debut du freinage -> point le plus lent -> pleine charge."""
        out, i, b, s, th = [], 0, r["b"], r["s"], r["th"]
        while i < N:
            if (b[i] or 0) > 0.25 and (i == 0 or (b[i - 1] or 0) <= 0.25):
                j0 = i
                end = min(N - 1, i + N // 12)
                apex = min(range(j0, end + 1), key=lambda k: s[k] or 999)
                ex = apex
                while ex < N - 1 and (th[ex] or 0) < 0.9 and ex - apex < N // 10:
                    ex += 1
                if (s[j0] or 0) - (s[apex] or 0) > 12:                # vrai virage (au moins 12 km/h perdus)
                    out.append({"b": j0, "a": apex, "x": ex})
                i = ex + 1
            else:
                i += 1
        return out

    def analyse(self):
        L, B = self.last, self.best
        if not L or not B:
            return None
        if L is B or abs(L["t"] - B["t"]) < 0.01:
            return {"same": True}
        res, m = [], (B.get("len") or 3000) / N
        for k, c in enumerate(self.corners(B)):
            j0, a, x = c["b"], c["a"], c["x"]
            s0, s1 = max(0, j0 - 8), min(N - 1, x + 4)
            try:
                dt = (L["tm"][s1] - L["tm"][s0]) - (B["tm"][s1] - B["tm"][s0])
            except TypeError:
                continue
            lb = next((i for i in range(max(0, j0 - N // 20), min(N, j0 + N // 20)) if (L["b"][i] or 0) > 0.25), None)
            la = min(range(max(0, a - 10), min(N, a + 10)), key=lambda i: L["s"][i] or 999)
            lx = next((i for i in range(la, min(N, la + N // 8)) if (L["th"][i] or 0) >= 0.9), None)
            res.append({"n": k + 1, "sec": min(3, int(j0 / N * 3) + 1), "dt": dt,
                        "brake": None if lb is None else round((lb - j0) * m),           # + = freine plus tard que ta reference
                        "vmin": (L["s"][la] or 0) - (B["s"][a] or 0), "gL": L["g"][la], "gB": B["g"][a],
                        "exit": None if lx is None else round((lx - x) * m)})          # + = reaccelere plus tard
        res.sort(key=lambda r: -r["dt"])
        return {"same": False, "loss": L["t"] - B["t"], "c": res, "bad": L.get("bad")}

    def advice(self):
        """Texte dit par l'ingenieur."""
        A = self.analyse()
        if A is None:
            return "Fais deux tours propres : je compare ensuite ton dernier tour à ton meilleur, virage par virage"
        if A["same"]:
            return "Ton dernier tour est ton meilleur. Rien à reprendre, garde ce rythme"
        top = [c for c in A["c"] if c["dt"] > 0.04][:3]
        if not top:
            return "Tu perds %s sur ton meilleur, réparti partout : reste propre et régulier" % _s(A["loss"])
        out = ["Tu perds %s sur ton meilleur" % _s(A["loss"])]
        for c in top:
            p = ["Virage %d, secteur %d : %s" % (c["n"], c["sec"], _s(c["dt"]))]
            if c["brake"] is not None and c["brake"] <= -8:
                p.append("tu freines %d mètres trop tôt, freine plus tard" % -c["brake"])
            elif c["brake"] is not None and c["brake"] >= 8 and c["vmin"] < -3:
                p.append("tu freines trop tard, freine %d mètres plus tôt" % c["brake"])
            if c["vmin"] <= -4:
                p.append("tu passes %d kilomètres-heure moins vite, garde plus de vitesse au point de corde" % round(-c["vmin"]))
            if c["gL"] and c["gB"] and c["gL"] != c["gB"] and c["gB"] > 0:
                p.append("passe en %s au lieu de %s" % (_g(c["gB"]), _g(c["gL"])))
            if c["exit"] is not None and c["exit"] >= 10:
                p.append("réaccélère plus tôt en sortie")
            out.append(", ".join(p))
        return ". ".join(out)


def _s(v):
    v = abs(v)
    if v < 1:
        n = max(1, round(v * 10))
        return "%d dixième%s" % (n, "s" if n > 1 else "")
    return ("%.1f secondes" % v).replace(".", ",")


def _g(g):
    return {1: "première", 2: "deuxième", 3: "troisième", 4: "quatrième", 5: "cinquième", 6: "sixième", 7: "septième"}.get(int(g), str(g))
