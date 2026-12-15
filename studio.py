"""RSIM - Studio en direct : la page web/studio.html compose en temps reel la camera (telephone en webcam)
et l'ecran du jeu deforme dans le contour de l'ecran filme, puis envoie la video enregistree ici par morceaux.
A l'arret : remise en ordre du fichier (lecture instantanee), miniature et telemetrie comme une capture normale."""
import os
import re
import threading
import time


class Studio:
    def __init__(self, cap):
        self.cap = cap
        self.recs = {}                       # id -> {path, t0, n}
        self.lock = threading.Lock()

    def open_window(self, base, port):
        """Ouvre le Studio dans sa propre fenetre Edge / Chrome reglee pour NE PAS se mettre en pause quand le jeu
        passe par-dessus (sinon le navigateur fige l'image des qu'il est cache)."""
        import subprocess
        from montage import BROWSERS
        br = next((os.path.expandvars(b) for b in BROWSERS if os.path.isfile(os.path.expandvars(b))), "")
        if not br:
            return {"ok": False, "error": "Edge ou Chrome introuvable"}
        prof = os.path.join(base, "cache", "studio_browser")
        os.makedirs(prof, exist_ok=True)
        subprocess.Popen([br, "--app=http://localhost:%d/studio.html" % port, "--user-data-dir=" + prof, "--no-first-run",
                          "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
                          "--disable-background-timer-throttling", "--autoplay-policy=no-user-gesture-required",
                          "--window-size=1500,950"], creationflags=0x08000000 if os.name == "nt" else 0)
        return {"ok": True}

    def chunk(self, sid, ext, data):
        sid = re.sub(r"[^\w]", "", sid or "")[:32]
        if not sid:
            return False
        with self.lock:
            r = self.recs.get(sid)
            if not r:
                ext = "mp4" if ext == "mp4" else "webm"
                name = time.strftime("%Y-%m-%d_%H-%M-%S") + "_studio." + ext
                r = self.recs[sid] = {"path": os.path.join(self.cap.folder, name + ".part"), "final": os.path.join(self.cap.folder, name),
                                      "t0": time.time(), "n": 0, "meta": self.cap.meta() if hasattr(self.cap, "meta") else {}}
            with open(r["path"], "ab") as f:
                f.write(data)
            r["n"] += len(data)
        return True

    def end(self, sid):
        sid = re.sub(r"[^\w]", "", sid or "")[:32]
        with self.lock:
            r = self.recs.pop(sid, None)
        if not r or not os.path.isfile(r["path"]):
            return {"ok": False}
        t1 = time.time()
        threading.Thread(target=self._finish, args=(r, t1), daemon=True).start()
        return {"ok": True, "file": os.path.basename(r["final"]).replace(".webm", ".mp4")}

    def _finish(self, r, t1):
        out = os.path.splitext(r["final"])[0] + ".mp4"
        src = r["path"]
        # fichier du navigateur -> mp4 propre (copie sans reencodage si possible, sinon h264 rapide)
        code, err = self.cap.run(["-y", "-loglevel", "error", "-fflags", "+genpts", "-i", src, "-c", "copy", "-movflags", "+faststart", out], 600)
        if code != 0 or not os.path.isfile(out):
            code, err = self.cap.run(["-y", "-loglevel", "error", "-i", src, "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
                                      "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], 3600)
        if code == 0 and os.path.isfile(out):
            try:
                os.remove(src)
            except OSError:
                pass
            dur = self._dur(out) or (t1 - r["t0"])
            try:
                self.cap.finish(out, r["t0"], r["t0"] + dur, r.get("meta") or {}, "studio", dur=dur)
            except Exception as e:
                print("  ! Studio :", e)
            print("  > Studio : %s" % os.path.basename(out))
        else:
            print("  ! Studio : remise en forme impossible (%s) - fichier brut garde : %s" % ((err or "")[-120:], src))

    def _dur(self, path):
        _, err = self.cap.run(["-hide_banner", "-i", path], 20)
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err or "")
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0
