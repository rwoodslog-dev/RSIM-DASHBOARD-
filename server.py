"""RSIM Dash - serveur. Lance :  python server.py   (ou  python server.py --demo)

Telephone : http://<IP du PC>:8890        Page admin (sur le PC) : http://localhost:8890/admin   (8888 = SimHub)
"""
import argparse
import glob
import base64
import json
import math
import os
import shutil
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


# ---- d300 : sons des boutons joues sur le PC (le telephone demande, le PC joue ; Windows : winsound, aucun fichier fourni) ----
BTN_EV = {
  "toggle": [(0, .0008, 2000, 9000, 1), (.0035, .0006, 3000, 10000, .6)],
  "push": [(0, .0015, 600, 4000, 1), (.004, .0008, 1500, 6000, .35)], "push_up": [(0, .0008, 1500, 7000, .45)],
  "pushsq": [(0, .001, 1000, 5000, .8)], "pushsq_up": [(0, .0007, 1800, 7000, .35)],
  "rocker": [(0, .001, 900, 6000, .9), (.009, .0008, 1800, 8000, .7)],
  "cover": [(0, .003, 400, 3000, .8), (.06, .0008, 2000, 9000, 1), (.0635, .0006, 3000, 10000, .5)],
  "key": [(0, .0005, 3000, 10000, .5), (.05, .0005, 3000, 10000, .5), (.1, .0005, 3000, 10000, .5), (.16, .0015, 800, 5000, 1)],
  "knob": [(0, .0004, 3500, 11000, .5)], "pad": [(0, .0005, 2500, 9000, .3)]}
BTN_EV["func"] = BTN_EV["pushsq"]; BTN_EV["func_up"] = BTN_EV["pushsq_up"]
def _i32(x): x &= 0xffffffff; return x - (1 << 32) if x & 0x80000000 else x
def _imul(a, b): return _i32((a & 0xffffffff) * (b & 0xffffffff))
def btn_synth(kind, up, soft, sr):
    ev = BTN_EV.get(kind + ("_up" if up else "")) or (None if up else BTN_EV["push"])
    if not ev: return None
    end = max(e[0] + e[1] * 10 for e in ev) + 0.01; out = [0.0] * math.ceil(end * sr)
    st = [12345]
    def rnd():
        st[0] = _i32(st[0] + 0x6D2B79F5); s = st[0]
        t = _imul(s ^ ((s & 0xffffffff) >> 15), 1 | s)
        t = _i32(_i32(t + _imul(t ^ ((t & 0xffffffff) >> 7), 61 | t)) ^ t)
        return ((t ^ ((t & 0xffffffff) >> 14)) & 0xffffffff) / 4294967296
    def bq(typ, f):
        w = 2 * math.pi * min(f, sr * 0.45) / sr; al = math.sin(w) / (2 * 0.7071); c = math.cos(w); a0 = 1 + al
        b = [(1 + c) / 2, -(1 + c), (1 + c) / 2] if typ == "hp" else [(1 - c) / 2, 1 - c, (1 - c) / 2]
        return [b[0] / a0, b[1] / a0, b[2] / a0, -2 * c / a0, (1 - al) / a0, 0.0, 0.0, 0.0, 0.0]
    def run(f, x):
        y = f[0] * x + f[1] * f[5] + f[2] * f[6] - f[3] * f[7] - f[4] * f[8]; f[6] = f[5]; f[5] = x; f[8] = f[7]; f[7] = y; return y
    for t0, tau, hp, lp0, g0 in ev:
        lp = lp0 * 0.6 if soft else lp0; g = g0 * (0.45 if soft else 1); h = bq("hp", hp); l = bq("lp", lp); n0 = math.floor(t0 * sr + 0.5); n = math.floor(tau * 10 * sr + 0.5)
        for i in range(n):
            x = (rnd() * 2 - 1) * math.exp(-i / (tau * sr)); y = run(l, run(h, x))
            if n0 + i < len(out): out[n0 + i] += y * g
    return out


def _btn_wav(kind, vol, up=False, soft=False):
    """meme son que le telephone (btnSynth de live.html, meme calcul, meme hasard) -> fichier WAV mis en cache"""
    import struct, tempfile, wave
    sr = 44100
    path = os.path.join(tempfile.gettempdir(), "rsc_btn3_%s_%s_%s_%d.wav" % (kind, "u" if up else "d", "s" if soft else "r", int(round(vol * 100))))
    if os.path.isfile(path):
        return path
    buf = btn_synth(kind, up, soft, sr)
    if not buf:
        return None
    k = max(0.05, min(1.0, vol))
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v * k)) * 32000)) for v in buf))
    return path


def play_btn_sound(kind, vol, up=False, soft=False):
    try:
        import winsound
    except ImportError:
        return False
    def go():
        try:
            p = _btn_wav(kind, vol, up, soft)
            if p:
                winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()
    return True
from urllib.parse import urlparse, parse_qs, unquote, quote as _q
import re
import subprocess

import inputs
import telemetry
import recorder
import stageroutes
import capture
import ingenieur
import macros
import shimport
import devices
import optimize
import acsuite
import actrack
import rearcam
import pcradio
import geonet
import training
import overlays
import course
import analysis
try:                    # modules de l'ancienne appli complete : absents de RSIM Dash (mode leger), ils ne sont plus charges
    import coaching
    import acserver
    import radio
    import moza
    import rigs
    import pithouse
except ImportError:
    coaching = acserver = radio = moza = rigs = pithouse = None

BASE = os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys, "frozen", False) else __file__))
_GEONET = None


def _geonet():
    global _GEONET
    if _GEONET is None:
        _GEONET = geonet.GeoNet(BASE)
    return _GEONET
WEB = os.path.join(BASE, "web")
SIMHUB = os.path.join(BASE, "simhub")      # dashboards SimHub importes
CARS = os.path.join(BASE, "cars.json")
ASSIGN = os.path.join(BASE, "assignments.json")
SEEN = os.path.join(BASE, "seen_cars.json")
CTR_FILE = os.path.join(BASE, "compteurs.json")
FFBP_FILE = os.path.join(BASE, "ffb_presets.json")   # presets FFB nommes (page Reglage FFB)
SUB_FILE = os.path.join(BASE, "radio_overlay.json")   # overlay radio de l'ingenieur (sous-titres + donnees)
FFBS_FILE = os.path.join(BASE, "ffb_state.json")     # reglage FFB en cours + overlay FFB (partage PC / telephone / overlay)
LIVE_PATH = os.path.join(BASE, "live_pages.json")
LIVE_PER_GAME = False      # RSC Dashboard : une seule suite de pages (communes) + pages par appareil si on veut ; plus de pages par jeu
DASH_DIR = os.path.join(BASE, "dashboards")
BB_DIR = os.path.join(BASE, "buttonboxes")      # button box fournies (modeles d'origine)
ACC_STORE = os.path.join(BASE, "acc_session.json")   # d289 : session du compte RSC de ce PC (reste sur le PC)
CATS_PATH = os.path.join(BASE, "dash_categories.json")   # d305 : categories perso des dashs (#Mes favoris…), gardees aux mises a jour
FEUX_PATH = os.path.join(BASE, "feux.json")      # d284 : phares / feux arriere places a la main (editeur des feux), garde aux mises a jour
BINDS = os.path.join(BASE, "bindings.json")
HIDDEN_DASH = os.path.join(BASE, "dashs_retires.json")   # dashs de base retires (panneau « Trier les dashs de base »)


def do_input(data):
    """telecommande : souris / clavier / texte (HTTP ou WebSocket)"""
    t = data.get("t")
    if t == "move":
        inputs.mouse_move(data.get("dx", 0), data.get("dy", 0))
    elif t == "btn":
        inputs.mouse_button(data.get("b", "left"), bool(data.get("down")))
    elif t == "click":
        inputs.mouse_click(data.get("b", "left"), bool(data.get("double")))
    elif t == "wheel":
        inputs.mouse_wheel(data.get("d", 0), bool(data.get("h")))
    elif t == "bs":
        for _ in range(min(200, int(data.get("n", 1)))):
            inputs.key_state("BACKSPACE", False); inputs.key_state("BACKSPACE", True)
    elif t == "text":
        inputs.type_text(str(data.get("s", ""))[:2000])


def ws_serve(h, st):
    """WebSocket minimal (stdlib) : la telecommande garde UNE connexion ouverte -> souris/clavier sans latence"""
    import base64, hashlib, struct
    key = h.headers.get("Sec-WebSocket-Key", "")
    acc = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
    h.send_response(101)
    h.send_header("Upgrade", "websocket")
    h.send_header("Connection", "Upgrade")
    h.send_header("Sec-WebSocket-Accept", acc)
    h.end_headers()
    h.wfile.flush()
    h.close_connection = True
    try:
        h.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        h.connection.settimeout(None)
    except Exception:
        pass
    r, w = h.rfile, h.wfile

    def rd(n):
        b = r.read(n)
        if not b or len(b) < n:
            raise EOFError
        return b
    buf = b""
    while True:
        try:
            b0, b1 = rd(2)
        except Exception:
            return
        op, ln = b0 & 0x0F, b1 & 0x7F
        if ln == 126:
            ln = struct.unpack(">H", rd(2))[0]
        elif ln == 127:
            ln = struct.unpack(">Q", rd(8))[0]
        if ln > 1 << 20:
            return
        mask = rd(4) if b1 & 0x80 else b"\0\0\0\0"
        pl = bytes(x ^ mask[k % 4] for k, x in enumerate(rd(ln)))
        if op == 8:
            try:
                w.write(b"\x88\x00"); w.flush()
            except Exception:
                pass
            return
        if op == 9:
            try:
                w.write(bytes([0x8A, len(pl)]) + pl); w.flush()
            except Exception:
                return
            continue
        if op in (0, 1):
            buf += pl
            if not b0 & 0x80:
                continue
            msg, buf = buf, b""
            try:
                d = json.loads(msg.decode("utf-8"))
                if "a" in d:
                    st.action(d["a"])
                else:
                    do_input(d)
            except Exception:
                pass


def import_logos(data, name=""):
    """d269 : ajoute un pack de logos dans web/img/logos (fusionne index.json, n'ecrase rien d'existant)."""
    import io, zipfile
    dst = os.path.join(WEB, "img", "logos")
    os.makedirs(dst, exist_ok=True)
    ip = os.path.join(dst, "index.json")
    try:
        idx = json.load(open(ip, encoding="utf-8"))
    except Exception:
        idx = {}
    for k in ("cars", "sponsors", "stickers", "mine"):
        idx.setdefault(k, [])
    have = {e.get("file") for k in idx if isinstance(idx[k], list) for e in idx[k]}
    img_ext = (".png", ".svg", ".webp", ".jpg", ".jpeg")
    added = 0

    def put(rel, raw):
        rel = rel.replace("\\", "/").lstrip("/")
        if ".." in rel.split("/"):
            return
        fp = os.path.join(dst, *rel.split("/"))
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        if not os.path.exists(fp):
            with open(fp, "wb") as fh:
                fh.write(raw)

    def loose(base, raw):
        nonlocal added
        f = "mine/" + base
        put(f, raw)
        if f not in have:
            idx["mine"].append({"file": f, "name": os.path.splitext(base)[0].replace("_", " ")})
            have.add(f)
            added += 1

    try:
        if data[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(data))
            names = [x for x in z.namelist() if not x.endswith("/")]
            ix = next((x for x in names if x.lower().endswith("index.json")), None)
            if ix:
                pre = ix[: -len("index.json")]
                src = json.loads(z.read(ix).decode("utf-8-sig"))
                for k in ("cars", "sponsors", "stickers", "mine"):
                    for e in src.get(k, []) or []:
                        f = e.get("file")
                        if not f:
                            continue
                        for ff in [f] + [f.replace(".svg", v + ".svg") for v in e.get("variants", []) or []]:
                            if pre + ff in names:
                                put(ff, z.read(pre + ff))
                        if f not in have:
                            idx[k].append(e)
                            have.add(f)
                            added += 1
            else:
                for x in names:
                    if x.lower().endswith(img_ext):
                        loose(os.path.basename(x), z.read(x))
        elif name.lower().endswith(img_ext):
            loose(os.path.basename(name), data)
        else:
            return {"ok": False, "error": "Glisse un fichier .zip de logos ou une image (png, svg, webp, jpg)."}
    except Exception as e:
        return {"ok": False, "error": str(e)}
    with open(ip, "w", encoding="utf-8") as fh:
        json.dump(idx, fh, ensure_ascii=False)
    return {"ok": True, "added": added, "total": sum(len(v) for v in idx.values() if isinstance(v, list))}


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


