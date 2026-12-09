"""Vraies notes de copilote AC Rally (pack de notes par speciale : <nom>.yml + stages.yml, et la voix du pack French/*.wav).
Le pack reste sur le PC (dossier pacenote_pack a cote de RSIM, jamais dans le depot).
- chaque speciale : liste de notes {distance, mots du pack} -> notes RSIM (texte francais, meme affichage que nos styles de notes)
- phrases : une note = une phrase (ses mots, sans les pauses) ; une phrase identique dans plusieurs speciales n'est enregistree qu'une fois
- ta voix : telemetry/pacenotes/_phrases/<id>.wav (enregistree note par note dans Pacenotes) ; sinon la voix du pack, mot par mot."""
import hashlib
import os
import re
import unicodedata

FR = {
    "And": "et", "Into": "dans", "Over": "sur", "Inside": "intérieur", "Caution": "attention", "Brake": "freine", "HeavyBrake": "gros freinage",
    "SlowDown": "ralentis", "Late": "tard", "Sudden": "soudain", "Long": "long", "VeryLong": "très long", "Short": "court",
    "Opens": "s'ouvre", "OpensLate": "s'ouvre tard", "Tightens": "se referme", "TightensLate": "se referme tard", "Widens": "s'élargit",
    "DontCut": "ne coupe pas", "Cut": "coupe", "BigCut": "coupe franchement", "SmallCut": "coupe un peu",
    "Crest": "crête", "OverCrest": "sur crête", "Bumps": "bosses", "OverBump": "sur bosse", "OverBumps": "sur bosses", "Dip": "creux",
    "IntoDip": "dans le creux", "Jump": "saut", "JumpBig": "gros saut", "JumpSmall": "petit saut", "JumpMaybe": "saut peut-être",
    "OverJump": "sur saut", "OverBigJump": "sur gros saut", "OverJumpSmall": "sur petit saut", "OverBridge": "sur le pont",
    "ThroughGate": "passe la barrière", "ThroughTunnel": "dans le tunnel", "DitchInside": "fossé intérieur", "DitchOutside": "fossé extérieur",
    "LogsInside": "rondins intérieur", "LogsOutside": "rondins extérieur", "Narrows": "rétrécit", "NarrowsOutside": "rétrécit extérieur",
    "BadCamber": "mauvais dévers", "Slippery": "glissant", "OnAsphalt": "sur asphalte", "OnGravel": "sur terre", "UpHill": "montée",
    "Downhill": "descente", "Junction": "carrefour", "AtJunction": "au carrefour", "AtTheJunction": "au carrefour",
    "AfterJunction": "après le carrefour", "AtTheHouse": "à la maison", "GoLeft": "à gauche", "GoRight": "à droite", "GoStraight": "tout droit",
    "KeepIn": "reste intérieur", "KeepOut": "reste extérieur", "KeepLeft": "garde la gauche", "KeepRight": "garde la droite",
    "KeepMiddle": "reste au milieu", "Kinks": "légers gauche-droite", "KinksStartingLeft": "légers, gauche d'abord",
    "KinksStartingRight": "légers, droite d'abord", "Finish": "arrivée", "AfterFinish": "après l'arrivée", "AfterEnd": "après la fin",
    "StopAtMarshals": "arrêt aux commissaires",
}
for _s, _n in (("Left", "gauche"), ("Right", "droite")):
    for _i in range(1, 7):
        FR["%s%d" % (_s, _i)] = "%s %d" % (_n, _i)
    FR[_s + "HP"] = "épingle " + _n
    FR[_s + "AcuteHP"] = "épingle " + _n + " serrée"
    FR[_s + "OpenHP"] = "épingle " + _n + " ouverte"
    FR[_s + "Square"] = "équerre " + _n
    FR[_s + "Flat"] = _n + " plat"
    FR[_s + "Kink"] = _n + " légère"
    FR[_s + "Chicane"] = "chicane " + _n
    FR[_s + "ChicaneEntry"] = "entrée de chicane " + _n
for _i in range(1, 6):
    FR["Tighten%d" % _i] = "se referme en %d" % _i


CD_IDS = ["cd5", "cd4", "cd3", "cd2", "cd1", "cd0"]          # depart : 5, 4, 3, 2, 1, partez (ta voix, mot par mot)
CD_TXT = ["Cinq", "Quatre", "Trois", "Deux", "Un", "Partez !"]


