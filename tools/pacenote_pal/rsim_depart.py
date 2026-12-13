"""RSIM - module « Départ » pour Pacenote Pal (AC Rally).

Pacenote Pal dit les notes, mais pas le départ : quand le copilote du jeu est coupé, on n'entend plus
« 5, 4, 3, 2, 1, partez ». Ce module, chargé par PacenotePal.exe (version RSIM), le fait :
  - il lit le frein à main (volant, frein à main USB...) directement par Windows (winmm), même jeu au premier plan ;
  - quand tu tires le frein à main sur la ligne de départ (voiture arrêtée, chrono à 0), il dit le compte à rebours ;
  - le « partez » est calé sur le vrai départ du jeu (le chrono démarre) et réappris à chaque spéciale.
Timing de base relevé sur une vidéo du jeu : « 5 » 0,18 s après le frein à main, puis 1 s par chiffre,
« GO » 5,18 s après le frein à main.

Voix : dans le dossier de la voix choisie (voices/<voix>) :
  Procedure.wav (+ Procedure.json {"go": 5.2})          ta phrase de départ en une prise, 0 = frein à main
  Countdown5.wav ... Countdown1.wav + CountdownGo.wav  (ta voix, envoyée par RSIM Dash)
  sinon EventCountdown.wav + EventCountdownGo.wav       (la voix du pack, comme le jeu)
Réglages : rsim_depart.json (à côté de PacenotePal.exe). Bouton « Départ » dans la fenêtre de Pacenote Pal.
Si ce fichier est absent, Pacenote Pal marche exactement comme avant.

Assetto Corsa (1) : bouton « 🏎 Assetto Corsa (Rally Copilot) ». Rally Copilot (appli CSP) affiche les notes de la
spéciale et décide quand les annoncer ; sa voix « Pacenote Pal » les passe ici et elles sont dites avec ta voix.
"""
import hashlib
import json
import re
import os
import sys
import threading
import time
import traceback

VERSION = "2.7"
DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
CFG_FILE = os.path.join(DIR, "rsim_depart.json")
ETAT_FILE = os.path.join(DIR, "rsim_depart_etat.json")      # RSIM Dash le lit : « Pacenote Pal dit le départ »
LOG_FILE = os.path.join(DIR, "rsim_depart_log.txt")
DEF = {"radio": False, "depart": "virage", "une": True, "chaine": True, "sansEt": True, "on": True, "lead": 5.2, "first": 0.18, "hb": None, "seuil": 0.95, "cfgv": 3}   # seuil : AC Rally lance le départ frein à main tiré à fond
CD_FILES = ["Countdown5", "Countdown4", "Countdown3", "Countdown2", "Countdown1", "CountdownGo"]


def log(*a):
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n")
    except Exception:
        pass


# ------------------------------------------------------------------ manettes (Windows winmm, sans pilote en plus)
class Joys:
    def __init__(self):
        self.ok, self.devs, self.scan_at = False, {}, 0
        try:
            import ctypes
            from ctypes import wintypes as W
            self.ct = ctypes

            class JOYINFOEX(ctypes.Structure):
                _fields_ = [(n, W.DWORD) for n in ("dwSize", "dwFlags", "x", "y", "z", "r", "u", "v",
                                                   "buttons", "buttonNumber", "pov", "res1", "res2")]

            class JOYCAPSW(ctypes.Structure):
                _fields_ = [("wMid", W.WORD), ("wPid", W.WORD), ("szPname", W.WCHAR * 32)] + \
                           [(n, W.UINT) for n in ("xmin", "xmax", "ymin", "ymax", "zmin", "zmax", "nbtn", "pmin", "pmax",
                                                  "rmin", "rmax", "umin", "umax", "vmin", "vmax", "caps", "maxax", "nax", "maxbtn")] + \
                           [("szRegKey", W.WCHAR * 32), ("szOEMVxD", W.WCHAR * 260)]
            self.JI, self.JC = JOYINFOEX, JOYCAPSW
            self.mm = ctypes.WinDLL("winmm")
            self.ok = True
        except Exception as e:
            log("winmm indisponible :", e)

    def scan(self):
        if not self.ok or time.time() - self.scan_at < 3:
            return
        self.scan_at = time.time()
        devs = {}
        for i in range(16):
            ji = self.JI()
            ji.dwSize, ji.dwFlags = self.ct.sizeof(ji), 0xFF
            if self.mm.joyGetPosEx(i, self.ct.byref(ji)) != 0:
                continue
            jc = self.JC()
            if self.mm.joyGetDevCapsW(i, self.ct.byref(jc), self.ct.sizeof(jc)) != 0:
                continue
            rng = [(jc.xmin, jc.xmax), (jc.ymin, jc.ymax), (jc.zmin, jc.zmax), (jc.rmin, jc.rmax), (jc.umin, jc.umax), (jc.vmin, jc.vmax)]
            devs[i] = {"id": i, "mid": jc.wMid, "pid": jc.wPid, "name": jc.szPname, "rng": rng,
                       "nax": max(0, min(6, jc.nax or 6)), "nbtn": max(0, min(32, jc.nbtn or 32))}
        self.devs = devs

    def state(self, i):
        """-> ([axes 0..1], [boutons 0/1]) ou None"""
        d = self.devs.get(i)
        if not d:
            return None
        ji = self.JI()
        ji.dwSize, ji.dwFlags = self.ct.sizeof(ji), 0xFF
        if self.mm.joyGetPosEx(i, self.ct.byref(ji)) != 0:
            return None
        raw = [ji.x, ji.y, ji.z, ji.r, ji.u, ji.v]
        ax = []
        for n in range(d["nax"]):
            lo, hi = d["rng"][n]
            if hi <= lo:
                lo, hi = 0, 65535
            ax.append(max(0.0, min(1.0, (raw[n] - lo) / float(hi - lo))))
        bt = [(ji.buttons >> n) & 1 for n in range(d["nbtn"])]
        return ax, bt

    def find(self, hb):
        """Retrouve le frein à main appris (même modèle de manette, sinon même numéro)."""
        same = [i for i, d in self.devs.items() if d["mid"] == hb.get("mid") and d["pid"] == hb.get("pid")]
        if hb.get("id") in same:                         # plusieurs vJoy ont le meme modele : on garde d'abord le meme numero
            return hb.get("id")
        for i in same:
            if self.devs[i]["name"] == hb.get("name") and self.devs[i].get("axes", 0) == hb.get("axes", self.devs[i].get("axes", 0)):
                return i
        if same:
            return same[0]
        return hb.get("id") if hb.get("id") in self.devs else None


