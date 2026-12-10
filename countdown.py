"""RSIM Dash - depart AC Rally : « 5, 4, 3, 2, 1, partez » quand tu tires le frein a main (comme le jeu).
Pacenote Pal ne sait pas quand tu tires le frein a main : c'est RSIM Dash qui dit le depart, cale sur le vrai
depart du jeu (le chrono de la speciale) et re-appris a chaque speciale.
Voix : ta voix (enregistree dans « Ma voix pour Pacenote Pal ») sinon la voix du pack (EventCountdown / EventCountdownGo).
Si Pacenote Pal (version RSIM, module rsim_depart.py) tourne et dit le depart, RSIM Dash se tait (pas de double voix).
Fichier : countdown.json"""
import json
import os
import queue
import threading
import time

CD_IDS = ["cd5", "cd4", "cd3", "cd2", "cd1", "cd0"]
CD_TXT = ["Cinq", "Quatre", "Trois", "Deux", "Un", "Partez !"]
DEF = {"on": True, "lead": 5.5, "hb": None, "mine": True}


class Countdown:
    def __init__(self, base, clip_of, voice_dir):
        self.base, self.clip_of, self.voice_dir = base, clip_of, voice_dir   # clip_of(id) -> ta voix ; voice_dir() -> dossier French du pack
        self.file = os.path.join(base, "countdown.json")
        try:
            self.cfg = dict(DEF, **json.load(open(self.file, encoding="utf-8")))
        except Exception:
            self.cfg = dict(DEF)
        self.hb_val, self.learn, self.msg = 0.0, None, ""
        self.pull, self.armed = None, False
        self.q = queue.Queue(maxsize=8)
        self.pnp_says = lambda: False                  # Pacenote Pal (version RSIM) dit le depart lui-meme -> RSIM Dash se tait
        threading.Thread(target=self._hb_loop, daemon=True).start()
        threading.Thread(target=self._player, daemon=True).start()

    def save(self, b=None):
        for k, v in (b or {}).items():
            if k in DEF:
                self.cfg[k] = v
        try:
            json.dump(self.cfg, open(self.file, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except OSError:
            pass
        return self.out()

    def out(self):
        try:
            pnp = bool(self.pnp_says())
        except Exception:
            pnp = False
        return {"cfg": self.cfg, "hbVal": round(self.hb_val, 2), "msg": self.msg, "learning": self.learn is not None, "pnp": pnp, "proc": bool(self.clip_of("cdf")),
                "cd": [{"id": k, "text": t, "rec": bool(self.clip_of(k))} for k, t in zip(CD_IDS, CD_TXT)]}

    # ---------- frein a main (volant / frein a main USB), lu directement
    def _hb_loop(self):
        try:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            os.environ["SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS"] = "1"
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
            import pygame
            pygame.display.init()
            pygame.joystick.init()
        except Exception as e:
            self.msg = "manettes illisibles (%s)" % e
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
                try:
                    pygame.event.pump()
                except Exception:
                    pass
                L = self.learn
                if L is not None:                          # apprentissage : ce qui bouge le plus pendant que tu tires
                    if "base" not in L:
                        L["base"] = {i: state(j) for i, j in enumerate(joys)}
                        L["best"] = None
                    for i, j in enumerate(joys):
                        b0 = L["base"].get(i)
                        if not b0:
                            continue
                        ax, bt = state(j)
                        for n, v in enumerate(ax):
                            dl = abs(v - b0[0][n]) if n < len(b0[0]) else 0
                            if dl > 0.5 and (not L["best"] or dl > L["best"][3]):
                                L["best"] = (j.get_name(), "axis", n, dl, b0[0][n], v)
                        for n, v in enumerate(bt):
                            if v and n < len(b0[1]) and not b0[1][n] and not L["best"]:
                                L["best"] = (j.get_name(), "button", n, 1.0, 0, 1)
                    if time.time() > L["until"]:
                        bst, self.learn = L["best"], None
                        if bst:
                            name, kind, n, _, rest, pull = bst
                            self.save({"hb": {"dev": name, "kind": kind, "n": n, "rest": round(rest, 3), "pull": round(pull, 3)}})
                            self.msg = "Frein à main appris : %s (%s %d)" % (name, "axe" if kind == "axis" else "bouton", n + 1)
                        else:
                            self.msg = "Rien détecté : recommence en tirant bien le frein à main"
                hb, v = self.cfg.get("hb"), 0.0
                if hb:
                    j = next((x for x in joys if x.get_name() == hb["dev"]), None)
                    if j:
                        if hb["kind"] == "button":
                            v = 1.0 if hb["n"] < j.get_numbuttons() and j.get_button(hb["n"]) else 0.0
                        elif hb["n"] < j.get_numaxes():
                            v = max(0.0, min(1.0, (j.get_axis(hb["n"]) - hb["rest"]) / ((hb["pull"] - hb["rest"]) or 1)))
                self.hb_val = v
            except Exception as e:
                self.msg = "manette : %s" % e
            time.sleep(0.02)

    def start_learn(self):
        self.msg = "Tire le frein à main maintenant…"
        self.learn = {"until": time.time() + 6}

    # ---------- au depart d'une speciale AC Rally
    def feed(self, d, now):
        if "rally" not in (d.get("game") or "").lower():
            return
        cur, dist, spd = d.get("cur") or 0, d.get("distTrav") or 0, d.get("speed") or 0
        if spd < 1 and dist < 5 and cur <= 0 and not self.pull:
            self.armed = True
        if self.armed and not self.pull and self.hb_val > 0.97:          # AC Rally : frein a main tire a fond
            self.pull, self.armed = now, False
            if self.cfg.get("on", True) and not self._pnp():
                self.play(now)
        if self.pull and cur > 0:                          # le chrono du jeu demarre = « partez » : on apprend le vrai delai
            meas = (now - cur) - self.pull
            if 2.0 < meas < 15.0:
                self.save({"lead": round(0.5 * float(self.cfg.get("lead", 5.5)) + 0.5 * meas, 2)})
            self.pull = None
        if self.pull and now - self.pull > 20:
            self.pull = None

    def _pnp(self):
        try:
            return bool(self.pnp_says())
        except Exception:
            return False

    def play(self, t0):
        L = float(self.cfg.get("lead", 5.5))
        mine = [self.clip_of(k) for k in CD_IDS] if self.cfg.get("mine", True) else [None] * 6
        proc = self.clip_of("cdf") if self.cfg.get("mine", True) else None
        if proc:                                           # ta phrase de depart en une prise : « partez » enregistre a 5,2 s
            plan = [(max(t0, t0 + L - 5.2), proc)]
        elif all(mine):
            plan = [(t0 + L - (5 - i), mine[i]) for i in range(6)]
        else:
            fd = self.voice_dir() or ""
            a, b = os.path.join(fd, "EventCountdown.wav"), os.path.join(fd, "EventCountdownGo.wav")
            plan = ([(t0 + L - 5, a)] if os.path.isfile(a) else []) + ([(t0 + L, b)] if os.path.isfile(b) else [])

        def run():
            for t, f in plan:
                time.sleep(max(0.0, t - time.time()))
                try:
                    self.q.put_nowait(f)
                except queue.Full:
                    pass
        threading.Thread(target=run, daemon=True).start()

    def _player(self):
        while True:
            f = self.q.get()
            try:
                import winsound
                winsound.PlaySound(f, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
            except Exception:
                time.sleep(0.3)
