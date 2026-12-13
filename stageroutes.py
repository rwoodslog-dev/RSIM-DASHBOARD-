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
        self.rec_key, self.rec, self.rec_len, self.rec_saved = None, [], 0.0, 0.0     # trace enregistre en roulant (speciale inconnue)
        self.local = {}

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

    # ---------- speciales qu'aucune base ne connait : enregistrees en roulant, reutilisees la fois suivante
    def _lfile(self, game, track):
        return os.path.join(self.dir, "_roule", re.sub(r"[^a-z0-9]+", "_", norm(game + " " + track)) + ".json")

    def local_get(self, game, track):
        k = (game, track)
        if k not in self.local:
            try:
                self.local[k] = json.load(open(self._lfile(game, track), encoding="utf-8"))
            except Exception:
                self.local[k] = None
        return self.local[k]

    def record(self, d):
        """Appele a chaque trame en rallye : garde la trajectoire (un point tous les 4 m)."""
        game, track, x, z = d.get("game") or "", d.get("track") or "", d.get("posX"), d.get("posZ")
        if not track or x is None or z is None:
            return
        key = (game, track)
        if key != self.rec_key:
            self._save_rec()
            self.rec_key, self.rec, self.rec_len, self.rec_saved = key, [], 0.0, 0.0
        if (d.get("speed") or 0) < 3:
            return
        if self.rec:
            lx, lz = self.rec[-1]
            dd = math.hypot(x - lx, z - lz)
            if dd > 80:                                   # restart / teleport : on repart de zero
                self._save_rec()
                self.rec, self.rec_len, self.rec_saved = [], 0.0, 0.0
            elif dd < 4:
                return
            else:
                self.rec_len += dd
        self.rec.append([round(x, 1), round(z, 1)])
        if self.rec_len - self.rec_saved > 500:          # sauvegarde au fur et a mesure (crash du jeu...)
            self._save_rec()

    def _save_rec(self):
        if not self.rec_key or self.rec_len < 300:
            return
        game, track = self.rec_key
        old = self.local_get(game, track)
        if old and old.get("len", 0) >= self.rec_len:
            return
        data = {"game": game, "track": track, "route": self.rec, "len": round(self.rec_len), "at": int(time.time()), "src": "enregistré en roulant"}
        try:
            f = self._lfile(game, track)
            os.makedirs(os.path.dirname(f), exist_ok=True)
            json.dump(data, open(f, "w", encoding="utf-8"), separators=(",", ":"))
            self.local[(game, track)] = data
            self.rec_saved = self.rec_len
        except OSError:
            pass

    def _local_out(self, game, track):
        L = self.local_get(game, track)
        if L and len(L.get("route") or []) > 20:
            return {"pts": L["route"], "name": track, "len": L.get("len"), "src": "enregistré en roulant"}
        return {"pts": None}

    def _dist(self, name, x, z):
        pts = self.mem.get(name)
        if not pts or x is None or z is None:
            return 1e9
        return math.sqrt(min((p[0] - x) ** 2 + (p[1] - z) ** 2 for p in pts[::2]))

    def _by_position(self, track, x, z):
        """Le nom du jeu (traduit) ne colle pas toujours au site (ex. « Alsace Foret » du jeu = « Alsace Foret de Munster ») :
        on prend la speciale qui passe sous la voiture, meme pays, le nom le plus proche en priorite."""
        names = self._names()
        if not names or x is None:
            return None
        en = to_en(track)
        country = en.split()[0] if en else ""
        pool = [n for n in names if norm(n).split()[:1] == [country]] or names
        words = set(en.split())
        cand = []
        for n in pool:
            if not self.route(n):
                continue
            d = self._dist(n, x, z)
            if d <= 40:
                w = set(norm(n).split())
                st = self.mem[n][0]
                cand.append((-len(words & w) / max(1, len(words | w)), math.hypot(st[0] - x, st[1] - z), d, n))
        return min(cand)[3] if cand else None

    def get(self, game, track, x=None, z=None):
        """Trace pour la speciale en cours, sans bloquer : {"pts", "name", "len"} | {"pending": True} | {"pts": None}."""
        if not track or not re.search(r"rally|dirt|wrc|beamng", game or "", re.I):
            return {"pts": None}
        if not re.search(r"rally", game or "", re.I) or re.search(r"dirt|wrc", game or "", re.I):
            return self._local_out(game, track)              # autres jeux de rallye : traces enregistres en roulant
        key = track
        name, t = self.match_cache.get(key, (None, 0))
        if name and name in self.mem:
            if x is None or self._dist(name, x, z) <= 60:     # la voiture est bien sur ce trace
                return self._out(name)
            if key not in self.busy and time.time() - t > 5:  # pas sur ce trace : on cherche la bonne speciale avec la position
                self._start(key, track, x, z, by_pos=True)
            lo = self._local_out(game, track)
            return lo if lo["pts"] else {"pending": True}
        if key in self.busy:
            lo = self._local_out(game, track)
            return lo if lo["pts"] else {"pending": True}
        if key in self.match_cache and not name and time.time() - t < (30 if x is not None else 600):
            return self._local_out(game, track)              # speciale inconnue du site : celle enregistree en roulant
        self._start(key, track, x, z)
        return {"pending": True}

    def _start(self, key, track, x, z, by_pos=False):
        self.busy.add(key)

        def work():
            try:
                n = None if by_pos else self.match(track, x, z)
                if n and self.route(n) and x is not None and self._dist(n, x, z) > 60:
                    n = None                                  # le nom colle mais pas l'endroit
                if not n:
                    n = self._by_position(track, x, z)
                if n:
                    print("  > Tracé spéciale : %s -> %s (acrdaily.com)" % (track, n))
                self.match_cache[key] = (n if n and self.route(n) else None, time.time())
            except Exception as e:
                print("  ! Tracé spéciale :", e)
            finally:
                self.busy.discard(key)
        threading.Thread(target=work, daemon=True).start()

    def neighbors(self, game, track, x=None, z=None, cur=None):
        """Autres speciales du meme endroit (meme carte du jeu) deja connues : pour les dessiner en routes secondaires."""
        if not re.search(r"rally", game or "", re.I) or re.search(r"dirt|wrc", game or "", re.I) or not cur:
            return []
        names = self.names or []
        ref = self.mem.get(cur)
        if not ref:
            return []
        xs, zs = [p[0] for p in ref], [p[1] for p in ref]
        bx0, bx1, bz0, bz1 = min(xs) - 4000, max(xs) + 4000, min(zs) - 4000, max(zs) + 4000
        country = norm(cur).split()[:1]
        out = []
        for n in names:
            if n == cur or norm(n).split()[:1] != country:
                continue
            pts = self.mem.get(n)
            if pts is None and os.path.isfile(self._file(n)):
                pts = self.route(n)
            if not pts:
                continue
            if any(bx0 < p[0] < bx1 and bz0 < p[1] < bz1 for p in pts[::5]):
                out.append(pts[::2])
        if not getattr(self, "_nb_dl", None) == country:       # telecharge en fond les speciales du pays pas encore connues
            self._nb_dl = country
            todo = [n for n in names if norm(n).split()[:1] == country and n not in self.mem and not os.path.isfile(self._file(n))]
            threading.Thread(target=lambda: [self.route(n) for n in todo[:40]], daemon=True).start()
        return out

    def _out(self, name):
        pts = self.mem[name]
        ln = sum(math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]) for i in range(1, len(pts)))
        return {"pts": pts, "name": name, "len": round(ln), "src": "acrdaily.com"}
