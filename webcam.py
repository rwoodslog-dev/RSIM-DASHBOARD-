"""RSIM - webcams : enregistrees en meme temps que la capture video de l'ecran (bouton ⏺).
Chaque webcam choisie donne sa propre video a cote de celle de l'ecran : <date>_<voiture>_cam<N>_<nom>.mp4
(meme debut, pour les caler au montage). Reglages par webcam (webcams.json) : resolution, images/s,
luminosite, contraste, saturation, gamma, teinte, nettete, zoom + cadrage (angle de vision), rotation, miroir.
Les reglages d'image sont appliques par ffmpeg (identiques en apercu et en video). Les reglages materiels de la
camera (exposition, mise au point, balance des blancs) s'ouvrent dans la fenetre Windows de la webcam.
Une webcam ne peut etre ouverte que par un seul programme a la fois : pas d'apercu pendant l'enregistrement."""
import json
import os
import re
import subprocess
import sys
import threading
import time

WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0

DEF = {"on": False, "label": "", "w": 1280, "h": 720, "fps": 30, "codec": "auto",
       "bright": 0.0, "contrast": 1.0, "sat": 1.0, "gamma": 1.0, "hue": 0, "sharp": 0.0,
       "zoom": 1.0, "panx": 0.0, "pany": 0.0, "rot": 0, "mirror": False, "flipv": False, "mbps": 8,
       "fmt": "land"}                       # fmt : land = paysage tel quel, port = portrait 9:16 recadre, sq = carre
LIM = {"w": (160, 3840), "h": (120, 2160), "fps": (5, 120), "bright": (-0.5, 0.5), "contrast": (0.3, 2.5), "sat": (0, 3),
       "gamma": (0.3, 3), "hue": (-180, 180), "sharp": (0, 2), "zoom": (1, 4), "panx": (-1, 1), "pany": (-1, 1), "mbps": (2, 40)}