class State:
    def __init__(self, demo=False):
        self.lock = threading.Lock()
        self.cars = load_json(CARS, {"profiles": [], "defaults": {}})
        self.assign = load_json(ASSIGN, {})          # "jeu|voiture" -> profil
        self.seen = load_json(SEEN, {})              # "jeu|voiture" -> {game, car, cls, last}
        try:
            r3e_migrate(self)                        # anciens "model_1234" RaceRoom -> vrais noms
        except Exception as e:
            print("  ! RaceRoom : noms des voitures :", e)
        self.frame = {"connected": False}
        self.demo = telemetry.Demo() if demo else None
        self.fuel_lap = {"lap": None, "fuel": None, "avg": 0.0}
        self.ui = {"page": 0, "override": None, "lastProfile": None, "lastAuto": None}
        self.binds = load_json(BINDS, [])            # [{dev, btn, action, devName}]
        self.dash_rev = 0
        self.joy = None
        self.phone_url = ""
        os.makedirs(DASH_DIR, exist_ok=True)
        self.dashes = {}
        self.load_dashes()
        self.ring = recorder.Ring(300)                                   # 5 min de telemetrie pour les videos
        self.ctr = load_json(CTR_FILE, {}) or {}            # compteurs ABS / TC / essuie-glace tenus par RSIM
        self.ctr_at = {}
        self.laps = recorder.LapRecorder(os.path.join(BASE, "telemetry"))
        self.runs = recorder.RunRecorder(os.path.join(BASE, "telemetry"))  # speciales completes (montage sur les replays)
        try:                                          # chrono / delta en speciale (meilleur passage garde par speciale)
            import rallydelta
            self.sdelta = rallydelta.StageDelta(BASE)
        except Exception as e:
            print("  ! Delta speciale :", e)
            self.sdelta = None
        self.fps = optimize.FpsMon(BASE)              # fps du jeu (videos enregistrees aux fps du jeu)
        self.devs = devices.Devices(os.path.join(BASE, "devices.json"))
        self.last_game = ""
        self.tracks = analysis.TrackMaps(os.path.join(BASE, "telemetry", "circuits"))
        self.routes = stageroutes.StageRoutes(os.path.join(BASE, "telemetry", "acr_routes"))   # vrais traces des speciales AC Rally
        self.pn = analysis.Pacenotes(os.path.join(BASE, "telemetry"))   # Mode Rally : notes de copilote par speciale
        self.voice = analysis.Voice(BASE)                # ta voix de copilote (presets enregistres au micro)
        self.pn.voice = self.voice
        self.ov = dict(OV_DEFAULT, **(load_json(OV_FILE, {}) or {}))   # overlay des notes au-dessus du jeu (RSIM.exe)
        self.subs = dict(SUB_DEFAULT, **(load_json(SUB_FILE, {}) or {}))      # overlay radio ingenieur
        self.ffbs = dict(FFBS_DEFAULT, **(load_json(FFBS_FILE, {}) or {}))   # page FFB + overlay FFB en jeu
        self.ffbs["v"] = 0
        self.cap = None
        self.hk = None
        # dash en direct : page 1 = dash principal ("auto" = selon jeu + voiture, sinon dash choisi et bloque) + pages ajoutees
        self.live = load_json(LIVE_PATH, None) or {"main": "auto", "pages": []}
        try:                                            # d289 : fin des pages communes -> chaque ecran recoit sa propre liste par jeu (une fois)
            com = {"*": [self.live.get("main") or "auto"] + list(self.live.get("pages", []))}
            for g, e in (self.live.get("games") or {}).items():
                if isinstance(e, dict) and g and "/" not in g:
                    com[g] = [e.get("main") or "auto"] + list(e.get("pages", []))
            self.devs.migrate(com)
        except Exception as e:
            print("  ! migration des pages :", e, flush=True)

    # ---- dashboards personnalises (dossier dashboards/)
    def load_dashes(self):
        self.dashes, self.builtin = {}, set()
        # d'abord les modeles fournis, puis tes versions modifiees (meme id = remplace)
        for folder in (BB_DIR, DASH_DIR):
            if not os.path.isdir(folder):
                continue
            for fn in sorted(os.listdir(folder)):
                if fn.endswith(".json"):
                    dsh = load_json(os.path.join(folder, fn), None)
                    if dsh and dsh.get("id") and not (folder == BB_DIR and dsh["id"] in OLD_BB):
                        if folder == BB_DIR:
                            self.builtin.add(dsh["id"])
                        self.dashes[dsh["id"]] = dsh

    def save_dash(self, dsh):
        for k in ("_builtin", "_modified"):                      # d283 : infos d'affichage de l'editeur, pas enregistrees
            dsh.pop(k, None)
        dsh["id"] = re.sub(r"[^a-zA-Z0-9_-]", "_", dsh.get("id") or "dash_%d" % int(time.time()))
        save_json(os.path.join(DASH_DIR, dsh["id"] + ".json"), dsh)
        self.dashes[dsh["id"]] = dsh
        self.dash_rev += 1
        return dsh["id"]

    def delete_dash(self, did):
        path = os.path.join(DASH_DIR, re.sub(r"[^a-zA-Z0-9_-]", "_", did) + ".json")
        if os.path.isfile(path):
            os.remove(path)
        self.load_dashes()          # un modele fourni reapparait (= reinitialiser)
        self.dash_rev += 1

    # ---- modules MODE RALLY / MODE GT3 : chaque dash / box / jeu est range dans un module ("both" = les deux)
    def all_profiles(self):
        hid = self.hidden_dash()
        return [dict(p, mode=mode_of(p)) for p in self._profiles() if p.get("id") not in hid]

    def hidden_dash(self):
        if not hasattr(self, "_hidden"):
            self._hidden = set(load_json(HIDDEN_DASH, []) or [])
        return self._hidden

    def base_profiles(self):
        """Dashs fournis avec l'appli (pas les tiens, pas les imports SimHub), retires compris."""
        hid = self.hidden_dash()
        out = [dict(p, mode=mode_of(p), hidden=p.get("id") in hid) for p in self.cars.get("profiles", [])]
        out += [dict(p, mode=mode_of(p), hidden=p.get("id") in hid) for p in self._profiles() if p.get("family") == "custom" and p.get("builtin")]
        return out

    def _profiles(self):
        try:                                          # dashs SimHub en premier : leurs voitures associees passent avant
            mt = os.path.getmtime(SIMHUB) if os.path.isdir(SIMHUB) else 0
            c = getattr(self, "_shc", None)
            if c and c[0] == mt and c[1] == self.dash_rev and time.time() - c[2] < 30:
                sh = c[3]
            else:
                sh = shimport.profiles(SIMHUB)
                self._shc = (mt, self.dash_rev, time.time(), sh)
        except Exception as e:
            print("  ! Dashs SimHub :", e)
            sh = []
        prof = sh + list(self.cars.get("profiles", []))
        for dsh in self.dashes.values():
            prof.append({"id": "custom:" + dsh["id"], "name": ("🎛 " if dsh.get("category") == "Button box" else "▤ " if dsh.get("type") == "multi" else "★ ") + dsh.get("name", dsh["id"]),
                         "family": "custom", "cat": dsh.get("category", "Mes dashboards perso"),
                         "aspect": "16:9" if dsh.get("w") == 1600 else None, "games": [], "match": dsh.get("match", []),
                         "builtin": dsh["id"] in getattr(self, "builtin", ()), "mode": dsh.get("mode"),
                         "modified": dsh["id"] in getattr(self, "builtin", ()) and os.path.isfile(os.path.join(DASH_DIR, dsh["id"] + ".json"))})
        return prof

    # ---- dash en direct (pages)
    def name_of(self, ref):
        if ref == "auto":
            return "Dash auto"
        AP = {"auto:delta": "Delta", "auto:board": "Classement", "auto:stats": "Voiture", "auto:map": "Circuit", "auto:radar": "Radar"}
        if ref in AP:                                                  # pages aux couleurs du dash auto
            return AP[ref]
        if ref in ("carplay", "camgt3"):                               # ecrans plein ecran : dashs comme les autres
            return {"carplay": "Écran Auto (CarPlay)", "camgt3": "Caméra arrière GT3"}[ref]
        p = next((x for x in self.all_profiles() if x["id"] == ref), None)
        return re.sub(r"^[★🎛▤] ", "", p["name"]) if p else ref

    def expand(self, ref):
        """Un ecran multi-pages ajoute toutes ses pages."""
        if ref and ref[7:] in OLD_BB:
            ref = "custom:" + OLD_BB[ref[7:]]
        if ref and ref.startswith("custom:"):
            dsh = self.dashes.get(ref[7:])
            if dsh and dsh.get("type") == "multi":
                return [{"ref": pg.get("ref") or "auto", "name": pg.get("name") or self.name_of(pg.get("ref") or "auto")} for pg in dsh.get("pages", [])]
        return [{"ref": ref, "name": self.name_of(ref)}]

    def live_dash(self):
        pages = []
        for ref in [self.live.get("main") or "auto"] + list(self.live.get("pages", [])):
            pages += self.expand(ref)
        return {"id": "__live", "name": "Dash en direct", "type": "multi", "w": 1600, "h": 900, "pages": pages,
                "main": self.live.get("main") or "auto", "extra": list(self.live.get("pages", [])), "game": self.live.get("cur") or ""}

    def use_game(self, game):
        """Pages par jeu (facon SIM Dashboard) : chaque jeu garde sa suite de pages (page auto et/ou dashs au choix)."""
        game = (game or "").strip()
        if not game or game == self.live.get("cur"):
            return False
        if not LIVE_PER_GAME:                                 # RSC : plus de pages par jeu -> les memes pages pour tous les jeux
            self.live["cur"] = game
            save_json(LIVE_PATH, self.live)
            return False
        G = self.live.setdefault("games", {})
        cur = self.live.get("cur")
        if cur:
            G[cur] = {"main": self.live.get("main") or "auto", "pages": list(self.live.get("pages", []))}
        elif not G:                                           # 1er jeu : il reprend les pages deja reglees
            G[game] = {"main": self.live.get("main") or "auto", "pages": list(self.live.get("pages", []))}
        g = G.get(game) or {"main": "auto", "pages": []}       # nouveau jeu = une page auto
        self.live.update(cur=game, main=g.get("main") or "auto", pages=list(g.get("pages", [])))
        G[game] = {"main": self.live["main"], "pages": list(self.live["pages"])}
        save_json(LIVE_PATH, self.live)
        self.ui["page"] = 0
        self.dash_rev += 1
        return True

    def live_games(self):
        G = dict(self.live.get("games", {}))
        if self.live.get("cur"):
            G[self.live["cur"]] = {"main": self.live.get("main") or "auto", "pages": list(self.live.get("pages", []))}
        known = [k for k, _ in LIVE_GAMES] + list(G) + [v["game"] for v in sorted(self.seen.values(), key=lambda x: -x["last"]) if v.get("game")]
        lab = dict(LIVE_GAMES)
        out = []
        for g in known:
            if g in [o["game"] for o in out] or "/" in g:
                continue
            e = G.get(g) or {"main": "auto", "pages": []}
            refs = [e.get("main") or "auto"] + list(e.get("pages", []))
            out.append({"game": g, "label": lab.get(g, g), "pages": [{"ref": r, "name": "Page auto" if r == "auto" else self.name_of(r)} for r in refs]})
        return {"cur": self.live.get("cur") or "", "connected": bool(self.frame.get("connected")), "games": out}

    def live_del(self, idx=None):
        """Supprime la page affichee (ou la page idx) du jeu en cours ; il reste toujours au moins une page."""
        refs = [self.live.get("main") or "auto"] + list(self.live.get("pages", []))
        if len(refs) < 2:
            return False
        if idx is None:
            n, idx = 0, len(refs) - 1
            for i, r in enumerate(refs):
                n += len(self.expand(r))
                if self.ui["page"] < n:
                    idx = i
                    break
        idx = max(0, min(int(idx), len(refs) - 1))
        refs.pop(idx)
        self.live["main"] = refs[0]
        self.set_live(pages=refs[1:])
        self.ui["page"] = max(0, min(self.ui["page"], len(self.live_dash()["pages"]) - 1))
        return True

    def set_live(self, main=None, pages=None):
        if main is not None:
            self.live["main"] = main or "auto"
        if pages is not None:
            self.live["pages"] = [p for p in pages if p and p != "custom:__live"][:20]
        if self.live.get("cur") and LIVE_PER_GAME:
            self.live.setdefault("games", {})[self.live["cur"]] = {"main": self.live.get("main") or "auto", "pages": list(self.live.get("pages", []))}
        save_json(LIVE_PATH, self.live)
        self.ui["page"] = min(self.ui["page"], len(self.live_dash()["pages"]) - 1)
        self.dash_rev += 1

    def pages_of(self, profile):
        if profile == "custom:__live":
            return max(1, len(self.live_dash()["pages"]))
        if profile and profile.startswith("custom:"):
            dsh = self.dashes.get(profile[7:])
            return max(1, len(dsh.get("pages", []))) if dsh else 1
        return 1

    # ---- actions (boutons du volant / boutons du telephone)
    def action(self, act):
        act = (act or "").strip()
        cur = "custom:__live"
        ids = [x["id"] for x in self.all_profiles()]
        if act.startswith(("devpage_next:", "devpage_prev:")):   # bouton du volant -> page d'UN appareil (telephone / tablette)
            code, up = act.split(":", 1)[1], act.startswith("devpage_next")
            dv = self.devs.get(code)
            if dv and dv.get("mode") != "pages" and dv.get("sync", code == "1"):
                act = "page_next" if up else "page_prev"          # appareil qui suit les pages communes
            elif dv:
                p0 = self.devs.pages.get(code, [0, 0])[0]
                self.devs.pages[code] = [p0 + (1 if up else -1), time.time()]
                return
        if act.startswith("carplay_dev:"):                     # appareil qui affiche le CarPlay (le seul que le bouton fait basculer)
            code = re.sub(r"\W", "", act.split(":", 1)[1])
            with self.devs.lock:
                self.devs.d["carplayDev"] = code
                try:
                    self.devs.save()
                except Exception:
                    pass
            return
        if act in ("carplay_toggle", "carplay_on", "carplay_off"):   # bouton : dash <-> ecran Auto (CarPlay) sur l'appareil choisi
            self.ui["carplay"] = (not self.ui.get("carplay")) if act == "carplay_toggle" else act == "carplay_on"
            self.ui["cpSeq"] = int(self.ui.get("cpSeq") or 0) + 1          # chaque appui = un evenement (l'appareil bascule ce qu'il affiche, quel que soit l'etat)
            self.ui["cpMode"] = {"carplay_toggle": "toggle", "carplay_on": "on", "carplay_off": "off"}[act]
            return
        if act.startswith("ltshow:"):                          # chrono boitier : afficher ABS / TC / FFB / FPS (voix, bouton)
            self.ui["ltShow"] = {"k": act[7:][:10], "t": time.time()}
            return
        if act == "page_next":
            self.ui["page"] = (self.ui["page"] + 1) % self.pages_of(cur)
        elif act == "page_prev":
            self.ui["page"] = (self.ui["page"] - 1) % self.pages_of(cur)
        elif act in ("dash_next", "dash_prev") and ids:      # change le dash principal (et le bloque)
            m = self.live.get("main")
            if m == "auto":
                m = self.ui.get("lastAuto")
            i = ids.index(m) if m in ids else 0
            self.set_live(main=ids[(i + (1 if act == "dash_next" else -1)) % len(ids)])
            self.ui["page"] = 0
        elif act in ("overlay", "overlay_lock"):              # notes par-dessus le jeu : afficher / verrouiller
            k = "on" if act == "overlay" else "locked"
            overlay_set(self, {k: not self.ov.get(k)})
        elif act in ("ffbpct_plus", "ffbpct_minus"):          # bouton de box FFB +/- lie dans le jeu : RSIM suit le % affiche (aucune touche envoyee)
            m = getattr(self, "macros", None)
            if not m or not m.track_ffb(1 if act == "ffbpct_plus" else -1):
                print("  ! FFB % non suivi : dis « calibrage volant » + la valeur actuelle")
                return False
        elif act.startswith("ffb_"):                          # overlay FFB en jeu : afficher, choisir la sensation, +/-
            ffb_action(self, act)
        elif act == "pn_learn":                               # apprentissage des pacenotes (ecoute du copilote du jeu)
            if self.pn.learn:
                self.pn.learn_stop()
            else:
                self.pn.learn = True
        elif act in ("cap_photo", "cap_video", "cap_replay"):       # capture : bouton du volant -> photo / video / replay
            fn = getattr(self, "capture_act", None)
            if fn:
                threading.Thread(target=fn, args=({"cap_photo": "photo", "cap_video": "rec_toggle", "cap_replay": "clip"}[act],), daemon=True).start()
        elif act == "dash_auto":
            self.set_live(main="auto")
            self.ui["page"] = 0
        elif act.startswith("dash:"):                         # dash choisi = page 1 bloquee
            self.set_live(main=act[5:])
            self.ui["page"] = 0
        elif act.startswith("live_add:"):                     # ajoute une page a la suite (et l'affiche)
            self.set_live(pages=self.live.get("pages", []) + [act[9:]])
            self.ui["page"] = len(self.live_dash()["pages"]) - 1
        elif act.startswith("live_rep:"):                     # live_rep:<page>=><nouvelle page> (page auto remplacee par sa copie modifiable)
            old, _, new = act[9:].partition("=>")
            refs = [self.live.get("main") or "auto"] + list(self.live.get("pages", []))
            if old in refs and new:
                refs[refs.index(old)] = new
                self.live["main"] = refs[0]
                self.set_live(pages=refs[1:])
        elif act == "live_del":                               # supprime la page affichee (jeu en cours)
            self.live_del()
        elif act.startswith("live_game:"):                    # voir / regler les pages d'un autre jeu (menu ☰)
            if not self.frame.get("connected"):
                self.use_game(act[10:])
            self.ui["page"] = self.pages_of(cur) - 1
        elif act.startswith("ctr:"):                          # compteur tenu par RSIM (ABS, TC, essuie-glace... que le jeu n'envoie pas)
            # ctr:<nom>:<+1|-1>:<min>:<max>[:<depart>]   ou   ctr:<nom>:cycle:<nb positions>   ou   ctr:<nom>:set:<valeur>
            pr = act.split(":")
            try:
                name, op = pr[1], pr[2]
                if op == "toggle":
                    self.ctr[name] = 0 if self.ctr.get(name) else 1
                elif op == "cycle":
                    self.ctr[name] = (int(self.ctr.get(name, 0)) + 1) % max(1, int(pr[3]))
                elif op == "set":
                    self.ctr[name] = float(pr[3]) if "." in pr[3] else int(pr[3])
                else:
                    lo, hi = float(pr[3]), float(pr[4])
                    start = float(pr[5]) if len(pr) > 5 else lo
                    v = float(self.ctr.get(name, start)) + float(op)
                    if len(pr) > 6 and pr[6] == "wrap":           # d311 : boucle (ACR : 1, 2, 3, 1)
                        v = lo if v > hi else hi if v < lo else v
                    v = max(lo, min(hi, v))
                    self.ctr[name] = int(v) if v == int(v) else round(v, 2)
                self.ctr_at[name] = time.time()
                save_json(CTR_FILE, self.ctr)
            except (IndexError, ValueError):
                pass
        elif act.startswith("page_set:"):                     # aller a la page N (commande vocale, sans retour)
            self.ui["shownAt"] = time.time()                   # affiche le dash meme sans jeu lance
            self.ui["page"] = max(0, int(act[9:]) - 1) % self.pages_of(cur)
        elif act.startswith("page_ref:"):                     # aller a la page qui montre ce dash (ex : auto:delta), ajoutee si besoin
            ref, pages = act[9:], self.live.get("pages", [])
            self.ui["shownAt"] = time.time()
            if ref not in pages:
                self.set_live(pages=pages + [ref])
                pages = self.live.get("pages", [])
            self.ui["page"] = (pages.index(ref) + 1) % self.pages_of(cur)
        elif act.startswith("page:"):                         # aller a la page N ; re-appui sur le meme bouton = retour page 1
            want = max(0, int(act[5:]) - 1) % self.pages_of(cur)
            self.ui["page"] = 0 if self.ui["page"] == want and want else want
        elif act in ("rec_toggle", "rec_start", "rec_stop", "clip", "buffer_toggle", "snap") and self.cap:
            threading.Thread(target=getattr(self.cap, act), daemon=True).start()   # ne bloque pas le bouton
        elif act.startswith("game_open:") or act.startswith("game_close:"):   # commande vocale « tom ferme raceroom »
            op, key = act.split(":", 1)
            threading.Thread(target=game_voice, args=(op[5:], key), daemon=True).start()
        elif act.startswith("launch:"):
            threading.Thread(target=launch, args=(act[7:],), daemon=True).start()
        elif act.startswith("openpc:"):
            open_on_pc(act[7:])
        elif act.startswith("media:"):
            inputs.media_key(act[6:])
        elif act == "relaunch_admin":                   # le jeu tourne en admin : RSIM doit l'etre aussi pour envoyer les touches
            threading.Thread(target=relaunch_admin, daemon=True).start()
        elif act.startswith("macro:"):                  # macro:tc_plus:2 -> « TC plus deux » (bouton de box, raccourci...)
            mid, _, n = act[6:].partition(":")
            if not getattr(self, "macros", None) or not self.macros.run(mid, int(n) if n.isdigit() else 1, force=True):
                return False
        elif act.startswith("key:"):
            inputs.send_keys(act[4:])
            m = getattr(self, "macros", None)
            if m:                                       # voyant / bouton du dash sur la touche FFB+/FFB- (ou TC/ABS) : le % suivi bouge aussi
                try:
                    m.track_key(act[4:])
                except Exception as e:
                    print("  ! suivi touche :", e)
        elif act.startswith("keydown:"):
            inputs.key_state(act[8:], False)
        elif act.startswith("keyup:"):
            inputs.key_state(act[6:], True)
        elif act.startswith("keyhold:"):                # keyhold:<touche>:<s> -> touche maintenue X secondes (bouton « appui = maintien »)
            k, _, sec = act[8:].rpartition(":")
            try:
                sec = max(0.1, min(10.0, float(sec)))
            except ValueError:
                k, sec = act[8:], 2.0
            inputs.key_state(k, False)
            threading.Timer(sec, lambda: inputs.key_state(k, True)).start()
        else:
            return False
        print("  > action :", act)
        return True

    def devices(self):
        j = getattr(self, "joy", None)
        return list(j.devices) if j else []

    def apply_hotkeys(self):
        if self.hk and self.cap:
            c = self.cap.cfg
            self.hk.set({"rec_toggle": c.get("hotRec"), "clip": c.get("hotClip"), "buffer_toggle": c.get("hotBuf"), "snap": c.get("hotSnap")})

    def on_button(self, dev, btn):
        """Bouton du volant -> action. Le numero de peripherique change d'un demarrage a l'autre (vJoy, G29, Moza...) :
        on retrouve le peripherique par son NOM quand il est unique, sinon par son numero."""
        devs = self.devices()
        name = next((d[1] for d in devs if d[0] == dev), "")
        for b in self.binds:
            if int(b.get("btn", -1)) != btn:
                continue
            bn = b.get("devName") or ""
            same = [d for d in devs if d[1] == bn] if bn else []
            if same:
                ok = name == bn and (len(same) == 1 or int(b.get("dev", -1)) == dev)
            else:
                ok = int(b.get("dev", -1)) == dev
            if ok:
                self.action(b.get("action"))

    # ---- choix du dashboard
    def is_multi(self, pid):
        return bool(pid and pid.startswith("custom:") and (self.dashes.get(pid[7:]) or {}).get("type") == "multi")

    def resolve(self, game, car, cls, no_multi=False, skip_assign=False):
        key = "%s|%s" % (game, car)
        if not skip_assign and key in self.assign and not (no_multi and self.is_multi(self.assign[key])):
            return self.assign[key], "manuel"
        hay = (car + " " + cls).lower()
        for p in self.all_profiles():
            if no_multi and self.is_multi(p["id"]):
                continue
            games = p.get("games") or []
            if games and not any(g.lower() in game.lower() for g in games):
                continue
            if any(m.lower() in hay for m in p.get("match", [])):
                return p["id"], "auto"
        ok = {p["id"] for p in self.all_profiles()}
        def dispo(v, rally):                                   # dash par defaut retire (« Trier les dashs de base ») -> un dash garde
            if v in ok:
                return v
            for alt in (["d169_rally", "rally_generic"] if rally else []) + ["gt3_generic", "universal", "d169_minimal"]:
                if alt in ok:
                    return alt
            return next(iter(sorted(ok)), v)
        for k, v in self.cars.get("defaults", {}).items():
            if k != "*" and k.lower() in game.lower():
                return dispo(v, "rally" in k.lower()), "défaut jeu"
        return dispo(self.cars.get("defaults", {}).get("*", "universal"), "rally" in game.lower()), "défaut"

    def remember(self, game, car, cls):
        if not car or car.startswith("model_-"):              # RaceRoom sans voiture (menus)
            return
        key = "%s|%s" % (game, car)
        new = key not in self.seen
        self.seen[key] = {"game": game, "car": car, "cls": cls, "last": int(time.time())}
        if new:
            print("  > Nouvelle voiture detectee : [%s] %s" % (game, car))
            save_json(SEEN, self.seen)

    def r3e_car(self, d):
        name = r3e_car_name(d.get("carId"))
        if name:
            d["carName"] = name

    def fuel_avg(self, d):
        """Conso / tour calculee si le jeu ne la donne pas."""
        fl = self.fuel_lap
        if d["fuelPerLap"]:
            return d["fuelPerLap"]
        if fl["lap"] is None or d["lap"] < fl["lap"]:
            fl.update(lap=d["lap"], fuel=d["fuel"], avg=0.0)
        elif d["lap"] > fl["lap"]:
            used = fl["fuel"] - d["fuel"]
            if 0 < used < 50:
                fl["avg"] = used if not fl["avg"] else fl["avg"] * 0.6 + used * 0.4
            fl.update(lap=d["lap"], fuel=d["fuel"])
        return fl["avg"]

    def publish(self, d):
        if d is None:   # pas de jeu : on garde le dernier dash affiche (le telephone le montre en attente)
            with self.lock:
                self.frame = {"connected": False, "ctr": self.ctr, "profile": "custom:__live", "page": self.ui["page"], "devPages": {k: v[0] for k, v in self.devs.pages.items()}, "liveMain": self.live.get("main"), "liveGame": self.live.get("cur") or "", "carplay": bool(self.ui.get("carplay")), "carplayDev": self.devs.d.get("carplayDev", ""), "cpSeq": self.ui.get("cpSeq", 0), "cpMode": self.ui.get("cpMode", ""),
                              "dashRev": self.dash_rev, "autoProfile": self.ui.get("lastAuto"),
                              "dashShow": time.time() - self.ui.get("shownAt", 0) < 900,
                              "ingOpen": bool(getattr(self, "ing", None) and getattr(self.ing, "open", False) and self.ing.on),     # dash demande a la voix : visible sans jeu (15 min)
                              "keysBlocked": (inputs.BLOCKED["exe"] or "le jeu") if now_ts() - inputs.BLOCKED["at"] < 15 else None}
                self.frame["memBlocked"], self.frame["noData"] = telemetry_hint()
                if self.cap:
                    r = self.cap.small()
                    self.frame.update(rec=r, recOn=int(r["on"]), bufOn=int(r["buf"]))
            self.laps.idle()
            self.runs.idle()
            self.pn.idle()
            if getattr(self, "ing", None):
                try:
                    self.ing.idle()                          # micro toujours a l'ecoute : lancer un jeu a la voix
                except Exception as e:
                    print("  ! Ingénieur :", e)
            return
        self.last_game = d["game"]
        if d["game"] and "/" not in d["game"]:
            self.use_game(d["game"])
        tt = d.get("tyreT") or []
        if any(isinstance(v, (int, float)) and v > 200 for v in tt):   # certains jeux (AC Rally) donnent les pneus en Kelvin
            d["tyreT"] = [round(v - 273.15, 1) if isinstance(v, (int, float)) and v > 200 else v for v in tt]
        for k_ in ("water", "oil"):                                  # idem eau / huile (jamais > 200 °C en vrai)
            if isinstance(d.get(k_), (int, float)) and d[k_] > 200:
                d[k_] = round(d[k_] - 273.15, 1)
        if d.get("posX") is None:                       # position de ta voiture : prise dans le classement si le jeu ne la donne pas a part (AMS2...)
            me = next((r for r in d.get("board") or [] if r.get("me") and r.get("x") is not None), None)
            if me:
                d["posX"], d["posZ"] = me["x"], me["z"]
        try:
            telemetry.norm_session(d)                    # essais / qualif / course / hotlap / contre-la-montre / trackday / speciale
            telemetry.SPOT.update(d)                     # spotter : voiture a gauche / a droite / trois de front
        except Exception:
            pass
        if getattr(self, "sdelta", None):
            try:
                self.sdelta.feed(d)                      # speciale : delta sur ton meilleur passage + meilleur temps
            except Exception as e:
                print("  ! Delta speciale :", e)
        auto, how_auto = self.resolve(d["game"], d["car"], d["carClass"], no_multi=True)
        d["autoProfile"] = self.ui["lastAuto"] = auto
        main = self.live.get("main") or "auto"
        prof, how = "custom:__live", ("auto · " + how_auto if main == "auto" else "bloqué")
        d["liveMain"] = main
        d["liveGame"] = self.live.get("cur") or ""
        d["carplay"] = bool(self.ui.get("carplay"))
        d["carplayDev"] = self.devs.d.get("carplayDev", "")
        d["cpSeq"], d["cpMode"] = self.ui.get("cpSeq", 0), self.ui.get("cpMode", "")
        if re.search(r"^assetto corsa$", d.get("game") or "", re.I) and getattr(self, "rearcam", None):    # AC : phares / clignotants via l'appli CSP de RSIM
            try:
                d["park"] = self.rearcam.park()                    # radar de recul (capteurs + gabarit) pour le CarPlay
                cs = self.rearcam.car_state()
                if cs:
                    d["lights"] = d.get("lights") or cs["lights"]
                    d["lightsStage"] = max(d.get("lightsStage") or 0, cs["lightsStage"])
                    for k in ("blinkL", "blinkR", "hazard"):
                        if not d.get(k):
                            d[k] = cs[k]
            except Exception:
                pass
        d["fuelPerLap"] = self.fuel_avg(d)
        d["fuelLaps"] = d["fuel"] / d["fuelPerLap"] if d["fuelPerLap"] > 0 else None
        now = time.time()
        d["fps"], d["fpsLow"] = self.fps.read()
        d["fpsStatus"] = None if d["fps"] else (self.fps.status if self.fps.target or self.fps.status in ("PresentMon absent",) else ("jeu non reconnu" if self.fps.available() else "PresentMon absent"))
        d["keysBlocked"] = (inputs.BLOCKED["exe"] or "le jeu") if now_ts() - inputs.BLOCKED["at"] < 15 else None
        d.update(connected=True, profile=prof, how=how, ts=now, page=self.ui["page"], dashRev=self.dash_rev, ctr=self.ctr,
                 devPages={k: v[0] for k, v in self.devs.pages.items()},          # page de chaque appareil (boutons du volant)
                 ltShow=self.ui.get("ltShow"))                                     # chrono boitier : valeur demandee (voix)
        # niveaux reels si le jeu les donne, sinon ceux tenus par les boutons +/- de la box
        if d.get("game") == "RaceRoom":
            self.r3e_car(d)
        d["ffbPct"] = getattr(getattr(self, "macros", None), "current_ffb", None)   # FFB : valeur interne (macros FFB+/FFB-/calibrage), pas la telemetrie
        d["absLvl"] = d.get("abs") if d.get("abs") else self.ctr.get("abs")
        d["tcLvl"] = d.get("tc") if d.get("tc") else self.ctr.get("tc")
        for k_ in ("abs", "tc", "map"):                      # d311 : le jeu ne donne rien (ex : AC Rally) -> les cases ABS / TC / MAP montrent le compteur des boutons
            if not d.get(k_) and self.ctr.get(k_) is not None:
                d[k_] = self.ctr.get(k_)
        d["sct"] = d.get("sct") or self.ctr.get("sct")
        d["wiper"] = self.ctr.get("wiper", 0)
        # clignotants : ceux du jeu s'il les envoie, sinon ceux actives par les boutons CLIGNO de la box
        if d.get("blinkL") or d.get("blinkR"):
            self.blink_game = True
        if not getattr(self, "blink_game", False):
            d["blinkL"], d["blinkR"] = self.ctr.get("blinkL", 0), self.ctr.get("blinkR", 0)
        if LITE:                                             # leger : dash, capture video, macros ; pas d'enregistrement de tours ni de notes
            self.ring.feed(d, now)                           # memoire des dernieres secondes (donnees incrustees dans les videos)
            try:
                self.tracks.feed(d, now)
            except Exception:
                pass
            if self.cap:
                r = self.cap.small()
                d["rec"], d["recOn"], d["bufOn"] = r, int(r["on"]), int(r["buf"])
            if getattr(self, "cd", None):
                try:
                    self.cd.feed(d, now)                     # AC Rally : 5, 4, 3, 2, 1, partez au frein a main
                except Exception as e:
                    print("  ! Depart :", e)
            if getattr(self, "ing", None):
                try:
                    self.ing.tick(d)                         # micro des macros vocales
                except Exception as e:
                    print("  ! Macros :", e)
            with self.lock:
                self.frame = d
            self.remember(d["game"], d["car"], d["carClass"])
            return
        self.ring.feed(d, now)
        try:
            self.tracks.feed(d, now)                         # trace du circuit (page Circuit des button box)
        except Exception as e:
            print("  ! Trace circuit :", e)
        if now - getattr(self, "_dump_at", 0) > 5:          # derniere trame en clair (diagnostic des donnees du jeu)
            self._dump_at = now
            try:
                save_json(os.path.join(BASE, "telemetry", "derniere_trame.json"), {k: v for k, v in d.items() if k not in ("rec",)})
            except Exception:
                pass
        try:
            self.runs.feed(d, now)
        except Exception as e:
            print("  ! Enregistrement run :", e)
        if game_mode(d.get("game")) == "rally":
            try:
                self.routes.record(d)                        # speciale inconnue : tracé gardé pour la prochaine fois
            except Exception:
                pass
            try:
                self.pn.feed(d, now)                         # distance dans la speciale + prochaines notes (d["pn"])
            except Exception as e:
                print("  ! Pacenotes :", e)
            if getattr(self, "_pnauto", None) != d.get("game"):   # AC Rally lance : notes du copilote visibles + audibles, sans rien regler
                self._pnauto = d.get("game")
                threading.Thread(target=pn_autostart, args=(self,), daemon=True).start()
        try:
            self.laps.feed(d, now)
        except Exception as e:
            print("  ! Enregistrement tour :", e)
        if getattr(self, "course", None):
            try:
                self.course.feed(d, now)                     # briefing au depart (nouvelle speciale / course)
            except Exception as e:
                print("  ! Overlay course :", e)
        if getattr(self, "ing", None):
            try:
                self.ing.tick(d)                             # ingenieur en direct (tous les jeux)
                d["ingOpen"] = bool(getattr(self.ing, "open", False) and self.ing.on)   # micro ouvert : casque sur le dash
            except Exception as e:
                print("  ! Ingénieur :", e)
        if self.cap:
            r = self.cap.small()
            d["rec"], d["recOn"], d["bufOn"] = r, int(r["on"]), int(r["buf"])
        with self.lock:
            self.frame = d
        self.remember(d["game"], d["car"], d["carClass"])


