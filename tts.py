"""RSIM - voix de synthese Windows (SAPI, voix francaise installee : Hortense, Julie, Paul...).
Sert de secours a l'ingenieur quand une phrase n'a pas (encore) ta voix enregistree.
Un seul processus PowerShell garde ouvert (System.Speech) : pas de delai au demarrage de chaque phrase.
Rien a installer : System.Speech est dans Windows. Hors Windows : texte affiche dans la console."""
import queue
import subprocess
import sys
import threading

PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$fr = $s.GetInstalledVoices() | Where-Object { $_.Enabled -and $_.VoiceInfo.Culture.Name -like 'fr*' } | Select-Object -First 1
if ($fr) { $s.SelectVoice($fr.VoiceInfo.Name) }
[Console]::Out.WriteLine('VOICES:' + (($s.GetInstalledVoices() | ForEach-Object { $_.VoiceInfo.Name + '|' + $_.VoiceInfo.Culture.Name }) -join ';'))
[Console]::Out.Flush()
while ($true) {
  $l = [Console]::In.ReadLine()
  if ($l -eq $null) { break }
  if ($l.StartsWith('VOICE:')) { try { $s.SelectVoice($l.Substring(6)) } catch {} ; continue }
  if ($l.StartsWith('RATE:')) { $s.Rate = [int]$l.Substring(5); continue }
  if ($l.StartsWith('VOL:')) { $s.Volume = [int]$l.Substring(4); continue }
  $s.Speak($l)
  [Console]::Out.WriteLine('DONE')
  [Console]::Out.Flush()
}
"""


class TTS:
    def __init__(self):
        self.p = None
        self.voices = []          # [(nom, langue)]
        self.voice = ""
        self.rate = 1             # -10..10 (SAPI)
        self.err = ""
        self.speaking = False
        self.q = queue.Queue(maxsize=20)
        self.lock = threading.Lock()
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
                                      creationflags=0x08000000, text=True, encoding="utf-8", bufsize=1)
            # le script est envoye par stdin puis la boucle lit les phrases sur la meme entree
            self.p.stdin.write(PS.replace("\n", "\r\n") + "\r\n")
            self.p.stdin.flush()
            line = self.p.stdout.readline().strip()
            if line.startswith("VOICES:"):
                self.voices = [tuple(v.split("|", 1)) for v in line[7:].split(";") if "|" in v]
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

    def set(self, voice=None, rate=None):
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

    def _worker(self):
        while True:
            t = self.q.get()
            with self.lock:
                if not self._start():
                    continue
                try:
                    self.speaking = True
                    self._send(t)
                    while True:                            # attend la fin de la phrase (on ne s'ecoute pas soi-meme)
                        l = self.p.stdout.readline()
                        if not l or l.strip() == "DONE":
                            break
                except Exception as e:
                    self.err, self.p = "Voix Windows : %s" % e, None
                finally:
                    self.speaking = False

    def state(self):
        if sys.platform == "win32" and not self.voices and not self.err:
            threading.Thread(target=lambda: self.lock.acquire() and (self._start(), self.lock.release()), daemon=True).start()
        return {"available": self.available(), "voices": [{"name": n, "lang": l} for n, l in self.voices], "voice": self.voice,
                "rate": self.rate, "err": self.err, "speaking": self.speaking}
