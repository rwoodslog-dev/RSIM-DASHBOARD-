# RSIM Notes : copilote AC Rally, leger (meme principe que Pacenote Pal).
# Lit la memoire partagee du jeu, prend les vraies notes de la speciale (pacenote_pack), les dit (ta voix phrase par phrase,
# sinon la voix du pack) et les affiche dans un overlay aux styles RSIM. Rien d'autre.
import json
import os
import queue
import random
import sys
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
os.chdir(BASE)
sys.path.insert(0, BASE)
if sys.stdout is None or getattr(sys, "frozen", False):
    sys.stdout = sys.stderr = open(os.path.join(BASE, "rsim_notes.log"), "a", encoding="utf-8", buffering=1)

import telemetry   # noqa: E402
import realnotes   # noqa: E402

PORT = 8899
WEB = os.path.join(BASE, "web")
CFG_F = os.path.join(BASE, "rsim_notes.json")
PN_DIR = os.path.join(BASE, "telemetry", "pacenotes")
DEF = {"style": "acr", "scale": 1.2, "opacity": 0.9, "count": 3, "warn": 80, "pos": "top", "x": None, "y": None, "locked": True, "on": True,
       "voice": "French", "mine": True, "callS": 4.0, "minM": 40, "sound": True,
       "rate": 1.0, "gapMs": 0,
       "pnpDir": "",                                       # dossier de Pacenote Pal (ta voix y est exportee)
       "cdOn": True, "cdLead": 5.5, "hb": None}            # depart : 5, 4, 3, 2, 1, partez cale sur le frein a main (hb = commande apprise)
MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8", ".css": "text/css", ".png": "image/png",
        ".svg": "image/svg+xml", ".json": "application/json", ".wav": "audio/wav", ".ico": "image/x-icon", ".woff2": "font/woff2", ".ttf": "font/ttf"}


def load_cfg():
    try:
        return dict(DEF, **json.load(open(CFG_F, encoding="utf-8")))
    except Exception:
        return dict(DEF)


def pnp_dirs(extra=""):
    """Ou est Pacenote Pal ? (dossier qui contient PacenotePal.exe)"""
    h = os.path.expanduser("~")
    roots = [extra, os.path.join(BASE, "PacenotePal"), BASE] + [os.path.join(h, d) for d in ("Desktop", "Bureau", "Downloads", "Téléchargements", "Documents")]
    out = []
    for r in roots:
        if not r or not os.path.isdir(r):
            continue
        for d in [r] + [os.path.join(r, n) for n in os.listdir(r) if "pacenote" in n.lower() and os.path.isdir(os.path.join(r, n))]:
            for d2 in (d, os.path.join(d, "PacenotePal")):
                if os.path.isfile(os.path.join(d2, "PacenotePal.exe")) and d2 not in out:
                    out.append(d2)
    return out


def wav44(src):
    """Ta voix (24 kHz) -> PCM 16 bits mono 44,1 kHz (format de Pacenote Pal), octets bruts."""
    import array
    with wave.open(src) as w:
        r_, ch = w.getframerate(), w.getnchannels()
        a = array.array("h", w.readframes(w.getnframes()))
    if ch > 1:
        a = array.array("h", a[::ch])
    if r_ == 44100 or len(a) < 2:
        return a
    k, n = r_ / 44100.0, int(len(a) * 44100 / r_)
    out = array.array("h", bytes(2 * n))
    for j in range(n):
        x = j * k
        i = int(x)
        f = x - i
        b = a[i + 1] if i + 1 < len(a) else a[i]
        out[j] = int(a[i] * (1 - f) + b * f)
    return out


def write44(path, a):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(a.tobytes())