IDLE_DIR = os.path.join(BASE, "ecran_attente")
# jeux toujours proposes dans le menu ☰ du telephone (nom donne par la telemetrie, nom affiche) ; meme liste dans web/offline.js
LIVE_GAMES = [("AMS3", "AMS3"), ("RaceRoom", "RaceRoom"), ("Assetto Corsa", "AC"), ("ACC", "ACC"), ("AC Rally", "ACR"),
              ("DiRT Rally 2.0", "DiRT Rally 2.0"), ("EA WRC", "EA WRC"), ("WRC Generations", "WRC Generations"), ("Richard Burns Rally", "RBR")]
IDLE_GAMES = ["AC Rally", "ACC", "Assetto Corsa", "AC EVO", "Le Mans Ultimate", "AMS2", "RaceRoom", "_tous"]
IDLE_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")
_IDLE_PROC = {"t": 0, "game": None}


def now_ts():
    return time.time()


def relaunch_admin():
    """Relance RSIM en administrateur (fenetre UAC sur le PC), puis ferme celui-ci."""
    if not sys.platform.startswith("win"):
        return
    import ctypes
    frozen = getattr(sys, "frozen", False)
    args = sys.argv[1:] if frozen else [os.path.abspath(sys.argv[0])] + sys.argv[1:]
    params = " ".join('"%s"' % a for a in args)
    r = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, BASE, 1)
    if r > 32:
        print("  > RSIM relance en administrateur")
        time.sleep(0.5)
        os._exit(0)
    print("  ! Relance en administrateur annulee")


def idle_init():
    try:
        for g in IDLE_GAMES:
            os.makedirs(os.path.join(IDLE_DIR, g), exist_ok=True)
        rd = os.path.join(IDLE_DIR, "LISEZMOI.txt")
        if not os.path.isfile(rd):
            with open(rd, "w", encoding="utf-8") as f:
                f.write("Ecran d'attente RSIM (quand aucune voiture n'est detectee)\n"
                        "Mets tes images (png/jpg/webp) dans le dossier du jeu : logo + photos.\n"
                        "Elles tournent en carrousel sur le telephone / la tablette.\n"
                        "Le dossier _tous sert quand aucun jeu n'est reconnu (ou si le dossier du jeu est vide).\n"
                        "Astuce : nomme le logo '0_logo.png' pour qu'il passe en premier.\n")
    except Exception as e:
        print("  ! ecran_attente :", e)


def idle_folder(label):
    l = (label or "").lower()
    if not l or "/" in l:                         # "ACC / AC Rally" = jeu pas identifie
        return None
    if "rally" in l: return "AC Rally"
    if "evo" in l: return "AC EVO"
    if "acc" in l or "competizione" in l: return "ACC"
    if "assetto" in l: return "Assetto Corsa"
    if "mans" in l or "lmu" in l: return "Le Mans Ultimate"
    if "automobilista" in l or "ams" in l: return "AMS2"
    if "raceroom" in l or "r3e" in l: return "RaceRoom"
    return None


def idle_proc_game():
    """Jeu lance mais sans telemetrie (menus) : on regarde les process (cache 5 s)."""
    if time.time() - _IDLE_PROC["t"] < 5:
        return _IDLE_PROC["game"]
    procs = telemetry.running_processes()
    g = None
    for p in procs:
        if p.startswith("dirtrally2"): g = "DiRT Rally 2.0"; break
        if p in ("drt.exe", "dirtrally.exe"): g = "DiRT Rally"; break
        if p in ("wrc.exe", "wrc_dx12.exe") or p.startswith("easportswrc"): g = "EA WRC"; break
        if p.startswith("beamng"): g = "BeamNG.drive"; break
        if "rally" in p or p.startswith("acr"): g = "AC Rally"; break
        if p.startswith("ac2-win64"): g = "ACC"; break
        if p == "acs.exe": g = "Assetto Corsa"; break
        if p.startswith("assettocorsaevo") or p.startswith("acevo"): g = "AC EVO"; break
        if p.startswith("le mans ultimate") or p.startswith("lemansultimate"): g = "Le Mans Ultimate"; break
        if p.startswith("ams2"): g = "AMS2"; break
        if p.startswith("rrre"): g = "RaceRoom"; break
    _IDLE_PROC.update(t=time.time(), game=g)
    return g


NODATA = {"since": 0.0, "warned": None}
SITE_SESSION = {}                                  # session Supabase en transit navigateur -> fenetre de l'appli (memoire seulement)
ACCOUNT_HANDOFF = {}                          # session du compte RSC (connexion Google dans le navigateur -> appli)


def telemetry_hint():
    """Pour la banniere : (jeu en administrateur dont la memoire partagee est refusee, jeu lance mais sans telemetrie depuis 10 s)."""
    g = idle_proc_game()
    blocked = (g or "Le jeu") if time.time() - telemetry.MEM_DENIED["at"] < 5 and not inputs.is_admin() else None
    return blocked, (g if g and NODATA["since"] and time.time() - NODATA["since"] > 45 else None)   # menus / chargement : pas d'alerte trop tot


def idle_imgs(folder):
    d = os.path.join(IDLE_DIR, folder)
    try:
        fs = sorted(f for f in os.listdir(d) if f.lower().endswith(IDLE_EXT) and not f.lower().startswith("_logo."))
    except OSError:
        return []
    return ["/idle/%s/%s" % (folder, f) for f in fs]


def idle_logo(folder):
    """Logo du jeu (_logo.png dans le dossier du jeu), affiche sur le carrousel a la place du nom."""
    d = os.path.join(IDLE_DIR, folder or "")
    try:
        for f in sorted(os.listdir(d)):
            if f.lower().startswith("_logo.") and f.lower().endswith(IDLE_EXT):
                return "/idle/%s/%s?v=%d" % (folder, f, int(os.path.getmtime(os.path.join(d, f))))
    except OSError:
        pass
    return None


def idle_path(game, name):
    """Chemin sur d'une image d'un dossier de jeu (None si invalide)."""
    if game not in IDLE_GAMES:
        return None
    name = os.path.basename((name or "").replace("\\", "/")).strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    if not name or not name.lower().endswith(IDLE_EXT):
        return None
    return os.path.join(IDLE_DIR, game, name)


def idle_list(label):
    imgs = idle_imgs
    folder = idle_folder(label) or idle_proc_game()
    out = imgs(folder) if folder else []
    return {"game": folder or "", "images": out or imgs("_tous"), "logo": idle_logo(folder) if folder else idle_logo("_tous")}


def source_loop(st):
    cur = st.demo
    adapters = [cls() for cls in telemetry.ADAPTERS]
    last_scan = 0
    while True:
        try:
            pv = getattr(st, "preview", None)                       # d283 : apercu sans jeu (tour de demo) lance depuis le PC
            if pv is not None and cur is None:
                cur = pv
            elif pv is None and cur is not None and getattr(cur, "_rsc_preview", False):
                cur = None
                st.publish(None)
                continue
            if cur is None:
                if time.time() - last_scan > 1.5:
                    last_scan = time.time()
                    for a in adapters:
                        if a.open():
                            cur = a
                            print("  > Jeu detecte : %s" % type(a).__name__)
                            break
                if cur is None:
                    g = idle_proc_game()
                    NODATA["since"] = (NODATA["since"] or time.time()) if g else 0.0
                    if g and "dirt" in g.lower() and time.time() - NODATA["since"] > 8 and NODATA.get("dfix") != g:
                        NODATA["dfix"] = g                      # DiRT Rally sans donnees : on active l'UDP du jeu tout seul
                        if dirt_udp_fix():
                            print("  ! %s : la telemetrie vient d'etre activee dans ses reglages -> quitte et relance le jeu" % g)
                    if g and time.time() - NODATA["since"] > 45 and NODATA["warned"] != g:
                        NODATA["warned"] = g
                        print("  ! %s est lance mais RSIM n'a aucune telemetrie : %s" % (g, "il tourne en administrateur -> relance RSIM en administrateur"
                              if telemetry_hint()[0] else "active la memoire partagee / l'UDP du jeu (voir README : LMU = plugin, AMS2 = Project CARS 2, BeamNG = OutGauge port 4444, DiRT Rally 2.0 = UDP 20777 extradata 3)"))
                    st.publish(None)
                    time.sleep(0.5)
                    continue
                NODATA["since"], NODATA["warned"] = 0.0, None
            if not cur.alive():
                print("  > Jeu ferme / plus de donnees")
                cur.close()
                cur = None
                st.publish(None)
                continue
            st.publish(cur.read())
        except Exception as e:
            print("  ! Erreur lecture :", e)
            if cur is not None and cur is not st.demo:
                cur.close()
                cur = None
            time.sleep(1)
        time.sleep(1 / 60)


MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
        ".css": "text/css", ".json": "application/json", ".png": "image/png", ".svg": "image/svg+xml",
        ".woff2": "font/woff2", ".mp4": "video/mp4", ".webm": "video/webm", ".jpg": "image/jpeg", ".webp": "image/webp", ".webmanifest": "application/manifest+json",
        ".ttf": "font/ttf", ".otf": "font/otf", ".jpeg": "image/jpeg", ".gif": "image/gif", ".wav": "audio/wav", ".zip": "application/zip"}


