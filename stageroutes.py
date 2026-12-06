# RSIM - vrais traces des speciales d'Assetto Corsa Rally (source : acrdaily.com, coordonnees du jeu).
# Telecharges a la demande depuis le PC, gardes en cache dans telemetry/acr_routes/ (jamais dans le depot).
# Sert : carte GPS des dashs (widget "stagemap"), carte des spéciales dans Télémétrie.
import json
import math
import os
import re
import threading
import time
import unicodedata
import urllib.parse
import urllib.request

SITE = "https://acrdaily.com"
FR_EN = [("pays de galles", "wales"), ("suede", "sweden"), ("grece", "greece"), ("ouest", "west"), ("est", "east"),
         ("sud", "south"), ("nord", "north"), ("nouveau", "new"), ("nouvelle", "new"), ("inversee", "reverse"), ("inverse", "reverse"),
         ("londres", "london"), ("monte-carlo", "monte carlo")]


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def to_en(s):
    s = " " + norm(s) + " "
    for fr, en in FR_EN:
        s = s.replace(" " + norm(fr) + " ", " " + en + " ")
    return re.sub(r"\s+", " ", s).strip()


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "RSIM-Dash (+telemetry stage map)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


class StageRoutes:
    def __init__(self, folder):
        self.dir = folder
        self.lock = threading.Lock()
        self.mem, self.names, self.names_at, self.busy, self.match_cache, self.fail_at = {}, None, 0, set(), {}, {}

    # ---------- liste des speciales connues du site
    def _names(self):
        if self.names is not None and time.time() - self.names_at < 86400 * 7:
            return self.names
        f = os.path.join(self.dir, "_noms.json")
        try:
            j = json.load(open(f, encoding="utf-8"))
            if time.time() - j.get("at", 0) < 86400 * 7:
                self.names, self.names_at = j["names"], j["at"]
                return self.names
        except Exception:
            pass
        try:
            html = _get(SITE + "/lab/map")
            i = html.find("FITS=")
            names = list(json.JSONDecoder().raw_decode(html[i + 5:])[0].keys()) if i >= 0 else []
            if not names:                               # repli : noms dans le menu deroulant
                names = re.findall(r'<option value="([^"]+)"', html)
            names = [n for n in names if n]
            if names:
                os.makedirs(self.dir, exist_ok=True)
                json.dump({"at": int(time.time()), "names": names}, open(f, "w", encoding="utf-8"), ensure_ascii=False)
                self.names, self.names_at = names, time.time()
        except Exception as e:
            print("  ! Tracés ACR Daily :", e)
            self.names, self.names_at = self.names or [], time.time() - 86400 * 7 + 600     # reessaie dans 10 min
        return self.names

    def _file(self, name):
        return os.path.join(self.dir, re.sub(r"[^a-z0-9]+", "_", norm(name)) + ".json")

    def route(self, name):
        """Trace d'une speciale (nom ACR Daily) : [[x, z], ...] ou None (telecharge si besoin)."""
        if name in self.mem:
            return self.mem[name]
        f = self._file(name)
        try:
            pts = json.load(open(f, encoding="utf-8"))["route"]
        except Exception:
            if time.time() - self.fail_at.get(name, 0) < 300:
                return None
            try:
                j = json.loads(_get(SITE + "/api/route?track=" + urllib.parse.quote(name)))
                pts = [[round(p[0], 1), round(p[1], 1)] for p in j.get("route") or []]
                if len(pts) < 10:
                    raise ValueError("tracé vide")
                os.makedirs(self.dir, exist_ok=True)
                json.dump({"track": name, "route": pts, "at": int(time.time())}, open(f, "w", encoding="utf-8"), separators=(",", ":"))
            except Exception as e:
                self.fail_at[name] = time.time()
                print("  ! Tracé %s :" % name, e)
                return None
        self.mem[name] = pts
        return pts

    # ---------- nom du jeu (souvent en francais) -> speciale du site
    def match(self, track, x=None, z=None):
        names = self._names()
        if not names:
            return None
        en = to_en(track)
        byn = {norm(n): n for n in names}
        if en in byn:
            return byn[en]
        words = set(en.split())
        best, score = None, 0.0
        for n in names:
            w = set(norm(n).split())
            s = len(words & w) / max(1, len(words | w))
            if s > score:
                best, score = n, s
        if score >= 0.75:
            return best
        if x is None or z is None:
            return None
        cand = []                                       # repli : la speciale qui passe sous la voiture (meme pays en priorite)
        for n in names:
            if score and best and norm(n).split()[0] != norm(best).split()[0]:
                continue
            pts = self.route(n)
            if not pts:
                continue
            dmin = min((p[0] - x) ** 2 + (p[1] - z) ** 2 for p in pts[::3])
            if dmin < 25 ** 2:
                cand.append((-len(words & set(norm(n).split())), dmin, n))
        return min(cand)[2] if cand else None

    def get(self, game, track, x=None, z=None):
        """Trace pour la speciale en cours, sans bloquer : {"pts", "name", "len"} | {"pending": True} | {"pts": None}."""
        if not track or not re.search(r"rally", game or "", re.I) or re.search(r"dirt|wrc", game or "", re.I):
            return {"pts": None}
        key = track
        name, t = self.match_cache.get(key, (None, 0))
        if name and name in self.mem:
            return self._out(name)
        if key in self.busy:
            return {"pending": True}
        if key in self.match_cache and not name and time.time() - t < 600:
            return {"pts": None}                         # speciale inconnue du site : on reessaie dans 10 min
        self.busy.add(key)

        def work():
            try:
                n = self.match(track, x, z)
                self.match_cache[key] = (n if n and self.route(n) else None, time.time())
            finally:
                self.busy.discard(key)
        threading.Thread(target=work, daemon=True).start()
        return {"pending": True}

    def _out(self, name):
        pts = self.mem[name]
        ln = sum(math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) for i in range(1, len(pts)))
        return {"pts": pts, "name": name, "len": round(ln), "src": "acrdaily.com"}
