"""RSIM - voix de synthese Windows (SAPI, voix francaise installee : Hortense, Julie, Paul...).
Sert de secours a l'ingenieur quand une phrase n'a pas (encore) ta voix enregistree.
Un seul processus PowerShell garde ouvert (System.Speech) : pas de delai au demarrage de chaque phrase.
Rien a installer : System.Speech est dans Windows. Hors Windows : texte affiche dans la console."""
import array
import glob
import json
import math
import os
import queue
import random
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import wave
import zipfile

PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$fr = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'fr*' -and $_.VoiceInfo.Gender -eq 'Male' } | Select-Object -First 1
if (-not $fr) { $fr = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'fr*' } | Select-Object -First 1 }
if ($fr) { $s.SelectVoice($fr.VoiceInfo.Name) }
[Console]::Out.WriteLine('VOICES:' + (($s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name + '|' + $_.VoiceInfo.Gender }) -join ';'))
[Console]::Out.Flush()
while ($true) {
  $l = [Console]::In.ReadLine()
  if ($l -eq $null) { break }
  if ($l.StartsWith('VOICE:')) { try { $s.SelectVoice($l.Substring(6)) } catch {} ; continue }
  if ($l.StartsWith('RATE:')) { $s.Rate = [int]$l.Substring(5); continue }
  if ($l.StartsWith('VOL:')) { $s.Volume = [int]$l.Substring(4); continue }
  if ($l.StartsWith('FILE:')) { $i = $l.IndexOf('|'); $s.SetOutputToWaveFile($l.Substring(5, $i - 5)); $s.Speak($l.Substring($i + 1)); $s.SetOutputToDefaultAudioDevice()
    [Console]::Out.WriteLine('DONE'); [Console]::Out.Flush(); continue }
  $s.Speak($l)
  [Console]::Out.WriteLine('DONE')
  [Console]::Out.Flush()
}
"""

# ---------------------------------------------------------------- voix naturelle hors-ligne (Piper, voix neuronales libres)
PIPER_ZIP = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip"
HF = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
PIPER_VOICES = {                       # id : (nom affiche, chemin, locuteur)
    "tom": ("Tom · homme (naturelle)", "fr/fr_FR/tom/medium/fr_FR-tom-medium", None),
    "gilles": ("Gilles · homme (naturelle)", "fr/fr_FR/gilles/low/fr_FR-gilles-low", None),
}


def _dl(url, dest, prog=None):
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "RSIM"})
    with urllib.request.urlopen(req, timeout=60) as r, open(tmp, "wb") as f:
        tot, n = int(r.headers.get("Content-Length") or 0), 0
        while True:
            b = r.read(256 * 1024)
            if not b:
                break
            f.write(b)
            n += len(b)
            if prog and tot:
                prog(n / tot)
    os.replace(tmp, dest)


# ---------------------------------------------------------------- effet radio (facon radio d'equipe) : filtre 300-3400 Hz, compression, souffle, clic
def _biquad(x, sr, kind, f0, q=0.707):
    w = 2 * math.pi * f0 / sr
    al, c = math.sin(w) / (2 * q), math.cos(w)
    if kind == "hp":
        b0, b1, b2 = (1 + c) / 2, -(1 + c), (1 + c) / 2
    else:
        b0, b1, b2 = (1 - c) / 2, 1 - c, (1 - c) / 2
    a0, a1, a2 = 1 + al, -2 * c, 1 - al
    b0, b1, b2, a1, a2 = b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0
    y, x1, x2, y1, y2 = [0.0] * len(x), 0.0, 0.0, 0.0, 0.0
    for i, v in enumerate(x):
        o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        x2, x1, y2, y1 = x1, v, y1, o
        y[i] = o
    return y


def radio_fx(src, dst):
    with wave.open(src, "rb") as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        return False
    a = array.array("h", raw)
    if ch == 2:
        a = array.array("h", a[0::2])
    x = [v / 32768.0 for v in a]
    x = _biquad(_biquad(x, sr, "hp", 320), sr, "lp", 3200)
    pk = max(1e-4, max(abs(v) for v in x))
    rnd = random.Random(7)
    out = []
    for v in x:                                    # saturation douce + souffle radio
        v = math.tanh(v / pk * 1.8) * 0.75 + (rnd.random() - 0.5) * 0.018
        out.append(v)
    clk = [((rnd.random() - 0.5) * 0.5) * math.exp(-i / (sr * 0.004)) for i in range(int(sr * 0.03))]
    sil = [0.0] * int(sr * 0.05)
    tail = [(rnd.random() - 0.5) * 0.05 * (1 - i / (sr * 0.12)) for i in range(int(sr * 0.12))]
    allv = clk + sil + out + tail + clk[:len(clk) // 2]
    b = array.array("h", (max(-32767, min(32767, int(v * 32767))) for v in allv))
    with wave.open(dst, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b.tobytes())
    return True


def wav_dur(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return None


VOL = [1.0]          # volume de l'ingenieur (0.2 .. 3.0), regle dans le menu Ingenieur


def gain(path, vol=None):
    """Copie du wav avec le volume applique (limiteur doux pour ne pas saturer). Retourne le chemin a jouer."""
    vol = VOL[0] if vol is None else vol
    if not path or abs(vol - 1.0) < 0.03:
        return path
    try:
        import array
        with wave.open(path, "rb") as w:
            p = w.getparams()
            if p.sampwidth != 2:
                return path
            a = array.array("h", w.readframes(p.nframes))
        for i in range(len(a)):
            v = a[i] * vol
            if v > 24000 or v < -24000:                       # au-dela : compression douce jusqu'a 32767
                s_ = 1 if v > 0 else -1
                v = s_ * (24000 + 8767 * math.tanh((abs(v) - 24000) / 8767))
            a[i] = int(v)
        out = os.path.join(tempfile.gettempdir(), "rsim_vol_%s" % os.path.basename(path))
        with wave.open(out, "wb") as w:
            w.setparams(p)
            w.writeframes(a.tobytes())
        return out
    except Exception:
        return path


def play_now(path):
    """Joue tout de suite (coupe ce qui se dit) : annonces du spotter."""
    path = gain(path)
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    print("  (spotter) %s" % path)
    return True


def play_wav(path):
    path = gain(path)
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME)
    else:
        print("  (voix) wav %s" % path)


class TTS:
    def __init__(self, base=None):
        self.p = None
        self.voices = []          # [(nom, langue)]
        self.voice = ""
        self.rate = 1             # -10..10 (SAPI)
        self.err = ""
        self.speaking = False
        self.cur, self.cur_id, self.cur_dur, self.cur_t, self.playing = "", 0, None, 0.0, False   # phrase en train d'etre dite (sous-titres)
        self.q = queue.Queue(maxsize=20)
        self.lock = threading.Lock()
        self.base = base or os.getcwd()
        self.engine = "windows"   # windows | piper
        self.pvoice = "tom"
        self.radio = False
        self.pp = None            # processus piper
        self.pkey = None
        self.inst = {"busy": False, "msg": "", "pct": 0}
        self.tmp = os.path.join(tempfile.gettempdir(), "rsim_tts")
        os.makedirs(self.tmp, exist_ok=True)
        threading.Thread(target=self._worker, daemon=True).start()

    def available(self):
        return sys.platform == "win32"

    def _start(self):
        if self.p and self.p.poll() is None:
            return True
        if sys.platform != "win32":
            return False
        try:
            self.p = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", "-"],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      creationflags=0x08000000 | 0x00004000, text=True, encoding="utf-8", bufsize=1)   # priorite basse : pas de saccade en jeu
            # le script est envoye par stdin puis la boucle lit les phrases sur la meme entree
            self.p.stdin.write(PS.replace("\n", "\r\n") + "\r\n")
            self.p.stdin.flush()
            line = self.p.stdout.readline().strip()
            if line.startswith("VOICES:"):
                self.voices = [tuple((v.split("|") + ["", ""])[:3]) for v in line[7:].split(";") if "|" in v]
            if self.voice:
                self._send("VOICE:" + self.voice)
            self._send("RATE:%d" % self.rate)
            self.err = ""
            return True
        except Exception as e:
            self.err, self.p = "Voix Windows indisponible : %s" % e, None
            return False

    def _send(self, line):
        self.p.stdin.write(line.replace("\r", " ").replace("\n", " ") + "\r\n")
        self.p.stdin.flush()

    def set(self, voice=None, rate=None, engine=None, pvoice=None, radio=None):
        if engine in ("windows", "piper"):
            self.engine = engine
        if pvoice in PIPER_VOICES:
            self.pvoice = pvoice
        if radio is not None:
            self.radio = bool(radio)
        if voice is not None:
            self.voice = voice
        if rate is not None:
            self.rate = max(-10, min(10, int(rate)))
        with self.lock:
            if self.p and self.p.poll() is None:
                if voice:
                    self._send("VOICE:" + voice)
                if rate is not None:
                    self._send("RATE:%d" % self.rate)

    def say(self, text):
        text = " ".join(str(text or "").split())
        if not text:
            return False
        if sys.platform != "win32":
            print("  (voix) %s" % text)
            return True
        try:
            self.q.put_nowait(text)
            return True
        except queue.Full:
            return False

    # ---------- Piper
    def pdir(self):
        return os.path.join(self.base, "tools", "piper")

    def piper_exe(self):
        f = os.path.join(self.pdir(), "piper", "piper.exe")
        return f if os.path.isfile(f) else None

    def pmodel(self, vid):
        return os.path.join(self.pdir(), "voices", os.path.basename(PIPER_VOICES[vid][1]) + ".onnx")

    def piper_ready(self, vid=None):
        vid = vid or self.pvoice
        return bool(self.piper_exe()) and os.path.isfile(self.pmodel(vid)) and os.path.isfile(self.pmodel(vid) + ".json")

    def install(self, vid=None):
        """Telecharge Piper (21 Mo) + la voix choisie (65-80 Mo) dans tools/piper, en arriere-plan."""
        vid = vid if vid in PIPER_VOICES else self.pvoice
        if self.inst["busy"]:
            return
        def run():
            I = self.inst
            I.update(busy=True, msg="Téléchargement…", pct=0)
            try:
                os.makedirs(os.path.join(self.pdir(), "voices"), exist_ok=True)
                if not self.piper_exe():
                    z = os.path.join(self.pdir(), "piper.zip")
                    I["msg"] = "Moteur Piper (21 Mo)…"
                    _dl(PIPER_ZIP, z, lambda p: I.update(pct=int(p * 30)))
                    with zipfile.ZipFile(z) as zf:
                        zf.extractall(self.pdir())
                    os.remove(z)
                m = self.pmodel(vid)
                if not os.path.isfile(m + ".json"):
                    _dl(HF + PIPER_VOICES[vid][1] + ".onnx.json", m + ".json")
                if not os.path.isfile(m):
                    I["msg"] = "Voix %s (≈ 70 Mo)…" % PIPER_VOICES[vid][0].split(" ·")[0]
                    _dl(HF + PIPER_VOICES[vid][1] + ".onnx", m, lambda p: I.update(pct=30 + int(p * 70)))
                I.update(msg="✓ Voix naturelle installée", pct=100)
                self.pvoice, self.engine = vid, "piper"
            except Exception as e:
                I.update(msg="Échec du téléchargement : %s" % e)
            finally:
                I["busy"] = False
        threading.Thread(target=run, daemon=True).start()

    def _piper_wav(self, text):
        """Phrase -> wav avec Piper (processus garde ouvert, une ligne JSON par phrase). Erreurs dans tools/piper/piper.log."""
        vid = self.pvoice
        key = (vid, self.rate)
        logf = os.path.join(self.pdir(), "piper.log")
        if self.pp is None or self.pp.poll() is not None or self.pkey != key:
            if self.pp and self.pp.poll() is None:
                self.pp.kill()
            args = [self.piper_exe(), "--model", self.pmodel(vid), "--json-input", "--output_dir", self.tmp,
                    "--length_scale", "%.2f" % max(0.7, min(1.3, 1.0 - self.rate * 0.05)), "--sentence_silence", "0.18"]
            spk = PIPER_VOICES[vid][2]
            if spk:
                try:
                    with open(self.pmodel(vid) + ".json", encoding="utf-8") as f:
                        sid = json.load(f).get("speaker_id_map", {}).get(spk)
                    if sid is not None:
                        args += ["--speaker", str(sid)]
                except Exception:
                    pass
            self.plog = open(logf, "ab")
            env = dict(os.environ, OMP_NUM_THREADS="2", ORT_NUM_THREADS="2")      # la voix ne prend pas tous les coeurs du jeu
            self.pp = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self.plog, env=env,
                                       creationflags=(0x08000000 | 0x00004000) if sys.platform == "win32" else 0,   # sans fenetre + priorite basse
                                       cwd=os.path.dirname(self.piper_exe()))
            self.pkey = key
        out = os.path.join(self.tmp, "piper_%d.wav" % int(time.time() * 1000))
        self.pp.stdin.write((json.dumps({"text": text, "output_file": out}, ensure_ascii=False) + "\n").encode("utf-8"))
        self.pp.stdin.flush()
        t0, last = time.time(), -1
        while time.time() - t0 < 20:                   # attend que le fichier soit ecrit (taille stable)
            if self.pp.poll() is not None:
                break
            if os.path.isfile(out):
                n = os.path.getsize(out)
                if n > 1000 and n == last:
                    self.err = ""
                    return out
                last = n
            time.sleep(0.08)
        try:                                           # echec : on garde la fin du journal pour l'afficher dans RSIM
            with open(logf, "rb") as f:
                tail = f.read()[-300:].decode("utf-8", "replace").strip().splitlines()
            self.err = "Voix naturelle : " + (tail[-1] if tail else ("arrêt du moteur (code %s)" % self.pp.poll()))
        except Exception:
            self.err = "Voix naturelle : pas de son produit"
        if self.pp.poll() is not None:
            self.pp = None
        return None

    def _sapi_wav(self, text):
        if not self._start():
            return None
        f = os.path.join(self.tmp, "sapi_%d.wav" % int(time.time() * 1000))
        self._send("FILE:" + f + "|" + text)
        while True:
            l = self.p.stdout.readline()
            if not l or l.strip() == "DONE":
                break
        return f if os.path.isfile(f) else None

    def male_sapi(self):
        return any(g == "Male" and l.lower().startswith("fr") for n, l, g in self.voices)

    def _cleanup(self):
        try:
            for f in sorted(glob.glob(os.path.join(self.tmp, "*.wav")))[:-6]:
                os.remove(f)
        except Exception:
            pass

    # ---------- phrases instantanees (spotter) : pre-calculees, jouees tout de suite en coupant le reste ----------
    def render(self, text):
        """Phrase -> wav (voix choisie + effet radio), sans la jouer. None si impossible."""
        with self.lock:
            wav = None
            if self.engine == "piper" and self.piper_ready():
                try:
                    wav = self._piper_wav(text)
                except Exception:
                    wav = None
            if wav is None and (self.engine != "piper" or self.male_sapi()):
                wav = self._sapi_wav(text)
            if wav and self.radio:
                r = wav[:-4] + "_radio.wav"
                if radio_fx(wav, r):
                    wav = r
            return wav

    def spot_key(self):
        return "%s_%s_%s_%s_%d" % (self.engine, self.pvoice if self.engine == "piper" else (self.voice or "def"), self.rate, int(self.radio), 1)

    def cache_spot(self, texts):
        """Prepare en arriere-plan les wav des annonces du spotter pour la voix actuelle."""
        if sys.platform != "win32":
            return
        k = self.spot_key()
        if getattr(self, "spot_k", None) == k:
            return
        self.spot_k, self.spot = k, {}
        def run():
            d = os.path.join(self.tmp, "spot")
            os.makedirs(d, exist_ok=True)
            for key, txt in texts.items():
                if self.spot_k != k:
                    return
                f = os.path.join(d, "%s_%s.wav" % (key, abs(hash(k)) % 10 ** 8))
                if not os.path.isfile(f):
                    w = self.render(txt)
                    if not w:
                        continue
                    try:
                        os.replace(w, f)
                    except Exception:
                        continue
                self.spot[key] = f
        threading.Thread(target=run, daemon=True).start()

    def spot_file(self, key):
        return (getattr(self, "spot", None) or {}).get(key)

    def _on_air(self, text, dur):
        self.cur, self.cur_id, self.cur_dur, self.cur_t, self.playing = text, self.cur_id + 1, dur, time.time(), True

    def _worker(self):
        while True:
            t = self.q.get()
            with self.lock:
                try:
                    self.speaking = True
                    wav = None
                    if self.engine == "piper" and self.piper_ready():
                        try:
                            wav = self._piper_wav(t)
                            if wav is None and self.pvoice != "tom" and self.piper_ready("tom"):   # cette voix bloque sur un mot : Tom prend le relais
                                pv, self.pvoice = self.pvoice, "tom"
                                try:
                                    wav = self._piper_wav(t)
                                finally:
                                    self.pvoice = pv
                        except Exception as e:
                            self.err, self.pp = "Voix naturelle : %s" % e, None
                    if wav is None and self.engine == "piper" and not self.male_sapi():
                        continue                               # voix naturelle en panne et pas de voix Windows d'homme : on se tait plutot qu'une voix de femme
                    if wav is None and (self.radio or self.engine == "piper" or abs(VOL[0] - 1.0) > 0.03):   # volume regle : on passe par un wav
                        wav = self._sapi_wav(t)
                    if wav:
                        if self.radio:
                            r = wav[:-4] + "_radio.wav"
                            if radio_fx(wav, r):
                                wav = r
                        self._on_air(t, wav_dur(wav))                  # sous-titre affiche au moment exact ou ca parle
                        try:
                            play_wav(wav)
                        finally:
                            self.playing = False
                        self._cleanup()
                    elif self._start():
                        self._on_air(t, None)
                        self._send(t)
                        while True:                            # attend la fin de la phrase (on ne s'ecoute pas soi-meme)
                            l = self.p.stdout.readline()
                            if not l or l.strip() == "DONE":
                                break
                except Exception as e:
                    self.err, self.p = "Voix Windows : %s" % e, None
                finally:
                    self.speaking = self.playing = False

    def state(self):
        if sys.platform == "win32" and not self.voices and not self.err:
            threading.Thread(target=lambda: self.lock.acquire() and (self._start(), self.lock.release()), daemon=True).start()
        return {"available": self.available(), "voices": [{"name": n, "lang": l, "gender": g} for n, l, g in self.voices], "voice": self.voice,
                "rate": self.rate, "err": self.err, "speaking": self.speaking, "engine": self.engine, "radio": self.radio,
                "pvoice": self.pvoice, "pvoices": [{"id": k, "name": v[0], "ready": self.piper_ready(k)} for k, v in PIPER_VOICES.items()],
                "install": dict(self.inst)}