def make_handler(st):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def send(self, code, body, ctype="application/json"):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode()
            elif isinstance(body, str):
                body = body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.cors()
            self.end_headers()
            self.wfile.write(body)

        def cors(self):
            # l appli Android (APK) appelle l agent depuis une autre origine : on autorise
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")

        def do_OPTIONS(self):
            self.send_response(204)
            self.cors()
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "86400")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def static(self, rel):
            path = os.path.normpath(os.path.join(WEB, rel))
            if not path.startswith(WEB) or not os.path.isfile(path):
                return self.send(404, {"error": "introuvable"})
            with open(path, "rb") as f:
                self.send(200, f.read(), MIME.get(os.path.splitext(path)[1], "application/octet-stream"))

        def do_GET(self):
            p = urlparse(self.path).path
            if p in ("/", "/index.html"):
                return self.static("index.html")          # d296 : plus jamais l'ancien accueil (dash_home) a la racine
            if p in ("/admin", "/hub"):                   # d289 : ancienne interface retiree -> nouvelle interface
                self.send_response(302)
                self.send_header("Location", "/pc.html")
                self.end_headers()
                return
            if p == "/ws" and self.headers.get("Upgrade", "").lower() == "websocket":
                return ws_serve(self, st)
            if re.match(r"^/d/\w{1,12}/?$", p):         # adresse propre a chaque appareil
                print("  > appareil %s ouvert depuis %s (%s)" % (p, self.client_address[0], (self.headers.get("User-Agent") or "")[:80]), flush=True)
                code = p.strip("/").split("/")[1]
                if code == "new":                          # d275 : code « Ajouter un telephone » : cree l'appareil au scan (ou reprend celui de cette adresse)
                    ua = self.headers.get("User-Agent") or ""
                    code = st.devs.auto("", "ios" if re.search(r"iPhone|iPad|iPod", ua) else "android", self.client_address[0])["code"]
                self.send_response(302)
                self.send_header("Location", "/device.html?dev=" + code)
                self.end_headers()
                return
            if p == "/device.webmanifest":                 # raccourci ecran d'accueil qui rouvre CET appareil
                code = re.sub(r"\W", "", (parse_qs(urlparse(self.path).query).get("dev") or [""])[0])[:12]
                dv = st.devs.get(code) or {}
                man = {"name": "RSIM " + (dv.get("name") or code), "short_name": "RSIM " + code, "start_url": "/live.html?dev=" + code,
                       "scope": "/", "display": "fullscreen", "orientation": "any", "background_color": "#000000", "theme_color": "#000000",
                       "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"}, {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"}]}
                return self.send(200, json.dumps(man).encode(), "application/manifest+json")
            if p == "/api/btnsound":                       # d300 : le telephone demande au PC de jouer le son d'un bouton
                q = parse_qs(urlparse(self.path).query)
                kind = re.sub(r"\W", "", (q.get("k") or ["push"])[0])[:10] or "push"
                try:
                    vol = float((q.get("v") or ["0.7"])[0])
                except ValueError:
                    vol = 0.7
                return self.send(200, {"ok": play_btn_sound(kind, vol, (q.get("up") or ["0"])[0] == "1", (q.get("s") or ["0"])[0] == "1")})
            if p == "/api/device":                         # un appareil demande ce qu'il doit afficher
                code = (parse_qs(urlparse(self.path).query).get("id") or [""])[0]
                dv = st.devs.get(code)
                if not dv:
                    return self.send(404, {"error": "appareil inconnu"})
                if code not in st.devs.seen:
                    print("  > appareil %s connecte : %s" % (code, self.client_address[0]), flush=True)
                qd = parse_qs(urlparse(self.path).query)
                try:
                    sw_, sh_ = int(float((qd.get("w") or ["0"])[0])), int(float((qd.get("h") or ["0"])[0]))
                except ValueError:
                    sw_ = sh_ = 0
                st.devs.hello(code, self.client_address[0], self.headers.get("User-Agent"), sw_, sh_)
                with st.lock:
                    fr = dict(st.frame)
                return self.send(200, st.devs.resolve(dv, fr, st.last_game))
            if p == "/api/devices":
                if not hasattr(st, "sims"):
                    try:
                        st.sims = devices.installed_sims(steam_games())
                    except Exception:
                        st.sims = []
                return self.send(200, {"devices": st.devs.listing(), "phoneUrl": st.phone_url, "sims": st.sims, "game": st.last_game,
                                       "games": [g["game"] for g in st.live_games().get("games", [])],
                                       "roles": devices.ROLE_NAMES})
            if p == "/api/optimize":                       # reglages auto d'un jeu : apercu (?game=&mode=perf|bal|qual|eco)
                if not hasattr(st, "sims"):
                    st.sims = devices.installed_sims(steam_games())
                q = parse_qs(urlparse(self.path).query)
                gname = (q.get("game") or ["Le Mans Ultimate"])[0]
                mode = (q.get("mode") or ["bal"])[0]
                pc = devices.pc_scan()
                info = {"tier": pc.get("tier", 2), "gpu": pc.get("gpu"), "pc": pc, "mode": mode, "level": optimize.mode_level(pc.get("tier", 2), mode),
                        "modes": optimize.MODES, "games": ["Le Mans Ultimate"] + list(optimize.GAMES)}
                if gname != "Le Mans Ultimate":
                    if gname not in optimize.GAMES:
                        return self.send(200, dict(info, error="Réglages auto pas encore disponibles pour ce jeu"))
                    return self.send(200, dict(info, running=optimize.game_running(gname),
                                               gfx=optimize.game_plan(gname, pc.get("tier", 2), mode, pc.get("hz")), keys=None))
                d = optimize.lmu_dir(st.sims)
                if not d:
                    return self.send(200, dict(info, error="Le Mans Ultimate introuvable dans Steam"))
                box = st.dashes.get("bbg_lmu") or {}
                return self.send(200, dict(info, running=optimize.lmu_running(),
                                           gfx=optimize.lmu_plan(d, pc.get("tier", 2), mode, pc.get("hz")), keys=optimize.lmu_keys_plan(d, box)))
            if p.startswith("/api/coach"):                 # coaching : analyse virage par virage, jour, semaine, bilans
                co = getattr(st, "coach", None)
                if not co:
                    return self.send(503, {"error": "indisponible"})
                q = parse_qs(urlparse(self.path).query)
                g = lambda k: (q.get(k) or [""])[0] or None
                try:
                    if p == "/api/coach":
                        return self.send(200, {"groups": co.groups(), "cfg": co.state["cfg"]})
                    if p == "/api/coach/analyse":
                        return self.send(200, co.analyse(g("game"), g("tk"), g("ck")))
                    if p == "/api/coach/today":
                        return self.send(200, co.today(g("game"), g("tk"), g("ck")))
                    if p == "/api/coach/friday":
                        return self.send(200, co.friday())
                    if p == "/api/coach/sunday":
                        return self.send(200, co.sunday())
                except Exception as e:
                    return self.send(500, {"error": str(e)})
            if p.startswith("/api/training"):              # entrainement : semaine, temps par circuit / voiture, courbes
                tr = getattr(st, "train", None)
                if not tr:
                    return self.send(503, {"error": "indisponible"})
                q = parse_qs(urlparse(self.path).query)
                g = lambda k: (q.get(k) or [""])[0] or None
                try:
                    if p == "/api/training":
                        return self.send(200, {"week": tr.week(), "car": tr.most_car(), "carGt3": tr.most_car("gt3"), "carRally": tr.most_car("rally"),
                                               "games": tr.games()})
                    if p == "/api/training/times":
                        return self.send(200, tr.times(g("disc"), g("game")))
                    if p == "/api/training/laps":
                        return self.send(200, {"laps": tr.laps(g("disc") or "gt3", g("track") or "", g("car"), g("game"))})
                    if p == "/api/training/curves":
                        return self.send(200, {"sessions": tr.sessions(g("disc") or "gt3", g("game"))})
                    if p == "/api/training/photo":
                        f = tr.photo_file(g("disc") or "gt3", g("track") or "")
                        if not f:
                            return self.send(404, {"error": "pas de photo"})
                        with open(f, "rb") as fh:
                            return self.send(200, fh.read(), "image/png" if f.endswith(".png") else "image/jpeg")
                except Exception as e:
                    return self.send(500, {"error": str(e)})
            if p == "/api/ac/keys":                        # macros vocales > Assetto Corsa : phrases RSIM + toutes les touches du controls.ini
                ac = getattr(st, "ac", None)
                if not ac:
                    return self.send(503, {"error": "indisponible"})
                try:
                    return self.send(200, {"voice": ac.keys_plan(), "all": ac.all_keys(), "running": ac.running()})
                except Exception as e:
                    return self.send(500, {"error": str(e)})
            if p == "/api/ac":                             # espace Assetto Corsa : tout l'etat (?gfx=mode&style=)
                ac = getattr(st, "ac", None)
                if not ac:
                    return self.send(503, {"error": "indisponible"})
                q = parse_qs(urlparse(self.path).query)
                pc = devices.pc_scan()
                r = ac.overview(pc.get("hz"))
                r["pc"] = {"gpu": pc.get("gpu"), "hz": pc.get("hz"), "tier": pc.get("tier")}
                r["gfx"] = ac.gfx_plan((q.get("gfx") or [ac.cfg.get("gfx", "bal")])[0], pc.get("hz"))
                r["ffb"] = ac.ffb_plan((q.get("style") or [ac.cfg.get("style", "gt3")])[0], (ac.cfg.get("over") or {}).get((q.get("style") or [ac.cfg.get("style", "gt3")])[0]))
                if "dl" in q:
                    r["downloads"] = ac.downloads()
                return self.send(200, r)
            if p == "/api/pcscan":
                force = "force" in urlparse(self.path).query
                if not hasattr(st, "sims"):
                    st.sims = devices.installed_sims(steam_games())
                return self.send(200, {"pc": devices.pc_scan(force), "sims": st.sims})
            if p == "/api/trackextra":                     # GPS : toutes les autres routes connues (plan map.png AC, stands, variantes, autres speciales)
                q0 = parse_qs(urlparse(self.path).query)
                g0, t0, l0, n0 = [(q0.get(k) or [""])[0].strip() for k in ("game", "track", "layout", "stage")]
                fr = st.frame or {}
                if re.search(r"assetto corsa$", g0 or "", re.I):
                    acd = (st.ac.ac_dir() if getattr(st, "ac", None) else "") or _ac_dir()
                    return self.send(200, actrack.extras(acd, t0, l0) or {"lines": [], "img": None})
                try:
                    ln = st.routes.neighbors(g0, t0, fr.get("posX"), fr.get("posZ"), n0)
                except Exception:
                    ln = []
                return self.send(200, {"lines": ln, "img": None})
            if p == "/api/trackmap.png":                   # plan du circuit dessine par le jeu (AC : map.png), lu sur le PC
                q0 = parse_qs(urlparse(self.path).query)
                acd = (st.ac.ac_dir() if getattr(st, "ac", None) else "") or _ac_dir()
                b = actrack.map_png(acd, (q0.get("track") or [""])[0].strip(), (q0.get("layout") or [""])[0].strip())
                if not b:
                    return self.send(404, {"error": "pas de plan"})
                return self.send(200, b, "image/png")
            if p == "/api/trackmap":                       # contour du circuit en cours (rallye : vrai trace de la speciale si connu)
                q0 = parse_qs(urlparse(self.path).query)
                g0, t0 = (q0.get("game") or [""])[0], (q0.get("track") or [""])[0]
                fr = st.frame or {}
                r = st.routes.get(g0, t0, fr.get("posX"), fr.get("posZ"))
                if r.get("pts"):
                    return self.send(200, {"pts": r["pts"], "done": 1, "stage": True, "name": r["name"], "len": r["len"]})
                m0 = st.tracks.get(g0, t0)
                if m0.get("done", 0) < 0.97 and t0 and re.search(r"assetto corsa$", g0 or "", re.I):    # AC : vrai trace du jeu (ai/fast_lane.ai)
                    try:                                       # lu directement dans les fichiers du jeu (marche aussi en mode leger, sans rouler)
                        acd = (st.ac.ac_dir() if getattr(st, "ac", None) else "") or _ac_dir()
                        fl = actrack.fast_lane(acd, t0.strip(), "", float(fr.get("trackLen") or 0))
                        if fl and fl.get("pts"):
                            return self.send(200, {"pts": fl["pts"], "done": 1, "len": fl["len"], "src": "ai", "layout": fl.get("layout", "")})
                    except Exception:
                        pass
                return self.send(200, m0)
            if p == "/api/overlays":                       # overlays perso : liste + taille de chaque dash
                o0 = st.dov.out()
                o0["dashes"] = [{"id": k, "name": v.get("name", k), "w": v.get("w"), "h": v.get("h"), "cat": v.get("category") or ""} for k, v in st.dashes.items()]
                o0["place"] = bool(st.course.cfg.get("unlock"))
                o0["app"] = bool(APP.get("dov"))
                fr0 = st.frame or {}
                o0["live"] = {"connected": bool(fr0.get("connected")), "game": fr0.get("game"), "car": fr0.get("car"), "autoProfile": fr0.get("autoProfile") or st.ui.get("lastAuto"),
                              "rally": bool(fr0.get("rally"))}
                return self.send(200, o0)
            if p == "/api/overlays/one":                   # fenetre d'un overlay : reglages + dash a afficher (selon la voiture)
                q0 = parse_qs(urlparse(self.path).query)
                o0 = st.dov.get((q0.get("id") or [""])[0])
                if not o0:
                    return self.send(404, {"error": "introuvable"})
                fr = st.frame or {}
                if o0.get("kind") == "pack" and o0.get("fixedDash") and st.dashes.get(o0["fixedDash"].replace("custom:", "")):   # toujours le meme overlay
                    dd = st.dashes.get(o0["fixedDash"].replace("custom:", ""))
                    return self.send(200, {"o": o0, "dash": dd, "pid": "", "disc": "", "packId": dd.get("id"), "place": bool(st.course.cfg.get("unlock")),
                                           "rev": st.dov.rev, "dashRev": st.dash_rev})
                if o0.get("kind") in ("pack", "packbtn"):      # mode overlays auto : pack de la voiture detectee (modifie par l'utilisateur ou construit par la page)
                    pid = o0.get("profile") or fr.get("autoProfile") or st.ui.get("lastAuto") or ""
                    disc = o0.get("disc") if o0.get("disc") in ("rally", "circuit") else (
                        "rally" if fr.get("rally") or "rally" in str(fr.get("game") or "").lower() or "wrc" in str(fr.get("game") or "").lower() else "circuit")
                    did = ("packbtn_" if o0.get("kind") == "packbtn" else "pack_") + re.sub(r"[^a-zA-Z0-9_-]", "_", pid) + "_" + disc
                    return self.send(200, {"o": o0, "dash": st.dashes.get(did), "pid": pid, "disc": disc, "packId": did,
                                           "place": bool(st.course.cfg.get("unlock")), "rev": st.dov.rev, "dashRev": st.dash_rev})
                did = st.dov.dash_for(o0, fr.get("car") or fr.get("carName"))
                return self.send(200, {"o": o0, "dash": st.dashes.get(did.replace("custom:", "")), "place": bool(st.course.cfg.get("unlock")),
                                       "rev": st.dov.rev, "dashRev": st.dash_rev})
            if p == "/api/screencap":                      # derniere capture du jeu (fond de l'apercu plein ecran de l'editeur)
                f0 = getattr(st, "lastcap", None)
                if not f0:
                    cd = os.path.join(BASE, "captures")
                    l0 = sorted(glob.glob(os.path.join(cd, "jeu_*.jpg")))
                    f0 = l0[-1] if l0 else None
                if (parse_qs(urlparse(self.path).query).get("img") or [""])[0]:
                    if not f0 or not os.path.isfile(f0):
                        return self.send(404, {"error": "aucune capture"})
                    with open(f0, "rb") as fh:
                        return self.send(200, fh.read(), "image/jpeg")
                return self.send(200, {"file": f0, "at": int(os.path.getmtime(f0)) if f0 and os.path.isfile(f0) else 0, "busy": bool(getattr(st, "capbusy", False))})
            if p == "/api/trackshapes":                    # apercu GPS : traces connus (circuits AC du PC + traces appris en roulant)
                out = []
                try:
                    for t in st.acsrv.tracks():
                        out.append({"game": "Assetto Corsa", "ac": t["id"], "layout": t["layout"], "name": t["name"]})
                except Exception:
                    pass
                try:
                    for f in sorted(os.listdir(st.tracks.dir)):
                        if f.endswith(".json"):
                            out.append({"key": f[:-5], "name": f[:-5].replace("_", " ")})
                except OSError:
                    pass
                return self.send(200, {"list": out})
            if p == "/api/trackshape":                     # un trace : ?ac=id&layout=x  ou  ?key=fichier
                q0 = parse_qs(urlparse(self.path).query)
                ac0, k0 = (q0.get("ac") or [""])[0], (q0.get("key") or [""])[0]
                if ac0:
                    fl = st.acsrv.fast_lane(ac0, (q0.get("layout") or [""])[0])
                    return self.send(200, fl or {"pts": None})
                if re.match(r"^[\w.-]+$", k0):
                    try:
                        j0 = json.load(open(os.path.join(st.tracks.dir, k0 + ".json"), encoding="utf-8"))
                        return self.send(200, {"pts": [q for q in j0.get("pts") or [] if q]})
                    except (OSError, ValueError):
                        pass
                return self.send(200, {"pts": None})
            if p == "/api/stageroute":                     # trace d'une speciale AC Rally : {pts, name, len} | {pending} | {pts:null}
                q0 = parse_qs(urlparse(self.path).query)
                fr = st.frame or {}
                return self.send(200, st.routes.get((q0.get("game") or [""])[0], (q0.get("track") or [""])[0], fr.get("posX"), fr.get("posZ")))
            if p == "/api/idle":                           # carrousel d'images quand aucune voiture
                q0 = parse_qs(urlparse(self.path).query)
                return self.send(200, idle_list((q0.get("game") or [""])[0]))
            if p == "/api/idle/all":                       # gestion depuis le panneau
                idle_init()
                return self.send(200, {"dir": IDLE_DIR, "games": [{"name": g, "images": idle_imgs(g), "logo": idle_logo(g)} for g in IDLE_GAMES]})
            if p.startswith("/idle/"):
                fp = os.path.normpath(os.path.join(IDLE_DIR, unquote(p[6:])))
                if not fp.startswith(IDLE_DIR + os.sep) or not os.path.isfile(fp):
                    return self.send(404, {"error": "introuvable"})
                with open(fp, "rb") as f:
                    return self.send(200, f.read(), MIME.get(os.path.splitext(fp)[1].lower(), "application/octet-stream"))
            if p.startswith("/voices/"):                  # enregistrements des voix de copilote
                vd = st.voice.dir
                fp = os.path.normpath(os.path.join(vd, unquote(p[8:])))
                if not fp.startswith(vd) or not fp.endswith(".wav") or not os.path.isfile(fp):
                    return self.send(404, {"error": "introuvable"})
                with open(fp, "rb") as f:
                    return self.send(200, f.read(), "audio/wav")
            if p.startswith("/simhub/"):                  # fichiers des dashs SimHub importes
                fp = os.path.normpath(os.path.join(SIMHUB, unquote(p[8:])))
                if not fp.startswith(SIMHUB) or not os.path.isfile(fp):
                    return self.send(404, {"error": "introuvable"})
                with open(fp, "rb") as f:
                    return self.send(200, f.read(), MIME.get(os.path.splitext(fp)[1].lower(), "application/octet-stream"))
            if p == "/cars.json":
                return self.send(200, dict(st.cars, profiles=st.all_profiles()))
            q = parse_qs(urlparse(self.path).query)
            if p in ("/editor", "/buttons"):
                return self.static("buttons.html")
            if p == "/api/dashboards" and (q.get("full") or [""])[0]:     # tous les dashs complets en une seule fois (appli PC plus rapide)
                return self.send(200, {k: v for k, v in st.dashes.items()})
            if p == "/api/dashboards":
                return self.send(200, [{"id": k, "name": v.get("name", k), "pages": len(v.get("pages", [])),
                                        "mode": mode_of(dict(v, id=k, cat=v.get("category") or "Mes dashboards perso"))} for k, v in st.dashes.items()])
            if p == "/api/live":
                return self.send(200, st.live_dash())
            if p == "/api/rearcam":                        # camera de recul (dash CarPlay) : reglages
                return self.send(200, st.rearcam.out())
            if p == "/api/pcradio":                        # radio du dash Auto jouee par le PC
                return self.send(200, st.pcradio.out())
            if p == "/api/osm":                            # OpenStreetMap (Overpass) via le PC pour la carte du CarPlay
                q = (parse_qs(urlparse(self.path).query).get("q") or [""])[0]
                if not q or len(q) > 30000:
                    return self.send(400, {"error": "q"})
                b = _geonet().overpass(q)
                return self.send(200, b) if b else self.send(502, {"error": "OpenStreetMap injoignable depuis le PC", "detail": _geonet().last_err})
            if p.startswith("/api/tile/"):                 # tuiles de fond de carte (plan / sombre / satellite) via le PC, en cache disque
                try:
                    _, _, _, sty, z, x, y = p.split("/")[:7]
                    b, ct = _geonet().tile(sty, int(z), int(x), int(y.split(".")[0]))
                except Exception:
                    b, ct = None, None
                if not b:
                    return self.send(502, {"error": "tuile"})
                self.send_response(200); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "max-age=604800"); self.cors(); self.end_headers(); self.wfile.write(b)
                return
            if p == "/api/trackgeo":                       # position GPS du circuit (AC : ui_track.json) pour la carte facon GPS
                tq = (parse_qs(urlparse(self.path).query).get("track") or [""])[0].strip()
                acd = (st.ac.ac_dir() if getattr(st, "ac", None) else "") or _ac_dir()
                return self.send(200, actrack.geo(acd, tq) or {})
            if p == "/api/rearcam/shot.jpg":               # tout l'ecran du PC (petit) pour choisir la zone filmee
                j = st.rearcam.shot()
                return self.send(200, j, "image/jpeg") if j else self.send(503, {"error": "capture impossible (ffmpeg ?)"})
            if p == "/api/topcam":                         # GPS « vue reelle » : reglages de la vue du dessus
                return self.send(200, {k: st.rearcam.cfg.get(k, rearcam.TOP_DEF[k]) for k in rearcam.TOP_DEF})
            if p == "/api/topcam.mjpg":                    # GPS « vue reelle » : la route du jeu vue du dessus (AC + appli CSP RSIM)
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.cors()
                self.end_headers()

                def wr2(b):
                    try:
                        self.wfile.write(b)
                        self.wfile.flush()
                        return True
                    except Exception:
                        return False
                st.rearcam.stream_top(wr2)
                return
            if p == "/api/rearcam.mjpg":                   # flux video de la zone (retroviseur CSP...) tant que le telephone regarde
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.cors()
                self.end_headers()

                def wr(b):
                    try:
                        self.wfile.write(b)
                        self.wfile.flush()
                        return True
                    except Exception:
                        return False
                st.rearcam.stream(wr)
                return
            if p == "/api/live/games":
                return self.send(200, st.live_games())
            if p == "/api/imgs/sigs":                     # logos / images du PC (web/img/logos, web/img/sd) -> copies sur le telephone (hors ligne)
                out = {}
                for sub in ("logos", "sd"):
                    root = os.path.join(WEB, "img", sub)
                    for dp, _, fs in os.walk(root):
                        for f in fs:
                            fp = os.path.join(dp, f)
                            try:
                                stt = os.stat(fp)
                            except OSError:
                                continue
                            out[os.path.relpath(fp, os.path.join(WEB, "img")).replace(os.sep, "/")] = "%d-%d" % (stt.st_size, int(stt.st_mtime))
                return self.send(200, out)
            if p == "/api/simhub/sigs":                    # empreinte de chaque dash SimHub (le telephone ne recopie que ceux qui ont change)
                out = {}
                if os.path.isdir(SIMHUB):
                    for n in os.listdir(SIMHUB):
                        dd = os.path.join(SIMHUB, n)
                        if not os.path.isfile(os.path.join(dd, "dash.json")):
                            continue
                        sz, mt = 0, 0
                        for f in os.listdir(dd):
                            try:
                                stt = os.stat(os.path.join(dd, f))
                                sz, mt = sz + stt.st_size, max(mt, int(stt.st_mtime))
                            except OSError:
                                pass
                        out[n] = "%d-%d" % (sz, mt)
                return self.send(200, out)
            if p == "/api/dashboard":
                if (q.get("id") or [""])[0] == "__live":
                    return self.send(200, st.live_dash())
                dsh = st.dashes.get((q.get("id") or [""])[0])
                if dsh and dsh.get("id") in st.builtin:              # d283 : dash fourni avec l'appli -> l'editeur propose « Reinitialiser »
                    dsh = dict(dsh, _builtin=True, _modified=os.path.isfile(os.path.join(DASH_DIR, dsh["id"] + ".json")))
                return self.send(200 if dsh else 404, dsh or {"error": "introuvable"})
            if p == "/api/dashcats":                               # d305 : categories perso des dashs
                return self.send(200, load_json(CATS_PATH, {}) or {"cats": [], "tags": {}})
            if p == "/api/feux":
                return self.send(200, load_json(FEUX_PATH, {}) or {})
            if p == "/api/acc_store" and self.client_address[0] in ("127.0.0.1", "::1"):   # d289 : session du compte gardee sur CE PC (jamais envoyee ailleurs)
                k = (parse_qs(urlparse(self.path).query).get("k") or [""])[0]
                return self.send(200, {"v": (load_json(ACC_STORE, {}) or {}).get(k)})
            if p == "/api/joy":
                lp = st.joy.last_press if st.joy else None
                return self.send(200, {"devices": st.joy.devices if st.joy else [], "last": lp, "now": time.time()})
            if p == "/api/basedash":
                return self.send(200, st.base_profiles())
            if p == "/api/site/session":                  # connexion Google faite dans le navigateur -> la fenetre de l'appli la recupere (une fois, PC seulement)
                if self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
                    return self.send(403, {"error": "PC seulement"})
                s0 = SITE_SESSION.pop("s", None)
                return self.send(200, s0 if s0 and time.time() - s0.get("t", 0) < 300 else {})
            if p == "/api/site/export":                  # dash a envoyer en ligne : JSON (dash RSC) ou .simhubdash (zip du dossier)
                ref = (q.get("ref") or [""])[0]
                if ref.startswith("custom:") and ref[7:] in st.dashes:
                    data = json.dumps(st.dashes[ref[7:]], ensure_ascii=False).encode("utf-8")
                    return self.send(200, data, "application/json")
                if ref.startswith("sh:"):
                    folder = os.path.join(SIMHUB, re.sub(r"[^\w.\- ]", "_", ref[3:]))
                    if os.path.isdir(folder):
                        import io, zipfile
                        buf = io.BytesIO()
                        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                            for root, _, files in os.walk(folder):
                                for fn in files:
                                    z.write(os.path.join(root, fn), os.path.relpath(os.path.join(root, fn), folder))
                        return self.send(200, buf.getvalue(), "application/zip")
                return self.send(404, {"error": "dash introuvable"})
            if p == "/api/bindings":
                return self.send(200, {"binds": st.binds, "keys": inputs.KEY_NAMES, "rev": getattr(st, "binds_rev", 0)})
            if p == "/api/ping":
                return self.send(200, {"app": "rsim-agent", "version": 1, "phoneUrl": st.phone_url,
                                       "game": st.frame.get("game") if st.frame.get("connected") else None})
            if p == "/live":
                return self.static("live.html")
            if p == "/api/account" and self.client_address[0] in ("127.0.0.1", "::1"):   # connexion Google faite dans le navigateur : l'appli recupere la session une fois
                acc = ACCOUNT_HANDOFF.pop("s", None) if time.time() - ACCOUNT_HANDOFF.get("t", 0) < 300 else None
                return self.send(200, {"session": acc})
            if p == "/api/state":
                with st.lock:
                    fr = dict(st.frame)
                return self.send(200, {"frame": fr, "seen": sorted(st.seen.values(), key=lambda x: -x["last"]),
                                       "assign": st.assign, "demo": st.demo is not None, "phoneUrl": st.phone_url,
                                       "mode": game_mode(fr.get("game")) if fr.get("connected") else ""})
            if p == "/api/course":                         # briefing de depart + barre de progression de speciale
                return self.send(200, st.course.out(st.frame or {}))
            if p == "/api/rigs":                           # profils volant 1 clic (base MOZA + reglages du jeu)
                return self.send(200, st.rigs.out() if st.rigs else {"lite": True, "games": {}})   # mode LITE : pas de reglages volant
            if p == "/api/sub":                            # overlay radio : reglages + phrase en cours + donnees
                return self.send(200, sub_out(st))
            if p == "/api/ffbstate":
                return self.send(200, ffb_state_out(st))
            if p == "/api/pithouse/presets":               # preréglages de base MOZA Pit House de ce PC
                try:
                    return self.send(200, pithouse.listing())
                except Exception as e:
                    return self.send(200, {"dirs": [], "presets": [], "error": str(e)})
            if p == "/api/ffbpresets":
                l = load_json(FFBP_FILE, [])
                return self.send(200, l if isinstance(l, list) else [])
            if p in ("/api/radio", "/api/radio/now"):      # radios : etat (page) / quoi jouer (lecteur cache de l'appli)
                rd = getattr(st, "radio", None)
                if not rd:
                    return self.send(503, {"error": "indisponible"})
                return self.send(200, rd.now() if p.endswith("/now") else rd.out())
            if p.startswith("/api/acserver"):              # serveur Assetto Corsa entre amis (Radmin VPN)
                sv = getattr(st, "acsrv", None)
                if not sv:
                    return self.send(503, {"error": "indisponible"})
                try:
                    if p == "/api/acserver":
                        return self.send(200, sv.out())
                    if p == "/api/acserver/content":
                        return self.send(200, {"tracks": sv.tracks(), "cars": ac_cars().get("cars", [])})
                    if p == "/api/acserver/img":
                        f = sv.track_img((q.get("track") or [""])[0], (q.get("layout") or [""])[0], (q.get("kind") or [""])[0])
                        if not f:
                            return self.send(404, {"error": "pas d'image"})
                        with open(f, "rb") as fh:
                            return self.send(200, fh.read(), "image/png")
                except Exception as e:
                    return self.send(500, {"error": str(e)})
            if p == "/api/ac/cars":                        # Chrono : toutes les voitures d'Assetto Corsa (Kunos + mods), photos = api/carphoto
                try:
                    return self.send(200, ac_cars())
                except Exception as e:
                    return self.send(500, {"error": str(e)})
            if p == "/api/carphoto":                       # photo d'une voiture (la tienne, sinon preview.jpg d'Assetto Corsa)
                f = car_photo((q.get("game") or [""])[0], (q.get("car") or [""])[0])
                if not f:
                    return self.send(404, {"error": "pas de photo"})
                with open(f, "rb") as fh:
                    return self.send(200, fh.read(), "image/jpeg" if f.lower().endswith((".jpg", ".jpeg")) else "image/png")
            if p == "/api/cars/list":                      # voitures roulees + dash utilise (manuel / auto) : pages Dash Rally / Dash GT3
                out = []
                for v in sorted(st.seen.values(), key=lambda x: -x["last"]):
                    pid, how = st.resolve(v["game"], v["car"], v.get("cls") or "", no_multi=True)
                    out.append(dict(v, dash=pid, how=how, manual=("%s|%s" % (v["game"], v["car"])) in st.assign,
                                    autoDash=st.resolve(v["game"], v["car"], v.get("cls") or "", no_multi=True, skip_assign=True)[0]))
                return self.send(200, out)
            if p == "/api/stream":
                return self.stream()
            # ---- telemetrie (tours)
            if p == "/api/offline/pack":                   # tout pour le telephone sans PC (Parametres > Hors-ligne > Synchroniser)
                return self.send(200, build_pack(st))
            if p == "/api/pacenotes/wx":
                return self.send(200, {"sel": st.pn.wx_sel, "wx": st.pn.wx(), "game": st.pn.wx_game})
            if p == "/api/pacenotes/game":                 # vraies notes AC Rally importees (classees pour une speciale si track=)
                tr = (q.get("track") or [""])[0]
                ln = float((q.get("len") or ["0"])[0] or 0) or None
                return self.send(200, st.pn.game_suggest(tr, ln) if tr else st.pn.game_list())
            if p == "/api/pacenotes":                      # speciales qui ont des notes
                return self.send(200, st.pn.listing())
            if p == "/api/pacenotes/stage":
                k = (q.get("k") or [""])[0]
                j = st.pn.get(k)
                if not j and q.get("game"):
                    k = st.pn.key(q["game"][0], (q.get("track") or [""])[0])
                    j = st.pn.get(k) or st.pn.build(q["game"][0], (q.get("track") or [""])[0])
                return self.send(200 if j else 404, dict(j, key=k) if j else {"error": "Pas encore de notes : roule une spéciale complète."})
            if p == "/api/overlay":
                return self.send(200, dict(st.ov, app=bool(APP.get("overlay"))))
            if p == "/api/voices":                         # voix de copilote : presets + reglages + liste des mots
                return self.send(200, {"presets": st.voice.listing(), "cfg": st.voice.cfg,
                                       "vocab": [{"key": k, "text": t, "sec": sec} for k, t, sec in analysis.VOICE_VOCAB]})
            if p == "/api/voices/preset":
                j = st.voice.preset((q.get("id") or [""])[0])
                return self.send(200 if j else 404, j or {"error": "introuvable"})
            if p == "/api/voices/save":                    # fenetre RSIM du PC : le .zip va sur le Bureau (le partage Windows est refuse)
                pid = (q.get("id") or [""])[0]
                pr = st.voice.preset(pid)
                if not pr:
                    return self.send(404, {"error": "introuvable"})
                nom = re.sub(r'[\\/:*?"<>|]+', "_", (q.get("name") or [pr.get("name") or pid])[0]).strip() or pid
                desk = os.path.join(os.path.expanduser("~"), "Desktop")
                if not os.path.isdir(desk):
                    desk = BASE
                fn = os.path.join(desk, "RSIM - %s.zip" % nom)
                with open(fn, "wb") as f:
                    f.write(st.voice.export(pid))
                if sys.platform == "win32":
                    try:
                        import subprocess
                        subprocess.Popen(["explorer", "/select,", fn])
                    except Exception:
                        pass
                return self.send(200, {"ok": True, "file": fn})
            if p == "/api/voices/export":                  # preset -> .zip a partager
                pid = (q.get("id") or [""])[0]
                if not st.voice.preset(pid):
                    return self.send(404, {"error": "introuvable"})
                body = st.voice.export(pid)
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", 'attachment; filename="voix_%s.zip"' % st.voice._id(pid))
                self.send_header("Content-Length", str(len(body)))
                self.cors()
                self.end_headers()
                return self.wfile.write(body)
            if p == "/api/pacenotes/status":
                ok, why = st.pn.learner.available() if st.pn.learner else (False, "indisponible")
                lr = st.pn.learner
                return self.send(200, {"learn": st.pn.learn, "ok": ok, "why": why, "listening": bool(lr and lr.on), "status": lr.status if lr else "",
                                       "src": lr.src if lr else "game", "heard": lr.heard if lr else [], "voiceOn": bool(st.voice.cfg.get("on")),
                                       "stage": st.pn.live.get("track"), "game": st.pn.live.get("game"), "d": round(st.pn.live.get("dist") or 0)})
            if p == "/api/macros":                         # macros vocales : catalogue, touches, dernier resultat
                return self.send(200, st.macros.state() if getattr(st, "macros", None) else {"cfg": {"enabled": False}, "macros": []})
            if p == "/api/ing":                            # ingenieur en direct : etat
                return self.send(200, st.ing.state() if getattr(st, "ing", None) else {"on": False, "status": "indisponible"})
            if p == "/api/countdown":                      # depart au frein a main : reglages + etat
                cd0 = getattr(st, "cd", None)
                return self.send(200, cd0.out() if cd0 else {"error": "indisponible"})
            if p == "/api/notes":                          # enregistrement de ta voix + envoi a Pacenote Pal
                rn = getattr(st.pn, "real", None)
                cfg0 = load_json(os.path.join(BASE, "pacenote_pal.json"), {}) or {}
                import realnotes as _rn
                d0 = cfg0.get("dir") if cfg0.get("dir") and os.path.isfile(os.path.join(cfg0["dir"], "PacenotePal.exe")) else next(iter(_rn.pnp_dirs(BASE)), "")
                return self.send(200, {"pnp": d0, "last": cfg0.get("last"), "pack": {"ok": bool(rn and rn.ok)}})
            if p == "/api/pacenotes/pack":                 # vraies notes (pack) : speciales + avancement de ta voix
                rn = getattr(st.pn, "real", None)
                if not rn:
                    return self.send(200, {"ok": False})
                q0 = parse_qs(urlparse(self.path).query)
                if (q0.get("reload") or [""])[0]:
                    rn.load()
                    st.pn.real_install()
                o0 = rn.status()
                o0["packOn"] = bool(st.voice.cfg.get("packOn"))
                return self.send(200, o0)
            if p == "/api/pacenotes/pack/stage":
                rn = getattr(st.pn, "real", None)
                j0 = rn and rn.stage((parse_qs(urlparse(self.path).query).get("name") or [""])[0])
                return self.send(200 if j0 else 404, j0 or {"error": "spéciale introuvable"})
            if p == "/api/pacenotes/phrase":               # ?id=  ta voix (ou ?pack=1 : la voix du pack, mot par mot)
                rn = getattr(st.pn, "real", None)
                q0 = parse_qs(urlparse(self.path).query)
                pid = (q0.get("id") or [""])[0]
                fs = (rn.files([pid]) if (q0.get("pack") or [""])[0] else [rn.clip(pid)]) if rn else []
                fs = [f for f in fs if f]
                if not fs:
                    return self.send(404, {"error": "pas d'enregistrement"})
                data0 = analysis.Voice.join(fs, 30, 1.0) if len(fs) > 1 or (q0.get("pack") or [""])[0] else open(fs[0], "rb").read()
                return self.send(200, data0 or b"", "audio/wav")
            if p == "/api/pacenotes/clip":                 # ta voix pour une note (reco au micro)
                cp = st.pn.clip_path((q.get("k") or [""])[0], (q.get("f") or [""])[0])
                if not cp:
                    return self.send(404, {"error": "introuvable"})
                body = open(cp, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(body)))
                self.cors()
                self.end_headers()
                return self.wfile.write(body)
            if p == "/api/stages":                         # Mode Rally : speciales -> voitures -> runs (meilleur / dernier)
                return self.send(200, analysis.stages(os.path.join(BASE, "telemetry")))
            if p == "/api/analysis/list":
                return self.send(200, analysis.listing(os.path.join(BASE, "telemetry")))
            if p == "/api/analysis":
                a_, b_ = (q.get("a") or [""])[0], (q.get("b") or [""])[0]
                try:
                    return self.send(200, analysis.compare(os.path.join(BASE, "telemetry"), a_, b_, float((q.get("lock") or ["540"])[0] or 540)))
                except Exception as e:
                    return self.send(200, {"error": "Analyse impossible : %s" % e})
            if p == "/api/tele/sessions":                 # tours (circuits) + speciales (rallye)
                return self.send(200, st.laps.sessions() + st.laps.run_sessions())
            if p == "/api/tele/lap":
                sid_ = qv(q, "s") or ""
                lap = st.laps.run_lap(qv(q, "f") or "") if sid_.startswith("run-") else st.laps.lap(sid_, qv(q, "f"))
                return self.send(200 if lap else 404, lap or {"error": "introuvable"})
            # ---- videos
            if p == "/api/capture":
                return self.send(200, st.cap.status())
            if p == "/api/capture/audio":
                return self.send(200, st.cap.audio_devices())
            if p == "/api/capture/diag":
                return self.send(200, st.cap.diag())
            if p == "/api/capture/probe":
                return self.send(200, st.cap.probe(force=True))
            if p == "/api/webcams":                        # webcams : liste + reglages
                wc = getattr(st.cap, "webcams", None)
                if wc and qv(q, "refresh"):
                    wc.devices(True)
                return self.send(200, wc.state() if wc else {"ok": False, "devices": []})
            if p == "/api/studio/cfg":
                try:
                    with open(os.path.join(BASE, "studio.json"), encoding="utf-8") as f:
                        return self.send(200, json.load(f))
                except Exception:
                    return self.send(200, {})
            if p == "/api/studio":                          # le Studio en direct verifie que RSIM sait recevoir ses videos
                sd = getattr(st.cap, "studio", None)
                return self.send(200, {"ok": bool(sd), "folder": getattr(st.cap, "folder", "")})
            if p == "/api/montage/preview":                # vue telephone : image d'apercu du montage
                mt = getattr(st.cap, "montage", None)
                img, err = mt.preview(os.path.basename(qv(q, "f") or "")) if mt else (None, "?")
                return self.send(200, img, "image/jpeg") if img else self.send(400, {"error": err})
            if p == "/api/montage/phone":                  # infos de la video du telephone d'un enregistrement
                mt = getattr(st.cap, "montage", None)
                return self.send(200, mt.phone_info(os.path.basename(qv(q, "f") or "")) if mt else {})
            if p == "/api/montage/mask":                   # zone peinte d'une webcam (cockpit reel)
                mt = getattr(st.cap, "montage", None)
                mp = mt.mask_path(qv(q, "id") or "") if mt else ""
                if not mp or not os.path.isfile(mp):
                    return self.send(404, {"error": "?"})
                with open(mp, "rb") as f:
                    return self.send(200, f.read(), "image/png")
            if p == "/api/montage":                        # disposition + montages en cours
                mt = getattr(st.cap, "montage", None)
                return self.send(200, dict(mt.get(), jobs=mt.status()) if mt else {"ok": False})
            if p == "/api/webcams/options":                # resolutions / cadences d'une webcam
                wc = getattr(st.cap, "webcams", None)
                return self.send(200, wc.options(qv(q, "n") or "") if wc else [])
            if p == "/api/webcam.mjpg":                    # apercu en direct d'une webcam avec ses reglages
                wc = getattr(st.cap, "webcams", None)
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.cors()
                self.end_headers()
                def w_(b):
                    try:
                        self.wfile.write(b); self.wfile.flush(); return True
                    except Exception:
                        return False
                if wc:
                    wc.preview(qv(q, "n") or "", w_, raw=qv(q, "raw") != "0")
                return
            if p == "/api/videos":
                return self.send(200, st.cap.list())
            if p == "/api/video":
                path = st.cap.safe(qv(q, "f"))
                j = os.path.splitext(path)[0] + ".json" if path else ""
                return self.send(200, load_json(j, {})) if j and os.path.isfile(j) else self.send(404, {"error": "?"})
            if p.startswith("/media/"):
                return self.media(p[7:], "dl" in q)
            if p.startswith("/photo/"):
                return self.media(p[7:], "dl" in q, photo=True)
            if p == "/api/launchers":
                return self.send(200, [{"id": x["id"], "name": x["name"], "sim": x.get("sim", True)} for x in launchers()])
            if p == "/api/photos":
                return self.send(200, st.cap.photo_list())
            return self.static(p.lstrip("/"))

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            u = urlparse(self.path)
            if u.path == "/api/simhub/sources":        # ce qu'on peut reinstaller (SimHub installe, .simhubdash du PC, sauvegarde RSC)
                try:
                    return self.send(200, {"ok": True, "list": shimport.find_sources(SIMHUB)})
                except Exception as e:
                    return self.send(200, {"ok": False, "error": str(e), "list": []})
            if u.path == "/api/simhub/reinstall":      # {items:[{src, kind}]}
                b = json.loads(self.rfile.read(n) or b"{}")
                ok, bad = [], []
                os.makedirs(SIMHUB, exist_ok=True)
                for it in (b.get("items") or [])[:200]:
                    try:
                        info = shimport.import_source(SIMHUB, it.get("src", ""), it.get("kind", ""))
                        ok.append(info.get("title") or "?")
                    except Exception as e:
                        bad.append("%s : %s" % (os.path.basename(str(it.get("src", "")).split("|")[-1]), e))
                st.dash_rev += 1
                return self.send(200, {"ok": True, "done": ok, "errors": bad})
            if u.path == "/api/simhub/import":         # dashboard SimHub (.simhubdash ou .zip) envoye tel quel
                q = parse_qs(u.query)
                match = [m.strip() for m in (q.get("match") or [""])[0].split(",") if m.strip()] or None
                try:
                    infos, fonts, errs = shimport.import_any(self.rfile.read(n), SIMHUB, match=match, fname=(q.get("name") or [""])[0])
                    gm = (q.get("game") or [""])[0]
                    if gm:                                 # jeu choisi a l'import
                        infos = [shimport.set_game(SIMHUB, i["id"], gm) for i in infos]
                except Exception as e:
                    return self.send(400, {"ok": False, "error": "Import impossible : %s" % e})
                for info in infos:
                    print("  > Dash SimHub importe :", info["title"], info["screens"])
                if fonts:
                    print("  > Polices SimHub ajoutees :", ", ".join(fonts))
                return self.send(200, {"ok": True, "dash": infos[0] if infos else None, "dashes": infos, "fonts": fonts, "errors": errs})
            if u.path == "/api/screencap":             # {delay} : capture du jeu dans N s (le temps de revenir dans le jeu)
                b = json.loads(self.rfile.read(n) or b"{}")
                dl = max(0, min(60, int(b.get("delay") or 0)))

                def run_cap():
                    st.capbusy = True
                    try:
                        time.sleep(dl)
                        screen_capture(st)
                    finally:
                        st.capbusy = False
                threading.Thread(target=run_cap, daemon=True).start()
                return self.send(200, {"ok": True, "delay": dl})
            if u.path == "/api/winfs":                 # {on} : fenetre RSIM du PC en plein ecran (apercu de l'editeur)
                b = json.loads(self.rfile.read(n) or b"{}")
                fn = APP.get("fullscreen")
                return self.send(200, {"ok": bool(fn), "on": fn(b.get("on")) if fn else False})
            if u.path == "/api/overlays":              # {do: add|del|up|down|set|place, id, ...}
                b = json.loads(self.rfile.read(n) or b"{}")
                if b.get("do") == "place":
                    st.course.set({"unlock": bool(b.get("on"))})
                    return self.send(200, {"ok": True})
                r = st.dov.set(b)
                return self.send(200, r)
            if u.path == "/api/radio":                 # {do: play|stop|next, id, genre, volume, favGenre, addNamed, delNamed, addCustom, delCustom}
                rd = getattr(st, "radio", None)
                b = json.loads(self.rfile.read(n) or b"{}")
                if not rd:
                    return self.send(503, {"ok": False})
                out = rd.set(b)
                if (b.get("addNamed") or b.get("delNamed") or b.get("addCustom")) and getattr(st.ing, "on", False):
                    def _re():                                  # nouveaux noms a reconnaitre : micro relance avec la grammaire a jour
                        try:
                            st.ing.stop(); time.sleep(0.5); st.ing.start()
                        except Exception:
                            pass
                    threading.Thread(target=_re, daemon=True).start()
                return self.send(200, out)
            if u.path == "/api/acserver":              # {do: set|start|stop|firewall, cfg, preset, save, load, delete}
                sv = getattr(st, "acsrv", None)
                b = json.loads(self.rfile.read(n) or b"{}")
                if not sv:
                    return self.send(503, {"ok": False})
                d = b.get("do")
                try:
                    if d == "start":
                        if b.get("cfg"):
                            sv.set(b)
                        r = sv.start()
                    elif d == "stop":
                        r = sv.stop()
                    elif d == "firewall":
                        r = sv.firewall()
                    else:
                        r = {"ok": True}
                        sv.set(b)
                    return self.send(200, dict(sv.out(), result=r))
                except Exception as e:
                    return self.send(500, {"ok": False, "error": str(e)})
            if u.path == "/api/coach":                 # {do: cfg, lock, rim, n}
                co = getattr(st, "coach", None)
                b = json.loads(self.rfile.read(n) or b"{}")
                if not co:
                    return self.send(503, {"ok": False})
                return self.send(200, co.set_cfg(b) if b.get("do") == "cfg" else {"ok": False})
            if u.path == "/api/training":              # {do: choose, disc} | {do: tick, i}
                tr = getattr(st, "train", None)
                b = json.loads(self.rfile.read(n) or b"{}")
                if not tr:
                    return self.send(503, {"ok": False})
                return self.send(200, tr.choose(b.get("disc")) if b.get("do") == "choose" else tr.tick(b.get("i", 0)) if b.get("do") == "tick" else {"ok": False})
            if u.path == "/api/ac":                    # espace Assetto Corsa : {do: gfx|neck|ffb|keys|test|mod|session_*|backup|restore|undo|voice|launch}
                ac = getattr(st, "ac", None)
                if not ac:
                    return self.send(503, {"ok": False, "error": "indisponible"})
                b = json.loads(self.rfile.read(n) or b"{}")
                do = b.get("do")
                try:
                    hz = devices.pc_scan().get("hz")
                    if do == "gfx":
                        r = ac.gfx_apply(b.get("mode", "bal"), hz)
                    elif do == "neck":
                        r = ac.neck_apply(b.get("on"), b.get("preset"), b.get("mul"))
                    elif do == "ffb":
                        r = ac.ffb_apply(b.get("style", "gt3"), b.get("over"))
                    elif do == "keys":
                        r = ac.keys_assign()
                    elif do == "test":
                        r = ac.test(b.get("id"))
                    elif do == "mod":
                        r = ac.mod_install(b.get("name"))
                    elif do == "session_save":
                        r = ac.session_save(b.get("name"))
                    elif do == "session_launch":
                        r = ac.session_launch(b.get("id"))
                    elif do == "session_del":
                        r = ac.session_delete(b.get("id"))
                    elif do == "backup":
                        r = ac.backup_now()
                    elif do == "restore":
                        r = ac.backup_restore(b.get("name"))
                    elif do == "undo":
                        r = ac.undo(b.get("name"))
                    elif do == "voice":
                        ac.cfg["voice"] = bool(b.get("on"))
                        ac._save()
                        r = {"ok": True}
                    elif do == "launch":
                        lid = "cm" if any(x["id"] == "cm" for x in launchers()) else "steam" + acsuite.APPID
                        r = {"ok": bool(launch(lid))}
                    else:
                        r = {"ok": False, "error": "action inconnue"}
                except Exception as e:
                    r = {"ok": False, "error": str(e)}
                return self.send(200, r)
            if u.path == "/api/optimize":              # reglages auto d'un jeu : appliquer / restaurer
                b = json.loads(self.rfile.read(n) or b"{}")
                gname = b.get("game") or "Le Mans Ultimate"
                if gname != "Le Mans Ultimate":
                    try:
                        if gname not in optimize.GAMES:
                            r = {"ok": False, "error": "jeu non pris en charge"}
                        elif b.get("do") == "gfx":
                            pc = devices.pc_scan()
                            r = optimize.game_apply(gname, pc.get("tier", 2), b.get("mode") or "bal", pc.get("hz"))
                        elif b.get("do") == "restore":
                            r = optimize.game_restore(gname, b.get("backup"))
                        else:
                            r = {"ok": False, "error": "action inconnue"}
                    except Exception as e:
                        r = {"ok": False, "error": str(e)}
                    if r.get("ok"):
                        print("  > Réglages %s :" % gname, b.get("do"), r)
                    return self.send(200, r)
                if not hasattr(st, "sims"):
                    st.sims = devices.installed_sims(steam_games())
                d = optimize.lmu_dir(st.sims)
                if not d:
                    return self.send(200, {"ok": False, "error": "Le Mans Ultimate introuvable"})
                try:
                    if b.get("do") == "gfx":
                        pc = devices.pc_scan()
                        r = optimize.lmu_apply_gfx(d, pc.get("tier", 2), b.get("mode") or "bal", pc.get("hz"))
                    elif b.get("do") == "keys":
                        box = json.loads(json.dumps(st.dashes.get("bbg_lmu") or {}))
                        r, box = optimize.lmu_keys_apply(d, box)
                        if box and r.get("box"):
                            st.save_dash(box)                  # copie perso de la box LMU (le modele d'origine ne bouge pas)
                    elif b.get("do") == "restore":
                        r = optimize.lmu_restore(d, b.get("backup"))
                    else:
                        r = {"ok": False, "error": "action inconnue"}
                except Exception as e:
                    r = {"ok": False, "error": str(e)}
                if r.get("ok"):
                    print("  > Réglages LMU :", b.get("do"), r)
                return self.send(200, r)
            if u.path == "/api/logos/import":          # d269 : pack de logos glisse-depose (zip : index.json + cars/ sponsors/ stickers/, ou images en vrac)
                return self.send(200, import_logos(self.rfile.read(n), unquote(self.headers.get("X-Name") or "")))
            if u.path == "/api/devices":               # gestion des appareils depuis le PC
                b = json.loads(self.rfile.read(n) or b"{}")
                a = b.get("action")
                if a == "setup":
                    st.devs.setup(b.get("count", 1))
                elif a == "add":
                    st.devs.add(b.get("role"))
                elif a == "update":
                    if not st.devs.update(str(b.get("code")), b):
                        return self.send(404, {"ok": False})
                elif a == "delete":
                    st.devs.delete(str(b.get("code")))
                elif a == "auto":                          # d266 : l'appli du telephone s'inscrit toute seule (une fois, reconnue par son uid)
                    return self.send(200, {"ok": True, "code": st.devs.auto(str(b.get("uid") or "")[:40], str(b.get("kind") or ""), self.client_address[0])["code"]})
                elif a == "pages":                         # d289 : liste de dashs d'un ecran pour un jeu ("*" = Auto)
                    if not st.devs.set_pages(str(b.get("code")), b.get("game") or "*", b.get("list") or []):
                        return self.send(404, {"ok": False})
                    st.dash_rev += 1
                elif a == "page":                          # un telephone tourne la page de son appareil
                    st.devs.pages[str(b.get("code"))] = [int(b.get("page") or 0), time.time()]
                    return self.send(200, {"ok": True})
                return self.send(200, {"ok": True, "devices": st.devs.listing()})
            if u.path == "/api/simhub/delete":         # retire un dash SimHub de la bibliotheque (deplace dans simhub_corbeille, recuperable)
                b = json.loads(self.rfile.read(n) or b"{}")
                did = os.path.basename(str(b.get("id", "")).replace("sh:", "", 1))
                src = os.path.join(SIMHUB, did)
                if not did or not os.path.isdir(src):
                    return self.send(404, {"ok": False, "error": "dash introuvable"})
                bin_ = os.path.join(BASE, "simhub_corbeille")
                os.makedirs(bin_, exist_ok=True)
                dst = os.path.join(bin_, did)
                if os.path.exists(dst):
                    dst += "_" + str(int(time.time()))
                shutil.move(src, dst)
                st.dash_rev += 1
                return self.send(200, {"ok": True})
            if u.path == "/api/simhub/game":           # range un dash SimHub dans un jeu
                b = json.loads(self.rfile.read(n) or b"{}")
                try:
                    shimport.set_game(SIMHUB, b.get("id", ""), b.get("game", ""))
                except Exception as e:
                    return self.send(400, {"ok": False, "error": str(e)})
                return self.send(200, {"ok": True})
            if u.path in ("/api/idle/upload", "/api/idle/delete"):   # images de l'ecran d'attente
                q = parse_qs(u.query)
                fp = idle_path((q.get("game") or [""])[0], (q.get("name") or [""])[0])
                if not fp:
                    return self.send(400, {"ok": False, "error": "fichier ou jeu invalide (png, jpg, webp, gif)"})
                data = self.rfile.read(n)
                if u.path.endswith("delete"):
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
                    return self.send(200, {"ok": True})
                if n > 40 * 1024 * 1024:
                    return self.send(400, {"ok": False, "error": "image trop lourde (40 Mo max)"})
                if (q.get("logo") or [""])[0] == "1":       # logo du jeu : remplace l'ancien
                    gdir = os.path.dirname(fp)
                    for f in os.listdir(gdir) if os.path.isdir(gdir) else []:
                        if f.lower().startswith("_logo."):
                            try: os.remove(os.path.join(gdir, f))
                            except OSError: pass
                    fp = os.path.join(gdir, "_logo" + os.path.splitext(fp)[1].lower())
                base, ext = os.path.splitext(fp); k = 2
                while os.path.exists(fp):
                    fp = "%s_%d%s" % (base, k, ext); k += 1
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                with open(fp, "wb") as f:
                    f.write(data)
                return self.send(200, {"ok": True, "file": os.path.basename(fp)})
            if u.path == "/api/simhub/layout":          # reperes RSIM deplaces a la main sur le dash -> rsim.json
                did = (parse_qs(u.query).get("id") or [""])[0]
                fp = os.path.normpath(os.path.join(SIMHUB, did, "rsim.json"))
                if not did or not fp.startswith(SIMHUB) or not os.path.isfile(fp):
                    return self.send(404, {"ok": False})
                try:
                    body = json.loads(self.rfile.read(n) or b"{}")
                    info = load_json(fp, {})
                    pos = {it["n"]: it for it in body.get("items", []) if it.get("n")}
                    for its in (info.get("add") or {}).values():
                        for it in its:
                            if it.get("n") in pos:
                                it["x"], it["y"] = int(pos[it["n"]]["x"]), int(pos[it["n"]]["y"])
                                if isinstance(pos[it["n"]].get("pts"), list):     # positions du point de la molette
                                    it["pts"] = [[int(p[0]), int(p[1])] for p in pos[it["n"]]["pts"]][:12]
                    save_json(fp, info)
                    return self.send(200, {"ok": True})
                except Exception as e:
                    return self.send(400, {"ok": False, "error": str(e)})
            if u.path == "/api/studio/log":               # messages de la page Studio (erreurs, cadence) -> rsim.log pour le diagnostic
                try:
                    print("  > Studio (page) :", self.rfile.read(min(n, 2000)).decode("utf-8", "replace").strip()[:500])
                except Exception:
                    pass
                return self.send(200, {"ok": True})
            if u.path == "/api/studio/cfg":               # reglages du Studio (communs a toutes les fenetres / navigateurs)
                b = self.rfile.read(n)
                try:
                    json.loads(b.decode("utf-8"))
                    with open(os.path.join(BASE, "studio.json"), "wb") as f:
                        f.write(b)
                    return self.send(200, {"ok": True})
                except Exception:
                    return self.send(400, {"ok": False})
            if u.path in ("/api/studio/chunk", "/api/studio/end"):   # video du Studio en direct envoyee par morceaux
                sd = getattr(st.cap, "studio", None)
                qq = parse_qs(u.query)
                sid = (qq.get("id") or [""])[0]
                if not sd:
                    return self.send(503, {"ok": False})
                if u.path == "/api/studio/end" and qq.get("open"):   # ouvrir le Studio dans sa fenetre « jamais en pause »
                    self.rfile.read(n)
                    return self.send(200, sd.open_window(BASE, PORT[0]))
                if u.path == "/api/studio/end":
                    self.rfile.read(n)
                    return self.send(200, sd.end(sid))
                return self.send(200, {"ok": sd.chunk(sid, (qq.get("ext") or ["webm"])[0], self.rfile.read(n))})
            if u.path == "/api/montage/phone":         # video du telephone envoyee telle quelle (gros fichier, par morceaux)
                mt = getattr(st.cap, "montage", None)
                qq = parse_qs(u.query)
                if not mt:
                    return self.send(503, {"ok": False})
                return self.send(200, mt.phone_upload(os.path.basename((qq.get("f") or [""])[0]), (qq.get("ext") or ["mp4"])[0], self.rfile, n))
            if u.path == "/api/montage/frames":        # images du dash (PNG a la suite) dessinees par dashrender.html
                mt = getattr(st.cap, "montage", None)
                ok = bool(mt) and mt.feed((parse_qs(u.query).get("f") or [""])[0], self.rfile.read(n))
                return self.send(200 if ok else 409, {"ok": ok})
            if u.path == "/api/video/upload":          # montage envoye par l'appli (donnees brutes)
                name = (parse_qs(u.query).get("name") or ["montage.webm"])[0]
                return self.send(200, {"ok": True, "file": st.cap.video_save(name, self.rfile.read(n))})
            try:
                data = json.loads(self.rfile.read(n) or b"{}")
            except Exception:
                return self.send(400, {"error": "json"})
            p = urlparse(self.path).path
            if p == "/api/voices/preset":                  # creer / renommer un preset {id?, name, game, author}
                return self.send(200, st.voice.save_preset(data))
            if p == "/api/voices/clip":                    # {id, key, wav: base64} ou {id, key, delete: true}
                j = st.voice.del_clip(data.get("id"), data.get("key")) if data.get("delete") else \
                    st.voice.save_clip(data.get("id"), data.get("key"), data.get("wav") or "")
                return self.send(200 if j else 400, j or {"error": "Enregistrement refusé"})
            if p == "/api/voices/delete":
                st.voice.delete(data.get("id"))
                return self.send(200, {"ok": True})
            if p == "/api/voices/cfg":                     # {on, active: {jeu: preset}, lead, minlead}
                return self.send(200, st.voice.save_cfg(data))
            if p == "/api/voices/test":                    # fait dire une note sur le PC {id, text}
                n = st.voice.say(data.get("id"), analysis.note_keys(data.get("text", "")))
                return self.send(200, {"ok": n > 0, "clips": n})
            if p == "/api/voices/import":                  # {zip: base64, name?}
                try:
                    return self.send(200, st.voice.import_zip(base64.b64decode((data.get("zip") or "").split(",", 1)[-1]), data.get("name")))
                except Exception as e:
                    return self.send(400, {"error": "Import impossible : %s" % e})
            if p == "/api/app/quit" and LITE and not data.get("force"):   # RSIM Dash leger : on reste (l'editeur s'ouvre dessus)
                return self.send(200, {"ok": False, "lite": True})
            if p == "/api/app/quit" and self.client_address[0] in ("127.0.0.1", "::1"):   # la fenetre RSIM reprend la main
                threading.Timer(0.3, lambda: os._exit(0)).start()
                return self.send(200, {"ok": True})
            if p == "/api/overlay":                         # reglages de l'overlay (style, taille, opacite, position, verrou)
                return self.send(200, overlay_set(st, data))
            if p == "/api/pacenotes/build":                # (re)faire les notes d'une speciale depuis le meilleur run
                j = st.pn.build(data.get("game", ""), data.get("track", ""), keep_edits=not data.get("reset"))
                return self.send(200 if j else 404, dict(j, key=st.pn.key(data.get("game", ""), data.get("track", ""))) if j else {"error": "Aucun run complet sur cette spéciale"})
            if p == "/api/pacenotes/phrase":               # {id, wav: base64 | ""} : ta voix pour une phrase (sert dans toutes les speciales)
                rn = getattr(st.pn, "real", None)
                wav = base64.b64decode(str(data.get("wav") or "").split(",")[-1]) if data.get("wav") else b""
                ok = bool(rn and rn.set_clip(data.get("id", ""), wav if wav[:4] == b"RIFF" else b""))
                return self.send(200 if ok else 404, {"ok": ok, "done": rn.status()["done"] if rn else 0})
            if p in ("/api/countdown/cfg", "/api/countdown/learn", "/api/countdown/test"):
                cd0 = getattr(st, "cd", None)
                if not cd0:
                    return self.send(404, {"error": "indisponible"})
                if p.endswith("/learn"):
                    cd0.start_learn()
                elif p.endswith("/test"):
                    cd0.play(time.time() - float(cd0.cfg.get("lead", 5.5)) + 5.3)
                else:
                    cd0.save(data)
                return self.send(200, cd0.out())
            if p == "/api/notes/pnp":                      # ta voix -> voix « RSIM » de Pacenote Pal
                import realnotes as _rn
                rn = getattr(st.pn, "real", None)
                cfg0 = load_json(os.path.join(BASE, "pacenote_pal.json"), {}) or {}
                dd = data.get("dir") or cfg0.get("dir") or next(iter(_rn.pnp_dirs(BASE)), "")
                r0 = _rn.pnp_export(rn, dd) if rn else {"ok": False, "error": "pack de notes introuvable"}
                if r0.get("ok"):
                    save_json(os.path.join(BASE, "pacenote_pal.json"), {"dir": dd, "last": r0})
                return self.send(200, r0)
            if p == "/api/pacenotes/pack/apply":           # remet les vraies notes sur les speciales deja roulees
                rn = getattr(st.pn, "real", None)
                n0 = 0
                for it in st.pn.listing():
                    try:
                        if st.pn.real_apply(it.get("game"), it.get("track"), force=True):
                            n0 += 1
                    except Exception:
                        pass
                return self.send(200, {"ok": True, "n": n0})
            if p == "/api/pacenotes/geo":                  # nos propres notes depuis le trace exact de la speciale (AC Rally)
                j = st.pn.build_geo(data.get("game", ""), data.get("track", ""), keep_edits=not data.get("reset"))
                return self.send(200 if j else 404, dict(j, key=st.pn.key(data.get("game", ""), data.get("track", ""))) if j else
                                 {"error": "Tracé exact pas encore disponible pour cette spéciale (lance-la une fois en jeu)"})
            if p == "/api/pacenotes/edit":
                j = st.pn.edit(data.get("k", ""), data.get("id"), data.get("text"), bool(data.get("restore")), bool(data.get("delete")), data.get("add"), data.get("wx"))
                return self.send(200 if j else 404, dict(j, key=data.get("k")) if j else {"error": "introuvable"})
            if p == "/api/pacenotes/wx":                   # meteo des notes : auto (jeu) / dry / damp / wet / snow
                return self.send(200, st.pn.set_wx(data.get("sel", "auto")))
            if p == "/api/pacenotes/game/import":         # fichiers DT_Pacenote*.uasset envoyes depuis la page (base64)
                fs = []
                for f in (data.get("files") or [])[:400]:
                    try:
                        fs.append((str(f.get("name", "")), base64.b64decode((f.get("b64") or "").split(",", 1)[-1])))
                    except Exception:
                        pass
                return self.send(200, st.pn.game_import(fs))
            if p == "/api/pacenotes/game/scan":           # cherche les exports FModel sur le PC (Bureau, Telechargements, Documents...)
                return self.send(200, st.pn.game_scan())
            if p == "/api/pacenotes/game/apply":
                j = st.pn.game_apply(data.get("game", ""), data.get("track", ""), data.get("table", ""))
                return self.send(200 if j else 404, dict(j, key=st.pn.key(data.get("game", ""), data.get("track", ""))) if j else {"error": "Table introuvable"})
            if p == "/api/pacenotes/clip":                 # {k, id, wav: base64} : re-enregistrer ta voix pour une note
                try:
                    wav = base64.b64decode((data.get("wav") or "").split(",", 1)[-1])
                except Exception:
                    wav = b""
                j = st.pn.set_clip(data.get("k", ""), int(data.get("id") or 0), wav if wav[:4] == b"RIFF" else b"")
                return self.send(200 if j else 400, dict(j, key=data.get("k")) if j else {"error": "Enregistrement refusé"})
            if p == "/api/ing":                            # {on, auto, pid}
                ren = {"on": "ingOn", "auto": "ingAuto", "brief": "ingBrief", "briefItems": "ingBriefItems", "pid": "ingPid", "mic": "micName", "voice": "ingVoice", "ttsVoice": "ttsVoice", "ttsRate": "ttsRate", "engine": "ttsEngine", "piper": "ttsPiper", "radio": "ttsRadio", "wake": "ingWake", "dashes": "ingDashes", "volume": "ingVolume"}
                st.voice.save_cfg({ren[k_]: data[k_] for k_ in ren if k_ in data})
                if "volume" in data:
                    import tts as _tts
                    _tts.VOL[0] = float(st.voice.cfg.get("ingVolume", 1.0))
                if getattr(st, "ing", None) and st.ing.tts and any(k_ in data for k_ in ("ttsVoice", "ttsRate", "engine", "piper", "radio")):
                    c_ = st.voice.cfg
                    st.ing.tts.set(c_.get("ttsVoice"), c_.get("ttsRate", 0), c_.get("ttsEngine"), c_.get("ttsPiper"), c_.get("ttsRadio", False))
                if data.get("install") and getattr(st, "ing", None) and st.ing.tts:     # telecharger la voix naturelle (Piper)
                    vid_ = data.get("piper") or st.voice.cfg.get("ttsPiper") or "tom"
                    st.voice.save_cfg({"ttsEngine": "piper", "ttsPiper": vid_})
                    st.ing.tts.set(engine="piper", pvoice=vid_)
                    st.ing.tts.install(vid_)
                if data.get("sample") and getattr(st, "ing", None):          # « entendre un message de course » avec la voix choisie
                    st.ing.say(["i_m_bon_rythme"], prio=4)
                if data.get("subTest") and getattr(st, "ing", None):         # essai de l'overlay radio
                    st.ing.say(["#Box ce tour, on remet de l'essence. Tu es en position 4, la voiture devant est à 1,2 seconde."], prio=4)
                if data.get("briefTest") and getattr(st, "ing", None):        # rejouer le briefing de la seance en cours
                    st.ing.brief(force=True)
                if data.get("ttsTest") and getattr(st, "ing", None) and st.ing.tts:     # essai de la voix Windows
                    st.ing.tts.say(str(data["ttsTest"])[:200])
                if ("mic" in data or "wake" in data or "dashes" in data) and getattr(st, "ing", None):          # autre micro / autre mot d'appel : on relance l'ecoute
                    st.ing.stop()
                    st.ing.retry = 0.0
                return self.send(200, st.ing.state() if getattr(st, "ing", None) else {})
            if p == "/api/pithouse/export":                # {name, params, game} -> Bureau/ffb-RSIM/<nom>.mzpreset (a importer dans Pit House)
                try:
                    return self.send(200, pithouse.export(data.get("name"), data.get("params") or {}, data.get("game")))
                except Exception as e:
                    return self.send(400, {"error": str(e)})
            if p == "/api/rigs":                           # {do: apply|read|save|reset, game, cat, vals}
                d_ = data.get("do")
                if d_ == "apply":
                    return self.send(200, st.rigs.apply(data.get("game"), data.get("cat")))
                if d_ == "read":
                    return self.send(200, st.moza.read())
                if d_ == "save":
                    return self.send(200, st.rigs.set_over(data.get("game"), data.get("cat"), data.get("vals") or {}))
                if d_ == "reset":
                    return self.send(200, st.rigs.set_over(data.get("game"), data.get("cat"), None))
                if d_ == "sdk":                            # relance Pit House en mode SDK puis reconnecte
                    return self.send(200, st.moza.pithouse_sdk())
                return self.send(400, {"error": "action inconnue"})
            if p == "/api/course":                         # {brief?, bar?, barStyle?, ..., test?, dismiss?}
                return self.send(200, st.course.set(dict(data, frame=st.frame or {})))
            if p == "/api/sub":                            # {on?, locked?, pos?, scale?, data?, hold?, x?, y?}
                return self.send(200, sub_set(st, data))
            if p == "/api/ffbstate":                       # {S?, sel?, on?, locked?, auto?, pos?, scale?}
                return self.send(200, ffb_state_set(st, data))
            if p in ("/api/ffbpresets", "/api/ffbpresets/delete"):   # {id, name, game, car, force, f, p} | {id}
                l = load_json(FFBP_FILE, [])
                l = [x for x in (l if isinstance(l, list) else []) if isinstance(x, dict) and x.get("id") != data.get("id")]
                if p == "/api/ffbpresets":
                    if not str(data.get("name", "")).strip() or not data.get("game"):
                        return self.send(400, {"error": "Nom et jeu requis"})
                    l.append({k_: data.get(k_) for k_ in ("id", "name", "game", "car", "force", "method", "f", "p", "eqMan", "curveMan", "at")})
                save_json(FFBP_FILE, l)
                return self.send(200, l)
            if p == "/api/ing/ask":                        # {text} : question tapee (test)
                qid = st.ing.ask(data.get("text", "")) if getattr(st, "ing", None) else None
                return self.send(200, {"q": qid})
            if p == "/api/pacenotes/name":                 # {k, name} : ton nom pour la speciale
                j = st.pn.rename(data.get("k", ""), data.get("name", ""))
                return self.send(200 if j else 404, dict(j, key=data.get("k")) if j else {"error": "Spéciale introuvable"})
            if p == "/api/pacenotes/game/shift":
                j = st.pn.game_shift(data.get("k", ""), data.get("m", 0))
                return self.send(200 if j else 404, dict(j, key=data.get("k")) if j else {"error": "Pas de notes du jeu sur cette spéciale"})
            if p == "/api/pacenotes/learn":                # {on, src: "mic" (ta reco) | "game" (copilote du jeu)}
                if data.get("on"):
                    if st.pn.learner:
                        if st.pn.learner.on and data.get("src") and data["src"] != st.pn.learner.src:
                            st.pn.learner.stop()
                        st.pn.learner.src = "mic" if data.get("src") == "mic" else "game"
                    st.pn.learn = True
                    if data.get("src") == "mic" and not st.voice.cfg.get("on"):
                        st.voice.save_cfg({"on": True})          # ta voix relira tes notes
                else:
                    st.pn.learn_stop()
                ok, why = st.pn.learner.available() if st.pn.learner else (False, "indisponible")
                return self.send(200, {"learn": st.pn.learn, "ok": ok, "why": why})
            if p == "/api/site/session":                  # le navigateur (connexion Google) depose la session pour la fenetre de l'appli
                if self.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
                    return self.send(403, {"error": "PC seulement"})
                if data.get("access_token") and data.get("refresh_token"):
                    SITE_SESSION["s"] = {"access_token": str(data["access_token"]), "refresh_token": str(data["refresh_token"]), "t": time.time()}
                return self.send(200, {"ok": True})
            if p == "/api/site/install":                 # {url, kind: rsc|simhub, name, games} : dash en ligne -> installe sur ce PC
                import urllib.request
                url = str(data.get("url") or "")
                if not re.match(r"^https://[a-z0-9-]+\.supabase\.co/storage/v1/object/public/rsc-dashs/", url):
                    return self.send(400, {"ok": False, "error": "adresse refusée"})
                try:
                    raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "RSC-Dashboard"}), timeout=60).read()
                except Exception as e:
                    return self.send(502, {"ok": False, "error": "Téléchargement impossible : %s" % e})
                if data.get("kind") == "simhub":
                    infos, fonts, errs = shimport.import_any(raw, SIMHUB, fname=re.sub(r"[^\w.\- ]", "_", data.get("name") or "dash") + ".simhubdash")
                    gm = (data.get("games") or [""])[0] if len(data.get("games") or []) == 1 else ""
                    if gm:
                        infos = [shimport.set_game(SIMHUB, i["id"], gm) for i in infos]
                    st.dash_rev += 1
                    return self.send(200, {"ok": bool(infos), "dashes": infos, "errors": errs})
                try:
                    dsh = json.loads(raw.decode("utf-8"))
                    assert isinstance(dsh, dict)
                except Exception:
                    return self.send(400, {"ok": False, "error": "fichier de dash invalide"})
                dsh["id"] = "web_" + re.sub(r"[^a-zA-Z0-9_-]", "_", (data.get("name") or dsh.get("name") or "dash"))[:40]
                dsh["name"] = data.get("name") or dsh.get("name") or "Dash en ligne"
                return self.send(200, {"ok": True, "id": st.save_dash(dsh)})
            if p == "/api/basedash":                     # {ids:[...], hide:true|false} | {restoreAll:true}
                hid = st.hidden_dash()
                if data.get("restoreAll"):
                    hid.clear()
                for i in data.get("ids") or []:
                    (hid.add if data.get("hide", True) else hid.discard)(str(i))
                save_json(HIDDEN_DASH, sorted(hid))
                return self.send(200, {"ok": True, "hidden": sorted(hid)})
            if p == "/api/assign":
                key = "%s|%s" % (data.get("game", ""), data.get("car", ""))
                if data.get("profile"):
                    st.assign[key] = data["profile"]
                else:
                    st.assign.pop(key, None)
                save_json(ASSIGN, st.assign)
                return self.send(200, {"ok": True})
            if p == "/api/dashboard":
                return self.send(200, {"ok": True, "id": st.save_dash(data)})
            if p == "/api/live":
                st.set_live(data.get("main"), data.get("pages"))
                return self.send(200, st.live_dash())
            if p == "/api/pcradio":                        # {do: play|stop|toggle, vol, name}
                do = data.get("do")
                if do == "toggle":
                    do = "stop" if st.pcradio.on else "play"
                if do == "play":
                    st.pcradio.play()
                elif do == "stop":
                    st.pcradio.stop()
                return self.send(200, st.pcradio.set(data))
            if p == "/api/topcam":
                return self.send(200, st.rearcam.top_set(data))
            if p == "/api/park":                           # radar de recul : {action: "touch" | "reset"} (calibration « je touche »)
                return self.send(200, st.rearcam.calib(data.get("action") or "touch"))
            if p == "/api/rearcam":                        # {x, y, w, h, mon, fps, q, flip, width, src, cw, ch, cfps, fov, back, height, pitch, cq, lod} | {install: 1}
                if data.get("install"):
                    return self.send(200, st.rearcam.install())
                return self.send(200, st.rearcam.set(data))
            if p == "/api/live/games":                     # pages par jeu reglees sur le telephone hors-ligne : {games: {jeu: {main, pages}}}
                for g, e in (data.get("games") or {}).items():
                    if not g or not isinstance(e, dict):
                        continue
                    main = e.get("main") or "auto"
                    pages = [x for x in (e.get("pages") or []) if x and x != "custom:__live"][:20]
                    if g == st.live.get("cur"):
                        st.live["main"] = main
                        st.set_live(pages=pages)
                    else:
                        st.live.setdefault("games", {})[g] = {"main": main, "pages": pages}
                save_json(LIVE_PATH, st.live)
                st.dash_rev += 1
                return self.send(200, st.live_games())
            if p == "/api/carphoto":                       # {game, car, data: "data:image/jpeg;base64,..."} | {game, car, delete: true} | {game, car, grab: true}
                return self.send(200, car_photo_set(st, data))
            if p == "/api/dashboard/delete":
                did = data.get("id", "")
                st.delete_dash(did)
                if did in st.dashes:                       # dash fourni avec l'appli : on le range dans les retires
                    st.hidden_dash().add("custom:" + did)
                    save_json(HIDDEN_DASH, sorted(st.hidden_dash()))
                    st.dash_rev += 1
                return self.send(200, {"ok": True})
            if p == "/api/account" and self.client_address[0] in ("127.0.0.1", "::1"):   # {access_token, refresh_token} : garde en memoire 5 min, jamais sur le disque
                ses = data.get("session") or {}
                if ses.get("access_token") and ses.get("refresh_token"):
                    ACCOUNT_HANDOFF.update(s={"access_token": ses["access_token"], "refresh_token": ses["refresh_token"]}, t=time.time())
                return self.send(200, {"ok": True})
            if p == "/api/fixtel":                         # bouton « Réparer » (nouvelle interface) : jeu lance sans telemetrie
                blocked, nod = telemetry_hint()
                g = (blocked or nod or idle_proc_game() or "").lower()
                if blocked:
                    threading.Thread(target=relaunch_admin, daemon=True).start()
                    return self.send(200, {"ok": True, "msg": "RSC se relance en administrateur (le jeu tourne en administrateur)."})
                if "wrc" in g:
                    return self.send(200, {"ok": True, "msg": telemetry.wrc_setup() + " — quitte et relance le jeu."})
                if "dirt" in g:
                    ok = dirt_udp_fix()
                    return self.send(200, {"ok": bool(ok), "msg": "Télémétrie DiRT activée — quitte et relance le jeu." if ok else "Réglage DiRT introuvable : lance le jeu une fois."})
                return self.send(200, {"ok": False, "msg": "Pour ce jeu, active sa télémétrie dans ses réglages (LMU = plugin, AMS2 = Project CARS 2, BeamNG = OutGauge port 4444)."})
            if p == "/api/action":
                try:
                    ok = st.action(data.get("action"))
                except Exception as e:
                    return self.send(400, {"error": str(e)})
                return self.send(200, {"ok": ok, "page": st.ui["page"], "override": st.ui["override"]})
            if p == "/api/tele/delete":
                return self.send(200, {"ok": st.laps.delete(data.get("s"), data.get("f"))})
            if p == "/api/tele/import":
                return self.send(200, {"ok": True, "s": st.laps.import_lap(data.get("lap"), data.get("owner"))})
            if p == "/api/webcams":                        # {name, cfg: {...}} : reglages d'une webcam
                wc = getattr(st.cap, "webcams", None)
                return self.send(200, wc.set(data.get("name") or "", data.get("cfg") or {}) if wc else {})
            if p == "/api/webcams/dialog":                 # reglages materiels (fenetre Windows de la webcam)
                wc = getattr(st.cap, "webcams", None)
                return self.send(200, wc.hw_dialog(data.get("name") or "") if wc else {"ok": False})
            if p == "/api/capture/install":
                return self.send(200, {"ok": st.cap.install_ffmpeg()})
            if p == "/api/capture/config":
                st.cap.save_cfg(data)
                st.apply_hotkeys()
                return self.send(200, st.cap.status())
            if p == "/api/input":          # telecommande : souris / texte
                try:
                    do_input(data)
                except Exception as e:
                    return self.send(200, {"ok": False, "error": str(e)})
                return self.send(200, {"ok": True})
            if p == "/api/photo/upload":
                return self.send(200, {"ok": True, "file": st.cap.photo_save(data.get("name"), data.get("data"), data.get("meta"))})
            if p == "/api/photo/delete":
                return self.send(200, {"ok": st.cap.photo_delete(data.get("f"))})
            if p == "/api/video/delete":
                return self.send(200, {"ok": st.cap.delete(data.get("f"))})
            if p in ("/api/montage", "/api/montage/start", "/api/montage/end", "/api/montage/mask", "/api/montage/phoneoff"):
                mt = getattr(st.cap, "montage", None)
                if not mt:
                    return self.send(503, {"ok": False})
                if p == "/api/montage/start":                  # {f} : refaire le montage d'une video
                    return self.send(200, {"ok": mt.start(os.path.basename(data.get("f") or ""), kind=data.get("kind") if data.get("kind") == "studio" else None)})
                if p == "/api/montage/phoneoff":               # {f, off} : decalage regle a la main / {f, sync: true} : recalage auto
                    f_ = os.path.basename(data.get("f") or "")
                    return self.send(200, mt.phone_sync(f_) if data.get("sync") else mt.phone_offset(f_, data.get("off", 0)))
                if p == "/api/montage/mask":                   # {id, png: dataURL}
                    return self.send(200, {"ok": mt.save_mask(data.get("id"), data.get("png"))})
                if p == "/api/montage/end":
                    return self.send(200, {"ok": mt.end(os.path.basename(data.get("f") or ""))})
                return self.send(200, mt.set(data))
            if p == "/api/video/offset":
                return self.send(200, {"ok": st.cap.set_offset(data.get("f"), data.get("offset", 0))})
            if p == "/api/macros/run":                 # {id, count} ou {text} (test sans micro : « tc plus deux »)
                mc = getattr(st, "macros", None)
                if not mc:
                    return self.send(503, {"ok": False, "error": "macros indisponibles"})
                if data.get("text"):
                    r = mc.parse(data["text"])
                    if not r:
                        return self.send(200, {"ok": False, "error": "phrase non reconnue"})
                    mc.handle(data["text"], 1.0) if r[0] == "_cancel" else mc.run(r[0], r[1], force=True)
                    return self.send(200, {"ok": True, "id": r[0], "count": r[1]})
                ok = mc.run(str(data.get("id") or ""), int(data.get("count") or 1), force=True)
                return self.send(200, {"ok": bool(ok)})
            if p == "/api/macros/cfg":                 # {cfg:{enabled,needWake,minConf...}, macros:{id:{key,says,...}}}
                mc = getattr(st, "macros", None)
                if mc:
                    mc.set_cfg(data)
                return self.send(200, {"ok": bool(mc), "state": mc.state() if mc else None})
            if p in ("/api/macros/save", "/api/macros/delete"):    # macros perso : {macro:{id?,label,says,mode,key,s?,multi?}} | {id}
                mc = getattr(st, "macros", None)
                if not mc:
                    return self.send(503, {"ok": False, "error": "macros indisponibles"})
                if p == "/api/macros/save":
                    ok, r = mc.save_custom(data.get("macro") or {})
                else:
                    ok, r = mc.delete_custom(str(data.get("id") or "")), None
                ing = getattr(st, "ing", None)
                if ok and ing and ing.on:                           # l'ecoute redemarre toute seule avec la nouvelle grammaire vocale
                    threading.Thread(target=ing.stop, daemon=True).start()
                return self.send(200, {"ok": bool(ok), "id": r if ok else None, "error": None if ok else (r or "macro introuvable")})
            if p == "/api/bindings":
                new = [b for b in (data.get("binds") or []) if isinstance(b, dict)]
                if data.get("rev") != getattr(st, "binds_rev", 0):
                    # envoi d'une ancienne liste (autre page restee ouverte, telephone qui se reconnecte...) :
                    # on GARDE les boutons deja enregistres qu'elle ne connait pas (ex. raccourcis Photo / Video / Replay)
                    used = {(b.get("action"), int(b.get("dev", -1)), int(b.get("btn", -1))) for b in new}
                    acts, btns = {b.get("action") for b in new}, {(int(b.get("dev", -1)), int(b.get("btn", -1))) for b in new}
                    new += [b for b in st.binds if b.get("action") not in acts and (int(b.get("dev", -1)), int(b.get("btn", -1))) not in btns
                            and (b.get("action"), int(b.get("dev", -1)), int(b.get("btn", -1))) not in used and not data.get("replace")]
                st.binds = new
                st.binds_rev = getattr(st, "binds_rev", 0) + 1
                save_json(BINDS, st.binds)
                return self.send(200, {"ok": True, "rev": st.binds_rev})
            if p == "/api/acc_store" and self.client_address[0] in ("127.0.0.1", "::1"):
                k, v = str(data.get("k") or "")[:120], data.get("v")
                if k:
                    cur = load_json(ACC_STORE, {}) or {}
                    if v:
                        cur[k] = str(v)[:20000]
                    else:
                        cur.pop(k, None)
                    save_json(ACC_STORE, cur)
                return self.send(200, {"ok": True})
            if p == "/api/dashcats":                               # d305 : {cats: [nom…], tags: {id_du_dash: [nom…]}}
                cats = [str(c).strip()[:30] for c in (data.get("cats") or []) if str(c).strip()][:40]
                tags = {str(k)[:120]: [c for c in (v or []) if c in cats] for k, v in (data.get("tags") or {}).items() if isinstance(v, list)}
                save_json(CATS_PATH, {"cats": cats, "tags": {k: v for k, v in tags.items() if v}})
                return self.send(200, {"ok": True})
            if p == "/api/feux":                                   # d284 : enregistre les positions des feux {voiture: {f: [...], r: [...]}}
                if isinstance(data, dict):
                    save_json(FEUX_PATH, data)
                return self.send(200, {"ok": True})
            if p == "/api/preview":                                # d283 : apercu des dashs avec un faux tour (pas de jeu lance)
                on = bool(data.get("on"))
                if on and getattr(st, "preview", None) is None:
                    d0 = telemetry.Demo()
                    d0._rsc_preview = True
                    try:
                        d0.set_car("Voiture de démo", "Aperçu RSC", 8500)
                    except Exception:
                        pass
                    st.preview = d0
                elif not on:
                    st.preview = None
                return self.send(200, {"ok": True, "on": getattr(st, "preview", None) is not None})
            if p == "/api/demo" and st.demo:
                prof = next((x for x in st.all_profiles() if x["id"] == data.get("profile")), None)
                if prof:
                    game = "AC Rally" if "Rally" in (prof.get("games") or [""]) else "Le Mans Ultimate"
                    st.demo.set_car(prof["name"], game, data.get("maxRpm") or 8000)
                    st.assign["%s|%s" % (game, prof["name"])] = prof["id"]
                return self.send(200, {"ok": True})
            return self.send(404, {"error": "?"})

        def media(self, name, download=False, photo=False):
            from urllib.parse import unquote
            path = (st.cap.photo_path if photo else st.cap.safe)(unquote(name))
            if not path or not os.path.isfile(path):
                return self.send(404, {"error": "introuvable"})
            size = os.path.getsize(path)
            start, end, code = 0, size - 1, 200
            m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
                code = 206
            self.send_response(code)
            self.send_header("Content-Type", MIME.get(os.path.splitext(path)[1], "application/octet-stream"))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            if code == 206:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            if download:
                self.send_header("Content-Disposition", 'attachment; filename="%s"' % os.path.basename(path))
            self.cors()
            self.end_headers()
            try:
                with open(path, "rb") as f:
                    f.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = f.read(min(262144, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass

        def stream(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "keep-alive")
            self.cors()
            self.end_headers()
            try:
                while True:
                    with st.lock:
                        fr = st.frame
                    self.wfile.write(b"data: " + json.dumps(fr, separators=(",", ":")).encode() + b"\n\n")
                    self.wfile.flush()
                    time.sleep(1 / 30)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass

    return H


def docs_dirs():
    """Dossiers « Documents » possibles (classique, OneDrive, dossier deplace)."""
    out = []
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        out.append(os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0]))
    except Exception:
        pass
    h = os.path.expanduser("~")
    out += [os.path.join(h, "Documents"), os.path.join(h, "OneDrive", "Documents"), os.path.join(h, "OneDrive", "Documents".replace("Documents", "Documents"))]
    seen, res = set(), []
    for d in out:
        if d and d.lower() not in seen and os.path.isdir(d):
            seen.add(d.lower())
            res.append(d)
    return res