def slug(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", s or "").strip("_")[:30] or "cam"


class Webcams:
    def __init__(self, base, cap):
        self.base, self.cap = base, cap
        self.path = os.path.join(base, "webcams.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.cfg = json.load(f)
        except Exception:
            self.cfg = {}
        self.devs, self.modes, self.dev_at = [], {}, 0
        self.recs = []                       # [{name, proc, part, out}]
        self.prev = {}                       # nom -> processus d'apercu
        self.lock = threading.Lock()
        self.err = {}

    # ------------------------------------------------------------ appareils
    def ff(self):
        return self.cap.ffmpeg if self.cap else None

    def devices(self, force=False):
        """Webcams vues par Windows (DirectShow) : [{name, alt}]"""
        if not WIN or not self.ff():
            return []
        if self.devs and not force and time.time() - self.dev_at < 30:
            return self.devs
        _, err = self.cap.run(["-list_devices", "true", "-f", "dshow", "-i", "dummy"], 10)
        out, last = [], None
        for line in err.splitlines():
            m = re.search(r'"([^"]+)"\s*\(video\)', line)
            if m:
                last = {"name": m.group(1), "alt": ""}
                out.append(last)
                continue
            m = re.search(r'Alternative name\s*"([^"]+)"', line)
            if m and last is not None and not last["alt"]:
                last["alt"] = m.group(1)
        if not out:                          # anciens ffmpeg : bloc « DirectShow video devices »
            sect = False
            for line in err.splitlines():
                if "video devices" in line:
                    sect = True
                elif "audio devices" in line:
                    sect = False
                elif sect:
                    m = re.search(r'\]\s+"([^"]+)"', line)
                    if m:
                        out.append({"name": m.group(1), "alt": ""})
        # webcams identiques (meme nom) : chacune a son propre nom « Nom #2 », « Nom #3 » et est ouverte par son
        # identifiant Windows unique (alternative name) ou, a defaut, par son numero parmi les webcams du meme nom
        seen = {}
        for d in out:
            k = seen.get(d["name"], 0)
            seen[d["name"]] = k + 1
            d["dev"], d["num"] = d["name"], k
            if k:
                d["name"] = "%s #%d" % (d["name"], k + 1)
        self.devs, self.dev_at = out, time.time()
        return out

    def dev_id(self, name):
        for d in self.devs or self.devices():
            if d["name"] == name:
                return d["alt"] or d.get("dev", d["name"])
        return name

    def src(self, name):
        """Arguments d'ouverture de la webcam (bonne webcam meme si plusieurs portent le meme nom)."""
        for d in self.devs or self.devices():
            if d["name"] == name:
                if d["alt"]:
                    return ["-i", "video=" + d["alt"]]
                return (["-video_device_number", str(d["num"])] if d.get("num") else []) + ["-i", "video=" + d.get("dev", name)]
        return ["-i", "video=" + name]

    def options(self, name):
        """Resolutions / cadences proposees par la webcam : [{codec, w, h, fps}] (du plus grand au plus petit)."""
        if name in self.modes:
            return self.modes[name]
        _, err = self.cap.run(["-f", "dshow", "-list_options", "true"] + self.src(name), 12)
        seen, res = set(), []
        for line in err.splitlines():
            m = re.search(r"(?:vcodec=(\w+)|pixel_format=(\w+)).*?max s=(\d+)x(\d+) fps=([\d.]+)", line)
            if not m:
                continue
            codec = m.group(1) or "raw"
            w, h, fps = int(m.group(3)), int(m.group(4)), int(round(float(m.group(5))))
            k = (codec if codec == "mjpeg" else "raw", w, h, fps)
            if k in seen:
                continue
            seen.add(k)
            res.append({"codec": k[0], "w": w, "h": h, "fps": fps})
        res.sort(key=lambda o: (-o["w"] * o["h"], -o["fps"], o["codec"] != "mjpeg"))
        self.modes[name] = res
        return res

    # ------------------------------------------------------------ reglages
    def get(self, name):
        c = dict(DEF)
        c.update(self.cfg.get(name) or {})
        return c

    def set(self, name, data):
        c = self.get(name)
        for k, v in (data or {}).items():
            if k not in DEF:
                continue
            try:
                if isinstance(DEF[k], bool):
                    c[k] = bool(v)
                elif isinstance(DEF[k], str):
                    c[k] = str(v)[:40]
                elif isinstance(DEF[k], int) and k != "hue":
                    c[k] = int(float(v))
                else:
                    c[k] = float(v)
                if k in LIM:
                    c[k] = max(LIM[k][0], min(LIM[k][1], c[k]))
                if k == "rot":
                    c[k] = int(c[k]) % 360 // 90 * 90
            except (TypeError, ValueError):
                pass
        self.cfg[name] = c
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=1)
        except OSError:
            pass
        return c

    def state(self):
        devs = self.devices()
        rec = {r["name"] for r in self.recs}
        return {"ok": bool(self.ff()), "devices": [dict(d, cfg=self.get(d["name"]), rec=d["name"] in rec, err=self.err.get(d["name"], "")) for d in devs],
                "recording": bool(self.recs)}

    # ------------------------------------------------------------ commande ffmpeg
    @staticmethod
    def out_size(c):
        """Taille de la video : paysage = resolution choisie ; portrait 9:16 / carre = recadre dans la hauteur de l'image."""
        w, h = int(c["w"]), int(c["h"])
        fmt = c.get("fmt", "land")
        if fmt == "port":
            return int(round(h * 9 / 16 / 2)) * 2, h
        if fmt == "sq":
            return h, h
        return w, h

    def vfilter(self, c):
        f = []
        z = max(1.0, float(c["zoom"]))
        ow, oh = self.out_size(c)
        ar = ow / float(oh)                   # proportion voulue (portrait, carre ou celle de la webcam)
        # zoom + cadrage (angle de vision plus serre, deplacable) et recadrage au format, en une seule decoupe
        cw = r"min(iw\,ih*%.5f)/%.4f" % (ar, z)
        ch = r"min(ih\,iw/%.5f)/%.4f" % (ar, z)
        if z > 1.001 or c.get("fmt", "land") != "land":
            f.append("crop=%s:%s:(iw-ow)*%.4f:(ih-oh)*%.4f" % (cw, ch, (c["panx"] + 1) / 2, (c["pany"] + 1) / 2))
        f.append("scale=%d:%d:flags=lanczos" % (ow, oh))
        if any(abs(c[k] - DEF[k]) > 1e-3 for k in ("bright", "contrast", "sat", "gamma")):
            f.append("eq=brightness=%.3f:contrast=%.3f:saturation=%.3f:gamma=%.3f" % (c["bright"], c["contrast"], c["sat"], c["gamma"]))
        if abs(c["hue"]) > 0.5:
            f.append("hue=h=%d" % c["hue"])
        if c["sharp"] > 0.01:
            f.append("unsharp=5:5:%.2f:5:5:0" % c["sharp"])
        if c["mirror"]:
            f.append("hflip")
        if c["flipv"]:
            f.append("vflip")
        f.append({90: "transpose=1", 180: "hflip,vflip", 270: "transpose=2"}.get(int(c["rot"]), "null"))
        f.append("format=yuv420p")
        return ",".join(f)

    def input_args(self, name, c):
        a = ["-f", "dshow", "-rtbufsize", "256M"]
        mode = None
        for o in self.options(name):            # mode exact de la webcam le plus proche de ce qui est demande
            if o["w"] == c["w"] and o["h"] == c["h"] and o["fps"] >= c["fps"] and (c["codec"] in ("auto", o["codec"])):
                mode = o
                break
        if mode:
            a += ["-video_size", "%dx%d" % (mode["w"], mode["h"]), "-framerate", str(c["fps"])]
            if mode["codec"] == "mjpeg":
                a += ["-vcodec", "mjpeg"]
        else:
            a += ["-framerate", str(c["fps"])]
        return a + self.src(name)

    def encoder(self, c):
        """Encodeur materiel de la carte graphique si la capture d'ecran en utilise un, sinon x264 rapide."""
        pipes = " ".join(self.cap.probe_cache or []) if self.cap else ""
        br = "%dM" % c["mbps"]
        g = ["-g", str(int(c["fps"]) * 2)]
        if "amf" in pipes:
            return ["-c:v", "h264_amf", "-usage", "transcoding", "-quality", "balanced", "-rc", "vbr_peak", "-b:v", br, "-maxrate", br] + g
        if "nvenc" in pipes:
            return ["-c:v", "h264_nvenc", "-preset", "p3", "-b:v", br] + g
        return ["-c:v", "libx264", "-preset", "veryfast", "-b:v", br, "-maxrate", br, "-bufsize", "%dM" % (c["mbps"] * 2)] + g

    # ------------------------------------------------------------ apercu (MJPEG pour la page de reglage)
    def preview(self, name, write, raw=True):
        """Apercu MJPEG. raw=True : image brute de la webcam (les reglages d'image sont appliques en direct par la page,
        sans rouvrir la webcam a chaque curseur). Reessaie si la webcam n'est pas encore liberee par l'apercu precedent."""
        if any(r["name"] == name for r in self.recs):
            return False
        c = self.get(name)
        k = min(1.0, 720.0 / max(1, c["h"]))
        pw, ph = int(c["w"] * k / 2) * 2, int(c["h"] * k / 2) * 2
        flt = ("scale=%d:%d" % (pw, ph)) if raw else self.vfilter(dict(c, w=pw, h=ph)).replace(",format=yuv420p", "")
        got = False
        for attempt in range(4):
            self.stop_preview(name)
            if attempt:
                time.sleep(0.8)                  # Windows libere la webcam avec un petit delai
            cmd = [self.ff(), "-hide_banner", "-loglevel", "error"] + self.input_args(name, c) + \
                ["-vf", flt + ",fps=%d" % min(30, c["fps"]), "-f", "mpjpeg", "-q:v", "5", "-boundary_tag", "frame", "pipe:1"]
            try:
                p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)
            except Exception as e:
                self.err[name] = str(e)
                return False
            self.prev[name] = p
            threading.Thread(target=self._errs, args=(name, p), daemon=True).start()
            try:
                while True:
                    b = p.stdout.read(16384)
                    if not b:
                        break
                    if not got:
                        self.err.pop(name, None)
                    got = True
                    if not write(b):
                        return True
            finally:
                self.stop_preview(name, p)
            if got:
                return True
        return got

    def _errs(self, name, p):
        try:
            e = (p.stderr.read() or b"").decode("utf-8", "replace").strip()
            if e:
                self.err[name] = e.splitlines()[-1][:200]
        except Exception:
            pass

    def stop_preview(self, name, only=None):
        p = self.prev.get(name)
        if not p or (only is not None and p is not only):
            return
        self.prev.pop(name, None)
        try:
            p.kill()
        except Exception:
            pass

    def hw_dialog(self, name):
        """Fenetre Windows des reglages materiels de la webcam (exposition, mise au point, balance des blancs...)."""
        self.stop_preview(name)
        try:
            subprocess.Popen([self.ff(), "-hide_banner", "-loglevel", "error", "-f", "dshow", "-show_video_device_dialog", "true"] +
                             self.src(name) + ["-frames:v", "1", "-f", "null", "-"], creationflags=NOWIN)
            return {"ok": True}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ------------------------------------------------------------ enregistrement avec la capture d'ecran
    def rec_start(self, base_path):
        """Appele au debut d'un enregistrement de l'ecran : une video par webcam cochee, meme nom + _camN."""
        if not self.ff():
            return
        with self.lock:
            if self.recs:
                return
            n = 0
            for d in self.devices():
                c = self.get(d["name"])
                if not c["on"]:
                    continue
                n += 1
                self.stop_preview(d["name"])
                time.sleep(0.3)
                root = os.path.splitext(base_path)[0] + "_cam%d_%s" % (n, slug(c["label"] or d["name"]))
                part = root + ".mkv"
                cmd = [self.ff(), "-hide_banner", "-y", "-loglevel", "error", "-stats", "-stats_period", "0.25"] + self.input_args(d["name"], c) + \
                    ["-vf", self.vfilter(c), "-r", str(c["fps"])] + self.encoder(c) + [part]
                try:
                    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NOWIN)
                except Exception as e:
                    self.err[d["name"]] = str(e)
                    continue
                self.err.pop(d["name"], None)
                r = {"name": d["name"], "proc": p, "part": part, "out": root + ".mp4", "t0": time.time(), "first": None, "fps": c["fps"]}
                threading.Thread(target=self._rec_err, args=(r,), daemon=True).start()
                self.recs.append(r)
                print("  > Webcam %d enregistree : %s" % (n, d["name"]))

    def _rec_err(self, r):
        """Progression ffmpeg : date la 1re image de la webcam (pour la caler sur la video de l'ecran au montage)."""
        acc, log = b"", []
        while True:
            ch = r["proc"].stderr.read(1)
            if not ch:
                break
            if ch not in b"\r\n":
                acc += ch
                continue
            line, acc = acc.decode("utf-8", "replace").strip(), b""
            m = re.search(r"frame=\s*(\d+)", line)
            if m:
                n = int(m.group(1))
                if n > 0 and r["first"] is None:
                    tm = re.search(r"time=\s*(\d+):(\d+):([\d.]+)", line)
                    el = int(tm.group(1)) * 3600 + int(tm.group(2)) * 60 + float(tm.group(3)) if tm else n / float(r["fps"])
                    r["first"] = time.time() - el
            elif line:
                log.append(line)
        if log:
            self.err[r["name"]] = log[-1][:200]

    def rec_stop(self):
        with self.lock:
            recs, self.recs = self.recs, []
        for r in recs:
            try:
                r["proc"].stdin.write(b"q")
                r["proc"].stdin.flush()
                r["proc"].wait(8)
            except Exception:
                try:
                    r["proc"].kill()
                except Exception:
                    pass
        done = []
        for r in recs:                         # .mkv (sur meme si ffmpeg coupe) -> .mp4 lisible partout
            if os.path.isfile(r["part"]) and os.path.getsize(r["part"]) > 1000:
                code, err = self.cap.run(["-y", "-loglevel", "error", "-i", r["part"], "-c", "copy", "-movflags", "+faststart", r["out"]], 300)
                if code == 0 and os.path.isfile(r["out"]):
                    try:
                        os.remove(r["part"])
                    except OSError:
                        pass
                    done.append({"file": os.path.basename(r["out"]), "first": r["first"] or r["t0"] + 1.0, "name": r["name"]})
            else:
                self.err[r["name"]] = self.err.get(r["name"]) or "aucune image enregistrée"
        return done
