"""RSIM - camera de recul pour le dash CarPlay, envoyee au telephone en MJPEG.
Source 1 (qualite native, Assetto Corsa + CSP) : l'appli CSP « rsim_rearcam » (dossier csp/ de RSIM, copiee dans
<AC>/apps/lua/) dessine la vue arriere de la voiture et l'enregistre en JPEG ; RSIM la relit et l'envoie.
Source 2 (repli, tous les jeux) : on filme une zone de l'ecran du PC (retroviseur du jeu).
FFmpeg ne tourne que tant qu'un telephone regarde (marche arriere), puis s'arrete tout seul.
Reglages (rearcam.json) : zone x, y, l, h sur l'ecran, ecran n°, images/s, qualite, miroir."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time

WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0
DEFAULT = {"x": 760, "y": 40, "w": 400, "h": 130, "mon": 0, "fps": 20, "q": 6, "flip": False, "width": 800,
           "src": "auto",                                                # auto = appli CSP si elle repond, sinon ecran
           "cw": 1280, "ch": 720, "cfps": 20, "fov": 120, "back": 2.2, "height": 0.85, "pitch": 18, "cq": 1, "lod": 3}
CSP_KEYS = {"cw": "W", "ch": "H", "cfps": "FPS", "fov": "FOV", "back": "BACK", "height": "HEIGHT", "pitch": "PITCH", "cq": "QUALITY", "lod": "LOD"}
FLOATS = ("back", "height", "pitch")
APP = "rsim_rearcam"
TOP_KEYS = {"tw": "W", "th": "H", "tfps": "FPS", "tfov": "FOV", "talt": "ALT", "ttilt": "TILT", "tahead": "AHEAD", "tmode": "MODE"}     # vue du dessus (GPS « vue reelle »)
TOP_DEF = {"tw": 1280, "th": 720, "tfps": 15, "tfov": 50, "talt": 60, "ttilt": 0, "tahead": 0.25, "tmode": 0}     # tmode 1 = vue 360° de la camera de recul


class RearCam:
    def __init__(self, base, ffmpeg_fn, ac_dir_fn=None):
        self.base, self.ffmpeg_fn, self.ac_dir_fn = base, ffmpeg_fn, ac_dir_fn or (lambda: "")
        self.path = os.path.join(base, "rearcam.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.cfg = dict(DEFAULT, **json.load(f))
        except (OSError, ValueError):
            self.cfg = dict(DEFAULT)
        self.lock = threading.Lock()
        self.proc, self.frame, self.seq, self.err = None, None, 0, ""
        self.viewers, self.last_view = 0, 0.0

    # ------------------------------------------------------------ reglages
    def out(self):
        try:
            import capture
            sw, sh = capture.screen_size()
        except Exception:
            sw, sh = 1920, 1080
        app = self.app_dir()
        return dict(self.cfg, running=bool(self.proc and self.proc.poll() is None), viewers=self.viewers, err=self.err,
                    ffmpeg=bool(self.ffmpeg_fn()), sw=sw, sh=sh, ac=bool(self.ac_dir_fn()),
                    cspInstalled=bool(app and os.path.isfile(os.path.join(app, APP + ".lua"))), live=getattr(self, "live", ""))

    def set(self, data):
        for k in DEFAULT:
            if k in data:
                v = data[k]
                if k == "flip":
                    self.cfg[k] = bool(v)
                elif k == "src":
                    self.cfg[k] = v if v in ("auto", "csp", "screen") else "auto"
                elif k in FLOATS:
                    self.cfg[k] = round(float(v), 2)
                else:
                    self.cfg[k] = max(0, int(float(v)))
        self.cfg["w"], self.cfg["h"] = max(32, self.cfg["w"]) // 2 * 2, max(32, self.cfg["h"]) // 2 * 2
        self.cfg["fps"] = min(30, max(5, self.cfg["fps"]))
        self.cfg["q"] = min(20, max(2, self.cfg["q"]))
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f)
        except OSError:
            pass
        self.write_csp_cfg()
        self.stop()                                   # relance avec la nouvelle zone au prochain affichage
        return self.out()

    # ------------------------------------------------------------ appli CSP (qualite native)
    def app_dir(self):
        d = self.ac_dir_fn()
        return os.path.join(d, "apps", "lua", APP) if d else ""

    def install(self):
        """Copie l'appli CSP de RSIM (csp/rsim_rearcam) dans Assetto Corsa. A faire jeu ferme (CSP charge les applis au lancement)."""
        src, dst = os.path.join(self.base, "csp", APP), self.app_dir()
        if not dst:
            return {"ok": False, "error": "Assetto Corsa introuvable"}
        if not os.path.isdir(src):
            return {"ok": False, "error": "dossier csp/%s absent de RSIM" % APP}
        try:
            os.makedirs(dst, exist_ok=True)
            for f in os.listdir(src):
                if os.path.isfile(os.path.join(src, f)):
                    shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
            self.write_csp_cfg()
        except OSError as e:
            return {"ok": False, "error": str(e)}
        return dict(self.out(), ok=True)

    def sync_app(self):
        """Met a jour l'appli CSP deja installee si RSIM en a une version plus recente (phares / clignotants pour les dashs)."""
        src, dst = os.path.join(self.base, "csp", APP), self.app_dir()
        if not dst or not os.path.isdir(dst) or not os.path.isdir(src):
            return False
        ch = False
        for f in os.listdir(src):
            a, b = os.path.join(src, f), os.path.join(dst, f)
            try:
                if os.path.isfile(a) and (not os.path.isfile(b) or open(a, "rb").read() != open(b, "rb").read()):
                    shutil.copy2(a, b)
                    ch = True
            except OSError:
                pass
        return ch

    def car_state(self):
        """Phares / clignotants lus par l'appli CSP (out/state.txt). None si absent ou trop vieux."""
        d = self.app_dir()
        if not d:
            return None
        f = os.path.join(d, "out", "state.txt")
        try:
            mt = os.path.getmtime(f)
            if time.time() - mt > 3:
                return None
            if getattr(self, "_st_mt", None) != mt:
                with open(f, encoding="utf-8") as fh:
                    v = [int(x) for x in fh.read().split()[:6]]
                self._st_mt, self._st = mt, v
            hl, hb, bl, br, hz, ph = self._st
            return {"lights": bool(hl), "lightsStage": 2 if hb else 1 if hl else 0,
                    "blinkL": bool((bl or hz) and ph), "blinkR": bool((br or hz) and ph), "hazard": bool(hz)}
        except (OSError, ValueError):
            return None

    def park(self):
        """Radar de recul lu par l'appli CSP (out/park.txt) : distances des 10 capteurs + gabarit de la voiture. None si inactif."""
        d = self.app_dir()
        if not d:
            return None
        f = os.path.join(d, "out", "park.txt")
        try:
            if time.time() - os.path.getmtime(f) > 2:
                return None
            with open(f, encoding="utf-8") as fh:
                v = fh.read().split()
            if not v or v[0] != "1" or len(v) < 17:
                return None
            n = [float(x) for x in v[2:17]]
            return {"d": n[:10], "hw": n[10], "front": n[11], "rear": n[12], "cx": n[13], "gy": n[14]}
        except (OSError, ValueError):
            return None

    def calib(self, action):
        """« Je touche » / effacer : transmis a l'appli CSP (calib.txt), qui mesure et garde la correction par voiture."""
        d = self.app_dir()
        if not d or not os.path.isdir(d):
            return {"ok": False, "error": "Appli CSP RSIM introuvable"}
        try:
            with open(os.path.join(d, "calib.txt"), "w", encoding="utf-8") as f:
                f.write("%d %s" % (int(time.time() * 1000), "reset" if action == "reset" else "touch"))
            return {"ok": True}
        except OSError as e:
            return {"ok": False, "error": str(e)}

    def write_csp_cfg(self):
        d = self.app_dir()
        if not d or not os.path.isdir(d):
            return
        c = self.cfg
        c["cw"], c["ch"] = min(2560, max(320, c["cw"])) // 2 * 2, min(1080, max(180, c["ch"])) // 2 * 2
        lines = ["[CAM]"] + ["%s=%s" % (v, c[k]) for k, v in CSP_KEYS.items()]
        lines += ["", "[TOP]"] + ["%s=%s" % (v, c.get(k, TOP_DEF[k])) for k, v in TOP_KEYS.items()]
        try:
            with open(os.path.join(d, "config.ini"), "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        except OSError:
            pass

    def top_set(self, data):
        """Reglages de la vue du dessus (hauteur = zoom, inclinaison = 3D)."""
        for k, (lo, hi) in {"talt": (4, 400), "ttilt": (0, 82), "tfov": (20, 90), "tfps": (5, 30), "tahead": (-0.3, 0.6), "tw": (320, 1920), "th": (180, 1080), "tmode": (0, 1)}.items():
            if k in data:
                try:
                    self.cfg[k] = max(lo, min(hi, float(data[k]) if k == "tahead" else int(float(data[k]))))
                except (TypeError, ValueError):
                    pass
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f)
        except OSError:
            pass
        self.write_csp_cfg()
        return {k: self.cfg.get(k, TOP_DEF[k]) for k in TOP_DEF}

    def stream_top(self, write):
        """Flux de la vue du dessus rendue par CSP (seulement AC + appli CSP RSIM)."""
        return self._csp_frames(write, "_top")

    def _csp_frames(self, write, kind=""):
        """Images rendues par CSP (out/a.jpg / b.jpg + seq.txt). Renvoie False si l'appli ne repond pas."""
        d = self.app_dir()
        if not d or not os.path.isfile(os.path.join(d, APP + ".lua")):
            return False
        out, want = os.path.join(d, "out"), os.path.join(d, "want%s.txt" % kind)
        last_seq, last_img, t_want, t0 = None, time.time(), 0, time.time()
        got = False
        while True:
            now = time.time()
            self.last_view = now
            if now - t_want > 1:                      # « je regarde » : CSP dessine meme sans marche arriere
                try:
                    with open(want, "w") as f:
                        f.write(str(int(now)))
                except OSError:
                    return got
                t_want = now
            try:
                with open(os.path.join(out, "seq%s.txt" % kind), encoding="utf-8") as f:
                    sq = f.read().split()
            except OSError:
                sq = []
            if len(sq) == 2 and sq[0] != last_seq:
                fr = None
                for name in (sq[1], sq[1].replace("a.jpg", "b.jpg") if sq[1].endswith("a.jpg") else sq[1].replace("b.jpg", "a.jpg")):
                    try:
                        with open(os.path.join(out, name), "rb") as f:
                            b = f.read()
                    except OSError:
                        continue
                    if b[:2] == b"\xff\xd8" and b.rstrip(b"\x00")[-2:] == b"\xff\xd9":
                        fr = b
                        break
                if fr:
                    last_seq, last_img, got = sq[0], now, True
                    if not kind:
                        self.live = "csp"
                    if not write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(fr) + fr + b"\r\n"):
                        return True
            if now - last_img > (8 if not got else 5):   # plus d'images : jeu ferme / appli pas chargee
                return got
            time.sleep(0.012)

    # ------------------------------------------------------------ capture
    def _src(self, full=False):
        c = self.cfg
        if full:
            return [["-f", "lavfi", "-i", "ddagrab=output_idx=%d:framerate=2,hwdownload,format=bgra" % c["mon"]],
                    ["-f", "gdigrab", "-framerate", "2", "-i", "desktop"]]
        return [["-f", "lavfi", "-i", "ddagrab=output_idx=%d:framerate=%d:offset_x=%d:offset_y=%d:video_size=%dx%d,hwdownload,format=bgra"
                 % (c["mon"], c["fps"], c["x"], c["y"], c["w"], c["h"])],
                ["-f", "gdigrab", "-framerate", str(c["fps"]), "-offset_x", str(c["x"]), "-offset_y", str(c["y"]),
                 "-video_size", "%dx%d" % (c["w"], c["h"]), "-i", "desktop"]]

    def shot(self):
        """Image de tout l'ecran (petite) pour choisir la zone sur le telephone."""
        ff = self.ffmpeg_fn()
        if not ff:
            return None
        for src in self._src(full=True):
            try:
                r = subprocess.run([ff, "-loglevel", "error"] + src + ["-frames:v", "1", "-vf", "scale=960:-2", "-q:v", "5", "-f", "mjpeg", "pipe:1"],
                                   capture_output=True, timeout=12, creationflags=NOWIN)
                if r.stdout[:2] == b"\xff\xd8" and len(r.stdout) > 3000:
                    return r.stdout
            except Exception:
                continue
        return None

    def _start(self):
        ff = self.ffmpeg_fn()
        if not ff:
            self.err = "ffmpeg introuvable"
            return False
        vf = "scale=%d:-2" % self.cfg["width"] + (",hflip" if self.cfg["flip"] else "")
        for src in self._src():
            try:
                p = subprocess.Popen([ff, "-loglevel", "error"] + src + ["-vf", vf, "-q:v", str(self.cfg["q"]), "-f", "mjpeg", "pipe:1"],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
            except Exception as e:
                self.err = str(e)
                continue
            time.sleep(0.8)
            if p.poll() is None:
                self.proc, self.err = p, ""
                threading.Thread(target=self._read, args=(p,), daemon=True).start()
                threading.Thread(target=self._watch, args=(p,), daemon=True).start()
                return True
        self.err = self.err or "capture impossible"
        return False

    def _read(self, p):
        buf = b""
        while p.poll() is None:
            ch = p.stdout.read(65536)
            if not ch:
                break
            buf += ch
            while True:
                a = buf.find(b"\xff\xd8")
                b = buf.find(b"\xff\xd9", a + 2) if a >= 0 else -1
                if a < 0 or b < 0:
                    if len(buf) > 4000000:
                        buf = b""
                    break
                self.frame, self.seq = buf[a:b + 2], self.seq + 1
                buf = buf[b + 2:]

    def _watch(self, p):
        while p.poll() is None:                       # plus personne ne regarde depuis 4 s : on coupe ffmpeg
            time.sleep(1)
            if self.viewers <= 0 and time.time() - self.last_view > 4:
                self.stop()
                break

    def stop(self):
        with self.lock:
            p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass

    def stream(self, write):
        """write(bytes) -> False si le telephone a coupe. Envoie les images tant qu'il regarde."""
        if self.cfg.get("src", "auto") in ("auto", "csp"):
            self.viewers += 1
            try:
                if self._csp_frames(write) or self.cfg.get("src") == "csp":
                    return
            finally:
                self.viewers -= 1
        self.live = "screen"
        with self.lock:
            if not (self.proc and self.proc.poll() is None) and not self._start():
                return
        self.viewers += 1
        last = -1
        try:
            t0 = time.time()
            while True:
                self.last_view = time.time()
                if self.seq != last and self.frame:
                    last, fr = self.seq, self.frame
                    if not write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(fr) + fr + b"\r\n"):
                        break
                    t0 = time.time()
                elif time.time() - t0 > 6:            # plus d'image : capture tombee
                    break
                time.sleep(0.01)
        finally:
            self.viewers -= 1
