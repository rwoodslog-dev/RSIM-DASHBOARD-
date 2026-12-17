"""RSIM - montage automatique (disposition) : a l'arret de l'enregistrement, une seule video finale
au format TikTok 9:16 avec l'ecran du jeu, la ou les webcams et le dash auto, places dans la page « Disposition ».
Le dash est redessine depuis la telemetrie enregistree (net, sans rien a afficher sur le PC) par le moteur des
dashs (web/dashrender.html) ouvert en arriere-plan dans Edge / Chrome sans fenetre ; ses images sont envoyees
directement a ffmpeg qui assemble tout. Sans navigateur : montage sans le dash."""
import json
import os
import subprocess
import sys
import threading
import time
from urllib.parse import quote

WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0

# x, y, w, h : position dans la video finale (0..1) ; zoom / panx / pany : cadrage dans l'image source
DEF = {"on": True, "fmt": "port", "W": 1080, "H": 1920, "fps": 30, "mbps": 14, "bg": "blur", "keep": True,
       "layers": [
           {"id": "screen", "on": True, "x": 0.0, "y": 0.27, "w": 1.0, "h": 0.46, "zoom": 1.0, "panx": 0.0, "pany": 0.0},
           {"id": "cam1", "on": True, "x": 0.03, "y": 0.025, "w": 0.94, "h": 0.23, "zoom": 1.0, "panx": 0.0, "pany": 0.0},
           {"id": "cam2", "on": False, "x": 0.52, "y": 0.025, "w": 0.45, "h": 0.23, "zoom": 1.0, "panx": 0.0, "pany": 0.0},
           {"id": "dash", "on": True, "x": 0.03, "y": 0.75, "w": 0.94, "h": 0.22},
       ]}
BROWSERS = [r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe", r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
            r"%ProgramFiles%\Google\Chrome\Application\chrome.exe", r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
            r"%LocalAppData%\Google\Chrome\Application\chrome.exe"]


def even(v):
    return max(2, int(round(v / 2.0)) * 2)