class Notes:
    def __init__(self):
        self.cfg = load_cfg()
        self.rn = realnotes.RealNotes(BASE, PN_DIR)
        self.ac = telemetry.AcFamily()
        self.open = False
        self.frame = {"connected": False}
        self.stage, self.notes, self.said, self.dist, self.last_d = None, [], set(), 0.0, None
        self.t_last = None
        self.q = queue.Queue(maxsize=6)
        self.cache = {}
        self.app_win = None                  # rappel de la fenetre overlay (pywebview)
        self.hb_val, self.hb_learn, self.hb_msg = 0.0, None, ""
        self.cd = {"armed": False, "pull": None, "done": False}
        threading.Thread(target=self.loop, daemon=True).start()
        threading.Thread(target=self.player, daemon=True).start()
        threading.Thread(target=self.hb_loop, daemon=True).start()

    # ---------- frein a main (volant / frein a main USB) : lance le compte a rebours comme dans le jeu
    def hb_loop(self):
        try:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            import pygame
            pygame.display.init()
            pygame.joystick.init()
        except Exception as e:
            self.hb_msg = "manettes illisibles (%s)" % e
            return
        joys, scan_at = [], 0

        def state(j):
            return [j.get_axis(k) for k in range(j.get_numaxes())], [j.get_button(k) for k in range(j.get_numbuttons())]
        while True:
            try:
                if time.time() - scan_at > 5:
                    scan_at = time.time()
                    if pygame.joystick.get_count() != len(joys):
                        joys = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]
                        for j in joys:
                            try:
                                j.init()
                            except Exception:
                                pass
                pygame.event.pump()
                L = self.hb_learn
                if L is not None:                            # apprentissage : ce qui bouge le plus pendant que tu tires
                    if "base" not in L:
                        L["base"] = {j.get_name() + "#%d" % i: state(j) for i, j in enumerate(joys)}
                        L["best"] = None
                    for i, j in enumerate(joys):
                        k = j.get_name() + "#%d" % i
                        ax, bt = state(j)
                        b0 = L["base"].get(k)
                        if not b0:
                            continue
                        for n, v in enumerate(ax):
                            dlt = abs(v - b0[0][n]) if n < len(b0[0]) else 0
                            if dlt > 0.5 and (not L["best"] or dlt > L["best"][3]):
                                L["best"] = (j.get_name(), "axis", n, dlt, b0[0][n], v)
                        for n, v in enumerate(bt):
                            if v and n < len(b0[1]) and not b0[1][n] and not L["best"]:
                                L["best"] = (j.get_name(), "button", n, 1.0, 0, 1)
                    if time.time() > L["until"]:
                        bst = L["best"]
                        self.hb_learn = None
                        if bst:
                            name, kind, n, _, rest, pull = bst
                            self.save({"hb": {"dev": name, "kind": kind, "n": n, "rest": round(rest, 3), "pull": round(pull, 3)}})
                            self.hb_msg = "Frein à main appris : %s (%s %d)" % (name, "axe" if kind == "axis" else "bouton", n + 1)
                        else:
                            self.hb_msg = "Rien détecté : recommence en tirant bien le frein à main"
                hb = self.cfg.get("hb")
                v = 0.0
                if hb:
                    j = next((x for x in joys if x.get_name() == hb["dev"]), None)
                    if j:
                        if hb["kind"] == "button":
                            v = 1.0 if hb["n"] < j.get_numbuttons() and j.get_button(hb["n"]) else 0.0
                        elif hb["n"] < j.get_numaxes():
                            span = (hb["pull"] - hb["rest"]) or 1
                            v = max(0.0, min(1.0, (j.get_axis(hb["n"]) - hb["rest"]) / span))
                self.hb_val = v
            except Exception as e:
                self.hb_msg = "manette : %s" % e
            time.sleep(0.02)

    def countdown(self, d, now):
        """Avant le depart : frein a main tire -> 5, 4, 3, 2, 1, partez, cales sur le depart du jeu (appris a chaque depart)."""
        C, cur = self.cd, d.get("cur") or 0
        at_start = (d.get("speed") or 0) < 1 and self.dist < 5 and cur <= 0
        if at_start and not C["pull"]:
            C["armed"] = True
        if C["armed"] and not C["pull"] and self.hb_val > 0.6:
            C["pull"], C["armed"] = now, False
            if self.cfg.get("cdOn", True) and self.cfg.get("sound", True):
                self.cd_play(now)
        if C["pull"] and cur > 0:                       # le chrono du jeu demarre = « partez » : on apprend le vrai delai
            go = now - cur
            meas = go - C["pull"]
            if 2.0 < meas < 15.0:
                self.save({"cdLead": round(0.5 * float(self.cfg.get("cdLead", 5.5)) + 0.5 * meas, 2)})
            C["pull"] = None
        if C["pull"] and now - C["pull"] > 20:
            C["pull"] = None

    def cd_play(self, t0):
        L = float(self.cfg.get("cdLead", 5.5))
        mine = [self.rn.clip(k) for k in realnotes.CD_IDS] if self.cfg.get("mine", True) else [None] * 6
        plan = []
        if all(mine):                                  # ta voix : chaque chiffre a sa seconde
            plan = [(t0 + L - (5 - i), [mine[i]]) for i in range(6)]
        else:                                           # voix du pack : « 5, 4, 3, 2, 1 » d'une traite puis « partez »
            fd = dict(self.rn.voices()).get(self.cfg.get("voice") or "French") or ""
            a, b = os.path.join(fd, "EventCountdown.wav"), os.path.join(fd, "EventCountdownGo.wav")
            if os.path.isfile(a):
                plan.append((t0 + L - 5, [a]))
            if os.path.isfile(b):
                plan.append((t0 + L, [b]))

        def run():
            for t, fs in plan:
                time.sleep(max(0.0, t - time.time()))
                try:
                    self.q.put_nowait((fs, time.time()))
                except queue.Full:
                    pass
        threading.Thread(target=run, daemon=True).start()

    def save(self, b=None):
        if any(k in (b or {}) for k in ("rate", "gapMs", "voice", "mine")):
            self.cache.clear()
            if self.notes:
                threading.Thread(target=self.warm, args=(list(self.notes),), daemon=True).start()
        for k, v in (b or {}).items():
            if k in DEF:
                self.cfg[k] = v
        try:
            json.dump(self.cfg, open(CFG_F, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except OSError:
            pass
        if self.app_win:
            try:
                self.app_win(dict(self.cfg))
            except Exception as e:
                print("  ! overlay :", e)
        return self.cfg

    def pnp_dir(self):
        if self.cfg.get("pnpDir"):
            return self.cfg["pnpDir"]
        if time.time() - getattr(self, "_pnp_at", 0) > 15:
            self._pnp_at = time.time()
            self._pnp = next(iter(pnp_dirs()), "")
        return self._pnp

    # ---------- Pacenote Pal : ta voix exportee comme une voix de Pacenote Pal
    def pnp_export(self, d=None, name="RSIM"):
        import array
        import shutil
        dd = d or self.pnp_dir() or None
        if not dd or not os.path.isfile(os.path.join(dd, "PacenotePal.exe")):
            return {"ok": False, "error": "Pacenote Pal introuvable : dézippe-le dans C:\\rsim-dash\\PacenotePal (ou donne son dossier)"}
        vd = os.path.join(dd, "voices", name)
        os.makedirs(vd, exist_ok=True)
        base_v = os.path.join(dd, "voices", self.cfg.get("voice") or "French")
        if not os.path.isdir(base_v):
            base_v = dict(self.rn.voices()).get(self.cfg.get("voice") or "French")
        n_base = 0
        if base_v and os.path.isdir(base_v):            # voix de base pour tout ce que tu n'as pas encore enregistre
            for f in os.listdir(base_v):
                if f.lower().endswith(".wav") and not os.path.isfile(os.path.join(vd, f)):
                    shutil.copyfile(os.path.join(base_v, f), os.path.join(vd, f))
                    n_base += 1
        n = 0
        for pid, p in self.rn.ph.items():                # chaque phrase enregistree = fichier combine « Into-Left4-Long.wav »
            c = self.rn.clip(pid)
            if not c or not p.get("toks"):
                continue
            try:
                write44(os.path.join(vd, "-".join(p["toks"]) + ".wav"), wav44(c))
                n += 1
            except Exception as e:
                print("  ! export", pid, e)
        cds = [self.rn.clip(k) for k in realnotes.CD_IDS]
        if all(cds[:5]):                                 # 5, 4, 3, 2, 1 (une seconde chacun) -> EventCountdown.wav
            out = array.array("h")
            for c in cds[:5]:
                a = wav44(c)[:44100]
                out.extend(a)
                out.extend(array.array("h", bytes(2 * (44100 - len(a)))))
            write44(os.path.join(vd, "EventCountdown.wav"), out)
            n += 5
        if cds[5]:
            write44(os.path.join(vd, "EventCountdownGo.wav"), wav44(cds[5]))
            n += 1
        cf = os.path.join(dd, "config.yml")              # Pacenote Pal prend cette voix (au prochain lancement)
        try:
            txt = open(cf, encoding="utf-8").read() if os.path.isfile(cf) else ""
            lines = [ln for ln in txt.splitlines() if not ln.startswith("voice:")] + ["voice: " + name]
            open(cf, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        except OSError as e:
            print("  ! config Pacenote Pal :", e)
        self.save({"pnpDir": dd, "sound": False, "on": False, "cdOn": False})     # RSIM ne parle plus : c'est Pacenote Pal
        return {"ok": True, "dir": vd, "mine": n, "base": n_base}

    # ---------- son
    def join(self, files):
        rate, gms = float(self.cfg.get("rate", 1.0) or 1.0), int(self.cfg.get("gapMs", 0) or 0)
        key = (tuple(files), rate, gms)
        if key in self.cache:
            return self.cache[key]
        import array
        try:
            from analysis import Voice as _V                 # memes outils que la voix de RSIM : blancs, vitesse sans changer la voix
        except Exception:
            _V = None
        sr, out = 44100, array.array("h")
        xf = int(sr * 0.012)                               # fondu enchaine 12 ms entre deux mots : plus de « et … » hache ni de clic
        for i, p in enumerate(files):
            try:
                with wave.open(p) as w:
                    if w.getsampwidth() != 2:
                        continue
                    r_, ch = w.getframerate(), w.getnchannels()
                    a = array.array("h", w.readframes(w.getnframes()))
            except Exception:
                continue
            if ch > 1:
                a = array.array("h", a[::ch])
            if r_ != sr and len(a) > 1:                  # ta voix (24 kHz) -> 44,1 kHz
                k = r_ / float(sr)
                a = array.array("h", (a[min(len(a) - 1, int(j * k))] for j in range(int(len(a) / k))))
            if _V:
                try:
                    a = _V.trim(a, thr=0.02, keep=0.02, sr=sr)
                    a = _V.squeeze(a, sr=sr)
                    if abs(rate - 1.0) > 0.02:
                        a = _V.stretch(a, rate, sr=sr)
                except Exception:
                    pass
            if not out:
                out.extend(a)
                continue
            if gms > 0:
                out.extend(array.array("h", bytes(2 * int(sr * gms / 1000.0))))
                out.extend(a)
                continue
            n = min(xf, len(out), len(a))
            st = len(out) - n
            for j in range(n):
                k = j / float(n)
                out[st + j] = max(-32768, min(32767, int(out[st + j] * (1 - k) + a[j] * k)))
            out.extend(a[n:])
        if not out:
            return None
        import io
        b = io.BytesIO()
        with wave.open(b, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(out.tobytes())
        data = b.getvalue()
        if len(self.cache) > 800:
            self.cache.clear()
        self.cache[key] = data
        return data

    def files(self, n):
        return self.rn.files(n.get("ph"), voice=self.cfg.get("voice"), mine=self.cfg.get("mine", True))

    def player(self):
        while True:
            files, t0 = self.q.get()
            if time.time() - t0 > 2.5:                   # trop tard : on saute (la suite reste a l'heure)
                continue
            data = self.join(files)
            if not data:
                continue
            try:
                import winsound
                winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
            except Exception:
                time.sleep(0.3)

    def warm(self, notes):
        for n in notes:
            try:
                self.join(self.files(n))
            except Exception:
                pass

    # ---------- jeu
    def set_stage(self, track):
        name = self.rn.match(track) if self.rn.ok else None
        self.stage = name
        self.notes = self.rn.notes(name) if name else []
        self.said, self.dist, self.last_d = set(), 0.0, None
        print("  > Spéciale : %s -> %s (%d notes)" % (track, name or "aucune note", len(self.notes)))
        if self.notes and self.cfg.get("sound", True):
            threading.Thread(target=self.warm, args=(list(self.notes),), daemon=True).start()

    def loop(self):
        track = None
        while True:
            try:
                if not self.open:
                    self.open = self.ac.open()
                    if not self.open:
                        self.frame = {"connected": False}
                        time.sleep(1.0)
                        continue
                d = self.ac.read()
                if not self.ac.alive() and (d.get("speed") or 0) < 1:
                    if time.time() - self.ac.last_change > 8:
                        self.ac.close()
                        self.open = False
                        self.frame = {"connected": False}
                        time.sleep(1.0)
                        continue
                if "rally" not in (d.get("game") or "").lower() and d.get("game") != "ACC / AC Rally":
                    self.frame = {"connected": False, "game": d.get("game")}
                    time.sleep(0.5)
                    continue
                if d.get("track") != track:
                    track = d.get("track")
                    self.set_stage(track)
                self.tick(d)
            except Exception as e:
                print("  ! lecture :", e)
                self.open = False
                time.sleep(1.0)
            time.sleep(0.05)

    def tick(self, d):
        now, spd = time.time(), max(0.0, d.get("speed") or 0)
        dt_ = d.get("distTrav")
        if dt_ is not None:
            dist = dt_
        else:                                            # pas de distance du jeu : vitesse integree
            dist = self.dist + (spd / 3.6) * max(0.0, min(0.5, now - (self.t_last or now))) if not d.get("paused") else self.dist
        self.t_last = now
        if self.last_d is not None and dist < self.last_d - 80:      # restart : on reprend depuis le debut
            self.said = set()
        if dist < 3 and spd < 1:
            self.said = set()
        self.dist, self.last_d = dist, dist
        try:
            self.countdown(d, now)
        except Exception as e:
            print("  ! depart :", e)
        lead = max(float(self.cfg.get("minM", 40)), spd / 3.6 * float(self.cfg.get("callS", 4.0)))
        if self.cfg.get("sound", True) and not d.get("paused"):
            i = 0
            while i < len(self.notes):
                n = self.notes[i]
                if n["id"] not in self.said and dist - 10 <= n["at"] <= dist + lead:
                    grp = [n]
                    while grp[-1].get("link") and i + 1 < len(self.notes):      # notes liees : dites d'une traite
                        i += 1
                        grp.append(self.notes[i])
                    fs = []
                    for g in grp:
                        self.said.add(g["id"])
                        fs += self.files(g)
                    if fs:
                        try:
                            self.q.put_nowait((fs, now))
                        except queue.Full:
                            pass
                elif n["at"] < dist - 10:
                    self.said.add(n["id"])
                i += 1
        nx = [n for n in self.notes if n["at"] >= dist - 5][:4]
        self.frame = {"connected": True, "game": d.get("game"), "track": d.get("track"), "stage": self.stage, "paused": bool(d.get("paused")),
                      "speed": spd, "pn": {"d": round(dist), "len": self.notes[-1]["at"] if self.notes else None,
                                           "next": [{"t": n["text"], "in": round(n["at"] - dist), "id": n["id"]} for n in nx]}}


N = None


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        p, q = u.path, parse_qs(u.query)
        try:
            if p == "/api/stream":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    self.wfile.write(("data: " + json.dumps(N.frame, ensure_ascii=False) + "\n\n").encode())
                    self.wfile.flush()
                    time.sleep(0.1)
            if p == "/api/ping":
                return self.send(200, {"app": "rsim-notes"})
            if p == "/api/overlay":
                return self.send(200, dict(N.cfg, app=True))
            if p == "/api/voices":                       # la fenetre overlay ne parle pas (c'est l'appli qui joue le son)
                return self.send(200, {"cfg": {"on": False}, "presets": []})
            if p == "/api/notes":
                st = N.rn.status() if N.rn.ok else {"ok": False}
                return self.send(200, {"cfg": N.cfg, "frame": N.frame, "stage": N.stage, "notes": len(N.notes), "hbVal": round(N.hb_val, 2), "hbMsg": N.hb_msg,
                                       "hbLearn": N.hb_learn is not None, "pnp": N.pnp_dir(),
                                       "cd": [{"id": k, "text": t, "rec": bool(N.rn.clip(k))} for k, t in zip(realnotes.CD_IDS, realnotes.CD_TXT)],
                                       "voices": [v for v, _ in N.rn.voices()], "pack": {k: st.get(k) for k in ("ok", "dir", "total", "done", "pct")}})
            if p == "/api/pacenotes/pack":
                o = N.rn.status() if N.rn.ok else {"ok": False}
                o["packOn"] = bool(N.cfg.get("sound", True))
                return self.send(200, o)
            if p == "/api/pacenotes/pack/stage":
                j = N.rn.stage((q.get("name") or [""])[0])
                return self.send(200 if j else 404, j or {"error": "spéciale introuvable"})
            if p == "/api/pacenotes/phrase":
                pid = (q.get("id") or [""])[0]
                fs = N.rn.files([pid], voice=N.cfg.get("voice")) if (q.get("pack") or [""])[0] else [N.rn.clip(pid)]
                fs = [f for f in fs if f]
                if not fs:
                    return self.send(404, {"error": "pas d'enregistrement"})
                return self.send(200, N.join(fs) if len(fs) > 1 or (q.get("pack") or [""])[0] else open(fs[0], "rb").read(), "audio/wav")
            fp = os.path.normpath(os.path.join(WEB, (p.lstrip("/") or "notes.html")))
            if not fp.startswith(WEB) or not os.path.isfile(fp):
                return self.send(404, {"error": "introuvable"})
            with open(fp, "rb") as f:
                return self.send(200, f.read(), MIME.get(os.path.splitext(fp)[1].lower(), "application/octet-stream"))
        except (ConnectionError, BrokenPipeError):
            return

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            b = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            b = {}
        p = urlparse(self.path).path
        if p in ("/api/overlay", "/api/notes/cfg"):
            return self.send(200, N.save(b))
        if p == "/api/voices/cfg":                       # bouton « lues en course » de la page
            return self.send(200, N.save({"sound": bool(b.get("packOn"))}))
        if p == "/api/pacenotes/phrase":
            import base64
            wav = base64.b64decode(str(b.get("wav") or "").split(",")[-1]) if b.get("wav") else b""
            ok = N.rn.set_clip(b.get("id", ""), wav if wav[:4] == b"RIFF" else b"")
            N.cache.clear()
            return self.send(200 if ok else 404, {"ok": ok, "done": N.rn.status()["done"]})
        if p == "/api/notes/pnp":                        # {dir?} : exporter ta voix vers Pacenote Pal
            return self.send(200, N.pnp_export(b.get("dir") or None))
        if p == "/api/notes/hb":                         # apprendre le frein a main : tire-le dans les 6 s
            N.hb_msg = "Tire le frein à main maintenant…"
            N.hb_learn = {"until": time.time() + 6}
            return self.send(200, {"ok": True})
        if p == "/api/notes/cdtest":                     # ecouter le depart tel qu'il sera dit
            N.cd_play(time.time() - float(N.cfg.get("cdLead", 5.5)) + 5.2)
            return self.send(200, {"ok": True})
        if p == "/api/notes/reload":
            N.rn.load()
            N.set_stage(N.frame.get("track"))
            return self.send(200, {"ok": N.rn.ok})
        if p == "/api/notes/test":
            n0 = next((x for x in N.notes[:1]), None) or {"ph": list(N.rn.ph)[:1]}
            fs = N.files(n0)
            if fs:
                N.q.put_nowait((fs, time.time()))
            return self.send(200, {"ok": bool(fs)})
        return self.send(404, {"error": "?"})


def clickthrough(title, on):
    try:
        import ctypes
        u = ctypes.windll.user32
        for _ in range(50):
            h = u.FindWindowW(None, title)
            if h:
                ex = u.GetWindowLongW(h, -20) | 0x80000 | 0x80 | 0x8
                ex = ex | 0x20 if on else ex & ~0x20
                u.SetWindowLongW(h, -20, ex)
                u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40)
                return
            time.sleep(0.1)
    except Exception:
        pass


def start_backend():
    """Moteur des notes + son + petit serveur (port 8899). Renvoie l'adresse, ou None s'il tourne deja."""
    global N
    N = Notes()
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", PORT), H)       # le telephone peut aussi ouvrir les reglages des notes
    except OSError:
        print("RSIM Notes est deja lance")
        return None
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/" % PORT
    print("RSIM Notes :", url)
    return url


def setup_overlay(webview, url):
    """Fenetre overlay des notes (transparente, par-dessus le jeu). Renvoie la fonction a lancer avec webview.start."""
    OV = {"w": None, "cfg": {}}

    def size(c):
        k = float(c.get("scale") or 1)
        return int((165 * int(c.get("count") or 3) + 60) * k), int(240 * k)

    def place(c, w, h):
        try:
            sc = webview.screens[0]
            sw, sh = sc.width, sc.height
        except Exception:
            sw, sh = 1920, 1080
        if c.get("pos") == "custom" and c.get("x") is not None:
            return int(c["x"]), int(c["y"])
        return {"top": ((sw - w) // 2, 40), "bottom": ((sw - w) // 2, sh - h - 90), "left": (30, (sh - h) // 3), "right": (sw - w - 30, (sh - h) // 3),
                "topleft": (30, 40), "topright": (sw - w - 30, 40)}.get(c.get("pos"), ((sw - w) // 2, 40))

    def moved(x, y):
        if not OV["cfg"].get("locked") and x > -10000 and y > -10000:
            N.cfg.update(pos="custom", x=x, y=y)
            N.save()

    def overlay(c):
        old, OV["cfg"] = OV["cfg"], c
        w = OV["w"]
        if not c.get("on"):
            if w:
                OV["w"] = None
                try:
                    w.destroy()
                except Exception:
                    pass
            return
        ww, hh = size(c)
        x, y = place(c, ww, hh)
        if not w:
            kw = dict(width=ww, height=hh, x=x, y=y, frameless=True, on_top=True, easy_drag=True, transparent=True,
                      background_color="#000000", resizable=False, focus=False)
            try:
                w = webview.create_window("RSIM Notes overlay", url + "overlay.html", **kw)
            except TypeError:
                kw.pop("focus", None)
                w = webview.create_window("RSIM Notes overlay", url + "overlay.html", **kw)
            OV["w"] = w
            try:
                w.events.moved += moved
            except Exception:
                pass
            w.events.shown += lambda: threading.Thread(target=clickthrough, args=("RSIM Notes overlay", c.get("locked", True)), daemon=True).start()
            return
        try:
            if (old.get("scale"), old.get("count")) != (c.get("scale"), c.get("count")):
                w.resize(ww, hh)
            if c.get("pos") != "custom" and (old.get("pos"), old.get("scale"), old.get("count")) != (c.get("pos"), c.get("scale"), c.get("count")):
                w.move(x, y)
        except Exception:
            pass
        if old.get("locked") != c.get("locked"):
            threading.Thread(target=clickthrough, args=("RSIM Notes overlay", c.get("locked", True)), daemon=True).start()

    N.app_win = overlay
    return lambda: overlay(dict(N.cfg))


def allow_mic(main_w):
    try:
        from System import Action                     # micro autorise dans la fenetre (enregistrer ta voix)
        from Microsoft.Web.WebView2.Core import CoreWebView2PermissionKind as K, CoreWebView2PermissionState as S

        def micro():
            try:
                wv = main_w.native.browser.webview

                def ok(sender, a):
                    if a.PermissionKind == K.Microphone:
                        a.State = S.Allow

                def add():
                    if wv.CoreWebView2 is not None:
                        wv.CoreWebView2.PermissionRequested += ok
                main_w.native.Invoke(Action(add))
            except Exception:
                pass
        main_w.events.loaded += micro
    except Exception:
        pass


def main():
    url = start_backend()
    if not url:
        return
    try:
        import webview
    except ImportError:
        import webbrowser
        webbrowser.open(url + "notes.html")
        while True:
            time.sleep(3600)
    go = setup_overlay(webview, url)
    w = webview.create_window("RSIM Notes", url + "notes.html", width=980, height=760, background_color="#0E0F12")
    allow_mic(w)
    webview.start(go)


if __name__ == "__main__":
    main()