def dirt_udp_fix():
    """DiRT Rally 1 / 2.0 : active tout seul la telemetrie UDP du jeu (port 20777, extradata 3) dans
    hardware_settings_config.xml. Copie de l'original gardee (.avant_rsim). A prendre en compte au prochain lancement du jeu."""
    done = []
    for d in docs_dirs():
        for g in ("DiRT Rally 2.0", "DiRT Rally"):
            f = os.path.join(d, "My Games", g, "hardwaresettings", "hardware_settings_config.xml")
            if not os.path.isfile(f):
                continue
            try:
                with open(f, encoding="utf-8", errors="replace") as fh:
                    x = fh.read()
                m = re.search(r"<udp\s[^>]*/>", x)
                want = '<udp enabled="true" extradata="3" ip="127.0.0.1" port="20787" delay="1" />'      # port reserve a RSIM (relaye sur 20777)
                if m and re.search(r'enabled="true"', m.group(0)) and re.search(r'extradata="3"', m.group(0)) and 'port="20787"' in m.group(0):
                    continue
                if not os.path.isfile(f + ".avant_rsim"):
                    shutil.copy2(f, f + ".avant_rsim")
                if m:
                    x = x[:m.start()] + want + x[m.end():]
                elif "<motion_platform>" in x:
                    x = x.replace("<motion_platform>", "<motion_platform>\n\t\t" + want, 1)
                else:
                    continue
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(x)
                done.append(g)
                print("  > %s : telemetrie UDP activee dans le jeu (port 20787, relaye sur 20777) -> relance le jeu" % g)
            except Exception as e:
                print("  ! %s : activation UDP impossible : %s" % (g, e))
    return done