# ------------------------------------------------------------------ le module
class Depart:
    def __init__(self):
        self.cfg = dict(DEF)
        try:
            j = json.load(open(CFG_FILE, encoding="utf-8"))
            if int(j.get("cfgv", 1)) < 3:                 # v1.2 : seuil trop strict (99 %) et délai mal appris -> valeurs de base
                j.update(seuil=0.95, cfgv=3, lead=5.2 if not (4.0 < float(j.get("lead", 5.2)) < 7.5) else j.get("lead"))
            self.cfg.update(j)
        except Exception:
            pass
        self.inst = None                 # ACRally de Pacenote Pal (quand on a appuyé sur Start)
        self.joys = Joys()
        self.hb_val, self.msg, self.learn = 0.0, "", None
        self.pull, self.armed, self.prev = None, False, 0.0
        self.released, self.top, self.t_pull, self.t_prev = True, None, 0, 0
        self.base, self.last_t = None, 0
        self.etat_at = 0
        self.lock = threading.Lock()

    def save(self, **kw):
        self.cfg.update(kw)
        try:
            json.dump(self.cfg, open(CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception as e:
            log("save :", e)

    # ---------- voix
    def voice_dir(self):
        v = getattr(self.inst, "voice", None)
        if not v:
            try:
                import yaml
                v = (yaml.safe_load(open(os.path.join(DIR, "config.yml"), encoding="utf-8")) or {}).get("voice")
            except Exception:
                v = None
        for name in (v, "RSIM", "French"):
            if name and os.path.isdir(os.path.join(DIR, "voices", name)):
                return os.path.join(DIR, "voices", name), name
        return None, None

    # ---------- depart « premier virage » : « Premier virage, droite 3, attention… 3, 2, 1, go ! » (tient dans le delai appris)
    @staticmethod
    def _dur(f):
        try:
            import wave
            with wave.open(f) as w:
                return w.getnframes() / float(w.getframerate())
        except Exception:
            return 0.0

    def _vfile(self, vd, name):
        for d in (vd, os.path.join(DIR, "voices", "Copilote Tom"), os.path.join(DIR, "voices", "Tom"), os.path.join(DIR, "voices", "French")):
            f = os.path.join(d, name + ".wav") if d else ""
            if f and os.path.isfile(f):
                return f
        return None

    def _first_note(self):
        a = self.inst
        if a is None:
            return None
        notes = getattr(a, "_rs_all", None) or list(getattr(a, "notes_list", None) or [])
        pos = float(getattr(a, "distance", 0) or 0)
        for n in notes:
            try:
                if float(n["distance"]) >= pos - 5 and [t for t in n.get("notes", []) if not re.match(r"^(Pause|Dist)", str(t))]:
                    return n
            except Exception:
                pass
        return None

    def _note_files(self, vd, toks):
        out, i = [], 0
        while i < len(toks):
            f = None
            for k in (3, 2, 1):                          # « Left3-Tightens » d'un bloc si la voix l'a
                if i + k <= len(toks):
                    f = self._vfile(vd, "-".join(toks[i:i + k]))
                    if f:
                        i += k
                        break
            if not f:
                i += 1
                continue
            out.append(f)
        return out

    def plan_virage(self, t0):
        L, first = float(self.cfg.get("lead", 5.2)), float(self.cfg.get("first", 0.18))
        vd, _ = self.voice_dir()
        n = self._first_note()
        go = self._vfile(vd, "StartGo") or self._vfile(vd, "CountdownGo")
        if not n or not go:
            return None
        toks = [str(t) for t in n["notes"] if not str(t).startswith("Pause")]
        while toks and toks[0].startswith("Dist"):        # « 90 » tout seul ne dit rien au depart
            toks.pop(0)
        nf = self._note_files(vd, toks)
        if not nf:
            return None
        intro = self._vfile(vd, "StartFirst")
        att = self._vfile(vd, "Caution")
        cd = [self._vfile(vd, "Countdown%d" % k) for k in (3, 2, 1)]
        gap = 0.12
        for seq in ([intro] + nf, nf, nf[:1]):           # on raccourcit si ca ne tient pas avant le GO
            seq = [f for f in seq if f]
            dur = sum(self._dur(f) + gap for f in seq)
            if first + dur <= L - 0.5:
                break
        t, pl = t0 + first, []
        for f in seq:
            pl.append((t, f, 0))
            t += self._dur(f) + gap
        if all(cd) and t <= t0 + L - 2.9:                # assez de temps : 3, 2, 1
            pl += [(t0 + L - 3 + k, cd[k], 0) for k in range(3)]
        elif att and "Caution" not in toks and t + self._dur(att) <= t0 + L - 0.25:
            pl.append((max(t, t0 + L - 0.35 - self._dur(att)), att, 0))   # « attention » juste avant le go
        pl.append((t0 + L, go, 0))
        return pl

    def phrases(self):
        """Phrases de depart toutes faites : voices/<voix>/departs/pNN.wav (sinon celles de Tom)."""
        vd, _ = self.voice_dir()
        out = {}
        for d in (os.path.join(DIR, "voices", "Tom", "departs"), os.path.join(DIR, "voices", "Copilote Tom", "departs"),
                  os.path.join(vd, "departs") if vd else ""):
            if d and os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    if f.endswith(".wav"):
                        k = f[:-4]
                        txt = k
                        try:
                            txt = json.load(open(os.path.join(d, k + ".json"), encoding="utf-8")).get("txt", k)
                        except Exception:
                            pass
                        out[k] = (os.path.join(d, f), txt)
        return out

    def plan(self, t0):
        """[(heure, fichier.wav)] du compte à rebours"""
        dep = self.cfg.get("depart", "virage")
        ph = self.phrases().get(dep) if dep.startswith("p") else None
        if ph:
            go = 5.2
            try:
                go = float(json.load(open(ph[0][:-4] + ".json", encoding="utf-8")).get("go", 5.2))
            except Exception:
                pass
            d = float(self.cfg.get("lead", 5.2)) - go
            return [(t0 + max(0.0, d), ph[0], max(0.0, -d))]
        if dep == "virage":
            try:
                pl = self.plan_virage(t0)
                if pl:
                    return pl
            except Exception:
                log("depart virage :", traceback.format_exc())
        L, first = float(self.cfg.get("lead", 5.2)), float(self.cfg.get("first", 0.18))
        vd, _ = self.voice_dir()
        if not vd:
            return []
        pr = os.path.join(vd, "Procedure.wav")           # ta phrase de départ en une prise (ce que tu veux, « partez » à `go` s)
        if os.path.isfile(pr):
            go = 5.2
            try:
                go = float(json.load(open(os.path.join(vd, "Procedure.json"), encoding="utf-8")).get("go", 5.2))
            except Exception:
                pass
            d = L - go                                   # le « partez » tombe sur le vrai départ appris
            return [(t0 + max(0.0, d), pr, max(0.0, -d))]
        mine = [os.path.join(vd, f + ".wav") for f in CD_FILES]
        if all(os.path.isfile(f) for f in mine):
            step = (L - first) / 5.0                     # 5 -> GO : réparti sur le délai appris
            return [(t0 + first + i * step, mine[i], 0) for i in range(6)]
        a, b = os.path.join(vd, "EventCountdown.wav"), os.path.join(vd, "EventCountdownGo.wav")
        if not os.path.isfile(a):
            a, b = os.path.join(DIR, "voices", "French", "EventCountdown.wav"), os.path.join(DIR, "voices", "French", "EventCountdownGo.wav")
        return ([(t0 + first, a, 0)] if os.path.isfile(a) else []) + ([(t0 + L, b, 0)] if os.path.isfile(b) else [])

    def play(self, t0):
        pl = self.plan(t0)
        if not pl:
            self.msg = "Pas de voix de départ trouvée"
            return

        def run():
            import util                                  # module audio de Pacenote Pal (sounddevice)
            import io
            import wave
            for t, f, skip in pl:
                time.sleep(max(0.0, t - time.time()))
                try:
                    data = open(f, "rb").read()
                    if self.cfg.get("radio"):
                        data = radio_wav(data, clicks=(f == pl[0][1]))
                    with wave.open(io.BytesIO(data)) as w:
                        fr, ch, sw, nf = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
                        if skip > 0:                     # départ plus court que ta phrase : on coupe le début
                            w.setpos(min(nf, int(skip * fr)))
                            pcm = w.readframes(nf)
                            b = io.BytesIO()
                            with wave.open(b, "wb") as o:
                                o.setnchannels(ch)
                                o.setsampwidth(sw)
                                o.setframerate(fr)
                                o.writeframes(pcm)
                            data = b.getvalue()
                        dur = max(0.0, nf / float(fr) - skip)
                    st = util.open_stream(data)
                    util.play_audio(st, data)
                    threading.Timer(dur + 0.4, st.close).start()
                except Exception as e:
                    log("son", f, e)
        threading.Thread(target=run, daemon=True).start()

    # ---------- apprentissage du frein à main
    def start_learn(self):
        self.msg = "Tire le frein à main À FOND maintenant (6 s)…"
        self.learn = {"until": time.time() + 6}

    def _learn_step(self):
        L = self.learn
        if "base" not in L:
            self.joys.scan_at = 0
            self.joys.scan()
            L["base"] = {i: self.joys.state(i) for i in self.joys.devs}
            L["best"] = None
        for i, b0 in L["base"].items():
            s = self.joys.state(i)
            if not s or not b0:
                continue
            d = self.joys.devs[i]
            for n, v in enumerate(s[0]):
                dl = abs(v - b0[0][n]) if n < len(b0[0]) else 0
                if dl > 0.3 and (not L["best"] or dl > L["best"]["dl"]):
                    L["best"] = {"id": i, "mid": d["mid"], "pid": d["pid"], "name": d["name"], "kind": "axis", "n": n,
                                 "rest": round(b0[0][n], 3), "pull": round(v, 3), "dl": dl}
            for n, v in enumerate(s[1]):
                if v and n < len(b0[1]) and not b0[1][n] and not L["best"]:
                    L["best"] = {"id": i, "mid": d["mid"], "pid": d["pid"], "name": d["name"], "kind": "button", "n": n,
                                 "rest": 0, "pull": 1, "dl": 1.0}
        if time.time() > L["until"]:
            b, self.learn = L["best"], None
            if b:
                b.pop("dl", None)
                self.save(hb=b)
                self.msg = "Frein à main appris : %s (%s %d)" % (b["name"], "axe" if b["kind"] == "axis" else "bouton", b["n"] + 1)
            else:
                self.msg = "Rien détecté : recommence en tirant bien le frein à main"
            log(self.msg)

    def _read_hb(self):
        hb = self.cfg.get("hb")
        if not hb:
            return 0.0
        i = self.joys.find(hb)
        s = self.joys.state(i) if i is not None else None
        if not s:
            return 0.0
        if hb["kind"] == "button":
            return 1.0 if hb["n"] < len(s[1]) and s[1][hb["n"]] else 0.0
        if hb["n"] >= len(s[0]):
            return 0.0
        return max(0.0, min(1.0, (s[0][hb["n"]] - hb["rest"]) / ((hb["pull"] - hb["rest"]) or 1)))

    # ---------- boucle
    def loop(self):
        log("RSIM Départ", VERSION, "démarré")
        while True:
            try:
                self.joys.scan()
                if self.learn is not None:
                    self._learn_step()
                self.hb_val = v = self._read_hb()
                now = time.time()
                a = self.inst
                if a is not None and not getattr(a, "exit_all", False):
                    t_ms = getattr(a, "time", 0) or 0
                    spd = getattr(a, "speed_kmh", 0) or 0
                    dist = getattr(a, "distance", 0) or 0
                    seuil = min(0.97, float(self.cfg.get("seuil", 0.95)))
                    if self.base is None or t_ms + 300 < self.last_t or dist + 5 < self.base or (t_ms <= 0 and spd < 3):
                        self.base = dist                         # restart, chrono a 0 a l'arret ou premier passage : ligne de depart ici
                    self.last_t = t_ms
                    dist = max(0.0, dist - self.base)
                    if v < 0.5:                                  # frein à main relâché : prêt pour le prochain coup
                        if self.top is not None and not self.pull and self.top > 0.3:
                            log("frein à main relâché à %d %% (seuil %d %%) sans départ" % (self.top * 100, seuil * 100))
                        self.released, self.top = True, None
                    elif self.released:
                        self.top = max(self.top or 0, v)
                    if self.pull and spd < 3 and now - self.pull > float(self.cfg.get("lead", 5.2)) + 6:
                        self.pull = None                         # départ annulé (restart, menu) : on réarme
                    if self.released and not self.pull and v >= seuil:
                        self.released = False
                        # sur la ligne = arrêté et pas encore roulé (AC Rally fait tourner son chrono avant le départ : on ne s'y fie plus)
                        if spd < 3 and dist < float(self.cfg.get("maxDist", 60)):
                            self.pull, self.t_pull, self.t_prev = now, t_ms, t_ms
                            log("frein à main tiré (%d %%, chrono %d ms, %.0f m)" % (v * 100, t_ms, dist))
                            if self.cfg.get("on", True):
                                self.play(now)
                        else:
                            log("frein à main tiré mais pas sur la ligne (%.0f m parcourus, %d km/h)" % (dist, spd))
                    if self.pull:                                # le chrono du jeu repart de 0 au « GO » : on apprend le vrai délai
                        if (self.t_prev or 0) <= 0 < t_ms or t_ms + 300 < (self.t_prev or 0):   # GO : le chrono demarre (ou repart de 0)
                            meas = (now - t_ms / 1000.0) - self.pull
                            if 4.0 < meas < 7.5:
                                self.save(lead=round(0.7 * float(self.cfg.get("lead", 5.2)) + 0.3 * meas, 2))
                                log("GO détecté : délai %.2f s -> %.2f s" % (meas, self.cfg["lead"]))
                            else:
                                log("GO détecté : délai %.2f s ignoré" % meas)
                            self.pull = None
                        elif spd > 8 and now - self.pull > 2:
                            log("voiture partie (%.1f s après le frein à main)" % (now - self.pull)); self.pull = None
                        self.t_prev = t_ms
                    if self.pull and now - self.pull > 20:
                        self.pull = None
                self.prev = v
                if now - self.etat_at > 2:
                    self.etat_at = now
                    try:
                        json.dump({"t": now, "on": bool(self.cfg.get("on", True)), "hb": bool(self.cfg.get("hb")),
                                   "lead": self.cfg.get("lead"), "v": VERSION}, open(ETAT_FILE, "w", encoding="utf-8"))
                    except Exception:
                        pass
            except Exception as e:
                self.msg = "erreur : %s" % e
                log("boucle :", traceback.format_exc())
                time.sleep(1)
            time.sleep(0.02)

    # ---------- fenêtre « Départ »
    def window(self, root):
        import tkinter as tk
        from tkinter import ttk
        w = tk.Toplevel(root)
        w.title("Départ (frein à main)")
        w.geometry("420x560")
        try:
            w.attributes("-topmost", True)
        except Exception:
            pass
        f = ttk.Frame(w, padding=10)
        f.pack(fill="both", expand=True)
        on = tk.BooleanVar(value=bool(self.cfg.get("on", True)))
        ttk.Checkbutton(f, text="Dire « 5, 4, 3, 2, 1, partez » quand je tire\nle frein à main sur la ligne de départ",
                        variable=on, command=lambda: self.save(on=bool(on.get()))).pack(anchor="w")
        choix = [("virage", "Premier virage droite 3… 3, 2, 1, go !")]
        choix += [(k, "%s. %s" % (int(k[1:]) if k[1:].isdigit() else k, t)) for k, (_, t) in self.phrases().items()]
        choix += [("proc", "Ma phrase enregistrée (RSIM)")]
        labels = [c[1] for c in choix]
        cur = self.cfg.get("depart", "virage")
        dep = tk.StringVar(value=next((c[1] for c in choix if c[0] == cur), labels[0]))
        ttk.Label(f, text="Phrase de départ :").pack(anchor="w", pady=(6, 0))
        cb = ttk.Combobox(f, values=labels, textvariable=dep, state="readonly", width=52)
        cb.pack(anchor="w")
        cb.bind("<<ComboboxSelected>>", lambda e: self.save(depart=choix[labels.index(dep.get())][0]))
        une = tk.BooleanVar(value=bool(self.cfg.get("une", True)))
        ttk.Checkbutton(f, text="Notes une par une, dites juste avant chaque virage\n(avance = « call distance » de Pacenote Pal, en secondes)",
                        variable=une, command=lambda: self.save(une=bool(une.get()))).pack(anchor="w", pady=(8, 0))
        cha = tk.BooleanVar(value=bool(self.cfg.get("chaine", True)))
        ttk.Checkbutton(f, text="Enchaîner les notes en « et » / « dans » juste après\nla précédente (« gauche 4 … et droite 3 »)",
                        variable=cha, command=lambda: self.save(chaine=bool(cha.get()))).pack(anchor="w", pady=(4, 0))
        se = tk.BooleanVar(value=bool(self.cfg.get("sansEt", True)))
        ttk.Checkbutton(f, text="Note dite seule : sans le « et » / « dans » du début\n(si la phrase sans ce mot est enregistrée)",
                        variable=se, command=lambda: self.save(sansEt=bool(se.get()))).pack(anchor="w", pady=(4, 0))
        ttk.Button(f, text="Apprendre mon frein à main", command=self.start_learn).pack(anchor="w", pady=(10, 2))
        lbl = ttk.Label(f, text="")
        lbl.pack(anchor="w")
        bar = ttk.Progressbar(f, maximum=100, length=360)
        bar.pack(anchor="w", pady=4)
        lead = tk.DoubleVar(value=float(self.cfg.get("lead", 5.2)))
        ll = ttk.Label(f, text="")
        ll.pack(anchor="w", pady=(8, 0))
        sc = ttk.Scale(f, from_=3.0, to=10.0, variable=lead, length=360,
                       command=lambda e: ll.config(text="« Partez » %.1f s après le frein à main (appris tout seul)" % lead.get()))
        sc.pack(anchor="w")
        sc.bind("<ButtonRelease>", lambda e: self.save(lead=round(lead.get(), 2)))
        ll.config(text="« Partez » %.1f s après le frein à main (appris tout seul)" % lead.get())
        sv = tk.DoubleVar(value=round(float(self.cfg.get("seuil", 0.97)) * 100))
        sl = ttk.Label(f, text="")
        sl.pack(anchor="w", pady=(8, 0))
        txt = lambda: sl.config(text="Départ quand le frein à main est tiré à %d %% (le jeu : 100 %%)" % round(sv.get()))
        ss = ttk.Scale(f, from_=50, to=97, variable=sv, length=360, command=lambda e: txt())
        ss.pack(anchor="w")
        ss.bind("<ButtonRelease>", lambda e: self.save(seuil=round(min(0.99, sv.get() / 100.0), 2)))
        txt()
        vl = ttk.Label(f, text="")
        vl.pack(anchor="w", pady=(8, 0))
        ttk.Button(f, text="▶ Écouter", command=lambda: self.play(time.time())).pack(anchor="w", pady=(6, 0))

        def tick():
            if not w.winfo_exists():
                return
            hb = self.cfg.get("hb")
            lbl.config(text=self.msg or ("Frein à main : %s" % hb["name"] if hb else "Frein à main pas encore appris"))
            bar["value"] = int(self.hb_val * 100)
            vd, vn = self.voice_dir()
            if vd and os.path.isfile(os.path.join(vd, "Procedure.wav")):
                vt = "ta phrase de départ (%s)" % vn
            elif vd and all(os.path.isfile(os.path.join(vd, x + ".wav")) for x in CD_FILES):
                vt = "ta voix (%s)" % vn
            else:
                vt = "voix du jeu (ta phrase : Procedure.wav dans le dossier de la voix)"
            vl.config(text="Voix du départ : " + vt)
            w.after(150, tick)
        tick()


D = None
_BTN = False


def _distance_spe(cls):
    """(Option « dist0 », coupee par defaut.) Distance comptee depuis la ligne de depart.
    ATTENTION : AC Rally donne la position sur la route, pas une distance cumulee, et les notes sont dans ce repere.
    Pacenote Pal compare cette distance aux notes (comptees depuis le depart) -> toutes les notes deja « passees »
    partaient a la suite. Ici la distance devient celle parcourue depuis la ligne de depart :
    tant que la voiture n'est pas partie, la ligne = la ou elle est arretee ; restart (chrono qui redescend) -> on recommence."""
    def _get(self):
        return max(0.0, self.__dict__.get("_rs_raw", 0.0) - (self.__dict__.get("_rs_base") or 0.0))

    def _set(self, v):
        d = self.__dict__
        try:
            v = float(v or 0)
        except Exception:
            v = 0.0
        spd = d.get("speed_kmh", 0) or 0
        t = d.get("time", 0) or 0
        b, lock = d.get("_rs_base"), d.get("_rs_lock", False)
        if t + 300 < d.get("_rs_t", 0) or (t <= 0 and spd < 3):   # restart / chrono a zero a l'arret : nouveau depart
            lock = False
        if b is None or v + 5 < b:                    # 1er passage, ou le jeu a remis sa distance a 0
            b = v
        elif not lock:
            if spd < 3:
                b = v                                 # arrete sur la ligne : le depart est ici
            elif spd > 8:
                lock = True
                log("distance de la spéciale : départ à %.0f m du compteur du jeu" % b)
        d["_rs_raw"], d["_rs_base"], d["_rs_lock"], d["_rs_t"] = v, b, lock, t
    if D.cfg.get("dist0", False):                     # desactive : les notes AC Rally sont en position sur la route (ex. Turini - Peira Cava commence a 12 km)
        cls.distance = property(_get, _set)


# ------------------------------------------------------------------ voix « radio copilote »
_RFX = {}


def radio_wav(data, clicks=False):
    """wav (octets) -> meme wav passe a la radio : bande 320-3200 Hz, saturation douce, souffle (+ clic d'ouverture/fermeture)."""
    try:
        import io
        import wave
        import numpy as np
        with wave.open(io.BytesIO(data)) as w:
            sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
            raw = w.readframes(n)
        if sw != 2:
            return data
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
        if ch == 2:
            a = a.reshape(-1, 2).mean(1)
        if len(a) < 16:
            return data
        F = np.fft.rfft(a)
        f = np.fft.rfftfreq(len(a), 1.0 / sr)
        g = 1.0 / np.sqrt(1 + (320.0 / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / 3200.0) ** 4)
        x = np.fft.irfft(F * g, len(a))
        pk = max(1e-4, float(np.abs(x).max()))
        rng = np.random.default_rng(7)
        x = np.tanh(x / pk * 1.8) * 0.75 + (rng.random(len(x)) - 0.5) * 0.018
        if clicks:
            c = (rng.random(int(sr * 0.03)) - 0.5) * 0.5 * np.exp(-np.arange(int(sr * 0.03)) / (sr * 0.004))
            t = (rng.random(int(sr * 0.12)) - 0.5) * 0.05 * (1 - np.arange(int(sr * 0.12)) / (sr * 0.12))
            x = np.concatenate([c, np.zeros(int(sr * 0.05)), x, t, c[:len(c) // 2]])
        y = (np.clip(x, -1, 1) * 32767).astype(np.int16)
        if ch == 2:
            y = np.repeat(y, 2)
        b = io.BytesIO()
        with wave.open(b, "wb") as o:
            o.setnchannels(ch)
            o.setsampwidth(2)
            o.setframerate(sr)
            o.writeframes(y.tobytes())
        return b.getvalue()
    except Exception:
        log("radio :", traceback.format_exc())
        return data


def _radio_notes(acrally):
    """Les notes passent par la radio quand l'option est cochee (sans relancer)."""
    cls = acrally.ACRally
    orig = cls.play_tokens

    def play_tokens(self, stream, tokens, token_sounds):
        if D.cfg.get("radio"):
            k = id(token_sounds)
            if _RFX.get("_k") != k:
                _RFX.clear()
                _RFX["_k"] = k
            for t in tokens:                                # passe a la radio au fur et a mesure (phrases ajoutees en route)
                if t not in _RFX and t in token_sounds:
                    _RFX[t] = [radio_wav(b) for b in token_sounds[t]]
            token_sounds = dict(token_sounds, **{t: _RFX[t] for t in tokens if t in _RFX})
        return orig(self, stream, tokens, token_sounds)
    cls.play_tokens = play_tokens


_PZ = {}


def phrase_wav(voice, toks):
    """Note entiere dite d'une traite (voix de synthese) : voices/<voix>/phrases.zip ou phrases/<id>.wav ; sinon None (mot par mot)."""
    try:
        pid = hashlib.sha1("-".join(toks).encode("utf-8")).hexdigest()[:12]
        vd = os.path.join(DIR, "voices", voice or "")
        f = os.path.join(vd, "phrases", pid + ".wav")
        if os.path.isfile(f):
            return open(f, "rb").read()
        z = os.path.join(vd, "phrases.zip")
        if os.path.isfile(z):
            if z not in _PZ:
                import zipfile
                zf = zipfile.ZipFile(z)
                _PZ[z] = (zf, set(zf.namelist()))
            zf, names = _PZ[z]
            if pid + ".wav" in names:
                return zf.read(pid + ".wav")
    except Exception:
        log("phrase :", traceback.format_exc())
    return None


# ------------------------------------------------------------------ « Ma voix » : enregistrer une note directement ici
MOTS = {"After": "après", "AfterCrossroad": "après le croisement", "AfterEnd": "après la fin", "AfterFinish": "après l'arrivée", "AfterJunction": "après le carrefour", "AfterTheSign": "après le panneau", "AfterTheSigns": "après les panneaux", "And": "et", "AroundBale": "autour de la botte", "AroundBarrel": "autour du tonneau", "AroundPoles": "autour des poteaux", "AroundSign": "autour du panneau", "AroundSigns": "autour des panneaux", "AroundTyres": "autour des pneus", "Asphalt": "asphalte", "AtJunction": "au carrefour", "AtTheBale": "à la botte", "AtTheBarrel": "au tonneau", "AtTheCrossroad": "au croisement", "AtTheGate": "à la barrière", "AtTheHouse": "à la maison", "AtTheJunction": "au carrefour", "AtThePoles": "aux poteaux", "AtTheRail": "au rail", "AtTheRoundabout": "au rond-point", "AtTheSign": "au panneau", "AtTheSigns": "aux panneaux", "AtTheTyres": "aux pneus", "BadCamber": "mauvais dévers", "Bale": "botte de paille", "Barrel": "tonneau", "BigCrest": "grosse crête", "BigCut": "coupe franchement", "BigDip": "gros creux", "Blind": "aveugle", "Brake": "freine", "Bridge": "pont", "Bump": "bosse", "Bumps": "bosses", "Caution": "attention", "CautionInside": "attention intérieur", "CautionOutside": "attention extérieur", "Chicane": "chicane", "Cobbles": "pavés", "Concrete": "béton", "Crest": "crête", "Crossroad": "croisement", "Cut": "coupe", "CutIn": "coupe dedans", "Dip": "creux", "Ditch": "fossé", "DitchInside": "fossé intérieur", "DitchOutside": "fossé extérieur", "Dont": "non", "DontCut": "ne coupe pas", "Down": "descend", "Downhill": "descente", "Early": "tôt", "Finish": "arrivée", "FlatCrest": "crête à fond", "FlatOut": "à fond", "Ford": "gué", "Gate": "barrière", "GoLeft": "à gauche", "GoRight": "à droite", "GoStraight": "tout droit", "Gravel": "terre", "Handbrake": "frein à main", "HeavyBrake": "gros freinage", "Hidden": "caché", "Hole": "trou", "Holes": "trous", "Ice": "glace", "Immediate": "tout de suite", "Inside": "intérieur", "Into": "dans", "IntoDip": "dans le creux", "Jump": "saut", "JumpBig": "gros saut", "JumpMaybe": "saut peut-être", "JumpSmall": "petit saut", "Junction": "carrefour", "KeepIn": "reste intérieur", "KeepLeft": "garde la gauche", "KeepMiddle": "reste au milieu", "KeepOut": "reste extérieur", "KeepRight": "garde la droite", "Kinks": "légers gauche-droite", "KinksStartingLeft": "légers, gauche d'abord", "KinksStartingRight": "légers, droite d'abord", "Late": "tard", "Left1": "gauche 1", "Left2": "gauche 2", "Left3": "gauche 3", "Left4": "gauche 4", "Left5": "gauche 5", "Left6": "gauche 6", "LeftAcuteHP": "épingle gauche serrée", "LeftChicane": "chicane gauche", "LeftChicaneEntry": "entrée de chicane gauche", "LeftFlat": "gauche plat", "LeftHP": "épingle gauche", "LeftKink": "gauche légère", "LeftOpenHP": "épingle gauche ouverte", "LeftRight": "gauche droite", "LeftSquare": "équerre gauche", "Logs": "rondins", "LogsInside": "rondins intérieur", "LogsOutside": "rondins extérieur", "Long": "long", "LongStraight": "longue ligne droite", "Loose": "meuble", "LoseGravel": "graviers", "Minus": "moins", "Mud": "boue", "Narrows": "rétrécit", "NarrowsInside": "rétrécit intérieur", "NarrowsLeft": "rétrécit à gauche", "NarrowsOutside": "rétrécit extérieur", "NarrowsRight": "rétrécit à droite", "OnAsphalt": "sur asphalte", "OnCobbles": "sur pavés", "OnConcrete": "sur béton", "OnGravel": "sur terre", "OnIce": "sur glace", "OnLooseGravel": "sur graviers", "OnPavement": "sur goudron", "OnSnow": "sur neige", "OnSnowAndIce": "sur neige et glace", "Opens": "s'ouvre", "OpensLate": "s'ouvre tard", "Outside": "extérieur", "Over": "sur", "OverBigJump": "sur gros saut", "OverBridge": "sur le pont", "OverBump": "sur bosse", "OverBumps": "sur bosses", "OverCrest": "sur crête", "OverJump": "sur saut", "OverJumpSmall": "sur petit saut", "Pavement": "goudron", "Plus": "plus", "Poles": "poteaux", "Pothole1": "nid de poule", "Pothole2": "gros nid de poule", "Potholes1": "nids de poule", "Potholes2": "gros nids de poule", "Right1": "droite 1", "Right2": "droite 2", "Right3": "droite 3", "Right4": "droite 4", "Right5": "droite 5", "Right6": "droite 6", "RightAcuteHP": "épingle droite serrée", "RightChicane": "chicane droite", "RightChicaneEntry": "entrée de chicane droite", "RightFlat": "droite plat", "RightHP": "épingle droite", "RightKink": "droite légère", "RightLeft": "droite gauche", "RightOpenHP": "épingle droite ouverte", "RightSquare": "équerre droite", "Rock": "rocher", "Rocks": "rochers", "RocksInside": "rochers intérieur", "RocksOutside": "rochers extérieur", "Rough": "cassant", "Roundabout": "rond-point", "Ruts": "ornières", "Short": "court", "Sign": "panneau", "Signs": "panneaux", "Slippery": "glissant", "SlowDown": "ralentis", "SmallCrest": "petite crête", "SmallCut": "coupe un peu", "Snow": "neige", "SnowAndIce": "neige et glace", "StopAtMarshals": "arrêt aux commissaires", "Sudden": "soudain", "SuddenLeft": "gauche soudain", "SuddenRight": "droite soudain", "Threes": "arbres", "ThreesInside": "arbres intérieur", "ThreesOutside": "arbres extérieur", "ThroughGate": "passe la barrière", "ThroughTunnel": "dans le tunnel", "ThroughWater": "dans l'eau", "Tighten1": "se referme en 1", "Tighten2": "se referme en 2", "Tighten3": "se referme en 3", "Tighten4": "se referme en 4", "Tighten5": "se referme en 5", "Tightens": "se referme", "TightensLate": "se referme tard", "Tree": "arbre", "TreeInside": "arbre intérieur", "TreeOutside": "arbre extérieur", "Tunnel": "tunnel", "Tyres": "pneus", "UnderBridge": "sous le pont", "Up": "monte", "UpHill": "montée", "VeryLong": "très long", "VeryLongStraight": "très longue ligne droite", "Water": "eau", "WaterSplash": "flaque", "Wet": "mouillé", "Widens": "s'élargit", "WidensInside": "s'élargit intérieur", "WidensLeft": "s'élargit à gauche", "WidensOutside": "s'élargit extérieur", "WidensRight": "s'élargit à droite", "Yes": "oui"}


def mot(t):
    t = str(t)
    if t.startswith("Dist"):
        return t[4:]
    return MOTS.get(t) or re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", t).lower()


def voix_window(root):
    """Liste des notes d'une speciale ; ● Enregistrer = ta voix pour la note entiere (voices/<voix>/<Mots-De-La-Note>.wav).
    Pacenote Pal la joue telle quelle (meme avec une pause dans la note). Prise en compte au prochain Start."""
    import tkinter as tk
    from tkinter import ttk
    import glob
    import io
    import wave
    w = tk.Toplevel(root)
    w.title("Ma voix : enregistrer une note")
    w.geometry("560x520")
    try:
        w.attributes("-topmost", True)
    except Exception:
        pass
    f = ttk.Frame(w, padding=10)
    f.pack(fill="both", expand=True)
    vd, vname = D.voice_dir()
    ttk.Label(f, text="Voix : %s  (dossier voices\\%s)" % (vname, vname)).pack(anchor="w")
    stages = sorted(os.path.basename(x)[:-4] for x in glob.glob(os.path.join(DIR, "pacenotes", "*.yml")) if not x.endswith("_blank.yml"))
    TOUTES = "★ Toutes les spéciales (sans doublon)"
    stages = [TOUTES] + stages
    top = ttk.Frame(f)
    top.pack(fill="x", pady=(6, 4))
    sv = tk.StringVar(value=D.cfg.get("voixStage") or (stages[0] if stages else ""))
    cb = ttk.Combobox(top, values=stages, textvariable=sv, state="readonly", width=44)
    cb.pack(side="left")
    manq = tk.BooleanVar(value=True)
    ttk.Checkbutton(top, text="sans ma voix seulement", variable=manq, command=lambda: charge()).pack(side="left", padx=8)
    lb = tk.Listbox(f, height=14, font=("Segoe UI", 11), activestyle="none")
    lb.pack(fill="both", expand=True)
    dire = ttk.Label(f, text="", font=("Segoe UI", 14, "bold"), wraplength=520)
    dire.pack(anchor="w", pady=6)
    bt = ttk.Frame(f)
    bt.pack(fill="x")
    etat = ttk.Label(f, text="Choisis une note, clique ● Enregistrer, dis ta phrase, puis ■ Stop.")
    etat.pack(anchor="w", pady=(6, 0))
    rows = []
    R = {"rec": None, "buf": [], "sr": 44100}

    def cle(n):
        return "-".join(str(t) for t in n.get("notes", []) if not str(t).startswith("Pause"))

    def fichier(k):
        return os.path.join(vd, k + ".wav") if vd and k else ""

    def charge(*_):
        D.save(voixStage=sv.get())
        rows.clear()
        lb.delete(0, "end")
        try:
            import yaml
            fs = stages[1:] if sv.get() == TOUTES else [sv.get()]
            notes = []
            for st in fs:
                notes += yaml.safe_load(open(os.path.join(DIR, "pacenotes", st + ".yml"), encoding="utf-8")) or []
        except Exception as e:
            etat.config(text="Lecture impossible : %s" % e)
            return
        vu = {}                                  # une seule ligne par phrase : un enregistrement sert a toutes ses repetitions
        for n in notes:
            k = cle(n)
            if k:
                vu.setdefault(k, [n, 0])[1] += 1
        tout = len(vu)
        for k, (n, nb) in (sorted(vu.items(), key=lambda kv: (-kv[1][1], kv[0])) if sv.get() == TOUTES else vu.items()):
            mine = os.path.isfile(fichier(k)) and ("-" in k)
            if manq.get() and mine:
                continue
            rows.append((n, k))
            lb.insert("end", "%s%s%s" % ("" if sv.get() == TOUTES else "%6d m   " % int(n.get("distance", 0)),
                                         " ".join(mot(t) for t in k.split("-")), ("   ×%d" % nb if nb > 1 else "") + ("   ✔" if mine else "")))
        etat.config(text="%d phrase(s) à faire · %d différentes sur %d notes (les doublons sont regroupés)" % (len(rows), tout, len(notes)))
    cb.bind("<<ComboboxSelected>>", charge)

    def choisie():
        i = lb.curselection()
        return rows[i[0]] if i else None

    def maj_dire(*_):
        r = choisie()
        dire.config(text=("Dis : « %s »" % " ".join(mot(t) for t in r[1].split("-"))) if r else "")
    lb.bind("<<ListboxSelect>>", maj_dire)

    def start():
        r = choisie()
        if not r or R["rec"]:
            return
        try:
            import sounddevice as sd
            R["buf"] = []
            st = sd.InputStream(samplerate=R["sr"], channels=1, dtype="int16", callback=lambda d, fr, t, s_: R["buf"].append(bytes(d)))
            st.start()
            R["rec"], R["note"] = st, r
            etat.config(text="● Enregistrement… parle puis clique ■ Stop")
        except Exception as e:
            etat.config(text="Micro indisponible : %s" % e)

    def stop():
        st = R["rec"]
        if not st:
            return
        R["rec"] = None
        try:
            st.stop()
            st.close()
        except Exception:
            pass
        import numpy as np
        a = np.frombuffer(b"".join(R["buf"]), np.int16).astype(np.float32)
        if len(a) < R["sr"] * 0.3:
            etat.config(text="Trop court : recommence")
            return
        x = np.abs(a) / 32768.0
        i = np.where(x > max(0.02, float(x.max()) * 0.08))[0]
        if len(i):
            a = a[max(0, i[0] - int(0.05 * R["sr"])):min(len(a), i[-1] + int(0.12 * R["sr"]))]
        pk = float(np.abs(a).max()) or 1.0
        a = (a / pk * 32767 * 0.89).astype(np.int16)
        k = R["note"][1]
        try:
            with wave.open(fichier(k), "wb") as o:
                o.setnchannels(1)
                o.setsampwidth(2)
                o.setframerate(R["sr"])
                o.writeframes(a.tobytes())
            etat.config(text="✔ Enregistré : %s.wav (%.1f s) — servira au prochain Start" % (k, len(a) / R["sr"]))
            log("ma voix :", k)
        except Exception as e:
            etat.config(text="Écriture impossible : %s" % e)
        sel = lb.curselection()
        charge()
        if sel and not manq.get():
            lb.selection_set(sel[0])

    def ecoute():
        r = choisie()
        fn = fichier(r[1]) if r else ""
        if not fn or not os.path.isfile(fn):
            etat.config(text="Pas encore de ta voix pour cette note")
            return
        try:
            import util
            data = open(fn, "rb").read()
            if D.cfg.get("radio"):
                data = radio_wav(data)
            s2 = util.open_stream(data)
            util.play_audio(s2, data)
            with wave.open(io.BytesIO(data)) as q:
                dd = q.getnframes() / float(q.getframerate())
            threading.Timer(dd + 0.4, s2.close).start()
        except Exception as e:
            etat.config(text="Lecture : %s" % e)

    def efface():
        r = choisie()
        fn = fichier(r[1]) if r else ""
        if fn and os.path.isfile(fn) and "-" in r[1]:
            os.remove(fn)
            etat.config(text="Effacé : " + r[1])
            charge()
    ttk.Button(bt, text="● Enregistrer", command=start).pack(side="left")
    ttk.Button(bt, text="■ Stop", command=stop).pack(side="left", padx=6)
    ttk.Button(bt, text="▶ Écouter", command=ecoute).pack(side="left")
    ttk.Button(bt, text="🗑 Effacer ma prise", command=efface).pack(side="left", padx=6)
    ttk.Button(bt, text="↻", width=3, command=charge).pack(side="right")
    if vname in (None, "French", "Copilote Tom", "Tom"):
        etat.config(text="⚠ Choisis ta voix RSIM dans Pacenote Pal (ici : %s) pour enregistrer la tienne" % vname)
    charge()


def _phrases_enregistrees(acrally):
    """Ta phrase enregistree en entier (« And-Left3-Long-Tighten2-Late.wav ») passe avant le mot par mot,
    meme si la note contient une pause (Pacenote Pal coupait la note a la pause et ne la trouvait jamais)."""
    cls = acrally.ACRally
    orig = cls.combine_tokens

    def combine_tokens(self, notes, token_sounds):
        try:
            toks = [str(t) for t in notes if not str(t).startswith("Pause")]
            key = "-".join(toks)
            if len(toks) > 1 and key in token_sounds:
                return [key]
        except Exception:
            pass
        return orig(self, notes, token_sounds)
    cls.combine_tokens = combine_tokens


def _ma_voix(mot):
    """Un mot seul n'est pris que si c'est TON enregistrement (plus recent que la voix de base copiee a cote), pas la voix du jeu."""
    try:
        vd, _ = D.voice_dir()
        f, base = os.path.join(vd, mot + ".wav"), os.path.join(vd, "And.wav")
        return os.path.isfile(f) and (not os.path.isfile(base) or os.path.getmtime(f) > os.path.getmtime(base) + 60)
    except Exception:
        return False


def _une_par_une(acrally):
    """Remplace la lecture des notes de Pacenote Pal (meme fonctionnement, autre regle de declenchement) :
    chaque note est dite seule, quand le virage est a « call distance » secondes (au moins le temps de la dire + 1 s),
    jamais plusieurs d'avance, et une note deja depassee n'est plus dite (pas de rafale de rattrapage)."""
    cls = acrally.ACRally
    orig = cls.speak_thread

    def speak_thread(self):
        if not D.cfg.get("une", True):
            return orig(self)
        util = acrally.util
        token_sounds = self.build_token_sounds()
        self.load_notes_list()
        self.add_note_durations(self.notes_list, token_sounds)
        self._rs_all = list(self.notes_list)
        self.restarted = False
        while not self.exit_all and not self.started:
            time.sleep(0.1)
        util.play_beep()
        stream = util.open_stream(next(iter(token_sounds.values()))[0])
        try:
            while self.notes_list and not self.exit_all and not self.restarted:
                n = self.notes_list[0]
                v = max(0.0, float(self.speed_kmh or 0)) / 3.6
                ahead = float(n["distance"]) - float(self.distance or 0)
                if ahead < -15:                                    # virage deja passe : on ne le dit plus
                    self.notes_list.pop(0)
                    continue
                avance = max(float(self.call_earliness or 3.0), min(float(n.get("duration") or 0), 3.0) + 0.5)
                if ahead <= avance * max(v, 4.0):
                    self.notes_list.pop(0)
                    toks = [str(x) for x in n["notes"] if not str(x).startswith("Pause")]
                    lien = bool(toks) and toks[0] in ("And", "Into")
                    if lien and D.cfg.get("sansEt", True) and not getattr(self, "_rs_chain", False):   # note seule : « et droite 3 » -> « droite 3 »
                        alt = toks[1:]
                        if alt and ("-".join(alt) in token_sounds if len(alt) > 1 else _ma_voix(alt[0])):
                            toks = alt
                            n = dict(n, notes=alt)
                    self._rs_chain = False
                    ph = None if (not toks or "-".join(toks) in token_sounds) else phrase_wav(getattr(self, "voice", ""), toks)
                    if ph:                                         # la note d'une traite, naturelle (comme l'ingenieur)
                        key = "§" + "-".join(toks)
                        token_sounds[key] = [ph]
                        self.play_tokens(stream, [key], token_sounds)
                    else:
                        self.play_tokens(stream, self.combine_tokens(n["notes"], token_sounds), token_sounds)
                    if D.cfg.get("chaine", True) and self.notes_list:    # « … et droite 3 » : la note liee suit tout de suite
                        nx = self.notes_list[0]
                        t0 = [str(x) for x in nx.get("notes", []) if not str(x).startswith("Pause")]
                        v2 = max(4.0, float(self.speed_kmh or 0) / 3.6)
                        if t0 and t0[0] in ("And", "Into") and float(nx["distance"]) - float(self.distance or 0) <= v2 * 7.0:
                            self._rs_chain = True
                            nx["distance"] = min(float(nx["distance"]), float(self.distance or 0))   # declenchee au tour suivant
                else:
                    time.sleep(0.05)
        finally:
            try:
                stream.close()
            except Exception:
                pass
        while not self.exit_all:
            if self.restarted:
                self.speak_thread()
            time.sleep(0.5)
    cls.speak_thread = speak_thread



# ------------------------------------------------------------------ Assetto Corsa (1) : notes de Rally Copilot dites ici, avec ta voix
# Rally Copilot (appli CSP d'AC) calcule / charge les notes de la spéciale, les affiche et décide quand les annoncer.
# On lui ajoute une voix « Pacenote Pal » (voix scriptée Lua) : au lieu de parler, elle écrit chaque note dans out.txt ;
# Pacenote Pal la lit ici, la traduit dans le vocabulaire de tes phrases (Left4, And, Into, Dist100…) et la dit.
RC_VOICE = "PacenotePal"
RC_STRAIGHT = [20, 30, 40, 50, 70, 100, 200, 300, 400, 500]
RC_HINT = {1: "Cut", 2: "DontCut", 3: "Long", 4: "VeryLong", 5: "Tightens", 6: "Opens", 7: "Caution", 8: "KeepLeft", 9: "KeepRight"}
RC_DROP = ["Late", "Short", "VeryLong", "Long", "Opens", "KeepLeft", "KeepRight", "DontCut", "Cut", "Caution", "Tightens", "OverCrest", "OverJump", "OverBigJump"]
RC_LUA = r"""-- Pacenote Pal (RSIM) : chaque note de Rally Copilot est ecrite dans out.txt, Pacenote Pal la dit avec ta voix.
-- Installe par Pacenote Pal (bouton Assetto Corsa). Ne pas modifier : il est reecrit a chaque activation.
local out = __dirname .. '\\voices\\PacenotePal\\out.txt'
local sid = tostring(os.time())
local seq, lines = 0, {}
local function push(s)
  seq = seq + 1
  lines[#lines + 1] = sid .. ';' .. seq .. ';' .. s
  if #lines > 40 then table.remove(lines, 1) end
  pcall(io.save, out, table.concat(lines, '\n'))
end
local V = {}
function V.enqueue(type, modifier, hints, tags)
  local h = {}
  for i, v in ipairs(hints or {}) do h[i] = tostring(v) end
  push(string.format('%d;%d;%s', tonumber(type) or 0, tonumber(modifier) or 0, table.concat(h, ',')))
  return true
end
function V.supports(type, modifier) return true end
function V.update(dt, volume) end
function V.dispose() end
push('0;0;')
return V
"""
RC_MANIFEST = "[ABOUT]\nNAME = 'Pacenote Pal (ta voix)'\nAUTHOR = RSIM\nVERSION = 1.0\nDESCRIPTION = 'Les notes sont dites par Pacenote Pal (RSIM) avec ta voix enregistrée.'\n"


def _steam_ac():
    """Dossier d'Assetto Corsa (Steam, toutes les bibliothèques)."""
    cands = []
    try:
        import winreg
        for root, key in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam")):
            try:
                with winreg.OpenKey(root, key) as k:
                    for n in ("SteamPath", "InstallPath"):
                        try:
                            cands.append(winreg.QueryValueEx(k, n)[0])
                        except OSError:
                            pass
            except OSError:
                pass
    except Exception:
        pass
    cands += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    libs = []
    for c in cands:
        libs.append(c)
        try:
            txt = open(os.path.join(c, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="ignore").read()
            libs += [x.replace("\\\\", "\\") for x in re.findall(r'"path"\s+"([^"]+)"', txt)]
        except OSError:
            pass
    for l in libs:
        d = os.path.join(l, "steamapps", "common", "assettocorsa")
        if os.path.isfile(os.path.join(d, "acs.exe")) or os.path.isdir(os.path.join(d, "apps", "lua")):
            return d
    return None


def _docs():
    try:
        import ctypes
        b = ctypes.create_unicode_buffer(260)
        ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, b)
        if b.value:
            return b.value
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


def _ac_running():
    try:
        import subprocess
        o = subprocess.run(["tasklist", "/FI", "IMAGENAME eq acs.exe", "/NH"], capture_output=True, text=True, timeout=5,
                           creationflags=0x08000000).stdout
        return "acs.exe" in o.lower()
    except Exception:
        return False


class ACBridge:
    def __init__(self):
        self.msg = ""
        self.sid, self.last, self.mt = None, 0, 0
        self.pend, self.pend_t = [], 0.0
        self.pre = None, 0.0                     # « dans » / « et » en attente du virage suivant (ligne droite de 20 / 30 m)
        self.busy_until = 0.0
        self.q = []
        self.lock = threading.Lock()
        self.ac = None

    # ---------- installation dans Rally Copilot
    def rc_dir(self):
        if not self.ac:
            self.ac = _steam_ac()
        d = os.path.join(self.ac, "apps", "lua", "RallyCopilot") if self.ac else None
        return d if d and os.path.isdir(d) else None

    def out_file(self):
        d = self.rc_dir()
        return os.path.join(d, "voices", RC_VOICE, "out.txt") if d else None

    def rc_ini(self):
        return os.path.join(_docs(), "Assetto Corsa", "cfg", "extension", "state", "lua", "app", "RallyCopilot.ini")

    def _set_rc_voice(self, want):
        """Voix choisie dans Rally Copilot (réglage stocké dans RallyCopilot.ini, clé chiffrée de « voice »)."""
        f = self.rc_ini()
        try:
            txt = open(f, encoding="utf-8").read() if os.path.isfile(f) else "[STRING]\n"
        except OSError:
            return None
        voices = set(os.listdir(os.path.join(self.rc_dir(), "voices"))) if self.rc_dir() else set()
        prev = None
        key = None
        if "[STRING]" in txt:
            for k_, v_ in re.findall(r"^(\d+)=(.*?)\s*$", txt.split("[STRING]", 1)[1].split("\n[", 1)[0], re.M):
                if v_ in voices:
                    key, prev = k_, v_
        key = key or "3655142996562589283"
        if prev == want:
            return prev
        if "[STRING]" not in txt:
            txt = txt.rstrip() + "\n\n[STRING]\n"
        head, rest = txt.split("[STRING]", 1)
        sec, sep, tail = rest.partition("\n[")
        if re.search(r"^%s=.*$" % key, sec, re.M):
            sec = re.sub(r"^%s=.*$" % key, "%s=%s" % (key, want), sec, flags=re.M)
        else:
            sec = sec.rstrip("\n") + "\n%s=%s\n" % (key, want)
        try:
            open(f, "w", encoding="utf-8").write(head + "[STRING]" + sec + (sep + tail if sep else ""))
        except OSError as e:
            log("RallyCopilot.ini :", e)
        return prev

    def install(self):
        d = self.rc_dir()
        if not d:
            self.msg = "Rally Copilot introuvable (Assetto Corsa + CSP)"
            return False
        vd = os.path.join(d, "voices", RC_VOICE)
        try:
            os.makedirs(vd, exist_ok=True)
            for fn, data in ((RC_VOICE + ".lua", RC_LUA), (RC_VOICE + ".txt", "mode: lua\n"), ("manifest.ini", RC_MANIFEST)):
                p = os.path.join(vd, fn)
                if not os.path.isfile(p) or open(p, encoding="utf-8").read() != data:
                    open(p, "w", encoding="utf-8").write(data)
        except OSError as e:
            self.msg = "Impossible d'écrire dans Rally Copilot : %s" % e
            log("rc install :", traceback.format_exc())
            return False
        if _ac_running():
            self.msg = "AC lancé : dans Rally Copilot ⚙, choisis la voix « Pacenote Pal (ta voix) »"
        else:
            prev = self._set_rc_voice(RC_VOICE)
            if prev and prev != RC_VOICE:
                D.save(acPrevVoice=prev)
            self.msg = "Prêt : lance une spéciale dans Assetto Corsa (Rally Copilot affiche, Pacenote Pal parle)"
        return True

    def uninstall(self):
        if not _ac_running() and self.rc_dir():
            self._set_rc_voice(D.cfg.get("acPrevVoice") or "EngN")
        self.msg = ""

    # ---------- reception
    def poll(self):
        f = self.out_file()
        if not f or not os.path.isfile(f):
            return
        try:
            mt = os.path.getmtime(f)
            if mt == self.mt:
                return
            self.mt = mt
            lines = open(f, encoding="utf-8", errors="ignore").read().splitlines()
        except OSError:
            return
        for ln in lines:
            p = ln.split(";")
            if len(p) < 5:
                continue
            sid, seq = p[0], int(p[1] or 0)
            if sid != self.sid:                         # nouvelle session de Rally Copilot (AC relancé)
                first = self.sid is None
                self.sid, self.last = sid, 0
                if first and time.time() - mt > 3:       # vieux fichier au lancement de Pacenote Pal : on ne relit pas
                    self.last = max(int(x.split(";")[1]) for x in lines if x.count(";") >= 4 and x.split(";")[0] == sid)
                    continue
            if seq <= self.last:
                continue
            self.last = seq
            try:
                typ, mod = int(p[2]), int(p[3])
                hints = [int(x) for x in p[4].split(",") if x.strip()]
            except ValueError:
                continue
            if typ:
                self.pend.append((typ, mod, hints))
                self.pend_t = time.time()

    def phrases(self, items, busy):
        """éléments de Rally Copilot -> phrases dans le vocabulaire de tes notes"""
        out, cur = [], None
        pre, pre_t = self.pre
        if time.time() - pre_t > 6:
            pre = None
        for typ, mod, hints in items:
            if typ in (1, 2):                                       # virage gauche / droite : 1 = épingle, 2..6
                side = "Left" if typ == 1 else "Right"
                t = side + ("HP" if mod <= 1 else str(min(6, mod)))
                lien = pre or ("And" if (busy or out) else None)
                cur = ([lien] if lien else []) + [t] + [RC_HINT[h] for h in hints if h in RC_HINT]
                out.append(cur)
                pre = None
            elif typ == 5:                                          # ligne droite jusqu'au suivant
                d = RC_STRAIGHT[mod - 1] if 1 <= mod <= len(RC_STRAIGHT) else 0
                if d and d <= 20:
                    pre = "Into"
                elif d and d <= 30:
                    pre = "And"
                elif d:
                    cur = ["Dist%d" % min(d, 300)] if d <= 300 else ["LongStraight"]
                    out.append(cur)
            elif typ == 6:                                          # 1 gros saut, 2 saut, 3 sur crête
                w = {1: "OverBigJump", 2: "OverJump", 3: "OverCrest"}.get(mod, "OverCrest")
                if cur is not None:
                    cur.append(w)
                else:
                    cur = [{1: "JumpBig", 2: "Jump", 3: "Crest"}.get(mod, "Crest")]
                    out.append(cur)
            elif typ in (3, 4):
                cur = ["KeepLeft" if typ == 3 else "KeepRight"]
                out.append(cur)
            elif typ == 7:
                cur = ["Narrows"]
                out.append(cur)
            elif typ == 8:
                cur = ["OverBridge"]
                out.append(cur)
            elif typ == 9:
                cur = ["OnGravel" if mod in (2, 3) else "OnAsphalt"]
                out.append(cur)
            elif typ == 100:                                        # départ / arrivée (dits par Rally Copilot au bon moment)
                k = {1: "Finish", 3: "Countdown3", 4: "Countdown2", 5: "Countdown1", 6: "CountdownGo"}.get(mod)
                if k:
                    out.append([k])
                    cur = None
        self.pre = (pre, time.time())
        return out

    def sounds(self, vd, toks):
        """phrase -> sons (ta phrase entière d'abord, puis sans les petits mots, puis par morceaux)"""
        if not toks:
            return []
        f = D._vfile(vd, "-".join(toks))
        if f:
            return [open(f, "rb").read()]
        ph = phrase_wav(os.path.basename(vd or ""), toks)
        if ph:
            return [ph]
        for n in range(1, len(RC_DROP) + 1):
            v = [t for t in toks if t not in RC_DROP[:n]]
            if v and v != toks:
                f = D._vfile(vd, "-".join(v))
                if f:
                    return [open(f, "rb").read()]
        return [open(f, "rb").read() for f in D._note_files(vd, toks)]

    def speak(self, phrases):
        vd, _ = D.voice_dir()
        clips = []
        for ph in phrases:
            try:
                clips += self.sounds(vd, ph)
            except Exception:
                log("ac phrase :", ph, traceback.format_exc())
        if not clips:
            return
        log("AC :", " | ".join("-".join(p) for p in phrases))
        import io
        import wave
        import util                                  # module audio de Pacenote Pal
        first = True
        for data in clips:
            try:
                if D.cfg.get("radio"):
                    data = radio_wav(data, clicks=first)
                first = False
                with wave.open(io.BytesIO(data)) as w:
                    dur = w.getnframes() / float(w.getframerate())
                self.busy_until = time.time() + dur
                st = util.open_stream(data)
                util.play_audio(st, data)
                time.sleep(dur + 0.04)
                threading.Timer(0.4, st.close).start()
            except Exception:
                log("ac son :", traceback.format_exc())

    def loop(self):
        while True:
            try:
                if not D.cfg.get("ac"):
                    time.sleep(0.5)
                    continue
                self.poll()
                if self.pend and time.time() - self.pend_t > 0.12:     # éléments d'une même annonce : on attend la fin
                    items, self.pend = self.pend, []
                    busy = time.time() < self.busy_until + 0.4
                    phr = self.phrases(items, busy)
                    if phr:
                        with self.lock:
                            self.q.append(phr)
                time.sleep(0.03)
            except Exception:
                log("ac :", traceback.format_exc())
                time.sleep(1)

    def speaker(self):
        while True:
            phr = None
            with self.lock:
                if self.q:
                    phr = self.q.pop(0)
            if phr:
                self.speak(phr)
            else:
                time.sleep(0.03)


ACB = ACBridge()

def install():
    """Appelé au lancement de PacenotePal.exe (version RSIM), avant la fenêtre."""
    global D
    D = Depart()
    try:                                                  # on garde la main sur ACRally (temps, vitesse, distance)
        import acrally
        orig_init = acrally.ACRally.__init__

        def init(self, *a, **k):
            orig_init(self, *a, **k)
            D.inst = self
            D.pull, D.armed, D.base = None, False, None
        acrally.ACRally.__init__ = init
        _distance_spe(acrally.ACRally)
        _une_par_une(acrally)
        _radio_notes(acrally)
        _phrases_enregistrees(acrally)
    except Exception:
        log("acrally :", traceback.format_exc())
    try:                                                  # bouton « Départ » dans la fenêtre principale
        import tkinter as tk
        from tkinter import ttk
        orig_loop = tk.Tk.mainloop

        def mainloop(self, *a, **k):
            global _BTN
            if not _BTN:                                  # seulement la fenêtre principale (pas l'éditeur)
                _BTN = True
                try:
                    self.update_idletasks()
                    g = [int(x) for x in self.geometry().split("+")[0].split("x")]
                    if g[0] < 300 or g[1] < 150:
                        g = [440, 230]
                    self.geometry("%dx%d" % (g[0], g[1] + 160))
                    ttk.Button(self, text="🏁 Départ au frein à main", command=lambda: D.window(self)).pack(pady=(2, 2))
                    ttk.Button(self, text="🎙 Ma voix : enregistrer une note", command=lambda: voix_window(self)).pack(pady=(0, 2))
                    rb = ttk.Button(self, text="")

                    def maj_radio(bascule=False):
                        if bascule:
                            D.save(radio=not D.cfg.get("radio"))
                        rb.config(text="📻 Voix radio copilote : " + ("ACTIVÉE" if D.cfg.get("radio") else "désactivée"))
                    rb.config(command=lambda: maj_radio(True))
                    maj_radio()
                    rb.pack(pady=(0, 2))
                    ab = ttk.Button(self, text="")
                    al = ttk.Label(self, text="", wraplength=max(300, g[0] - 20), justify="center")

                    def maj_ac(bascule=False):
                        if bascule:
                            on = not D.cfg.get("ac")
                            D.save(ac=on)
                            if on:
                                ACB.install()
                            else:
                                ACB.uninstall()
                        ab.config(text="🏎 Assetto Corsa (Rally Copilot) : " + ("ACTIVÉ" if D.cfg.get("ac") else "désactivé"))
                        al.config(text=ACB.msg if D.cfg.get("ac") else "")
                    ab.config(command=lambda: maj_ac(True))
                    if D.cfg.get("ac"):
                        ACB.install()
                    maj_ac()
                    ab.pack(pady=(0, 2))
                    al.pack(pady=(0, 4))
                except Exception:
                    log("bouton :", traceback.format_exc())
            return orig_loop(self, *a, **k)
        tk.Tk.mainloop = mainloop
    except Exception:
        log("tk :", traceback.format_exc())
    threading.Thread(target=D.loop, daemon=True).start()
    threading.Thread(target=ACB.loop, daemon=True).start()          # Assetto Corsa : notes de Rally Copilot
    threading.Thread(target=ACB.speaker, daemon=True).start()