def word(t):
    if t.startswith("Pause"):
        return ""
    m = re.match(r"^Dist(\d+)$", t)
    if m:
        return m.group(1)
    return FR.get(t) or re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", t).lower()


def plain(s):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())


def toks_of(notes):
    return [t for t in notes if not t.startswith("Pause")]


def phrase_id(toks):
    return hashlib.sha1(" ".join(toks).encode("utf-8")).hexdigest()[:12]


def phrase_text(toks):
    return " ".join(w for w in (word(t) for t in toks) if w)


def parse_stage(txt):
    out, cur = [], None
    for ln in txt.splitlines():
        s = ln.strip()
        if s.startswith("- distance:"):
            cur = {"d": float(s.split(":", 1)[1] or 0), "link": False, "notes": []}
            out.append(cur)
        elif cur is not None and s.startswith("link_to_next:"):
            cur["link"] = s.split(":", 1)[1].strip().lower() == "true"
        elif cur is not None and s.startswith("notes:"):
            v = s.split(":", 1)[1].strip().strip("[]")
            cur["notes"] = [x.strip().strip("'\"") for x in v.split(",") if x.strip()]
    return [e for e in out if e["notes"]]


def parse_map(txt):
    m, sec = {}, None
    for ln in txt.splitlines():
        if not ln.strip() or ln.lstrip().startswith("#"):
            continue
        if not ln.startswith(" "):
            sec = ln.strip().rstrip(":")
            continue
        if ": " in ln:
            k, v = ln.strip().rsplit(": ", 1)
            m[k.strip().strip("'\"")] = v.strip().strip("'\"")
    return m