# jeux lancables depuis le stream deck : tous tes jeux Steam installes (detectes) + Content Manager
# + tes applis dans launchers.json : [{"id":"obs","name":"OBS","path":"C:/.../obs64.exe"}]
SIM_WORDS = ("assetto", "mans", "automobilista", "raceroom", "rally", "rfactor", "iracing", "beamng", "f1", "dirt", "wrc", "forza",
             "gran", "project cars", "kart", "race", "racing", "drift")
_LAUNCH_CACHE = {"t": 0, "list": []}


def steam_games():
    """Lit les bibliotheques Steam du PC (appmanifest_*.acf) -> [(appid, nom, dossier)]."""
    if sys.platform != "win32":
        return []
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
        steam = winreg.QueryValueEx(k, "SteamPath")[0]
    except Exception:
        steam = r"C:\Program Files (x86)\Steam"
    libs = [steam]
    try:
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="ignore") as f:
            libs += [x.replace("\\\\", "\\") for x in re.findall(r'"path"\s+"([^"]+)"', f.read())]
    except OSError:
        pass
    out, seen = [], set()
    for lib in libs:
        for acf in glob.glob(os.path.join(lib, "steamapps", "appmanifest_*.acf")):
            try:
                with open(acf, encoding="utf-8", errors="ignore") as f:
                    t = f.read()
                aid = re.search(r'"appid"\s+"(\d+)"', t).group(1)
                name = re.search(r'"name"\s+"([^"]+)"', t).group(1)
                idir = re.search(r'"installdir"\s+"([^"]+)"', t)
            except Exception:
                continue
            if aid in seen or aid == "228980" or re.search(r"redistributable|proton|runtime|steamworks", name, re.I):
                continue
            seen.add(aid)
            out.append((aid, name, os.path.join(lib, "steamapps", "common", idir.group(1)) if idir else ""))
    return out


