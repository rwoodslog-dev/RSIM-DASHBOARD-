"""RSIM - camera de recul pour le dash CarPlay : on filme une zone de l'ecran du PC (le retroviseur virtuel
de Custom Shaders Patch dans Assetto Corsa, ou n'importe quelle vue arriere) et on l'envoie au telephone en MJPEG.
FFmpeg ne tourne que tant qu'un telephone regarde (marche arriere), puis s'arrete tout seul.
Reglages (rearcam.json) : zone x, y, l, h sur l'ecran, ecran n°, images/s, qualite, miroir."""
import json
import os
import subprocess
import sys
import threading
import time

WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0
DEFAULT = {"x": 760, "y": 40, "w": 400, "h": 130, "mon": 0, "fps": 20, "q": 6, "flip": False, "width": 800}


class RearCam:
    def __init__(self, base, ffmpeg_fn):
        self.base, self.ffmpeg_fn = base, ffmpeg_fn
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
        return dict(self.cfg, running=bool(self.proc and self.proc.poll() is None), viewers=self.viewers, err=self.err,
                    ffmpeg=bool(self.ffmpeg_fn()), sw=sw, sh=sh)

    def set(self, data):
        for k in DEFAULT:
            if k in data:
                v = data[k]
                self.cfg[k] = bool(v) if k == "flip" else max(0, int(float(v)))
        self.cfg["w"], self.cfg["h"] = max(32, self.cfg["w"]) // 2 * 2, max(32, self.cfg["h"]) // 2 * 2
        self.cfg["fps"] = min(30, max(5, self.cfg["fps"]))
        self.cfg["q"] = min(20, max(2, self.cfg["q"]))
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f)
        except OSError:
            pass
        self.stop()                                   # relance avec la nouvelle zone au prochain affichage
        return self.out()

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
