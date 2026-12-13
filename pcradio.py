"""RSIM - radio du dash Auto, jouee par le PC (le son sort des haut-parleurs / du casque du PC, pas du telephone).
Une seule station (par defaut Nostalgie), trouvee dans l'annuaire libre radio-browser.info.
ffmpeg decode le flux en PCM, pygame.mixer le joue par petits morceaux. Le telephone ne fait que commander."""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

WIN = sys.platform == "win32"
NOWIN = 0x08000000 if WIN else 0
RB = ["https://de1.api.radio-browser.info", "https://fi1.api.radio-browser.info", "https://nl1.api.radio-browser.info"]
SR, CH = 44100, 2
CHUNK = SR * CH * 2 // 4                 # 0,25 s de son


class PcRadio:
    def __init__(self, base, ffmpeg_fn):
        self.base, self.ffmpeg_fn = base, ffmpeg_fn
        self.path = os.path.join(base, "pcradio.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.cfg = json.load(f)
        except (OSError, ValueError):
            self.cfg = {}
        self.cfg.setdefault("name", "Nostalgie")
        self.cfg.setdefault("vol", 0.7)
        self.on, self.err, self.proc, self.gen = False, "", None, 0
        self.lock = threading.Lock()

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False)
        except OSError:
            pass

    def out(self):
        st = self.cfg.get("station") or {}
        return {"on": self.on, "vol": self.cfg["vol"], "name": st.get("name") or self.cfg["name"], "logo": st.get("logo", ""),
                "query": self.cfg["name"], "err": self.err}

    # ------------------------------------------------------------ station
    def find(self, force=False):
        st = self.cfg.get("station")
        if st and st.get("url") and not force and st.get("q") == self.cfg["name"]:
            return st
        q = self.cfg["name"]
        for h in RB:
            for extra in ("&countrycode=FR", ""):
                try:
                    url = h + "/json/stations/search?name=" + urllib.parse.quote(q) + extra + "&order=votes&reverse=true&limit=10&hidebroken=true"
                    req = urllib.request.Request(url, headers={"User-Agent": "RSIM-Dash/1.0"})
                    with urllib.request.urlopen(req, timeout=8) as r:
                        lst = json.loads(r.read().decode("utf-8"))
                except Exception:
                    continue
                lst = [s for s in lst if s.get("url_resolved")]
                best = next((s for s in lst if (s.get("name") or "").strip().lower() == q.lower()), None) or (lst[0] if lst else None)
                if best:
                    st = {"name": (best.get("name") or q).strip(), "url": best["url_resolved"], "logo": best.get("favicon") or "", "q": q}
                    self.cfg["station"] = st
                    self.save()
                    return st
        return None

    # ------------------------------------------------------------ lecture
    def play(self):
        with self.lock:
            if self.on:
                return self.out()
            self.on, self.err = True, ""
            self.gen += 1
            g = self.gen
        threading.Thread(target=self._run, args=(g,), daemon=True).start()
        return self.out()

    def stop(self):
        with self.lock:
            self.on, self.err = False, ""
            self.gen += 1
            p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.kill()
            except Exception:
                pass
        try:
            import pygame
            if pygame.mixer.get_init():
                pygame.mixer.Channel(7).stop()
        except Exception:
            pass
        return self.out()

    def set(self, data):
        if "vol" in data:
            self.cfg["vol"] = max(0.0, min(1.0, float(data["vol"])))
            try:
                import pygame
                if pygame.mixer.get_init():
                    pygame.mixer.Channel(7).set_volume(self.cfg["vol"])
            except Exception:
                pass
        st = data.get("station")
        if isinstance(st, dict) and str(st.get("url", "")).startswith("http"):     # station choisie dans la liste du telephone
            self.cfg["station"] = {"name": str(st.get("name") or "Radio")[:80], "url": st["url"], "logo": str(st.get("logo") or ""), "q": str(st.get("name") or "")[:60]}
            self.cfg["name"] = self.cfg["station"]["q"]
            self.stop()
            self.play()
        elif data.get("name") and data["name"].strip() != self.cfg["name"]:
            self.cfg["name"] = data["name"].strip()[:60]
            was = self.on
            self.stop()
            if was:
                self.play()
        self.save()
        return self.out()

    def _run(self, g):
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, CH, 4096)
            fr, sz, nch = pygame.mixer.get_init()          # le mixer peut deja tourner (autre module) : on suit SON format, sinon voix robot / ralentie
            fmt, bps = {-16: ("s16le", 2), 16: ("u16le", 2), -8: ("s8", 1), 8: ("u8", 1), 32: ("f32le", 4), -32: ("f32le", 4)}.get(sz, ("s16le", 2))
            pygame.mixer.set_num_channels(max(8, pygame.mixer.get_num_channels()))
            ch = pygame.mixer.Channel(7)
            ch.set_volume(self.cfg["vol"])
        except Exception as e:
            self.err, self.on = "son du PC indisponible (%s)" % e, False
            return
        ff = self.ffmpeg_fn()
        if not ff:
            self.err, self.on = "ffmpeg introuvable", False
            return
        tries = 0
        while self.on and self.gen == g:
            st = self.find(force=tries > 0)
            if not st:
                self.err = "station « %s » introuvable (internet ?)" % self.cfg["name"]
                time.sleep(5)
                tries += 1
                continue
            try:
                p = subprocess.Popen([ff, "-loglevel", "error", "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5",
                                      "-i", st["url"], "-vn", "-f", fmt, "-ac", str(nch), "-ar", str(fr), "pipe:1"],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NOWIN)
            except Exception as e:
                self.err, self.on = str(e), False
                return
            with self.lock:
                self.proc = p
            got = False
            while self.on and self.gen == g:
                b = p.stdout.read(fr * nch * bps // 2)     # 0,5 s de son
                if not b:
                    break
                got = True
                self.err = ""
                snd = pygame.mixer.Sound(buffer=b[:len(b) // (nch * bps) * (nch * bps)])
                while ch.get_queue() is not None and self.on and self.gen == g:
                    time.sleep(0.02)
                if not (self.on and self.gen == g):
                    break
                if ch.get_busy():
                    ch.queue(snd)
                else:
                    ch.play(snd)
            try:
                p.kill()
            except Exception:
                pass
            if self.on and self.gen == g:                 # flux coupe : on se reconnecte
                tries = tries + 1 if not got else 0
                self.err = "reconnexion…"
                time.sleep(2 if got else 5)