def find_content_manager(ac_dir):
    home = os.path.expanduser("~")
    dirs = [ac_dir, os.path.join(home, "Desktop"), os.path.join(home, "Downloads"), os.path.join(home, "Documents"),
            os.path.join(home, "Documents", "Assetto Corsa"), os.path.join(os.environ.get("LOCALAPPDATA", ""), "AcTools Content Manager")]
    for d in dirs:
        if not d or not os.path.isdir(d):
            continue
        for pat in ("Content Manager*.exe", "*/Content Manager*.exe"):
            hit = glob.glob(os.path.join(d, pat))
            if hit:
                return hit[0]
    return None


def launchers():
    if time.time() - _LAUNCH_CACHE["t"] < 120:
        return _LAUNCH_CACHE["list"]
    out = []
    games = steam_games()
    games.sort(key=lambda g: (not any(w in g[1].lower() for w in SIM_WORDS), g[1].lower()))
    ac = next((g for g in games if g[0] == "244210"), None)
    cm = find_content_manager(ac[2] if ac else "")
    if cm:
        out.append({"id": "cm", "name": "Content Manager (AC)", "path": cm, "sim": True})
    for aid, name, _ in games:
        out.append({"id": "steam" + aid, "name": name, "path": "steam://rungameid/" + aid, "sim": any(w in name.lower() for w in SIM_WORDS)})
    extra = load_json(os.path.join(BASE, "launchers.json"), [])
    if isinstance(extra, list):
        out = [x for x in extra if isinstance(x, dict) and x.get("id") and x.get("path")] + out
    _LAUNCH_CACHE.update(t=time.time(), list=out)
    return out




def open_on_pc(what):
    """Ouvre la galerie Videos / Photos de RSIM sur l'ecran du PC."""
    if what.startswith("nav:"):                 # page dans le navigateur normal (ex. voix : demande d'acces au micro)
        import webbrowser
        webbrowser.open("http://localhost:%d/%s" % (PORT[0], what[4:].lstrip("/")))
        return True
    page = {"videos": "videos.html", "photos": "photos.html", "telemetry": "telemetry.html"}.get(what)
    if page:
        open_app_window("http://localhost:%d/%s" % (PORT[0], page))
        return True
    return False


PORT = [8890]
LITE = bool(os.environ.get("RSIM_LITE"))            # RSIM Dash leger : dash + macros vocales seulement (rsim_dash.py)


class _NoFps:
    target, status, proc = None, "off", None

    def read(self):
        return None, None

    def available(self):
        return False


def launch(lid):
    """Lance uniquement une entree de la liste ci-dessus (jamais une commande envoyee par le telephone)."""
    it = next((x for x in launchers() if x["id"] == lid), None)
    if not it:
        return False
    print("  > Lancement :", it["name"])
    if sys.platform == "win32":
        os.startfile(it["path"])
    return True


# ---- jeux lances / fermes a la voix : (nom Steam, regex des process)
GAME_VOICE = {
    "raceroom": (r"raceroom", r"^rrre"),
    "acr": (r"assetto corsa rally", r"^acr|rally"),
    "ac": (r"^assetto corsa$", r"^acs(_x86)?\.exe$|^content manager"),
    "acc": (r"competizione", r"^ac2-win64"),
    "evo": (r"assetto corsa evo", r"^assettocorsaevo|^acevo"),
    "lmu": (r"le mans ultimate", r"^le ?mans ?ultimate"),
    "ams2": (r"automobilista 2", r"^ams2"),
    "dr2": (r"dirt rally 2", r"^dirtrally2|^drt\.exe"),
    "wrc": (r"^ea sports.{0,3}wrc|^wrc$", r"^wrc(_dx12)?\.exe$|^easportswrc"),
    "wrcg": (r"wrc generations", r"^wrcg"),
    "beamng": (r"beamng", r"^beamng"),
}


def game_voice(op, key):
    """Lance ou ferme un jeu (liste fixe ci-dessus, jamais une commande libre)."""
    if key not in GAME_VOICE or sys.platform != "win32":
        return False
    name_re, proc_re = GAME_VOICE[key]
    if op == "close":
        procs = [p for p in telemetry.running_processes() if re.search(proc_re, p, re.I)]
        if key == "acr":                                   # ne pas fermer d'autres jeux « rally »
            procs = [p for p in procs if not re.search(r"dirtrally|^drt|wrc", p, re.I)]
        for p in procs:
            print("  > Fermeture :", p)
            subprocess.run(["taskkill", "/im", p, "/t"], capture_output=True, creationflags=0x08000000)
        time.sleep(4)
        left = [p for p in telemetry.running_processes() if p in procs]
        for p in left:
            subprocess.run(["taskkill", "/im", p, "/t", "/f"], capture_output=True, creationflags=0x08000000)
        return bool(procs)
    ls = launchers()
    if key == "ac":
        it = next((x for x in ls if x["id"] == "cm"), None) or next((x for x in ls if x["id"] == "steam244210"), None)
    else:
        it = next((x for x in ls if x["id"].startswith("steam") and re.search(name_re, x["name"], re.I)), None) \
            or next((x for x in ls if re.search(name_re, x["name"], re.I)), None)
    return launch(it["id"]) if it else False


# anciennes button box (remplacees par une box par jeu, touches simples)
OLD_BB = {"bb_gt3": "bbg_acc", "bb_rally": "bbg_acr", "bb_proto": "bbg_lmu"}

# ---- overlay des notes sur le PC (fenetre transparente au-dessus du jeu, geree par rsim_app.py)
OV_FILE = os.path.join(BASE, "overlay.json")
OV_DEFAULT = {"on": False, "locked": True, "style": "classic", "scale": 1.0, "opacity": 0.85, "count": 3, "warn": 80, "pos": "top", "x": None, "y": None}
OV_THEMES = ("acr", "dr2", "classic", "arcade", "elegant", "real", "sign")      # fleches : sobre, arcade, elegant, facon WRC, panneau routier
OV_KEYS = {"on": bool, "locked": bool, "style": str, "scale": float, "opacity": float, "count": int, "warn": int, "pos": str, "x": int, "y": int}


def course_notify(c, brief, live=None):
    """fenetres des overlays de course (rsim_app) : dans un fil a part, jamais dans la boucle de telemetrie (pas de blocage)"""
    def run():
        try:
            if APP.get("course"):
                APP["course"](c, brief, live)
        except Exception as e:
            print("  ! Overlay course :", e)
    threading.Thread(target=run, daemon=True).start()


def pn_autostart(st):
    """Speciale de rallye : la fenetre des notes s'ouvre (sauf si l'overlay principal affiche deja les notes) et les notes sont lues."""
    try:
        rn = getattr(st.pn, "real", None)
        if rn and rn.ok and "packOn" not in st.voice.cfg or (rn and rn.ok and not st.voice.cfg.get("packOn") and not st.voice.cfg.get("on")
                                                              and not st.voice.cfg.get("tom") and not st.voice.cfg.get("packOff")):
            st.voice.save_cfg({"packOn": True})
        dv = getattr(st, "dov", None)
        pack_notes = bool(dv and getattr(dv, "master", True) and APP.get("dov") and any(
            o.get("kind") == "pack" and o.get("on") and o.get("notes", 3) != 0 for o in dv.list))
        if not pack_notes and not st.ov.get("on"):
            overlay_set(st, {"on": True})
            print("  > Notes du copilote : overlay ouvert automatiquement")
    except Exception as e:
        print("  ! Notes auto :", e)


def overlay_set(st, data):
    for k, typ in OV_KEYS.items():
        if k in data and data[k] is not None:
            try:
                st.ov[k] = typ(data[k])
            except (TypeError, ValueError):
                pass
    st.ov["style"] = st.ov["style"] if st.ov["style"] in OV_THEMES else "classic"
    st.ov["scale"] = max(0.5, min(2.5, st.ov["scale"]))
    st.ov["opacity"] = max(0.2, min(1.0, st.ov["opacity"]))
    st.ov["count"] = max(1, min(4, st.ov["count"]))
    save_json(OV_FILE, st.ov)
    if APP.get("overlay"):
        try:
            APP["overlay"](dict(st.ov))
        except Exception as e:
            print("  ! Overlay :", e)
    return dict(st.ov, app=bool(APP.get("overlay")))


# ---- overlay FFB en jeu (fenetre RSIM FFB au-dessus du jeu, geree par rsim_app.py) + etat de la page Reglage FFB
SUB_DEFAULT = {"on": False, "always": False, "locked": True, "pos": "topleft", "scale": 1.0, "x": None, "y": None, "data": True, "hold": 4, "theme": "racing", "size": "compact"}
SUB_KEYS = ("pos", "lap", "lapsTotal", "lapsLeft", "numCars", "fuel", "fuelLaps", "fuelPerLap", "gapAhead", "gapBehind", "last", "best", "delta",
            "airT", "roadT", "sessionName", "sessionLeft", "tyreT", "tyreP", "brakeT", "speed", "track", "car", "carName", "game", "connected", "flag")


def sub_out(st):
    ing = getattr(st, "ing", None)
    f = st.frame or {}
    return {"cfg": dict(st.subs, app=bool(APP.get("subov"))), "msg": ing.subtitle() if ing else {"id": 0, "text": ""},
            "d": {k: f.get(k) for k in SUB_KEYS if f.get(k) is not None}}


def sub_set(st, data):
    c = st.subs
    for k in ("on", "locked", "data", "always"):
        if k in data:
            c[k] = bool(data[k])
    if data.get("pos") in ("top", "bottom", "left", "right", "topleft", "topright", "custom"):
        c["pos"] = data["pos"]
    if data.get("size") in ("compact", "large"):
        c["size"] = data["size"]
    for k in ("x", "y"):
        if k in data and data[k] is not None:
            c[k] = int(data[k])
    if "scale" in data:
        c["scale"] = max(0.6, min(2.0, float(data["scale"] or 1)))
    if "hold" in data:
        c["hold"] = max(1, min(15, int(data["hold"] or 4)))
    save_json(SUB_FILE, c)
    if APP.get("subov") and any(k in data for k in ("on", "locked", "pos", "scale", "x", "y", "size")) and not data.get("quiet"):
        try:
            APP["subov"](dict(c))
        except Exception as e:
            print("  ! Overlay radio :", e)
    return sub_out(st)


FFBS_DEFAULT = {"S": None, "sel": 0, "on": False, "locked": True, "auto": True, "pos": "topright", "scale": 1.0, "x": None, "y": None}
FFB_FEELS = ("weight", "road", "kerb", "front", "rear", "calm", "center")
FFB_GAME = {"Automobilista 2": "AMS2", "ACC / AC Rally": ""}


_R3E = {"cars": None, "uvm": {}}


CARPH = os.path.join(BASE, "carphotos")


def car_photo_file(game, car):
    import hashlib
    nm = re.sub(r"[^a-z0-9]+", "_", ("%s_%s" % (game, car)).lower()).strip("_")[:60]
    return os.path.join(CARPH, "%s_%s.jpg" % (nm, hashlib.sha1(("%s|%s" % (game, car)).encode("utf-8")).hexdigest()[:6]))


_AC_DIR = {"d": None}


ACRPH = os.path.join(BASE, "photos_voitures", "acr")   # photos exactes des voitures AC Rally (gardees sur le PC, pas dans le depot)
_ACR_AL = {"vw": "volkswagen", "integrale": "hf", "evo2": "evo2", "citroen": "citroen", "i20n": "i20 n", "mini": "mini", "quattro": "quattro"}
_ACR_STOP = {"rally", "rally2", "r5", "wrc", "gr", "gr4", "group", "groupe", "b", "s", "the", "evo", "kit", "car", "1999", "2003", "2020", "1973", "1980", "1974", "1976", "16v"}


def acr_photo(car):
    """nom de voiture du jeu -> photo AC Rally la plus proche (meme marque, le plus de mots du modele en commun)"""
    if not car or not os.path.isdir(ACRPH):
        return None
    toks = lambda n: [_ACR_AL.get(w, w) for w in re.sub(r"[^a-z0-9]+", " ", n.lower().replace("ë", "e").replace("é", "e")).split()]
    want = " ".join(toks(car)).split()
    if "s4" in want and ("evo" in want or "group" in want and "s" in want):
        want.append("evo2")
    best, sc = None, (0, 0)
    for fn in os.listdir(ACRPH):
        if not fn.lower().endswith((".jpg", ".png")):
            continue
        have = os.path.splitext(fn)[0].split("_")
        if not want or have[0] != want[0] and not (want[0] in ("alfa",) and have[0] == "alfa"):
            continue
        common = len({w for w in want[1:] if w not in _ACR_STOP} & set(have[1:]))
        k = (common, -len([w for w in have[1:] if w not in want]))
        if common and k > sc:
            best, sc = fn, k
    return os.path.join(ACRPH, best) if best else None


def car_photo(game, car):
    f = car_photo_file(game, car)
    if os.path.isfile(f):
        return f
    if game_mode(game) == "rally":
        f = acr_photo(car)
        if f:
            return f
    if game == "Assetto Corsa" and car and re.match(r"^[\w.-]+$", car):     # AC : image de la livree installee
        if _AC_DIR["d"] is None:
            try:
                _AC_DIR["d"] = next((g[2] for g in steam_games() if g[0] == "244210"), "") or ""
            except Exception:
                _AC_DIR["d"] = ""
        if _AC_DIR["d"]:
            pv = sorted(glob.glob(os.path.join(_AC_DIR["d"], "content", "cars", car, "skins", "*", "preview.jpg")))
            if pv:
                return pv[0]
    return None


_AC_CARS = {"t": 0, "n": -1, "cars": []}
KUNOS_BRANDS = None


def _ac_dir():
    if _AC_DIR["d"] is None:
        try:
            _AC_DIR["d"] = next((g[2] for g in steam_games() if g[0] == "244210"), "") or ""
        except Exception:
            _AC_DIR["d"] = ""
    return _AC_DIR["d"]


def _lenient_json(path):
    """ui_car.json d'AC : souvent du JSON abime (retours a la ligne dans les textes, virgules en trop)."""
    try:
        raw = open(path, "rb").read().decode("utf-8-sig", "replace")
    except Exception:
        return {}
    try:
        return json.loads(raw, strict=False)
    except Exception:
        pass
    out = {}
    for k in ("name", "brand", "class", "author", "year"):
        m = re.search(r'"%s"\s*:\s*"?([^",\n]*)' % k, raw)
        if m:
            out[k] = m.group(1).strip()
    m = re.search(r'"tags"\s*:\s*\[([^\]]*)\]', raw)
    if m:
        out["tags"] = re.findall(r'"([^"]+)"', m.group(1))
    return out


def ac_cars():
    """Toutes les voitures installees dans Assetto Corsa (Kunos + mods), relu toute seule quand une voiture est ajoutee."""
    d = _ac_dir()
    root = os.path.join(d, "content", "cars") if d else ""
    if not root or not os.path.isdir(root):
        return {"cars": [], "found": False}
    try:
        ids = [x for x in os.listdir(root) if os.path.isdir(os.path.join(root, x))]
    except Exception:
        ids = []
    if len(ids) == _AC_CARS["n"] and time.time() - _AC_CARS["t"] < 600:
        return {"cars": _AC_CARS["cars"], "found": True}
    cars = []
    for cid in ids:
        j = _lenient_json(os.path.join(root, cid, "ui", "ui_car.json"))
        if not j and not os.path.isdir(os.path.join(root, cid, "skins")):
            continue
        tags = [str(t).lstrip("#").lower() for t in (j.get("tags") or []) if isinstance(t, str)]
        author = str(j.get("author") or "")
        kunos = cid.startswith("ks_") or "kunos" in author.lower()
        cls = str(j.get("class") or "")
        for t in ("gt3", "gt2", "gt4", "gte", "lmp1", "lmp2", "f1", "formula", "drift", "rally", "kart", "vintage", "touring", "dtm", "tcr"):
            if t in tags:
                cls = t.upper() if len(t) <= 4 else t.capitalize()
                break
        cars.append({"id": cid, "n": str(j.get("name") or cid), "b": str(j.get("brand") or ""), "c": cls or ("Route" if "street" in tags or "road" in tags else ""),
                     "y": j.get("year") or "", "k": kunos})
    cars.sort(key=lambda c: (c["b"].lower(), c["n"].lower()))
    _AC_CARS.update(t=time.time(), n=len(ids), cars=cars)
    return {"cars": cars, "found": True}


def screen_capture(st):
    """Capture plein ecran du jeu (marche en plein ecran exclusif : ddagrab) -> captures/jeu_<date>.jpg, la derniere sert de fond a l'apercu."""
    cap = getattr(st, "cap", None)
    ff = cap.ffmpeg if cap else None
    if not ff:
        return None
    import subprocess
    d = os.path.join(BASE, "captures")
    os.makedirs(d, exist_ok=True)
    f = os.path.join(d, time.strftime("jeu_%Y%m%d_%H%M%S.jpg"))
    cf = 0x08000000 if sys.platform == "win32" else 0
    for src in (["-f", "lavfi", "-i", "ddagrab=output_idx=0:framerate=10,hwdownload,format=bgra"], ["-f", "gdigrab", "-i", "desktop"]):
        try:
            subprocess.run([ff, "-y", "-loglevel", "error"] + src + ["-frames:v", "1", "-q:v", "3", f], timeout=15, capture_output=True, creationflags=cf)
        except Exception:
            continue
        if os.path.isfile(f) and os.path.getsize(f) > 5000:
            st.lastcap = f
            return f
    return None