class Montage:
    def __init__(self, base, cap, port):
        self.base, self.cap, self.port = base, cap, port
        self.path = os.path.join(base, "montage.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.cfg = self._clean(json.load(f))
        except Exception:
            self.cfg = self._clean({})
        self.jobs = {}                  # video -> {state, pct, err, out}
        self.lock = threading.Lock()

    # ------------------------------------------------------------ reglages
    def _clean(self, c):
        out = json.loads(json.dumps(DEF))
        for k in ("on", "keep"):
            if k in c:
                out[k] = bool(c[k])
        if c.get("bg") in ("blur", "black"):
            out["bg"] = c["bg"]
        if c.get("fmt") in ("port", "land", "phone"):  # phone = video du telephone, ecran du PC remplace par le jeu         # port = TikTok 9:16 ; land = 16:9 a la resolution native de l'ecran
            out["fmt"] = c["fmt"]
        out["W"], out["H"] = (1920, 1080) if out["fmt"] == "land" else (1080, 1920)
        ins = c.get("insert") if isinstance(c.get("insert"), dict) else {}
        pts = ins.get("pts")
        if not (isinstance(pts, list) and len(pts) == 4):
            pts = [[0.3, 0.2], [0.8, 0.22], [0.3, 0.6], [0.8, 0.62]]     # haut-gauche, haut-droite, bas-gauche, bas-droite
        try:
            pts = [[round(min(1.5, max(-0.5, float(p[0]))), 4), round(min(1.5, max(-0.5, float(p[1]))), 4)] for p in pts]
        except (TypeError, ValueError, IndexError):
            pts = [[0.3, 0.2], [0.8, 0.22], [0.3, 0.6], [0.8, 0.62]]
        out["insert"] = {"pts": pts, "zoom": max(1.0, min(2.0, float(ins.get("zoom", 1) or 1)))}
        for k, lo, hi in (("fps", 24, 60), ("mbps", 4, 60)):
            try:
                out[k] = int(min(hi, max(lo, float(c.get(k, out[k])))))
            except (TypeError, ValueError):
                pass
        if isinstance(c.get("layers"), list):
            lays = []
            for l in c["layers"]:
                if not isinstance(l, dict) or l.get("id") not in ("screen", "cam1", "cam2", "cam3", "dash", "frame"):
                    continue
                d = next((x for x in DEF["layers"] if x["id"] == l["id"]), DEF["layers"][1])
                n = dict(d, id=l["id"], on=bool(l.get("on", True)))
                if l["id"] == "frame":                       # cadre d'habitacle (pare-brise transparent) : image de web/img/cadres
                    n = {"id": "frame", "on": bool(l.get("on", True)), "x": 0, "y": 0, "w": 1, "h": 1,
                         "src": l.get("src") if str(l.get("src", "")).replace("_", "").isalnum() else "rallye_rouge"}
                if l["id"].startswith("cam"):                # cockpit reel : on ne garde que la zone peinte (volant, mains, dashs)
                    n["cut"] = bool(l.get("cut", False))
                    try:
                        n["feather"] = int(min(40, max(0, float(l.get("feather", 8)))))
                    except (TypeError, ValueError):
                        n["feather"] = 8
                for k, lo, hi in [] if l["id"] == "frame" else (("x", -0.5, 1.5), ("y", -0.5, 1.5), ("w", 0.05, 2), ("h", 0.03, 2),
                                  ("zoom", 1, 4), ("panx", -1, 1), ("pany", -1, 1)):
                    if k in l or k in d:
                        try:
                            n[k] = round(min(hi, max(lo, float(l.get(k, d.get(k, 0))))), 4)
                        except (TypeError, ValueError):
                            pass
                lays.append(n)
            if lays:
                out["layers"] = lays
        return out

    def frame_path(self, l):
        return os.path.join(self.base, "web", "img", "cadres", "%s.png" % (l.get("src") or "rallye_rouge"))

    def mask_path(self, lid):
        return os.path.join(self.base, "montage_mask_%s.png" % (lid if lid in ("cam1", "cam2", "cam3", "phonefg") else "x"))

    def save_mask(self, lid, data_url):
        """Zone a garder peinte sur l'image de la webcam (blanc = garde, noir = remplace par le jeu)."""
        import base64
        b = base64.b64decode((data_url or "").split(",", 1)[-1])
        if not b.startswith(b"\x89PNG"):
            return False
        with open(self.mask_path(lid), "wb") as f:
            f.write(b)
        return True

    def get(self):
        return dict(self.cfg, jobs=self.jobs)

    def set(self, data):
        self.cfg = self._clean(dict(self.cfg, **(data or {})))
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, ensure_ascii=False, indent=1)
        return self.get()

    # ------------------------------------------------------------ lancement apres l'enregistrement
    def studio_cfg(self):
        try:
            with open(os.path.join(self.base, "studio.json"), encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def auto(self, video, cams):
        sc = self.studio_cfg()
        if sc.get("sep"):                                      # Studio « enregistre separement » : on assemble a la main (Capture video
            if sc.get("autoAsm"):                              # -> Assembler), ou tout seul si c'est demande
                self.start(video, cams, kind="studio")
        elif self.cfg["on"] and self.cfg["fmt"] != "phone":    # vue telephone : lance a l'import de sa video
            self.start(video, cams)

    def start(self, video, cams=None, kind=None):
        with self.lock:
            j = self.jobs.get(video)
            if j and j["state"] in ("dash", "run"):
                return False
            self.jobs[video] = {"state": "run", "pct": 0, "err": "", "out": "", "t": time.time()}
        self.jobs[video]["kind"] = kind or ""
        threading.Thread(target=self._run, args=(video, cams), daemon=True).start()
        return True

    def browser(self):
        for p in BROWSERS:
            p = os.path.expandvars(p)
            if os.path.isfile(p):
                return p
        return ""

    def _run(self, video, cams):
        job = self.jobs[video]
        try:
            if job.get("kind") == "studio":
                ok = self._compose_studio(video, job, True)
                if not ok and job.get("retry"):
                    job.update(state="run", pct=0, err="")
                    ok = self._compose_studio(video, job, False)
                job["state"] = "ok" if ok else "err"
                print("  > Studio assemblage %s : %s %s" % (video, job["state"], job.get("err") or job.get("out")))
                return
            ok = self._compose(video, cams, job, with_dash=True)
            if not ok and job.get("retry"):
                job.update(state="run", pct=0, err="")
                ok = self._compose(video, cams, job, with_dash=False)
            job["state"] = "ok" if ok else "err"
        except Exception as e:
            job.update(state="err", err=str(e)[:200])
        print("  > Montage %s : %s %s" % (video, job["state"], job.get("err") or job.get("out")))

    # ------------------------------------------------------------ video du telephone (vue de derriere)
    def phone_info(self, video):
        src = self.cap.safe(video)
        if not src:
            return {}
        try:
            with open(os.path.splitext(src)[0] + ".json", encoding="utf-8") as f:
                return json.load(f).get("phone") or {}
        except Exception:
            return {}

    def _set_info(self, video, **kv):
        src = self.cap.safe(video)
        jp = os.path.splitext(src)[0] + ".json"
        try:
            with open(jp, encoding="utf-8") as f:
                info = json.load(f)
        except Exception:
            info = {}
        info.update(kv)
        with open(jp, "w", encoding="utf-8") as f:
            json.dump(info, f, ensure_ascii=False, separators=(",", ":"))
        return info

    def phone_upload(self, video, ext, rfile, n):
        """Recoit la video du telephone (envoi direct, par morceaux), la range a cote de la video de l'ecran puis la cale."""
        src = self.cap.safe(video)
        if not src or not os.path.isfile(src):
            return {"ok": False, "error": "vidéo de l'écran introuvable"}
        ext = ext.lower() if ext.lower() in ("mp4", "mov", "mkv", "m4v") else "mp4"
        dst = os.path.splitext(src)[0] + "_phone." + ext
        left = n
        with open(dst + ".part", "wb") as f:
            while left > 0:
                b = rfile.read(min(4 << 20, left))
                if not b:
                    break
                f.write(b)
                left -= len(b)
        if left > 0:
            os.remove(dst + ".part")
            return {"ok": False, "error": "envoi interrompu"}
        os.replace(dst + ".part", dst)
        self.phone_sync(video, os.path.basename(dst))
        if self.cfg["fmt"] == "phone" and self.cfg["on"]:
            self.start(video)
        return dict(self.phone_info(video), ok=True)

    def _envelope(self, path, ss, t):
        """Energie autour de 3 kHz (les bips) par tranches de 10 ms."""
        import array
        p = subprocess.Popen([self.cap.ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % ss, "-t", "%.2f" % t, "-i", path,
                              "-vn", "-af", "highpass=f=2500,lowpass=f=3500,highpass=f=2700,lowpass=f=3300", "-ac", "1", "-ar", "8000",
                              "-f", "s16le", "pipe:1"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
        raw = p.stdout.read()
        p.wait()
        a = array.array("h")
        a.frombytes(raw[:len(raw) // 2 * 2])
        return [sum(v * v for v in a[i:i + 80]) / 80.0 for i in range(0, len(a) - 80, 80)]

    @staticmethod
    def _beeps(env):
        """Trouve les series de 3 bips (80 ms, toutes les 160 ms) : [(temps en s, force)]"""
        if len(env) < 60:
            return []
        srt = sorted(env)
        noise = max(1.0, srt[len(srt) // 2])
        out = []
        for k in range(0, len(env) - 40):
            on = [sum(env[k + j * 16 + 1:k + j * 16 + 7]) / 6.0 for j in range(3)]
            off = [sum(env[k + j * 16 + 9:k + j * 16 + 15]) / 6.0 for j in range(2)]
            sc = min(on) / (max(off) + noise)
            if sc > 6:
                out.append((k * 0.01, sc))
        res = []                                       # garde le meilleur de chaque groupe
        for t, sc in out:
            if res and t - res[-1][0] < 1.0:
                if sc > res[-1][1]:
                    res[-1] = (t, sc)
            else:
                res.append((t, sc))
        return res

    def phone_sync(self, video, pfile=None):
        src = self.cap.safe(video)
        root = os.path.splitext(src)[0]
        try:
            with open(root + ".json", encoding="utf-8") as f:
                info = json.load(f)
        except Exception:
            info = {}
        ph = dict(info.get("phone") or {})
        if pfile:
            ph["file"] = pfile
        path = os.path.join(os.path.dirname(src), ph.get("file", ""))
        if not os.path.isfile(path):
            return {}
        _, _, _, pdur = self.probe(path, True)
        found = []
        for ss in (0.0, max(0.0, pdur - 240)) if pdur > 300 else (0.0,):
            found += [(ss + t, sc) for t, sc in self._beeps(self._envelope(path, ss, min(pdur or 600, 240 if pdur > 300 else 600)))]
        found = sorted({round(t, 2): (t, sc) for t, sc in found}.values())
        claps = info.get("claps") or []
        off = None
        if found and claps:
            if len(found) >= 2 and len(claps) >= 2:      # debut et fin : on prend la moyenne
                off = ((claps[0] - found[0][0]) + (claps[-1] - found[-1][0])) / 2.0
            else:
                p0 = found[0][0]
                off = claps[0] - p0 if abs(claps[0] - p0) <= abs(claps[-1] - p0) or len(claps) == 1 else claps[-1] - p0
        ph.update(auto=off is not None, found=len(found))
        if off is not None:
            ph["off"] = round(off, 3)
        ph.setdefault("off", 0.0)
        self.cap.run(["-y", "-loglevel", "error", "-ss", "%.2f" % max(0.0, min(pdur - 1, 3.0 - ph["off"])) if pdur else "1", "-i", path,
                      "-frames:v", "1", "-vf", "scale='min(1280,iw)':-2", root + "_phone.jpg"], 60)
        self._set_info(video, phone=ph)
        return ph

    def phone_offset(self, video, off):
        ph = self.phone_info(video)
        if not ph:
            return {}
        ph.update(off=round(float(off), 3), auto=False)
        self._set_info(video, phone=ph)
        return ph

    def _phone_args(self, src, info, at=None):
        """Commande ffmpeg du mode « vue telephone » : la video du telephone en fond, l'image du jeu deformee dans
        le contour de l'ecran du PC, et ce qui est devant l'ecran (volant, mains) garde."""
        c = self.cfg
        ph = info.get("phone") or {}
        ppath = os.path.join(os.path.dirname(src), ph.get("file", ""))
        if not os.path.isfile(ppath):
            return None, "importe d'abord la vidéo du téléphone"
        PW, PH, pf, _ = self.probe(ppath, True)
        if not PW:
            return None, "vidéo du téléphone illisible"
        fps = int(round(min(60, pf or 30)))
        off = float(ph.get("off") or 0)
        dur = float(info.get("duration") or 1)
        args = [self.cap.ffmpeg, "-hide_banner", "-y", "-loglevel", "error", "-stats", "-stats_period", "1"]
        if at is not None:
            args += ["-ss", "%.3f" % at]
        args += ["-i", src]
        ps = (at or 0) - off                             # instant du telephone qui correspond au debut
        if ps > 0:
            args += ["-ss", "%.3f" % ps]
        args += ["-i", ppath]
        pad = -ps if ps < -0.02 else 0
        fg = self.mask_path("phonefg")
        has_fg = os.path.isfile(fg)
        if has_fg:
            args += ["-loop", "1", "-framerate", str(fps), "-i", fg]
        P = [(p[0] * PW, p[1] * PH) for p in c["insert"]["pts"]]
        z = c["insert"].get("zoom", 1)
        g = ["[1:v]fps=%d,setpts=PTS-STARTPTS%s,scale=%d:%d,setsar=1[base]" % (fps, ",tpad=start_duration=%.3f:start_mode=clone" % pad if pad else "", PW, PH)]
        persp = "perspective=%s:sense=destination:interpolation=cubic" % ":".join("%.1f:%.1f" % q for q in P)
        g.append("[0:v]fps=%d,setpts=PTS-STARTPTS,crop=iw/%.3f:ih/%.3f,scale=%d:%d:flags=lanczos,%s,format=rgba[gw]" % (fps, z, z, PW, PH, persp))
        # contour de l'ecran : image blanche bordee de noir, deformee pareil -> masque exact du quadrilatere
        g.append("color=c=white:s=%dx%d:r=%d,trim=duration=%.3f,format=gray,pad=%d:%d:3:3:black,%s,lut=y='clip((val-20)*255/210\\,0\\,255)',gblur=sigma=1.2[q]"
                 % (PW - 6, PH - 6, fps, dur + 1 if at is None else 1, PW, PH, persp))
        if has_fg:
            g.append("[%d:v]format=gray,scale=%d:%d,gblur=sigma=2,negate[f]" % (2, PW, PH))
            g.append("[q][f]blend=all_mode=multiply[m]")
        else:
            g.append("[q]null[m]")
        g.append("[gw][m]alphamerge[gi]")
        g.append("[base][gi]overlay=0:0:shortest=0:eof_action=repeat,format=yuv420p%s[vout]" % (",scale='min(1280,iw)':-2" if at is not None else ""))
        args += ["-filter_complex", ";".join(g), "-map", "[vout]"]
        return args, (PW, PH, fps, dur)

    def preview(self, video):
        """Image d'apercu du mode telephone (milieu de la video) -> octets JPEG"""
        src = self.cap.safe(video)
        try:
            with open(os.path.splitext(src)[0] + ".json", encoding="utf-8") as f:
                info = json.load(f)
        except Exception:
            return None, "vidéo introuvable"
        at = max(0.0, min(float(info.get("duration") or 10) - 1, float(info.get("duration") or 10) * 0.4))
        args, r = self._phone_args(src, info, at)
        if not args:
            return None, r
        out = os.path.join(self.base, "cache", "montage_preview.jpg")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        args = [a for a in args if a not in ("-stats",)]
        args = args[:args.index("-stats_period")] + args[args.index("-stats_period") + 2:]
        code = subprocess.run(args + ["-frames:v", "1", "-q:v", "3", out],
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NOWIN, timeout=120)
        if code.returncode != 0 or not os.path.isfile(out):
            return None, (code.stderr or b"").decode("utf-8", "replace").strip()[-200:]
        with open(out, "rb") as f:
            return f.read(), ""

    # ------------------------------------------------------------ Studio enregistre separement : assemblage a la fin
    def _compose_studio(self, video, job, with_els):
        """Meme rendu que la page Studio, mais calcule apres coup : camera (rotation, cadrage, zoom, couleurs),
        ecran du jeu deforme dans les 4 coins (sauf ce qui est devant), puis les elements (dashs, carte...) redessines
        depuis la telemetrie enregistree. Aucune charge pendant que tu roules."""
        import base64
        S = self.studio_cfg()
        src = self.cap.safe(video)
        if not src or not os.path.isfile(src):
            job["err"] = "vidéo introuvable"
            return False
        root = os.path.splitext(src)[0]
        try:
            with open(root + ".json", encoding="utf-8") as f:
                info = json.load(f)
        except Exception:
            info = {}
        dur = float(info.get("duration") or 0) or 1.0
        cams = info.get("cams") or []
        want = (S.get("camName") or "").lower()
        cam = next((c for c in cams if want and (c.get("name") or "").lower() == want), None) or \
            next((c for c in cams if any(k in (c.get("name") or "").lower() for k in ("iriun", "droidcam", "ivcam", "camo"))), None) or \
            (cams[0] if cams else None)
        cpath = os.path.join(os.path.dirname(src), cam["file"]) if cam else ""
        if not cam or not os.path.isfile(cpath):
            job["err"] = "pas de vidéo de la caméra du téléphone avec cet enregistrement (coche-la dans Webcams)"
            return False
        off = float(cam.get("off") or 0)
        tele_only = info.get("kind") == "tele"           # « telemetrie seule » : pas d'ecran, la camera seule + les elements
        if tele_only:
            S = dict(S, scrOn=False)
        OW, OH = [int(x) for x in str(S.get("out") or "1080x1920").split("x")]
        if str(S.get("ofps") or "native") == "native":    # meme cadence que la capture de l'ecran du jeu (60 i/s le plus souvent)
            _, _, sf, _ = self.probe(cpath if tele_only else src, True)
            fps = int(round(min(60, sf or 60)))
        else:
            fps = int(S.get("ofps") or 30)
        VW, VH, _, _ = self.probe(cpath, True)
        if not VW:
            job["err"] = "vidéo de la caméra illisible"
            return False
        rot = int(S.get("rot") or 0) % 360
        EW, EH = (VH, VW) if rot in (90, 270) else (VW, VH)
        zoom = max(1.0, float(S.get("zoom") or 1))
        k = max(OW / float(EW), OH / float(EH)) * zoom
        cw, ch = min(EW, OW / k), min(EH, OH / k)
        fx, fy = max(0.0, (EW - cw) / 2), max(0.0, (EH - ch) / 2)
        cx = (EW - cw) / 2 + float(S.get("px") or 0) * fx
        cy = (EH - ch) / 2 + float(S.get("py") or 0) * fy
        tr = {90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}.get(rot, "")
        g = []
        args = [self.cap.ffmpeg, "-hide_banner", "-y", "-loglevel", "error", "-stats", "-stats_period", "1"]
        aud = os.path.join(os.path.dirname(src), info.get("audio") or "") if tele_only and info.get("audio") else ""
        micp = os.path.join(os.path.dirname(src), info.get("mic") or "") if tele_only and info.get("mic") else ""
        if micp and os.path.isfile(micp):                # son du jeu + micro : melange en une piste (les deux sont deja cales)
            mixp = os.path.splitext(micp)[0] + "_mix.m4a"
            if aud and os.path.isfile(aud):
                code, _ = self.cap.run(["-y", "-loglevel", "error", "-i", aud, "-i", micp, "-filter_complex",
                                        "[0:a]aformat=channel_layouts=stereo[g];[1:a]aformat=channel_layouts=stereo,volume=1.6[m];[g][m]amix=inputs=2:duration=longest:normalize=0[a]",
                                        "-map", "[a]", "-c:a", "aac", "-b:a", "192k", mixp], 600)
                aud = mixp if code == 0 else aud
            else:
                aud = micp
        if tele_only:                                    # telemetrie seule : son du jeu enregistre a part (deja cale), sinon silence
            args += ["-i", aud] if aud and os.path.isfile(aud) else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        else:
            args += ["-i", src]
        if off < 0:
            args += ["-ss", "%.3f" % -off]
        args += ["-i", cpath]
        pad = ",tpad=start_duration=%.3f:start_mode=clone" % off if off > 0.02 else ""
        temp = float(S.get("temp") or 0) * 15
        grade = "eq=contrast=%.3f:brightness=%.3f:saturation=%.3f:gamma=%.3f" % (float(S.get("con", 1)), float(S.get("bri", 0)), float(S.get("sat", 1)), float(S.get("gam", 1)))
        if abs(temp) > 0.5:
            grade += ",lutrgb=r='clip(val+%.1f,0,255)':b='clip(val-%.1f,0,255)'" % (temp, temp)
        if float(S.get("sharp") or 0) > 0.05:
            grade += ",unsharp=5:5:%.2f" % min(2.0, float(S["sharp"]))
        if S.get("stab", True):
            grade += ",deflicker=size=9:mode=am"
        g.append("[1:v]fps=%d,setpts=PTS-STARTPTS%s,%s%scrop=%d:%d:%d:%d,scale=%d:%d:flags=lanczos,setsar=1,%s,format=yuv420p[cam]"
                 % (fps, pad, tr, "hflip," if S.get("mir") else "", int(cw) // 2 * 2, int(ch) // 2 * 2, int(cx), int(cy), OW, OH, grade))
        cur = "cam"
        n = 2
        if S.get("scrOn", True):
            pts = S.get("pts") or [[0.25, 0.25], [0.8, 0.27], [0.8, 0.55], [0.25, 0.52]]      # HG, HD, BD, BG
            q = [pts[0], pts[1], pts[3], pts[2]]                                                     # ordre ffmpeg : HG, HD, BG, BD
            persp = "perspective=%s:sense=destination:interpolation=cubic" % ":".join("%.1f:%.1f" % (p[0] * OW, p[1] * OH) for p in q)
            persp2 = "perspective=%s:sense=destination:interpolation=cubic" % ":".join("%.1f:%.1f" % (p[0] * OW * 2, p[1] * OH * 2) for p in q)
            sz, sb = max(1.0, float(S.get("sz") or 1)), float(S.get("sb") or 0.9)
            ssh = float(S.get("ssh", 0.6) or 0)
            # ecran deforme en double resolution puis reduit (details nets, sans escalier), puis un peu de nettete
            g.append("[0:v]fps=%d,setpts=PTS-STARTPTS,crop=iw/%.3f:ih/%.3f,scale=%d:%d:flags=lanczos,colorchannelmixer=rr=%.3f:gg=%.3f:bb=%.3f,%s,scale=%d:%d:flags=lanczos%s,format=rgba[sw]"
                     % (fps, sz, sz, OW * 2, OH * 2, sb, sb, sb, persp2, OW, OH, ",unsharp=5:5:%.2f" % ssh if ssh > 0.02 else ""))
            g.append("color=c=white:s=%dx%d:r=%d,trim=duration=%.3f,format=gray,pad=%d:%d:3:3:black,%s,lut=y='clip((val-20)*255/210\\,0\\,255)',gblur=sigma=%.1f[q]"
                     % (OW - 6, OH - 6, fps, dur + 1, OW, OH, persp, 0.6 + float(S.get("sf") or 1.5) * 0.8))
            mk = ""
            if S.get("mask"):
                try:
                    mp = os.path.join(self.base, "cache", "studio_mask.png")
                    os.makedirs(os.path.dirname(mp), exist_ok=True)
                    with open(mp, "wb") as f:
                        f.write(base64.b64decode(S["mask"].split(",", 1)[-1]))
                    args += ["-loop", "1", "-framerate", str(fps), "-t", "%.3f" % (dur + 1), "-i", mp]
                    mk = "[%d:v]alphaextract,scale=%d:%d,gblur=sigma=1.5,negate[f];[q][f]blend=all_mode=multiply[m]" % (n, OW, OH)
                    n += 1
                except Exception:
                    mk = ""
            g.append(mk or "[q]null[m]")
            g.append("[sw][m]alphamerge[si]")
            g.append("[cam][si]overlay=0:0:eof_action=repeat[v1]")
            cur = "v1"
        els = [e for e in (S.get("els") or []) if e.get("on") is not False]
        br = self.browser() if with_els and els else ""
        efps = min(fps, 30)                              # elements dessines a 30 i/s maxi (largement assez pour des compteurs)
        if br:
            args += ["-f", "image2pipe", "-framerate", str(efps), "-c:v", "png", "-i", "pipe:0"]
            g.append("[%d:v]format=rgba,setpts=PTS-STARTPTS[els]" % n)
            g.append("[%s][els]overlay=0:0:eof_action=repeat[v2]" % cur)
            cur = "v2"
            n += 1
        gr = float(S.get("grain", 0.25) or 0)
        g.append("[%s]%sformat=yuv420p[vout]" % (cur, "noise=alls=%d:allf=t+u," % max(1, round(gr * 20)) if gr > 0.02 else ""))     # leger grain : rendu « camera »
        out = root + "_studio.mp4"
        tmp = root + "_studio.tmp.mp4"
        mb = int(S.get("mbps") or 16)
        wc = getattr(self.cap, "webcams", None)          # encodeur de la carte graphique si dispo (bien plus rapide)
        enc = wc.encoder({"mbps": max(mb, 20) * 1.5, "fps": fps}) if wc else ["-c:v", "libx264", "-preset", "faster", "-crf", "16" if mb >= 30 else "19"]
        enc = enc + ["-g", str(fps * 2)]
        args += ["-filter_complex", ";".join(g), "-map", "[vout]", "-map", "0:a?", "-c:a", "aac", "-b:a", "192k", "-ac", "2",
                 "-t", "%.3f" % dur, "-r", str(fps)] + enc + ["-movflags", "+faststart", tmp]
        print("  > Studio assemblage :", " ".join('"%s"' % a if " " in a else a for a in args)[:3000])
        p = subprocess.Popen(args, stdin=subprocess.PIPE if br else subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                             creationflags=NOWIN | (0x00004000 if WIN else 0))
        job.update(proc=p, frames=0, total=int(dur * fps), last=time.time(), log=[])
        threading.Thread(target=self._read, args=(p, job, dur), daemon=True).start()
        bp = None
        if br:
            job["state"] = "dash"
            url = "http://127.0.0.1:%d/studioels.html?f=%s&w=%d&h=%d&fps=%d" % (self.port(), quote(video), OW, OH, efps)
            prof = os.path.join(self.base, "cache", "render_browser")
            os.makedirs(prof, exist_ok=True)
            bp = subprocess.Popen([br, "--headless=new", "--disable-gpu", "--mute-audio", "--no-first-run", "--no-default-browser-check",
                                   "--disable-background-timer-throttling", "--user-data-dir=" + prof, "--window-size=900,700", url],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN)
            while p.poll() is None:
                time.sleep(1)
                if time.time() - job["last"] > (90 if not job["frames"] else 30):
                    job["err"] = "les éléments ne se dessinent pas : assemblage sans eux"
                    job["retry"] = True
                    self._kill(p)
                    break
        p.wait()
        if bp:
            self._kill(bp)
        if job.get("retry") and with_els:
            return False
        if p.returncode != 0 or not os.path.isfile(tmp):
            job["err"] = (" / ".join(job["log"][-2:]) or "code %s" % p.returncode)[:200]
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False
        os.replace(tmp, out)
        with open(root + "_studio.json", "w", encoding="utf-8") as f:
            json.dump(dict({k: v for k, v in info.items() if k not in ("tele", "cams", "phone")}, kind="studio", tele=[], offset=0.0,
                           file=os.path.basename(out), source=video), f, ensure_ascii=False)
        self.cap.run(["-y", "-loglevel", "error", "-ss", "1", "-i", out, "-frames:v", "1", "-vf", "scale=320:-2", root + "_studio.jpg"], 30)
        job.update(out=os.path.basename(out), pct=100)
        return True

    def _compose(self, video, cams, job, with_dash):
        if self.cfg["fmt"] == "phone":
            return self._compose_phone(video, job)
        src = self.cap.safe(video)
        if not src or not os.path.isfile(src):
            job["err"] = "vidéo introuvable"
            return False
        root = os.path.splitext(src)[0]
        try:
            with open(root + ".json", encoding="utf-8") as f:
                info = json.load(f)
        except Exception:
            info = {}
        dur = float(info.get("duration") or 0) or 1.0
        if cams is None:
            cams = info.get("cams") or []
        c = self.cfg
        W, H, fps = c["W"], c["H"], c["fps"]
        if c["fmt"] == "land":                           # 16:9 natif : meme taille et meme cadence que la video de l'ecran
            sw, sh, sf = self.probe(src)
            if sw:
                W, H = even(sw), even(sh)
            if sf:
                fps = int(round(min(60, sf)))
        lays = [l for l in c["layers"] if l.get("on", True)]
        by_cam = {}
        for i, cm in enumerate(cams):
            p = os.path.join(os.path.dirname(src), cm.get("file", ""))
            if os.path.isfile(p):
                by_cam["cam%d" % (i + 1)] = (p, float(cm.get("off") or 0))
        lays = [l for l in lays if l["id"] in ("screen", "dash") or l["id"] in by_cam
                or (l["id"] == "frame" and os.path.isfile(self.frame_path(l)))]
        dash = next((l for l in lays if l["id"] == "dash"), None)
        br = self.browser() if with_dash and dash and info.get("tele") else ""
        if not br:
            lays = [l for l in lays if l["id"] != "dash"]
            dash = None

        args = [self.cap.ffmpeg, "-hide_banner", "-y", "-loglevel", "error", "-stats", "-stats_period", "1", "-i", src]
        idx = {"screen": 0}
        n = 1
        for l in lays:
            if l["id"] in by_cam:
                p, off = by_cam[l["id"]]
                if off < 0:                              # webcam partie avant l'ecran : on coupe son debut
                    args += ["-ss", "%.3f" % -off]
                args += ["-i", p]
                idx[l["id"]] = (n, max(0.0, off))
                n += 1
                if l.get("cut") and os.path.isfile(self.mask_path(l["id"])):
                    args += ["-framerate", str(fps), "-loop", "1", "-t", "%.3f" % (dur + 1), "-i", self.mask_path(l["id"])]
                    idx[l["id"] + "m"] = n
                    n += 1
        for l in lays:
            if l["id"] == "frame":
                args += ["-framerate", str(fps), "-loop", "1", "-t", "%.3f" % (dur + 1), "-i", self.frame_path(l)]
                idx["frame"] = n
                n += 1
        if dash:
            args += ["-f", "image2pipe", "-framerate", str(fps), "-c:v", "png", "-i", "pipe:0"]
            idx["dash"] = n
            n += 1

        def box(l):
            return even(l["w"] * W), even(l["h"] * H), int(round(l["x"] * W)), int(round(l["y"] * H))

        def crop(l, w, h):
            ar = "%.5f" % (w / float(h))
            z, px, py = max(1.0, l.get("zoom", 1)), (l.get("panx", 0) + 1) / 2, (l.get("pany", 0) + 1) / 2
            return (r"crop=w='min(iw\,ih*%s)/%.4f':h='min(ih\,iw/%s)/%.4f':x='(iw-ow)*%.4f':y='(ih-oh)*%.4f',scale=%d:%d:flags=lanczos,setsar=1"
                    % (ar, z, ar, z, px, py, w, h))

        g = []
        uses = sum(1 for l in lays if l["id"] == "screen") + (1 if c["bg"] == "blur" else 0)
        g.append("[0:v]fps=%d,setpts=PTS-STARTPTS%s" % (fps, ",split=%d" % uses + "".join("[s%d]" % i for i in range(uses)) if uses > 1 else "[s0]" if uses else "[sx]"))
        si = 0
        if c["bg"] == "blur":
            g.append("[s0]scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,scale=%d:%d,boxblur=12:2,scale=%d:%d,eq=brightness=-0.12[bg]"
                     % (W // 4, H // 4, W // 4, H // 4, W // 4, H // 4, W, H))
            si = 1
        else:
            g.append("color=c=black:s=%dx%d:r=%d:d=%.3f[bg]" % (W, H, fps, dur))
            if uses == 0:
                g.append("[sx]nullsink")
        cur = "bg"
        for k, l in enumerate(lays):
            w, h, x, y = box(l)
            if l["id"] == "screen":
                g.append("[s%d]%s[l%d]" % (si, crop(l, w, h), k))
                si += 1
                eof = "repeat"
            elif l["id"] == "frame":
                g.append("[%d:v]format=rgba,scale=%d:%d:flags=lanczos[l%d]" % (idx["frame"], w, h, k))
                eof = "repeat"
            elif l["id"] == "dash":
                g.append("[%d:v]format=rgba,scale=%d:%d,setpts=PTS-STARTPTS[l%d]" % (idx["dash"], w, h, k))
                eof = "repeat"
            else:
                i, off = idx[l["id"]]
                pad = ",tpad=start_duration=%.3f:start_mode=clone" % off if off > 0.02 else ""
                mi = idx.get(l["id"] + "m")
                if mi is not None:                       # decoupe : la zone peinte (adoucie) devient la transparence
                    g.append("[%d:v]format=gray,%s,gblur=sigma=%.1f[m%d]" % (mi, crop(l, w, h), max(0.1, l.get("feather", 8) * w / 640.0), k))
                    g.append("[%d:v]fps=%d,setpts=PTS-STARTPTS%s,%s,format=rgba[c%d]" % (i, fps, pad, crop(l, w, h), k))
                    g.append("[c%d][m%d]alphamerge[l%d]" % (k, k, k))
                else:
                    g.append("[%d:v]fps=%d,setpts=PTS-STARTPTS%s,%s[l%d]" % (i, fps, pad, crop(l, w, h), k))
                eof = "pass"
            g.append("[%s][l%d]overlay=x=%d:y=%d:eof_action=%s:shortest=0[o%d]" % (cur, k, x, y, eof, k))
            cur = "o%d" % k
        g.append("[%s]format=yuv420p[vout]" % cur)
        out = root + ("_tiktok.mp4" if c["fmt"] == "port" else "_cockpit.mp4")
        if c["mbps"] >= 40:                              # qualite maximale : x264 quasi sans perte (plus lent, en tache de fond)
            enc = ["-c:v", "libx264", "-preset", "faster", "-crf", "14", "-g", str(fps * 2)]
        elif getattr(self.cap, "webcams", None):
            enc = self.cap.webcams.encoder({"mbps": c["mbps"], "fps": fps})
        else:
            enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
        tmp = os.path.splitext(out)[0] + ".tmp.mp4"
        args += ["-filter_complex", ";".join(g), "-map", "[vout]", "-map", "0:a?", "-c:a", "aac", "-b:a", "256k",
                 "-t", "%.3f" % dur, "-r", str(fps)] + enc + ["-movflags", "+faststart", tmp]
        print("  > Montage :", " ".join('"%s"' % a if " " in a else a for a in args))
        p = subprocess.Popen(args, stdin=subprocess.PIPE if dash else subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.PIPE, creationflags=NOWIN | (0x00004000 if WIN else 0))   # priorite basse : le jeu passe avant
        job.update(proc=p, frames=0, total=int(dur * fps), last=time.time(), log=[])
        threading.Thread(target=self._read, args=(p, job, dur), daemon=True).start()
        bp = None
        if dash:
            job["state"] = "dash"
            w, h, _, _ = box(dash)
            url = "http://127.0.0.1:%d/dashrender.html?f=%s&w=%d&h=%d&fps=%d" % (self.port(), quote(video), w, h, fps)
            prof = os.path.join(self.base, "cache", "render_browser")
            os.makedirs(prof, exist_ok=True)
            bp = subprocess.Popen([br, "--headless=new", "--disable-gpu", "--mute-audio", "--no-first-run", "--no-default-browser-check",
                                   "--disable-background-timer-throttling", "--user-data-dir=" + prof, "--window-size=900,700", url],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NOWIN)
            job["bproc"] = bp
            while p.poll() is None:                       # le navigateur envoie les images ; on surveille qu'il avance
                time.sleep(1)
                if time.time() - job["last"] > (90 if not job["frames"] else 30):
                    job["err"] = "le dash ne se dessine pas : montage sans le dash"
                    job["retry"] = True
                    self._kill(p)
                    break
        p.wait()
        if bp:
            self._kill(bp)
        if job.get("retry") and with_dash:
            return False
        if p.returncode != 0 or not os.path.isfile(tmp):
            job["err"] = (" / ".join(job["log"][-2:]) or "code %s" % p.returncode)[:200]
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False
        os.replace(tmp, out)
        with open(os.path.splitext(out)[0] + ".json", "w", encoding="utf-8") as f:
            json.dump(dict({k: v for k, v in info.items() if k not in ("tele", "cams")}, kind="montage", tele=[], offset=0.0,
                           file=os.path.basename(out), source=video), f, ensure_ascii=False)
        self.cap.run(["-y", "-loglevel", "error", "-ss", "1", "-i", out, "-frames:v", "1", "-vf", "scale=270:-2",
                      os.path.splitext(out)[0] + ".jpg"], 30)
        job.update(out=os.path.basename(out), pct=100)
        return True

    def probe(self, path, full=False):
        """Taille (apres rotation du telephone), cadence et duree d'une video."""
        import re
        _, err = self.cap.run(["-hide_banner", "-i", path], 20)
        err = err or ""
        m = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", err)
        f = re.search(r"([\d.]+) fps", err)
        d = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
        rot = re.search(r"rotat\w*[^\d-]*(-?\d+)", err)
        w, h = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
        if rot and abs(int(rot.group(1))) % 180 == 90:
            w, h = h, w
        dur = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0
        r = (w - w % 2, h - h % 2, float(f.group(1)) if f else 0)
        return r + (dur,) if full else r

    def _compose_phone(self, video, job):
        src = self.cap.safe(video)
        root = os.path.splitext(src)[0]
        try:
            with open(root + ".json", encoding="utf-8") as f:
                info = json.load(f)
        except Exception:
            info = {}
        args, r = self._phone_args(src, info)
        if not args:
            job["err"] = r
            return False
        PW, PH, fps, dur = r
        c = self.cfg
        enc = ["-c:v", "libx264", "-preset", "faster", "-crf", "15" if c["mbps"] >= 40 else "19", "-g", str(fps * 2)]
        out = root + "_vue.mp4"
        tmp = root + "_vue.tmp.mp4"
        args += ["-map", "0:a?", "-c:a", "aac", "-b:a", "256k", "-t", "%.3f" % dur, "-r", str(fps)] + enc + ["-movflags", "+faststart", tmp]
        print("  > Montage telephone :", " ".join('"%s"' % a if " " in a else a for a in args))
        p = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                             creationflags=NOWIN | (0x00004000 if WIN else 0))
        job.update(proc=p, log=[])
        threading.Thread(target=self._read, args=(p, job, dur), daemon=True).start()
        p.wait()
        if p.returncode != 0 or not os.path.isfile(tmp):
            job["err"] = (" / ".join(job["log"][-2:]) or "code %s" % p.returncode)[:200]
            return False
        os.replace(tmp, out)
        with open(root + "_vue.json", "w", encoding="utf-8") as f:
            json.dump(dict({k: v for k, v in info.items() if k not in ("tele", "cams", "phone")}, kind="montage", tele=[], offset=0.0,
                           file=os.path.basename(out), source=video), f, ensure_ascii=False)
        self.cap.run(["-y", "-loglevel", "error", "-ss", "1", "-i", out, "-frames:v", "1", "-vf", "scale=320:-2", root + "_vue.jpg"], 30)
        job.update(out=os.path.basename(out), pct=100)
        return True

    def _read(self, p, job, dur):
        import re
        acc = b""
        while True:
            ch = p.stderr.read(1)
            if not ch:
                break
            if ch not in b"\r\n":
                acc += ch
                continue
            line, acc = acc.decode("utf-8", "replace").strip(), b""
            if not line:
                continue
            m = re.search(r"time=\s*(\d+):(\d+):([\d.]+)", line)
            if m:
                el = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                job["pct"] = int(min(99, el / max(0.1, dur) * 100))
            elif "frame=" not in line:
                job["log"] = (job["log"] + [line])[-10:]

    @staticmethod
    def _kill(p):
        try:
            p.kill()
        except Exception:
            pass

    # ------------------------------------------------------------ images du dash envoyees par dashrender.html
    def feed(self, video, data):
        job = self.jobs.get(video)
        p = job and job.get("proc")
        if not p or p.poll() is not None or job.get("state") != "dash":
            return False
        try:
            p.stdin.write(data)
            p.stdin.flush()
        except Exception:
            return False
        job["last"] = time.time()
        job["frames"] = job.get("frames", 0) + 1
        return True

    def end(self, video):
        job = self.jobs.get(video)
        p = job and job.get("proc")
        if p:
            job["state"] = "run"
            try:
                p.stdin.close()
            except Exception:
                pass
        return True

    def status(self):
        return {k: {x: v.get(x) for x in ("state", "pct", "err", "out")} for k, v in self.jobs.items()}