class RealNotes:
    def __init__(self, base, pn_dir):
        self.base, self.pn_dir = base, pn_dir
        self.ph_dir = os.path.join(pn_dir, "_phrases")
        self.dir, self.map, self.stages, self.ph, self.at = None, {}, {}, {}, 0
        self.load()

    def candidates(self):
        h = os.path.expanduser("~")
        return [os.path.join(self.base, "pacenote_pack"), os.path.join(self.base, "pacenote_pack", "pacenote"), os.path.join(self.base, "pacenote"),
                os.path.join(self.pn_dir, "_pack")] + [os.path.join(h, d, "pacenote") for d in ("Desktop", "Bureau", "Downloads", "Téléchargements", "Documents")]

    def load(self):
        self.dir = next((d for d in self.candidates() if os.path.isfile(os.path.join(d, "stages.yml"))), None)
        self.map, self.stages, self.ph = {}, {}, {}
        if not self.dir:
            return False
        try:
            with open(os.path.join(self.dir, "stages.yml"), encoding="utf-8") as f:
                mp = parse_map(f.read())
        except OSError:
            mp = {}
        for fn in sorted(os.listdir(self.dir)):
            if not fn.endswith(".yml") or fn in ("stages.yml", "_blank.yml"):
                continue
            try:
                with open(os.path.join(self.dir, fn), encoding="utf-8") as f:
                    ent = parse_stage(f.read())
            except (OSError, ValueError):
                continue
            if ent:
                self.stages[fn[:-4]] = ent
        for name in self.stages:
            mp.setdefault(name, name)
        self.map = {plain(k): v for k, v in mp.items() if v in self.stages}
        for name, ent in self.stages.items():
            for e in ent:
                tk = toks_of(e["notes"])
                if not tk:
                    continue
                pid = phrase_id(tk)
                p = self.ph.setdefault(pid, {"id": pid, "toks": tk, "text": phrase_text(tk), "n": 0, "stages": []})
                p["n"] += 1
                if name not in p["stages"]:
                    p["stages"].append(name)
        for k, t in zip(CD_IDS, CD_TXT):
            self.ph[k] = {"id": k, "toks": [], "text": t, "n": 1, "stages": ["Départ"]}
        print("  > Notes AC Rally (pack) : %d spéciales, %d phrases" % (len(self.stages), len(self.ph)))
        return True

    @property
    def ok(self):
        return bool(self.stages)

    def match(self, track):
        """Nom de la speciale envoye par le jeu ('Grèce Elatia', 'Suède Gravendal Ouest'...) -> speciale du pack."""
        tp = plain(track)
        if not tp or not self.ok:
            return None
        if tp in self.map:
            return self.map[tp]
        best, bl = None, 0
        for k, v in self.map.items():                       # nom du jeu tronque ou avec le pays devant
            if len(k) >= 6 and (tp.endswith(k) or k.endswith(tp) or tp.startswith(k) or k.startswith(tp)) and len(k) > bl:
                best, bl = v, len(k)
        return best

    # ---------- voix
    def clip(self, pid):
        p = os.path.join(self.ph_dir, re.sub(r"[^0-9a-f]", "", pid or "") + ".wav")
        return p if pid and os.path.isfile(p) else None

    def set_clip(self, pid, wav):
        pid = re.sub(r"[^0-9a-f]", "", pid or "")
        if pid not in self.ph:
            return False
        os.makedirs(self.ph_dir, exist_ok=True)
        p = os.path.join(self.ph_dir, pid + ".wav")
        if not wav:
            try:
                os.remove(p)
            except OSError:
                pass
            return True
        with open(p, "wb") as f:
            f.write(wav)
        return True

    def voices(self):
        """Voix disponibles : dossiers de .wav dans le pack (French) et dans pacenote_pack/voices/<nom> (voix Pacenote Pal)."""
        out = []
        for root in (self.dir or "", os.path.join(self.dir or "", "voices")):
            if os.path.isdir(root):
                for n in sorted(os.listdir(root)):
                    p = os.path.join(root, n)
                    if os.path.isdir(p) and n != "voices" and any(f.endswith(".wav") for f in os.listdir(p)[:50]):
                        out.append((n, p))
        return out

    def pack_wavs(self, toks, voice=None):
        """Voix du pack, mot par mot ('Left4' + 'Long' -> Left4-Long.wav si le pack l'a)."""
        fd = dict(self.voices()).get(voice or "French") or os.path.join(self.dir or "", "French")
        out, i = [], 0
        while i < len(toks):
            t = toks[i]
            if i + 1 < len(toks) and os.path.isfile(os.path.join(fd, t + "-" + toks[i + 1] + ".wav")):
                out.append(os.path.join(fd, t + "-" + toks[i + 1] + ".wav"))
                i += 2
                continue
            if os.path.isfile(os.path.join(fd, t + ".wav")):
                out.append(os.path.join(fd, t + ".wav"))
            i += 1
        return out

    def files(self, pids, mine_only=False, voice=None, mine=True):
        out = []
        for pid in pids or []:
            c = self.clip(pid) if mine else None
            if c:
                out.append(c)
            elif not mine_only and pid in self.ph:
                out += self.pack_wavs(self.ph[pid]["toks"], voice)
        return out

    # ---------- notes RSIM d'une speciale
    def notes(self, name):
        out = []
        for e in self.stages.get(name, []):
            tk = toks_of(e["notes"])
            if not tk:
                continue
            pid, txt = phrase_id(tk), phrase_text(tk)
            if re.match(r"^\d+$", txt) and out:                  # distance seule : collee a la note d'avant (« droite 4 · 100 »)
                out[-1]["text"] += " · " + txt
                out[-1]["orig"] = out[-1]["text"]
                out[-1]["ph"].append(pid)
                out[-1]["link"] = e["link"]                       # « lie a la suivante » : celui de la distance (la fin de la note)
                continue
            out.append({"at": round(e["d"]), "text": txt, "orig": txt, "src": "pack", "ph": [pid], "link": e["link"], "x0": None, "x1": None, "corner": None})
        for i, n in enumerate(out):
            n["id"] = i + 1
        return out

    # ---------- etat pour la page
    def status(self):
        rec = set(f[:-4] for f in os.listdir(self.ph_dir)) if os.path.isdir(self.ph_dir) else set()
        st = []
        for name, ent in self.stages.items():
            ids = set(phrase_id(toks_of(e["notes"])) for e in ent if toks_of(e["notes"]))
            d = len(ids & rec)
            st.append({"name": name, "notes": len(ent), "phrases": len(ids), "rec": d, "pct": round(d * 100 / max(1, len(ids))),
                       "len": round(ent[-1]["d"]) if ent else 0})
        done = len(rec & set(self.ph))
        return {"ok": self.ok, "dir": self.dir, "stages": st, "total": len(self.ph), "done": done, "pct": round(done * 1000 / max(1, len(self.ph))) / 10}

    def stage(self, name):
        if name not in self.stages:
            return None
        ns = self.notes(name)
        for n in ns:
            n["phr"] = [{"id": p, "text": self.ph[p]["text"], "rec": bool(self.clip(p)), "n": self.ph[p]["n"], "other": len(self.ph[p]["stages"]) - 1}
                        for p in n["ph"] if p in self.ph]
        return {"name": name, "notes": ns, "len": round(self.stages[name][-1]["d"])}