def car_photo_set(st, data):
    game, car = str(data.get("game") or ""), str(data.get("car") or "")
    if not car:
        return {"ok": False, "error": "voiture ?"}
    f = car_photo_file(game, car)
    os.makedirs(CARPH, exist_ok=True)
    if data.get("delete"):
        if os.path.isfile(f):
            os.remove(f)
        return {"ok": True}
    if data.get("grab"):                               # capture de l'ecran du jeu (mets la camera exterieure / le garage)
        cap = getattr(st, "cap", None)
        ff = cap.ffmpeg if cap else None
        if not ff:
            return {"ok": False, "error": "ffmpeg absent (voir Réglages > Vidéo)"}
        import subprocess
        cf = 0x08000000 if sys.platform == "win32" else 0
        for src in (["-f", "lavfi", "-i", "ddagrab=output_idx=0:framerate=10,hwdownload,format=bgra"], ["-f", "gdigrab", "-i", "desktop"]):
            try:
                subprocess.run([ff, "-y", "-loglevel", "error"] + src + ["-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "4", f],
                               timeout=15, capture_output=True, creationflags=cf)
            except Exception:
                continue
            if os.path.isfile(f) and os.path.getsize(f) > 2000:
                return {"ok": True}
        return {"ok": False, "error": "capture impossible"}
    m = re.match(r"data:image/\w+;base64,(.+)$", str(data.get("data") or ""), re.S)
    if not m:
        return {"ok": False, "error": "image ?"}
    raw = base64.b64decode(m.group(1))
    if len(raw) > 3_000_000:
        return {"ok": False, "error": "image trop lourde"}
    with open(f, "wb") as fh:
        fh.write(raw)
    return {"ok": True}


def r3e_dir():
    if telemetry.R3E_DATA["dir"] is None:
        try:
            telemetry.R3E_DATA["dir"] = next((g[2] for g in steam_games() if g[0] == "211500"), "") or ""
        except Exception:
            telemetry.R3E_DATA["dir"] = ""
    return telemetry.R3E_DATA["dir"]


def r3e_car_name(cid):
    """ID du modele RaceRoom -> nom de la voiture (r3e-data.json du jeu)."""
    if cid is None or cid < 0:
        return None
    r3e_dir()
    return telemetry.r3e_names()[0].get(int(cid))


def r3e_migrate(st):
    """seen_cars / assignments : "RaceRoom|model_1234" -> "RaceRoom|BMW M4 GT3" (une fois les noms connus)."""
    if not any(k.startswith("RaceRoom|model_") for k in list(st.seen) + list(st.assign)):
        return
    r3e_dir()
    cars, classes = telemetry.r3e_names()
    if not cars:
        return
    def real(car):
        m = re.match(r"model_(-?\d+)$", car or "")
        return cars.get(int(m.group(1))) if m else None
    n = 0
    for k in [k for k in st.seen if k.startswith("RaceRoom|model_")]:
        v = st.seen.pop(k)
        name = real(v.get("car"))
        if not name:
            continue                                   # model_-1 (menus) : supprime
        m = re.match(r"class_(-?\d+)$", v.get("cls") or "")
        v["car"], v["cls"] = name, (classes.get(int(m.group(1))) if m else None) or v.get("cls") or ""
        old = st.seen.get("RaceRoom|" + name)
        if not old or old.get("last", 0) < v.get("last", 0):
            st.seen["RaceRoom|" + name] = v
        n += 1
    for k in [k for k in st.assign if k.startswith("RaceRoom|model_")]:
        name = real(k.split("|", 1)[1])
        val = st.assign.pop(k)
        if name:
            st.assign.setdefault("RaceRoom|" + name, val)
    save_json(SEEN, st.seen)
    save_json(ASSIGN, st.assign)
    print("  > RaceRoom : %d voitures renommees (vrais noms)" % n)


def ffb_state_out(st):
    fr = st.frame or {}
    g = fr.get("game") or "" if fr.get("connected") else ""
    return dict(st.ffbs, live=FFB_GAME.get(g, g), app=bool(APP.get("ffbov")))


def ffb_state_set(st, data, quiet=False):
    f = st.ffbs
    if isinstance(data.get("S"), dict):
        f["S"] = data["S"]
    for k, typ in (("sel", int), ("on", bool), ("locked", bool), ("auto", bool), ("pos", str), ("scale", float), ("x", int), ("y", int)):
        if k in data and data[k] is not None:
            try:
                f[k] = typ(data[k])
            except (TypeError, ValueError):
                pass
    f["sel"] %= len(FFB_FEELS)
    if f.get("pos") == "custom" and ((f.get("x") or 0) < -10000 or (f.get("y") or 0) < -10000):   # position perdue (fenetre minimisee)
        f.update(pos="topright", x=None, y=None)
    f["scale"] = max(0.6, min(2.0, f["scale"]))
    f["v"] = f.get("v", 0) + 1
    save_json(FFBS_FILE, {k: v for k, v in f.items() if k != "v"})
    if not quiet and APP.get("ffbov") and any(k in data for k in ("on", "locked", "pos", "scale", "x", "y")):
        try:
            APP["ffbov"](dict(f))
        except Exception as e:
            print("  ! Overlay FFB :", e)
    return ffb_state_out(st)


def ffb_action(st, act):
    f = st.ffbs
    if act == "ffb_ov":
        return ffb_state_set(st, {"on": not f.get("on")})
    if act == "ffb_lock":
        return ffb_state_set(st, {"locked": not f.get("locked")})
    if act in ("ffb_next", "ffb_prev"):
        return ffb_state_set(st, {"sel": f.get("sel", 0) + (1 if act == "ffb_next" else -1)})
    if act in ("ffb_plus", "ffb_minus"):
        S = dict(f.get("S") or {"game": "ACC", "car": "gt3", "force": "med", "f": {}, "p": {}})
        fe = dict(S.get("f") or {})
        k = FFB_FEELS[f.get("sel", 0) % len(FFB_FEELS)]
        fe[k] = max(-2, min(2, int(fe.get(k) or 0) + (1 if act == "ffb_plus" else -1)))
        S["f"] = fe
        return ffb_state_set(st, {"S": S})


# ---- modules : MODE RALLY / MODE GT3
RALLY_RE = re.compile(r"rally|rallye|dirt|wrc|rbr|richard.?burns|(^|[^a-z0-9])r5([^a-z0-9]|$)")
BOTH_IDS = {"universal", "custom:bb_stream", "custom:bb_switches", "bb_stream", "bb_switches"}
BOTH_CATS = {"Minimaliste", "Ingénieur", "Mes dashboards perso"}


def game_mode(game):
    """Module d'un jeu : 'rally' (AC Rally, DiRT Rally 2.0, EA WRC, RBR) sinon 'gt3' ; '' si aucun jeu."""
    return "" if not game else "rally" if RALLY_RE.search(str(game).lower()) else "gt3"


def mode_of(p):
    """Module d'un dash / d'une box : champ "mode" s'il existe (rally / gt3 / both), sinon devine (nom, categorie, jeux)."""
    m = (p.get("mode") or "").lower()
    if m in ("rally", "gt3", "both"):
        return m
    if p.get("id") in BOTH_IDS or p.get("cat") in BOTH_CATS:
        return "both"
    txt = " ".join(str(p.get(k) or "") for k in ("id", "name", "title", "cat", "family", "game", "gameLabel")).lower()
    txt += " " + " ".join(str(g) for g in (p.get("games") or [])).lower()
    return "rally" if RALLY_RE.search(txt) else "gt3"


def qv(q, k):
    return (q.get(k) or [""])[0]


def lan_ip():
    """IP du PC sur le Wi-Fi / box (celle du telephone) : jamais celle d'un VPN (Radmin 26.x, Hamachi 25.x, Tailscale 100.x)."""
    vpn = lambda i: i.startswith(("26.", "25.", "100.")) or i.startswith("127.") or i.startswith("169.254")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        if not vpn(ip):
            return ip
    except Exception:
        pass
    try:
        import acserver
        lan = acserver.radmin_ips().get("lan")
        if lan:
            return lan
    except Exception:
        pass
    return "127.0.0.1"


APP = {}   # rempli quand RSIM tourne dans l'appli RSIM.exe (fenetre integree)


def fix_shortcuts():
    """Appli RSIM.exe : (re)fait les raccourcis RSIM du Bureau vers RSIM.exe avec l'icone RS, puis rafraichit le cache d'icones (1 fois)."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return
    mark = os.path.join(BASE, ".icone_rs_v2")
    if os.path.isfile(mark):
        return
    exe = sys.executable
    ps = ("$w=New-Object -ComObject WScript.Shell; $d=[Environment]::GetFolderPath('Desktop'); $e='%s';"
          "$l=@(Get-ChildItem $d -Filter 'RSIM*.lnk' | ForEach-Object { $_.FullName }); if ($l.Count -eq 0) { $l=@($d+'\\RSIM.lnk') };"
          "foreach ($f in $l) { $s=$w.CreateShortcut($f); $s.TargetPath=$e; $s.Arguments=''; $s.WorkingDirectory='%s'; $s.IconLocation=$e+',0'; $s.WindowStyle=1; $s.Save() };"
          "Start-Process ie4uinit.exe -ArgumentList '-show' -WindowStyle Hidden") % (exe, BASE)
    try:
        import subprocess
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                       creationflags=0x08000000, timeout=30, capture_output=True)
        open(mark, "w").write("ok")
    except Exception as e:
        print(" Raccourcis :", e)


def open_app_window(url):
    """Ouvre RSIM dans sa propre fenetre (Edge ou Chrome en mode appli, sans barre de navigateur)."""
    if APP.get("open"):                     # appli RSIM.exe : on affiche la page dans sa propre fenetre
        try:
            APP["open"](url)
            return
        except Exception:
            pass
    if sys.platform == "win32":
        import subprocess
        pf = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        for exe in [os.path.join(b, r"Microsoft\Edge\Application\msedge.exe") for b in pf] + \
                   [os.path.join(b, r"Google\Chrome\Application\chrome.exe") for b in pf]:
            if exe and os.path.isfile(exe):
                prof = os.path.join(BASE, ".appwindow")      # profil separe = fenetre independante, taille memorisee
                subprocess.Popen([exe, "--app=" + url, "--user-data-dir=" + prof, "--window-size=1280,800"])
                return
    import webbrowser
    webbrowser.open(url)


# ---- mode hors-ligne : instantane des donnees pour le telephone / l'APK sans PC
def _enc(x):
    """= encodeURIComponent du navigateur (cles du pack identiques aux adresses demandees)."""
    return _q(str(x), safe="!~*'()")


def build_pack(st, laps=True, max_laps=400):
    """Reponses GET du PC, rangees par adresse ("cars.json", "api/dashboard?id=x"...). Lu par web/offline.js."""
    def dl(sid, fn):
        try:
            return st.laps.lap(sid, fn)
        except Exception:
            return None
    pk = {"cars.json": dict(st.cars, profiles=st.all_profiles()),
          "api/dashboards": [{"id": k, "name": v.get("name", k), "pages": len(v.get("pages", [])),
                              "mode": mode_of(dict(v, id=k, cat=v.get("category") or "Mes dashboards perso"))} for k, v in st.dashes.items()],
          "api/live": st.live_dash(), "api/bindings": {"binds": st.binds, "keys": inputs.KEY_NAMES},
          "api/assign": st.assign, "api/ctr": st.ctr}
    for k, v in st.dashes.items():
        pk["api/dashboard?id=" + _enc(k)] = v
    try:
        ses = st.laps.sessions()
        pk["api/tele/sessions"] = ses
        n = 0
        for s in ses if laps else []:
            for lp in s.get("laps", []):
                if n >= max_laps:
                    break
                d = dl(s["id"], lp.get("file"))
                if d:
                    pk["api/tele/lap?s=%s&f=%s" % (_enc(s["id"]), lp.get("file") or "")] = d
                    n += 1
    except Exception as e:
        print("  ! Pack telemetrie :", e)
    try:                                         # speciales + analyse "dernier contre meilleur" deja calculee
        tdir = os.path.join(BASE, "telemetry")
        stg = analysis.stages(tdir)
        pk["api/stages"] = stg
        for sg in stg:
            for c in sg["cars"]:
                if c["best"] and c["last"] and c["best"] != c["last"]:
                    pk["api/analysis?a=%s&b=%s&lock=540" % (_enc(c["last"]), _enc(c["best"]))] = analysis.compare(tdir, c["last"], c["best"], 540)
        pk["api/pacenotes"] = st.pn.listing()
        for it in pk["api/pacenotes"]:
            j = st.pn.get(it["key"])
            if j:
                pk["api/pacenotes/stage?k=" + _enc(it["key"])] = dict(j, key=it["key"])
    except Exception as e:
        print("  ! Pack speciales :", e)
    try:
        pk["api/analysis/list"] = analysis.listing(os.path.join(BASE, "telemetry"))
    except Exception:
        pass
    try:
        circ = os.path.join(BASE, "telemetry", "circuits")
        pk["circuits"] = {fn[:-5]: load_json(os.path.join(circ, fn), {}) for fn in os.listdir(circ) if fn.endswith(".json")} if os.path.isdir(circ) else {}
    except Exception:
        pk["circuits"] = {}
    try:                                         # entrainement (semaine, temps, courbes) lisible sans le PC
        if getattr(st, "train", None):
            pk["training"] = st.train.pack()
    except Exception as e:
        print("  ! Pack entrainement :", e)
    try:                                         # Chrono : liste des voitures d'Assetto Corsa (photos : seulement avec le PC)
        pk["api/ac/cars"] = ac_cars()
    except Exception:
        pass
    try:                                         # coaching (planning, jour, bilans, analyses) lisible sans le PC
        if getattr(st, "coach", None):
            pk["coaching"] = st.coach.pack()
    except Exception as e:
        print("  ! Pack coaching :", e)
    pk["_info"] = {"made": int(time.time()), "version": 1}
    return pk


T0 = [time.time()]


def _t(lbl):
    """Temps de demarrage (rsim.log) : pour voir ce qui ralentit l'ouverture."""
    print("  ⏱ %-22s %5.1f s" % (lbl, time.time() - T0[0]), flush=True)


def main():
    T0[0] = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8890)
    ap.add_argument("--demo", action="store_true", help="donnees simulees (sans jeu)")
    ap.add_argument("--no-browser", action="store_true", help="ne pas ouvrir le panneau RSIM Dash")
    ap.add_argument("--pack", metavar="FICHIER", help="ecrit l'instantane hors-ligne (ex web/pack.json) puis quitte")
    a = ap.parse_args()
    PORT[0] = a.port
    st = State(demo=a.demo)
    _t("etat (jeux, voitures)")
    if a.pack:                                   # APK / apercu sans PC : donnees embarquees
        save_json(a.pack, build_pack(st, laps=False))
        print("Pack hors-ligne ecrit :", a.pack)
        return
    idle_init()
    threading.Thread(target=source_loop, args=(st,), daemon=True).start()
    st.joy = inputs.JoyWatcher(st.on_button)
    st.joy.start()
    _t("volant (boutons)")
    st.cap = capture.Capture(BASE, st.ring, lambda: st.frame)          # capture video / photo en jeu (gardee aussi en mode leger)
    try:                                                                  # webcams enregistrees avec la video de l'ecran
        import webcam
        st.cap.webcams = webcam.Webcams(BASE, st.cap)
    except Exception as e:
        print("  ! webcams :", e)
    try:                                                                  # studio en direct (camera du telephone + ecran du jeu incruste)
        import studio
        st.cap.studio = studio.Studio(st.cap)
        threading.Thread(target=dirt_udp_fix, daemon=True).start()     # DiRT Rally : telemetrie UDP activee d'avance
    except Exception as e:
        print("  ! studio :", e)
    try:                                                                  # disposition : montage auto ecran + webcams + dash
        import montage
        st.cap.montage = montage.Montage(BASE, st.cap, lambda: PORT[0])
    except Exception as e:
        print("  ! montage :", e)
    st.pcradio = pcradio.PcRadio(BASE, lambda: st.cap.ffmpeg)            # radio du dash Auto, son sur le PC
    st.rearcam = rearcam.RearCam(BASE, lambda: st.cap.ffmpeg, lambda: (st.ac.ac_dir() if getattr(st, "ac", None) else "") or _ac_dir())
    threading.Thread(target=lambda: st.rearcam.sync_app(), daemon=True).start()   # appli CSP a jour (phares / clignotants pour les dashs)          # camera de recul du dash CarPlay (zone de l'ecran du PC)
    st.mic = capture.Loopback(20, mic=True)                    # micro par defaut de Windows : reco des speciales + ingenieur
    st.cap.mic_lb = st.mic                                     # « telemetrie + son + micro » (Capture video)
    st.cap.mic_pref = lambda: st.voice.cfg.get("micName", "")  # meme micro que celui choisi dans Voix › Ingenieur › 🎤 Micro
    st.pn.learner = analysis.Learner(BASE, getattr(st.cap, "lb", None), st.mic)   # jeu ou micro (reco)
    st.voice.clip_of = st.pn.clip_path
    st.ing = ingenieur.Engineer(BASE, st.voice, st.mic)
    _t("capture + micro + voix")
    st.pn.route_of = lambda g, t: st.routes.get(g, t)                # pacenotes RSIM depuis le trace exact de la speciale
    try:                                                              # vraies notes AC Rally (pack sur le PC) + ta voix phrase par phrase
        import realnotes
        st.pn.real = realnotes.RealNotes(BASE, st.pn.dir)
        if st.pn.real.ok and not LITE:
            st.pn.real_install()
            if "packOn" not in st.voice.cfg:
                st.voice.save_cfg({"packOn": True})
        st.voice.phrase_files = lambda ids: st.pn.real.files(ids)
    except Exception as e:
        print("  ! Notes du pack :", e)
    try:                                                              # depart AC Rally au frein a main (Pacenote Pal ne le fait pas)
        import countdown
        st.cd = countdown.Countdown(BASE, lambda k: st.pn.real.clip(k) if getattr(st.pn, "real", None) else None,
                                    lambda: dict(st.pn.real.voices()).get("French") if getattr(st.pn, "real", None) else None)
        _pc = {"t": 0, "v": False}

        def _pnp_says():                                              # (garde 2 s : la page le demande souvent)
            if time.time() - _pc["t"] < 2:
                return _pc["v"]
            import realnotes as _rn
            cfg0 = load_json(os.path.join(BASE, "pacenote_pal.json"), {}) or {}
            dd = cfg0.get("dir") if cfg0.get("dir") and os.path.isdir(cfg0["dir"]) else next(iter(_rn.pnp_dirs(BASE)), "")
            _pc.update(t=time.time(), v=bool(dd) and _rn.pnp_depart(dd))
            return _pc["v"]
        st.cd.pnp_says = _pnp_says
    except Exception as e:
        print("  ! Depart :", e)
    st.voice.tom_say = lambda txt: bool(getattr(st.ing, "tts", None) and st.ing.tts.say(txt))   # Tom lit les notes
    st.radio = None if LITE else radio.Radio(BASE)                  # webradios (pas en mode leger)
    if st.radio:
        st.radio.speaking = lambda: st.ing.speaking()
        st.ing.radio = st.radio
    st.ing.capture = lambda: bool(screen_capture(st))                # « ingénieur, capture d'écran »
    st.macros = macros.Macros(BASE, lambda: st.frame, inputs)   # commandes vocales -> macros clavier (macros.json)
    _t("notes + macros")

    def _rsim_act(do):                                                # macros « capture » : video / photo / replay
        c = st.cap
        if not c:
            return False, "capture indisponible"
        if do.startswith("ltshow:"):                                  # « montre l'ABS » : fenetre sur le chrono boitier
            st.action(do)
            return True, "affiché"
        if do == "rec_toggle":
            c.rec_toggle()
            return True, "vidéo " + ("lancée" if c.small().get("on") else "arrêtée")
        if do == "photo":
            return bool(c.snap()), "photo prise" if not c.error else c.error
        if do == "clip":
            if not c.small().get("buf"):
                c.buffer_start()
                return False, "replay activé : redis-le dans quelques secondes"
            threading.Thread(target=c.clip, daemon=True).start()
            return True, "replay sauvegardé"
        return False, "action inconnue : " + do
    st.macros.rsim_action = _rsim_act
    st.capture_act = _rsim_act
    st.ac = acsuite.ACSuite(BASE, steam_games, lambda: st.frame, st.ing.say, find_content_manager)   # espace Assetto Corsa
    st.dov = overlays.Overlays(BASE)                                  # overlays perso (dashs par-dessus le jeu)
    _t("espace AC")
    st.acsrv = None if LITE else acserver.ACServer(BASE, st.ac.ac_dir)                 # serveur AC entre amis (Radmin VPN)
    st.train = training.Training(BASE, st.ac.ac_dir)    # entrainement : planning, objectifs, temps, progres
    st.coach = None if LITE else coaching.Coaching(BASE, st.train, rigs_fn=lambda: getattr(st, "rigs", None))        # coaching : analyse virage par virage, boucle du jour, bilans
    st.moza = None if LITE else moza.Moza(BASE)                       # SDK MOZA officiel (dossier moza_sdk/, hors depot)
    st.rigs = None if LITE else rigs.Rigs(BASE, st.moza, st.ac, lambda g: g == "ACC" and "acc.exe" in telemetry.running_processes())
    st.course = course.Course(BASE, st.train, lambda g: game_mode(g) == "rally",   # briefing de depart + barre de speciale
                              course_notify,
                              lambda g, t: st.routes.get(g, t) or {})
    st.macros.ac = st.ac
    st.ing.macros = st.macros
    st.ing.on_act = st.action                       # « Tom… dash delta / page trois / dash dirt rally »
    st.hk = inputs.Hotkeys(st.action)
    _t("entrainement + course")
    st.apply_hotkeys()
    if st.cap and not st.cap.ffmpeg:
        print(" Video     : ffmpeg.exe absent (capture video desactivee, voir README)")
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", a.port), make_handler(st))
    except OSError:                                                   # RSIM Dash (leger) deja sur ce port : l'editeur prend le suivant
        a.port += 1
        PORT[0] = a.port
        srv = ThreadingHTTPServer(("0.0.0.0", a.port), make_handler(st))
        print("  > Port", a.port - 1, "deja pris (RSIM Dash ?) : RSIM sur le port", a.port)
    srv.daemon_threads = True
    APP["st"], APP["srv"] = st, srv
    if a.port != 8888:                                                # anciennes adresses en :8888 -> renvoyees vers le nouveau port (si SimHub ne l'occupe pas)
        try:
            from http.server import BaseHTTPRequestHandler
            class _Moved(BaseHTTPRequestHandler):
                def _go(self):
                    h = (self.headers.get("Host") or "localhost").split(":")[0]
                    self.send_response(307); self.send_header("Location", "http://%s:%d%s" % (h, PORT[0], self.path))
                    self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers()
                do_GET = do_POST = do_HEAD = _go
                def do_OPTIONS(self):
                    self.send_response(204); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Headers", "*"); self.end_headers()
                def log_message(self, *x): pass
            old = ThreadingHTTPServer(("0.0.0.0", 8888), _Moved); old.daemon_threads = True
            threading.Thread(target=old.serve_forever, daemon=True).start()
        except OSError:
            print("  > Port 8888 occupe (SimHub ?) : les anciennes adresses en :8888 ne menent plus a RSIM, utilise :%d" % PORT[0])
    _t("serveur pret")
    threading.Thread(target=fix_shortcuts, daemon=True).start()
    ip = lan_ip()
    st.phone_url = "http://%s:%d" % (ip, a.port)
    print("=" * 52)
    print(" RSIM Dash %s" % ("(MODE DEMO)" if a.demo else ""))
    print(" Telephone : http://%s:%d" % (ip, a.port))
    print(" Panneau   : http://localhost:%d/hub" % a.port)
    print(" En attente d'un jeu (AC/ACC/AC Rally, LMU, AMS2, RaceRoom, EA WRC, DiRT Rally, BeamNG)...")
    print("=" * 52)
    if not a.no_browser:
        threading.Timer(1.0, open_app_window, args=("http://localhost:%d/pc.html" % a.port,)).start()   # nouvelle interface PC
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        st.cap and st.cap.shutdown()


if __name__ == "__main__":
    main()
