# RSIM - serveur Assetto Corsa entre amis (Radmin VPN / reseau local).
# Une page : circuit, voitures, regles, sessions, meteo -> bouton Lancer. RSIM ecrit server_cfg.ini + entry_list.ini
# dans son propre dossier, copie les fichiers de controle du contenu dans le dossier serveur d'AC, lance acServer.exe,
# affiche ton IP Radmin et un lien « Rejoindre » (Content Manager) a envoyer aux potes. Pare-feu ouvert en 1 clic.
import glob
import json
import os
import random
import re
import shutil
import socket
import string
import subprocess
import threading
import time
import urllib.request

DEFAULT = {
    "name": "Serveur RSIM", "password": "", "adminPassword": "", "track": "magione", "layout": "", "cars": ["bmw_m3_e30"],
    "slots": 0, "udp": 9600, "tcp": 9600, "http": 8081,
    "practice": 10, "qualify": 10, "race": 5, "raceBy": "laps", "raceWait": 60, "pickup": True, "loop": True,
    "hour": 16, "timeMult": 1, "weather": "3_clear", "tempAir": 18, "tempRoad": 24,
    "abs": 1, "tc": 1, "stability": False, "autoclutch": False, "blankets": False, "mirror": True,
    "fuel": 100, "damage": 100, "tyreWear": 100, "tyresOut": 2, "jumpStart": 0,
    "dynTrack": True, "cspMin": 0, "welcome": "",
}
WEATHERS = [("3_clear", "Dégagé"), ("4_mid_clear", "Quelques nuages"), ("5_light_clouds", "Nuages légers"), ("6_mid_clouds", "Nuageux"),
            ("7_heavy_clouds", "Couvert"), ("1_heavy_fog", "Brouillard"), ("2_light_fog", "Brume")]
PRESETS = {   # points de depart rapides
    "gt3": {"name": "GT3 · course", "practice": 10, "qualify": 10, "race": 10, "raceBy": "laps", "abs": 1, "tc": 1, "damage": 50},
    "fun": {"name": "Fun · tours libres", "practice": 120, "qualify": 0, "race": 0, "loop": True, "damage": 0},
    "drift": {"name": "Drift", "practice": 120, "qualify": 0, "race": 0, "abs": 0, "tc": 0, "damage": 0, "tyreWear": 0},
    "endu": {"name": "Endurance 45 min", "practice": 15, "qualify": 15, "race": 45, "raceBy": "time", "fuel": 100, "tyreWear": 100},
}


def _pw(n=8):
    return "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(n))


def _json(path):
    try:
        raw = open(path, "rb").read().decode("utf-8-sig", "replace")
    except Exception:
        return {}
    try:
        return json.loads(raw, strict=False)
    except Exception:
        out = {}
        for k in ("name", "pitboxes", "length", "country", "brand"):
            m = re.search(r'"%s"\s*:\s*"?([^",\n]*)' % k, raw)
            if m:
                out[k] = m.group(1).strip()
        return out


