# RSIM - appareils connectes (telephones / tablettes) : chacun a son adresse (http://PC:8890/d/<code>)
# et un role : dash voiture, button box ou telecommande. Tout se regle depuis le PC (onglet Appareils).
import json
import os
import re
import subprocess
import sys
import threading
import time

ROLES = ("dash", "box", "remote")
ROLE_NAMES = {"dash": "Dashboard", "box": "Button box", "remote": "Télécommande"}
# jeu detecte -> button box du jeu
GAME_BOX = [("rally", "bbg_acr"), ("competizione", "bbg_acc"), ("acc", "bbg_acc"), ("mans", "bbg_lmu"), ("automobilista", "bbg_ams2"),
            ("raceroom", "bbg_r3e"), ("assetto", "bbg_ac")]
# simulations reconnues dans les bibliotheques Steam
SIMS = [("Assetto Corsa Rally", r"assetto corsa rally", "bbg_acr"), ("Assetto Corsa EVO", r"assetto corsa evo", "bbg_ac"),
        ("Assetto Corsa Competizione", r"assetto corsa competizione", "bbg_acc"), ("Assetto Corsa", r"^assetto corsa$", "bbg_ac"),
        ("Le Mans Ultimate", r"le mans ultimate", "bbg_lmu"), ("Automobilista 2", r"automobilista 2", "bbg_ams2"),
        ("RaceRoom", r"raceroom", "bbg_r3e"), ("iRacing", r"iracing", None), ("rFactor 2", r"rfactor 2", None),
        ("DiRT Rally 2.0", r"dirt rally 2", None), ("EA SPORTS WRC", r"\bwrc\b", None), ("F1", r"^f1", None), ("BeamNG.drive", r"beamng", None)]


def box_for_game(game):
    g = (game or "").lower()
    for k, b in GAME_BOX:
        if k in g:
            return b
    return None


def _view(v):
    try:
        l, t, r, b = (min(1.0, max(0.0, float(v[k]))) for k in ("l", "t", "r", "b"))
    except Exception:
        return None
    if r - l < 0.2 or b - t < 0.2 or (l < 0.003 and t < 0.003 and r > 0.997 and b > 0.997):
        return None
    return {"l": round(l, 4), "t": round(t, 4), "r": round(r, 4), "b": round(b, 4)}