def radmin_ips():
    """IPs de ce PC : Radmin VPN = 26.x.x.x, puis reseau local."""
    ips = set()
    try:
        for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(x[4][0])
    except Exception:
        pass
    try:
        out = subprocess.run(["ipconfig"], capture_output=True, text=True, timeout=5, encoding="cp850", errors="replace",
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        ips.update(re.findall(r"IPv4[^:]*:\s*([\d.]+)", out))
    except Exception:
        pass
    ips = [i for i in ips if not i.startswith("127.") and not i.startswith("169.254")]
    rad = sorted(i for i in ips if i.startswith("26."))
    lan = sorted(i for i in ips if re.match(r"^(192\.168|10\.|172\.(1[6-9]|2\d|3[01]))", i))
    return {"radmin": rad[0] if rad else None, "lan": lan[0] if lan else None, "all": sorted(ips)}


class ACServer:
    def __init__(self, base, ac_dir_fn):
        self.base, self.ac_dir = base, ac_dir_fn
        self.dir = os.path.join(base, "acserver")
        self.path = os.path.join(base, "acserver.json")
        self.proc = None
        self.log = []
        self.started = 0
        self.lock = threading.Lock()
        try:
            self.st = json.load(open(self.path, encoding="utf-8"))
        except Exception:
            self.st = {}
        self.cfg = dict(DEFAULT, **(self.st.get("cfg") or {}))
        self.cfg.pop("_cm", None)
        if not self.cfg.get("adminPassword"):
            self.cfg["adminPassword"] = _pw()
        self.saved = self.st.get("saved") or {}
        self._cache = {"t": 0, "tracks": None}

    def _save(self):
        try:
            json.dump({"cfg": {k: v for k, v in self.cfg.items() if k != "_cm"}, "saved": self.saved, "fw": self.st.get("fw"), "cm": self.st.get("cm")}, open(self.path, "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
        except Exception:
            pass

    # -------------------------------------------------------------- contenu
    def server_dir(self):
        d = self.ac_dir()
        s = os.path.join(d, "server") if d else ""
        return s if s and os.path.isfile(os.path.join(s, "acServer.exe")) else None

    def tracks(self):
        if self._cache["tracks"] is not None and time.time() - self._cache["t"] < 300:
            return self._cache["tracks"]
        d = self.ac_dir()
        root = os.path.join(d, "content", "tracks") if d else ""
        out = []
        if root and os.path.isdir(root):
            for tid in sorted(os.listdir(root)):
                ui = os.path.join(root, tid, "ui")
                if not os.path.isdir(ui):
                    continue
                main = os.path.join(ui, "ui_track.json")
                if os.path.isfile(main):
                    j = _json(main)
                    out.append({"id": tid, "layout": "", "name": str(j.get("name") or tid), "pits": int(re.sub(r"\D", "", str(j.get("pitboxes") or "0")) or 0),
                                "len": str(j.get("length") or ""), "kunos": tid.startswith("ks_") or tid in KUNOS_TRACKS})
                for lay in sorted(os.listdir(ui)):
                    f = os.path.join(ui, lay, "ui_track.json")
                    if os.path.isfile(f):
                        j = _json(f)
                        out.append({"id": tid, "layout": lay, "name": str(j.get("name") or "%s %s" % (tid, lay)),
                                    "pits": int(re.sub(r"\D", "", str(j.get("pitboxes") or "0")) or 0), "len": str(j.get("length") or ""),
                                    "kunos": tid.startswith("ks_") or tid in KUNOS_TRACKS})
        self._cache.update(t=time.time(), tracks=out)
        return out

    def track_img(self, tid, layout, kind):
        d = self.ac_dir()
        if not d or not re.match(r"^[\w.-]+$", tid or "") or (layout and not re.match(r"^[\w.-]+$", layout)):
            return None
        f = os.path.join(d, "content", "tracks", tid, "ui", layout or "", "outline.png" if kind == "outline" else "preview.png")
        return f if os.path.isfile(f) else None

    def fast_lane(self, tid, layout="", want_len=0):
        """Vrai trace d'un circuit AC : ai/fast_lane.ai (x, z du monde = posX / posZ de la telemetrie).
        layout vide : la racine, sinon la variante la plus proche de want_len (m)."""
        import struct
        d = self.ac_dir()
        if not d or not re.match(r"^[\w.-]+$", tid or "") or (layout and not re.match(r"^[\w.-]+$", layout)):
            return None
        base = os.path.join(d, "content", "tracks", tid)
        cands = [os.path.join(base, layout, "ai", "fast_lane.ai")] if layout else \
            [os.path.join(base, "ai", "fast_lane.ai")] + sorted(glob.glob(os.path.join(base, "*", "ai", "fast_lane.ai")))
        best = None
        for f in cands:
            try:
                with open(f, "rb") as fh:
                    b = fh.read()
                ver, n = struct.unpack_from("<ii", b, 0)
                if n < 20 or 16 + n * 20 > len(b):
                    continue
                pts = [struct.unpack_from("<fff", b, 16 + i * 20) for i in range(n)]
                ln = struct.unpack_from("<f", b, 16 + (n - 1) * 20 + 12)[0]
                if not (100 < ln < 40000) or any(abs(pts[i][0] - pts[i - 1][0]) + abs(pts[i][2] - pts[i - 1][2]) > 80 for i in range(1, n, max(1, n // 200))):
                    continue                            # format inattendu : on n'affiche pas n'importe quoi
            except (OSError, struct.error, ValueError):
                continue
            step = max(1, n // 1500)
            r = {"pts": [[round(p[0], 1), round(p[2], 1)] for p in pts[::step]], "len": round(ln), "layout": os.path.basename(os.path.dirname(os.path.dirname(f))) if f != cands[0] or layout else ""}
            if not want_len:
                return r
            if best is None or abs(r["len"] - want_len) < abs(best["len"] - want_len):
                best = r
        return best

    def skins(self, car):
        d = self.ac_dir()
        sk = os.path.join(d, "content", "cars", car, "skins") if d else ""
        return sorted(x for x in os.listdir(sk) if os.path.isdir(os.path.join(sk, x))) if sk and os.path.isdir(sk) else []

    def _sync_content(self, sd, c):
        """acServer verifie les fichiers des joueurs : on copie les fichiers de controle (data.acd, surfaces.ini...) dans server/content."""
        d = self.ac_dir()
        n = 0
        for car in c["cars"]:
            src = os.path.join(d, "content", "cars", car)
            dst = os.path.join(sd, "content", "cars", car)
            for rel in ("data.acd", os.path.join("ui", "ui_car.json")):
                f = os.path.join(src, rel)
                if os.path.isfile(f):
                    os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
                    shutil.copy2(f, os.path.join(dst, rel))
                    n += 1
            for s in self.skins(car)[:1]:
                os.makedirs(os.path.join(dst, "skins", s), exist_ok=True)
        src = os.path.join(d, "content", "tracks", c["track"])
        dst = os.path.join(sd, "content", "tracks", c["track"])
        for sub in ([c["layout"]] if c["layout"] else []) + [""]:
            dd = os.path.join(src, sub, "data")
            if os.path.isdir(dd):
                for f in glob.glob(os.path.join(dd, "*.ini")):
                    od = os.path.join(dst, sub, "data")
                    os.makedirs(od, exist_ok=True)
                    shutil.copy2(f, od)
                    n += 1
            if c["layout"] and sub == c["layout"]:
                break
        for f in glob.glob(os.path.join(src, "models*.ini")):
            os.makedirs(dst, exist_ok=True)
            shutil.copy2(f, dst)
        return n

    # -------------------------------------------------------------- configuration
    def set(self, b):
        c = self.cfg
        for k, v in (b.get("cfg") or {}).items():
            if k not in DEFAULT:
                continue
            dv = DEFAULT[k]
            try:
                if isinstance(dv, bool):
                    c[k] = bool(v)
                elif isinstance(dv, int):
                    c[k] = int(float(v))
                elif isinstance(dv, list):
                    c[k] = [str(x) for x in v if re.match(r"^[\w.-]+$", str(x))][:20]
                else:
                    c[k] = str(v)[:200]
            except (TypeError, ValueError):
                pass
        if b.get("preset") in PRESETS:
            c.update({k: v for k, v in PRESETS[b["preset"]].items() if k != "name"})
        if b.get("save"):
            self.saved[str(b["save"])[:40]] = dict(c)
        if b.get("load") in self.saved:
            c.update(self.saved[b["load"]])
        if b.get("delete") in self.saved:
            del self.saved[b["delete"]]
        if b.get("newAdmin"):
            c["adminPassword"] = _pw()
        self._save()
        if b.get("toCM"):
            tr = next((t for t in self.tracks() if t["id"] == c["track"] and t["layout"] == c["layout"]), None)
            n = max(1, min((tr or {}).get("pits") or 16, c["slots"] or (tr or {}).get("pits") or 16, 40))
            c["_cm"] = self.st.get("cm")
            try:
                self.cm_preset(c, n)
                self.log.append("%s  RSIM : enregistré dans Content Manager (%s)" % (time.strftime("%H:%M:%S"), self.st.get("cm")))
            except Exception as e:
                self.log.append("! Content Manager : %s" % e)
            c.pop("_cm", None)
        return self.out()

    def _cfg_text(self, c, n):
        tr = next((t for t in self.tracks() if t["id"] == c["track"] and t["layout"] == c["layout"]), None)
        sun = max(-80, min(80, round((float(c["hour"]) - 13) * 16)))
        L = ["[SERVER]",
             "NAME=%s" % (c["name"] or "Serveur RSIM"), "CARS=%s" % ";".join(c["cars"]), "CONFIG_TRACK=%s" % c["layout"], "TRACK=%s" % c["track"],
             "SUN_ANGLE=%d" % sun, "PASSWORD=%s" % c["password"], "ADMIN_PASSWORD=%s" % c["adminPassword"],
             "UDP_PORT=%d" % c["udp"], "TCP_PORT=%d" % c["tcp"], "HTTP_PORT=%d" % c["http"], "MAX_BALLAST_KG=0",
             "QUALIFY_MAX_WAIT_PERC=120", "RACE_PIT_WINDOW_START=0", "RACE_PIT_WINDOW_END=0", "REVERSED_GRID_RACE_POSITIONS=0",
             "LOCKED_ENTRY_LIST=0", "PICKUP_MODE_ENABLED=%d" % (1 if c["pickup"] else 0), "LOOP_MODE=%d" % (1 if c["loop"] else 0),
             "SLEEP_TIME=1", "CLIENT_SEND_INTERVAL_HZ=18", "SEND_BUFFER_SIZE=0", "RECV_BUFFER_SIZE=0", "RACE_OVER_TIME=180",
             "KICK_QUORUM=85", "VOTING_QUORUM=80", "VOTE_DURATION=20", "BLACKLIST_MODE=1",
             "FUEL_RATE=%d" % c["fuel"], "DAMAGE_MULTIPLIER=%d" % c["damage"], "TYRE_WEAR_RATE=%d" % c["tyreWear"],
             "ALLOWED_TYRES_OUT=%d" % c["tyresOut"], "ABS_ALLOWED=%d" % c["abs"], "TC_ALLOWED=%d" % c["tc"], "START_RULE=%d" % c["jumpStart"],
             "RACE_GAS_PENALTY_DISABLED=0", "TIME_OF_DAY_MULT=%d" % max(1, c["timeMult"]), "RESULT_SCREEN_TIME=60", "MAX_CONTACTS_PER_KM=-1",
             "STABILITY_ALLOWED=%d" % c["stability"], "AUTOCLUTCH_ALLOWED=%d" % c["autoclutch"], "TYRE_BLANKETS_ALLOWED=%d" % c["blankets"],
             "FORCE_VIRTUAL_MIRROR=%d" % c["mirror"], "REGISTER_TO_LOBBY=0", "MAX_CLIENTS=%d" % n, "NUM_THREADS=2",
             "UDP_PLUGIN_LOCAL_PORT=0", "UDP_PLUGIN_ADDRESS=", "AUTH_PLUGIN_ADDRESS=", "LEGAL_TYRES=", "WELCOME_MESSAGE=", ""]
        if c["practice"] > 0:
            L += ["[PRACTICE]", "NAME=Essais", "TIME=%d" % c["practice"], "IS_OPEN=1", ""]
        if c["qualify"] > 0:
            L += ["[QUALIFY]", "NAME=Qualification", "TIME=%d" % c["qualify"], "IS_OPEN=1", ""]
        if c["race"] > 0:
            by_time = c["raceBy"] == "time"
            L += ["[RACE]", "NAME=Course", "LAPS=%d" % (0 if by_time else c["race"]), "TIME=%d" % (c["race"] if by_time else 0),
                  "WAIT_TIME=%d" % c["raceWait"], "IS_OPEN=1", ""]
        if c["dynTrack"]:
            L += ["[DYNAMIC_TRACK]", "SESSION_START=95", "RANDOMNESS=2", "SESSION_TRANSFER=90", "LAP_GAIN=10", ""]
        L += ["[WEATHER_0]", "GRAPHICS=%s" % c["weather"], "BASE_TEMPERATURE_AMBIENT=%d" % c["tempAir"],
              "BASE_TEMPERATURE_ROAD=%d" % max(0, c["tempRoad"] - c["tempAir"]), "VARIATION_AMBIENT=1", "VARIATION_ROAD=1",
              "WIND_BASE_SPEED_MIN=0", "WIND_BASE_SPEED_MAX=0", "WIND_BASE_DIRECTION=0", "WIND_VARIATION_DIRECTION=0", "",
              "[DATA]", "DESCRIPTION=", "EXSERVEREXE=", "EXSERVERBAT=", "EXSERVERHIDEWIN=0", "WEBLINK=", "WELCOME_PATH=", ""]
        return "\r\n".join(L), tr

    def _entries(self, c, n):
        L, k = [], 0
        sk = {car: self.skins(car) or [""] for car in c["cars"]}
        for i in range(n):
            car = c["cars"][i % len(c["cars"])]
            s = sk[car][(i // len(c["cars"])) % len(sk[car])]
            L += ["[CAR_%d]" % k, "MODEL=%s" % car, "SKIN=%s" % s, "SPECTATOR_MODE=0", "DRIVERNAME=", "TEAM=", "GUID=", "BALLAST=0",
                  "RESTRICTOR=0", ""]
            k += 1
        return "\r\n".join(L)

    def cm_preset(self, c, n):
        """Ecrit la config aussi en preset Content Manager (server/presets/SERVER_NN) : visible dans CM › Serveur."""
        sd = self.server_dir()
        if not sd:
            return None
        pd = os.path.join(sd, "presets")
        os.makedirs(pd, exist_ok=True)
        folder = c.get("_cm") if isinstance(c.get("_cm"), str) and re.match(r"^SERVER_\d\d$", c.get("_cm") or "") else None
        if not folder:
            used = set(os.listdir(pd))
            folder = next(("SERVER_%02d" % i for i in range(1, 100) if "SERVER_%02d" % i not in used), "SERVER_99")
            self.st["cm"] = folder
        d = os.path.join(pd, folder)
        os.makedirs(d, exist_ok=True)
        txt, _ = self._cfg_text(c, n)
        open(os.path.join(d, "server_cfg.ini"), "w", encoding="utf-8").write(txt)
        open(os.path.join(d, "entry_list.ini"), "w", encoding="utf-8").write(self._entries(c, n))
        self.st["cm"] = folder
        self._save()
        return d

    # -------------------------------------------------------------- lancement
    def running(self):
        return bool(self.proc and self.proc.poll() is None)

    def start(self):
        with self.lock:
            if self.running():
                return {"ok": True, "already": True}
            sd = self.server_dir()
            if not sd:
                return {"ok": False, "error": "acServer.exe introuvable (dossier « server » d'Assetto Corsa). Dans Steam : Bibliothèque › Outils › "
                                              "« Assetto Corsa Dedicated Server », ou il est déjà dans assettocorsa\\server."}
            c = self.cfg
            if not c["cars"]:
                return {"ok": False, "error": "Choisis au moins une voiture"}
            tr = next((t for t in self.tracks() if t["id"] == c["track"] and t["layout"] == c["layout"]), None)
            if not tr:
                return {"ok": False, "error": "Circuit introuvable : %s %s" % (c["track"], c["layout"])}
            pits = tr["pits"] or 16
            n = max(1, min(pits, c["slots"] or pits, 40))
            self.log = ["%s  RSIM : lancement (%s, %d places)" % (time.strftime("%H:%M:%S"), tr["name"], n)]
            c["_cm"] = self.st.get("cm")
            try:
                d = self.cm_preset(c, n)                    # meme config visible dans Content Manager › Serveur
                self.log.append("%s  RSIM : preset Content Manager « %s » (%s)" % (time.strftime("%H:%M:%S"), c["name"], os.path.basename(d)))
            except Exception as e:
                d = None
                self.log.append("! preset Content Manager impossible : %s" % e)
            if not d:
                d = self.dir
                os.makedirs(d, exist_ok=True)
                txt, _ = self._cfg_text(c, n)
                open(os.path.join(d, "server_cfg.ini"), "w", encoding="utf-8").write(txt)
                open(os.path.join(d, "entry_list.ini"), "w", encoding="utf-8").write(self._entries(c, n))
            fc, fe = os.path.join(d, "server_cfg.ini"), os.path.join(d, "entry_list.ini")
            try:
                k = self._sync_content(sd, c)
                self.log.append("%s  RSIM : %d fichiers de contrôle copiés" % (time.strftime("%H:%M:%S"), k))
            except Exception as e:
                self.log.append("! copie du contenu : %s" % e)
            try:
                self.proc = subprocess.Popen([os.path.join(sd, "acServer.exe"), "-c", fc, "-e", fe], cwd=sd, stdout=subprocess.PIPE,
                                             stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except Exception as e:
                return {"ok": False, "error": "Lancement impossible : %s" % e}
            self.started = time.time()
            threading.Thread(target=self._read, args=(self.proc,), daemon=True).start()
            return {"ok": True, "slots": n}

    def _read(self, p):
        for line in p.stdout:
            line = line.rstrip()
            if line:
                self.log.append(line)
                if len(self.log) > 400:
                    del self.log[:100]
        self.log.append("%s  RSIM : serveur arrêté (code %s)" % (time.strftime("%H:%M:%S"), p.poll()))

    def stop(self):
        with self.lock:
            p, self.proc = self.proc, None
            if p and p.poll() is None:
                try:
                    p.terminate()
                    p.wait(5)
                except Exception:
                    try:
                        p.kill()
                    except Exception:
                        pass
            return {"ok": True}

    def firewall(self):
        """Regles entrantes pour acServer.exe (+ ports), demandees une fois avec la fenetre admin de Windows."""
        sd = self.server_dir()
        if not sd:
            return {"ok": False, "error": "acServer.exe introuvable"}
        c = self.cfg
        exe = os.path.join(sd, "acServer.exe")
        cmds = ('netsh advfirewall firewall delete rule name="RSIM AC Server" & '
                'netsh advfirewall firewall add rule name="RSIM AC Server" dir=in action=allow program="%s" enable=yes profile=any & '
                'netsh advfirewall firewall add rule name="RSIM AC Server" dir=in action=allow protocol=TCP localport=%d,%d profile=any & '
                'netsh advfirewall firewall add rule name="RSIM AC Server" dir=in action=allow protocol=UDP localport=%d profile=any'
                % (exe, c["tcp"], c["http"], c["udp"]))
        try:
            import ctypes
            r = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", '/c %s' % cmds, None, 0)
            ok = r > 32
        except Exception as e:
            return {"ok": False, "error": str(e)}
        if ok:
            self.st["fw"] = {"at": int(time.time()), "ports": [c["tcp"], c["udp"], c["http"]]}
            self._save()
        return {"ok": ok, "error": None if ok else "Autorisation refusée (fenêtre administrateur)"}

    def info(self):
        """Etat en direct (API HTTP d'acServer) : joueurs connectes."""
        if not self.running():
            return None
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/INFO" % self.cfg["http"], timeout=1.5) as r:
                j = json.loads(r.read().decode("utf-8", "replace"))
            return {"clients": j.get("clients"), "max": j.get("maxclients"), "session": j.get("session"), "track": j.get("track")}
        except Exception:
            return None

    def join(self, ip):
        c = self.cfg
        if not ip:
            return None
        q = "ip=%s&httpPort=%d" % (ip, c["http"]) + ("&password=%s" % c["password"] if c["password"] else "")
        return {"cm": "acmanager://race/online/join?" + q, "web": "https://acstuff.club/s/q:race/online/join?" + q,
                "addr": "%s:%d" % (ip, c["http"])}

    def out(self):
        ips = radmin_ips()
        ip = ips["radmin"] or ips["lan"]
        players = []
        for l in self.log[-200:]:
            m = re.search(r"(?:DRIVER ACCEPTED|Driver accepted) (?:for car \d+ )?(.*)", l)
            if m:
                players.append(m.group(1).strip())
        return {"cfg": self.cfg, "saved": sorted(self.saved), "presets": {k: v["name"] for k, v in PRESETS.items()},
                "weathers": WEATHERS, "server": bool(self.server_dir()), "running": self.running(), "since": self.started if self.running() else 0,
                "ips": ips, "ip": ip, "join": self.join(ip), "log": self.log[-60:], "info": self.info(), "fw": self.st.get("fw"),
                "players": players[-20:], "cm": self.st.get("cm")}


KUNOS_TRACKS = {"magione", "monza", "mugello", "imola", "spa", "silverstone", "vallelunga", "nurburgring", "barcelona", "drift",
                "trento-bondone", "zandvoort", "brands_hatch", "red_bull_ring", "laguna_seca", "nordschleife", "highlands", "black_cat_county",
                "monza66", "silverstone-international", "zandvoort-2020"}