class Devices:
    def __init__(self, path):
        self.tmp = {}
        self.path = path
        self.lock = threading.Lock()
        try:
            self.d = json.load(open(path, encoding="utf-8"))
        except Exception:
            self.d = {"devices": []}
        self.seen = {}
        self.pages = {}                                 # page affichee par appareil (tous les telephones mis sur cet appareil la suivent)

    def save(self):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.d, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def get(self, code):
        return next((x for x in self.d["devices"] if x["code"] == code), None)

    def _new_code(self):
        used = {x["code"] for x in self.d["devices"]}
        k = 1
        while str(k) in used:
            k += 1
        return str(k)

    def add(self, role=None):
        with self.lock:
            code = self._new_code()
            dv = {"code": code, "name": "Appareil %s" % code, "role": role, "mode": "pages", "sets": {"*": ["auto"]}, "profile": "", "created": int(time.time())}   # d289 : chaque ecran a ses propres dashs
            self.d["devices"].append(dv)
            self.save()
            return dv

    def auto(self, uid, kind="", ip=""):
        """Telephone / tablette qui se connecte tout seul : retrouve son appareil (uid, sinon meme adresse IP) ou en cree un (role dash).
        d274 : l'appli du telephone peut perdre son uid a la fermeture -> on reconnait aussi l'appareil par son adresse IP (plus de doublons)."""
        with self.lock:
            dv = next((x for x in self.d["devices"] if uid and x.get("uid") == uid), None)
            if not dv and ip:
                same = lambda x: (not uid or not x.get("uid") or x.get("uid") == uid) and (not kind or not x.get("kind") or x.get("kind") == kind)   # d292 : jamais l'ecran d'un AUTRE appareil
                dv = next((x for x in self.d["devices"] if x.get("ip") == ip and x.get("role") in (None, "dash") and same(x)), None)
            if not dv and ip:                                   # appareils deja crees sans IP notee : vus a cette adresse, sinon le plus ancien
                dv = next((x for x in self.d["devices"] if x.get("uid") and not x.get("ip") and self.seen.get(x["code"], {}).get("ip") == ip), None) \
                    or None
            if dv:
                ch = dv.get("uid") != uid or (ip and dv.get("ip") != ip)
                dv["uid"] = uid or dv.get("uid")
                if ip:
                    dv["ip"] = ip
                if ch:
                    self.save()
                return dv
            # d292 : seulement un ecran cree sur le PC et JAMAIS utilise (ni adresse, ni vu) ; avant, un iPad ouvert dans le navigateur (sans uid) se faisait prendre sa place
            free = next((x for x in self.d["devices"] if not x.get("uid") and not x.get("ip") and x.get("role") in (None, "dash")
                         and x["code"] not in self.seen and not x.get("kind")), None)
            if free:
                free["uid"] = uid
                free["role"] = "dash"
                if ip:
                    free["ip"] = ip
                self.save()
                return free
        dv = self.add("dash")
        with self.lock:
            dv["uid"] = uid
            if ip:
                dv["ip"] = ip
            dv["name"] = ("iPhone" if kind == "ios" else "Téléphone") + (" %s" % dv["code"] if dv["code"] != "1" else "")
            self.save()
        return dv

    def migrate(self, common):
        """d289 : fin des pages communes. Chaque ecran recoit SA liste de dashs par jeu (copiee des anciennes pages communes, une seule fois)."""
        ch = False
        with self.lock:
            for dv in self.d["devices"]:
                if dv.get("role") in ("remote", "box"):
                    continue
                if dv.get("role") is None:
                    dv["role"] = "dash"
                    ch = True
                sets = dv.get("sets") if isinstance(dv.get("sets"), dict) else {}
                if dv.get("mode") != "pages" or not sets.get("*"):
                    if dv.get("mode") != "pages" or not sets:
                        for g, lst in (common or {}).items():
                            if lst and g not in sets:
                                sets[g] = [x for x in lst if x][:20]
                    sets.setdefault("*", ["auto"])
                    if not sets["*"]:
                        sets["*"] = ["auto"]
                    dv["sets"], dv["mode"] = sets, "pages"
                    ch = True
            if ch:
                self.save()
        return ch

    def set_pages(self, code, game, lst):
        """Liste de dashs d'un ecran pour un jeu ("*" = Auto : tous les jeux sans liste a eux). Liste vide = le jeu reprend la liste Auto."""
        with self.lock:
            dv = self.get(code)
            if not dv:
                return None
            sets = dv.get("sets") if isinstance(dv.get("sets"), dict) else {}
            g = str(game or "*")[:60]
            lst = [str(x)[:80] for x in (lst or []) if x][:20]
            if lst:
                sets[g] = lst
            elif g == "*":
                sets["*"] = ["auto"]
            else:
                sets.pop(g, None)
            dv["sets"], dv["mode"] = sets, "pages"
            if dv.get("role") is None:
                dv["role"] = "dash"
            dv["rev"] = int(dv.get("rev", 0)) + 1
            self.save()
            return dv

    def setup(self, count):
        """Assistant : 'combien d'appareils ?' -> complete la liste jusqu'a count."""
        count = max(1, min(8, int(count)))
        defaults = ["dash", "box", "remote"]
        while len(self.d["devices"]) < count:
            self.add(None)
        with self.lock:
            for i, dv in enumerate(self.d["devices"]):
                dv.setdefault("suggest", defaults[i] if i < 3 else "dash")
            self.save()
        return self.d["devices"]

    def update(self, code, fields):
        with self.lock:
            dv = self.get(code)
            if not dv:
                return None
            if "sets" in fields and isinstance(fields["sets"], dict):   # pages perso par jeu : {jeu ou "*": [dash, dash...]}
                dv["sets"] = {str(g)[:60]: [str(x)[:80] for x in (v or [])][:20] for g, v in fields["sets"].items() if isinstance(v, list)}
            if "carplay" in fields:                     # ecran CarPlay : un seul appareil (le bouton du volant ne fait basculer que lui)
                if fields["carplay"]:
                    self.d["carplayDev"] = code
                elif self.d.get("carplayDev") == code:
                    self.d["carplayDev"] = ""
            if isinstance(fields.get("fb"), dict):     # d301 : retour haptique / sons / sens Wheel Center (regles sur le PC, jamais sur le telephone)
                f = fields["fb"]; ok = {"haptic": ("0", "1", "2", "3"), "snd": ("off", "real", "soft"), "svol": ("30", "50", "70", "100"),
                                         "sndout": ("tel", "pc", "both"), "wc": ("d", "g"), "rot": ("free", "lock"), "rotm": ("auto", "0", "90", "180", "270")}
                dv["fb"] = {k: str(f[k]) for k in ok if str(f.get(k)) in ok[k]}
            for vk in ("volUp", "volDown"):              # d279 : boutons volume du telephone = page ou touche du jeu
                if vk in fields:
                    dv[vk] = str(fields[vk] or "page")[:40]
            if "kind" in fields and fields["kind"] in ("android", "ios", ""):   # cadre affiche sur le PC (detecte tout seul sinon)
                dv["kind"] = fields["kind"]
            if "viewTmp" in fields:                     # « Gerer la vue » : apercu en direct sur le telephone, pas enregistre
                v = _view(fields["viewTmp"])
                self.tmp[code] = (v, time.time()) if v else None
                if "view" not in fields:
                    return dv
            if "view" in fields:                        # zone de l'ecran ou s'affiche le dash (fractions gauche/haut/droite/bas), None = tout l'ecran
                dv["view"] = _view(fields["view"])
                self.tmp[code] = None
            if "sync" in fields:                        # pages : suivent le volant / la box (communes) ou propres a cet appareil
                dv["sync"] = bool(fields["sync"])
            for k in ("name", "role", "mode", "profile"):
                if k in fields:
                    v = fields[k]
                    if k == "role" and v not in ROLES and v is not None:
                        continue
                    if k == "mode" and v not in ("auto", "manual", "pages"):
                        continue
                    dv[k] = (str(v)[:40] if isinstance(v, str) else v)
            dv["rev"] = dv.get("rev", 0) + 1
            self.save()
            return dv

    def delete(self, code):
        with self.lock:
            self.d["devices"] = [x for x in self.d["devices"] if x["code"] != code]
            self.save()

    def hello(self, code, ip, ua, w=0, h=0):
        self.seen[code] = {"at": time.time(), "ip": ip, "ua": (ua or "")[:160], "w": w or self.seen.get(code, {}).get("w", 0), "h": h or self.seen.get(code, {}).get("h", 0)}

    def resolve(self, dv, frame, last_game):
        """Ce que l'appareil doit afficher maintenant."""
        role = dv.get("role") or "dash"                             # d289 : un ecran sans role = un ecran de dashs
        k = "*"
        if role == "dash" and dv.get("mode") != "manual":           # SES dashs pour le jeu en cours (sinon sa liste Auto)
            sets, g = dv.get("sets") or {}, ((frame.get("game") if frame.get("connected") else last_game) or "").lower()
            k = next((k for k in sets if k != "*" and g and k.lower() == g), None) \
                or next((k for k in sets if k != "*" and g and len(k) > 2 and (k.lower() in g or g in k.lower())), "*")
            dv = dict(dv, _set=[x for x in (sets.get(k) or sets.get("*") or ["auto"]) if x] or ["auto"])
        out = {"code": dv["code"], "name": dv.get("name"), "role": role, "mode": dv.get("mode", "auto"), "rev": dv.get("rev", 0), "setKey": k,
               "set": dv.get("_set"), "volUp": dv.get("volUp", "page"), "volDown": dv.get("volDown", "page"), "fb": dv.get("fb") or {},
               "sync": bool(dv.get("sync", dv.get("code") == "1")),   # par defaut seul le 1er appareil suit les pages du volant
               "page": self.pages.get(dv["code"], [0, 0])[0], "pageAt": self.pages.get(dv["code"], [0, 0])[1]}
        t = (getattr(self, "tmp", {}) or {}).get(dv["code"])
        if t and time.time() - t[1] < 20:
            out["view"], out["viewLive"] = t[0], True
        else:
            out["view"] = dv.get("view")
        game = frame.get("game") if frame.get("connected") else last_game
        if role == "box":
            if dv.get("mode") == "manual" and dv.get("profile"):
                out["show"] = dv["profile"]
            else:
                b = box_for_game(game)
                out["show"] = "custom:" + b if b else (dv.get("profile") or "custom:bbg_acr")
        elif role == "dash":
            out["show"] = dv.get("profile") if dv.get("mode") == "manual" and dv.get("profile") else ""
        out["game"] = game or ""
        return out

    def listing(self):
        now = time.time()
        out = []
        for dv in self.d["devices"]:
            s = self.seen.get(dv["code"], {})
            ua = s.get("ua", "")
            out.append(dict(dv, online=now - s.get("at", 0) < 8, ip=s.get("ip", ""), ua=ua, sw=s.get("w", 0), sh=s.get("h", 0),
                            kindAuto="ios" if re.search(r"iPhone|iPad|iPod", ua) else "android",
                            sync=bool(dv.get("sync", dv.get("code") == "1")), carplay=dv["code"] == self.d.get("carplayDev")))
        return out


def installed_sims(steam_games):
    out = []
    for aid, name, folder in steam_games:
        for label, rx, box in SIMS:
            if re.search(rx, name, re.I):
                out.append({"name": label, "steam": name, "appid": aid, "dir": folder, "box": box})
                break
    return out


# ------------------------------------------------------------------ scan materiel (onglet PC & jeux)
_SCAN = {"at": 0, "data": None}


def pc_scan(force=False):
    if _SCAN["data"] and not force:
        return _SCAN["data"]
    data = {"cpu": "", "cores": 0, "threads": 0, "ram_gb": 0, "gpu": "", "vram_gb": 0, "screen": "", "hz": 0, "os": ""}
    if sys.platform == "win32":
        ps = ("$c=Get-CimInstance Win32_Processor|Select -First 1;$m=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory;"
              "$g=Get-CimInstance Win32_VideoController|Sort-Object AdapterRAM -Descending|Select -First 1;"
              "$v=0;try{$k=Get-ItemProperty 'HKLM:\\SYSTEM\\ControlSet001\\Control\\Class\\{4d36e968-e325-11ce-bfc1-08002be10318}\\0*' -Name 'HardwareInformation.qwMemorySize' -EA SilentlyContinue|Select -First 1;$v=$k.'HardwareInformation.qwMemorySize'}catch{};"
              "$o=(Get-CimInstance Win32_OperatingSystem).Caption;"
              "[pscustomobject]@{cpu=$c.Name;cores=$c.NumberOfCores;threads=$c.NumberOfLogicalProcessors;ram=$m;gpu=$g.Name;vram=$v;vram32=$g.AdapterRAM;"
              "w=$g.CurrentHorizontalResolution;h=$g.CurrentVerticalResolution;hz=$g.CurrentRefreshRate;os=$o}|ConvertTo-Json -Compress")
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=25,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            j = json.loads(r.stdout.strip() or "{}")
            vram = j.get("vram") or j.get("vram32") or 0
            data.update(cpu=(j.get("cpu") or "").strip(), cores=j.get("cores") or 0, threads=j.get("threads") or 0,
                        ram_gb=round((j.get("ram") or 0) / 2 ** 30), gpu=j.get("gpu") or "", vram_gb=round(int(vram) / 2 ** 30, 1),
                        screen="%sx%s" % (j.get("w"), j.get("h")) if j.get("w") else "", hz=j.get("hz") or 0, os=j.get("os") or "")
        except Exception as e:
            data["error"] = str(e)
    data["tier"] = gpu_tier(data["gpu"], data["vram_gb"])
    _SCAN.update(at=time.time(), data=data)
    return data


GPU_TIERS = [  # (motif, niveau 1-4)  1 = entree de gamme ... 4 = haut de gamme
    (r"rtx\s*50[789]0|rtx\s*40[89]0|rx\s*7900|rx\s*9070", 4), (r"rtx\s*40[67]0|rtx\s*30[789]0|rx\s*6[89][05]0|rx\s*7[78]00|rtx\s*5060|arc\s*b580", 3),
    (r"rtx\s*20[678]0|rtx\s*30[56]0|gtx\s*1080|rx\s*5[67]00|rx\s*66[05]0|rx\s*7600|arc\s*a7", 2), (r".", 1)]


def gpu_tier(name, vram):
    n = (name or "").lower()
    for rx, t in GPU_TIERS:
        if re.search(rx, n):
            return t
    return 1
