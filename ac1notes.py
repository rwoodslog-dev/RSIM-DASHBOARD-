"""RSIM - notes du copilote dans Assetto Corsa (1) sur les speciales de rallye (mods), dites avec TA voix.
- notes calculees d'apres la forme de la speciale (ai/fast_lane.ai : virages, gravite, long / court, se referme / s'ouvre, cretes, distances)
- meme vocabulaire que le pack AC Rally (Left4, And, Into, Dist100, OverCrest...) : tes phrases deja enregistrees sont reutilisees telles quelles
- tu corriges les notes dans la page « Notes AC classique » (enregistrees dans telemetry/pacenotes/ac1/<piste>[__<variante>].json)
- en roulant : position sur la speciale (coordonnees de la voiture projetees sur le trace), note annoncee quelques secondes avant le virage."""
import glob
import json
import math
import os
import queue
import re
import struct
import threading
import time

import realnotes as R

DISTS = [40, 50, 60, 70, 80, 90, 100, 130, 150, 170, 200, 250, 300, 350]
CORNERS = ["Left%d" % i for i in range(1, 7)] + ["Right%d" % i for i in range(1, 7)] + \
    ["LeftHP", "RightHP", "LeftSquare", "RightSquare", "LeftKink", "RightKink", "LeftFlat", "RightFlat", "KinksStartingLeft", "KinksStartingRight"]
MODS = ["Long", "VeryLong", "Short", "Tightens", "TightensLate", "Opens", "OpensLate", "OverCrest", "DontCut", "Cut", "KeepIn", "KeepOut",
        "Caution", "Brake", "Late", "Narrows", "OverBumps", "OverJumpSmall", "Slippery"]
SOLO = ["", "Crest", "Caution", "Brake", "OverBumps", "Narrows", "Finish"]          # note sans virage
DROP = ["Late", "Short", "VeryLong", "Long", "Opens", "OpensLate", "KeepIn", "KeepOut", "DontCut", "Cut", "Brake", "Caution",
        "TightensLate", "Tightens", "OverCrest"]                                          # ordre d'abandon si la phrase exacte n'est pas enregistree
CFG_DEF = {"on": True, "lead": 3.5, "minLead": 45, "mineOnly": False, "auto": True, "tracks": {}}


# ---------------------------------------------------------------- trace de la speciale
def read_ai(ac_dir, tid, layout=""):
    """fast_lane.ai -> points (x, y, z) tous les ~2 m + longueur ; None si absent / illisible."""
    if not ac_dir or not re.match(r"^[\w.-]+$", tid or "") or (layout and not re.match(r"^[\w.-]+$", layout)):
        return None
    base = os.path.join(ac_dir, "content", "tracks", tid)
    f = os.path.join(base, layout, "ai", "fast_lane.ai") if layout else os.path.join(base, "ai", "fast_lane.ai")
    try:
        with open(f, "rb") as fh:
            b = fh.read()
        _ver, n = struct.unpack_from("<ii", b, 0)
        if n < 20 or 16 + n * 20 > len(b):
            return None
        raw = [struct.unpack_from("<fff", b, 16 + i * 20) for i in range(n)]
    except (OSError, struct.error, ValueError):
        return None
    pts, acc = [raw[0]], 0.0
    for p in raw[1:]:                                    # points tous les >= 2 m (le trace AI est souvent tres dense)
        q = pts[-1]
        dd = math.hypot(p[0] - q[0], p[2] - q[2])
        if dd > 60:                                      # saut : fichier inattendu
            return None
        acc += dd
        if acc >= 2.0:
            pts.append(p)
            acc = 0.0
    s = [0.0]
    for i in range(1, len(pts)):
        s.append(s[-1] + math.hypot(pts[i][0] - pts[i - 1][0], pts[i][2] - pts[i - 1][2]))
    gap = math.hypot(pts[-1][0] - pts[0][0], pts[-1][2] - pts[0][2])
    return {"pts": pts, "s": s, "len": s[-1], "stage": gap > 250 and s[-1] > 600}   # depart loin de l'arrivee = speciale (A -> B)


def _smooth(v, w):
    if w < 1:
        return list(v)
    n, out, acc = len(v), [], 0.0
    pre = [0.0]
    for x in v:
        pre.append(pre[-1] + x)
    for i in range(n):
        a, b = max(0, i - w), min(n, i + w + 1)
        out.append((pre[b] - pre[a]) / (b - a))
    return out


def generate(ai):
    """Notes a partir de la forme de la route : [{at, pre, c, m[], dist}]."""
    P, S = ai["pts"], ai["s"]
    n = len(P)
    if n < 30:
        return []
    hd = [math.atan2(P[min(n - 1, i + 1)][2] - P[max(0, i - 1)][2], P[min(n - 1, i + 1)][0] - P[max(0, i - 1)][0]) for i in range(n)]
    k = [0.0] * n                                         # courbure signee (1/m) sur +/- 4 m ; > 0 = virage a gauche (repere x est, z nord)
    for i in range(2, n - 2):
        dh = hd[i + 2] - hd[i - 2]
        dh = (dh + math.pi) % (2 * math.pi) - math.pi
        ds = S[i + 2] - S[i - 2]
        k[i] = dh / ds if ds > 0 else 0.0
    k = _smooth(k, 3)
    y = _smooth([p[1] for p in P], 4)
    slope = [0.0] * n
    for i in range(3, n - 3):
        slope[i] = (y[i + 3] - y[i - 3]) / max(1.0, S[i + 3] - S[i - 3])
    slope = _smooth(slope, 4)

    # virages : zones de courbure du meme signe au-dessus de ~ 1 / 220 m
    K0, corners, i = 1 / 220.0, [], 0
    while i < n:
        if abs(k[i]) < K0:
            i += 1
            continue
        sg, j = (1 if k[i] > 0 else -1), i
        while j < n and k[j] * sg > K0 * 0.6:
            j += 1
        ang = abs(sum(k[q] * (S[min(n - 1, q + 1)] - S[q]) for q in range(i, j))) * 180 / math.pi
        corners.append({"i0": i, "i1": max(i, j - 1), "sg": sg, "ang": ang})
        i = j
    merged = []                                           # deux morceaux du meme virage separes de moins de 8 m : un seul virage
    for c in corners:
        if merged and merged[-1]["sg"] == c["sg"] and S[c["i0"]] - S[merged[-1]["i1"]] < 8:
            merged[-1]["i1"], merged[-1]["ang"] = c["i1"], merged[-1]["ang"] + c["ang"]
        else:
            merged.append(dict(c))
    notes = []
    for c in merged:
        if c["ang"] < 14:
            continue
        seg = [abs(k[q]) for q in range(c["i0"], c["i1"] + 1)]
        kmax = sorted(seg)[int(len(seg) * 0.85)] if seg else 0
        rm = 1 / kmax if kmax > 0 else 999
        side = "Left" if c["sg"] > 0 else "Right"
        arc = S[c["i1"]] - S[c["i0"]]
        m = []
        if c["ang"] < 32 and rm > 55:
            cc = side + "Kink"
        elif rm < 15 or (c["ang"] >= 125 and rm < 24):
            cc = side + "HP"
        else:
            sev = 1 if rm < 20 else 2 if rm < 30 else 3 if rm < 45 else 4 if rm < 65 else 5 if rm < 95 else 6
            cc = "%s%d" % (side, sev)
            if c["ang"] >= 160 and sev >= 2:
                m.append("VeryLong")
            elif c["ang"] >= 95 and sev >= 3 or arc > 110:
                m.append("Long")
            elif c["ang"] < 40 and sev <= 4:
                m.append("Short")
            t3 = max(1, len(seg) // 3)
            a, b = sum(seg[:t3]) / t3, sum(seg[-t3:]) / t3
            if len(seg) >= 6 and b > a * 1.6 and b > 1 / 70:
                m.append("Tightens")
            elif len(seg) >= 6 and a > b * 1.6 and a > 1 / 70:
                m.append("Opens")
        notes.append({"at": round(S[c["i0"]]), "end": round(S[c["i1"]]), "pre": "", "c": cc, "m": m, "dist": 0})

    # cretes : la pente passe nettement de montee a descente
    crests = []
    for i in range(6, n - 6):
        a, b = i - 6, i + 6
        if slope[a] - slope[b] > 0.07 and y[i] >= max(y[a], y[b]) and (not crests or S[i] - crests[-1] > 40):
            crests.append(S[i])
    for cs in crests:
        hit = next((nt for nt in notes if nt["at"] - 25 <= cs <= nt["end"] + 10), None)
        if hit:
            if "OverCrest" not in hit["m"]:
                hit["m"].append("OverCrest")
        else:
            notes.append({"at": round(cs - 5), "end": round(cs), "pre": "", "c": "", "m": ["Crest"], "dist": 0})
    notes.sort(key=lambda nt: nt["at"])

    # enchainements entre virages : « dans » (< 12 m), « et » (< 35 m), sinon distance jusqu'au virage suivant
    # (une crete seule entre les deux devient « 200 sur crete »)
    cn = [nt for nt in notes if nt["c"]]
    drop = set()
    for a, b in zip(cn, cn[1:]):
        gap = b["at"] - a["end"]
        mid = [nt for nt in notes if not nt["c"] and a["at"] < nt["at"] < b["at"]]
        if gap < 12:
            b["pre"] = "Into"
        elif gap < 35:
            b["pre"] = "And"
        elif gap <= 380:
            a["dist"] = min(DISTS, key=lambda d: abs(d - gap))
            if mid and mid[0]["m"] == ["Crest"]:
                a["dc"] = True
                drop.add(id(mid[0]))
    out = [nt for nt in notes if id(nt) not in drop]
    for nt in out:
        nt.pop("end", None)
        nt.setdefault("dc", False)
    return out


def toks(nt):
    """note -> (phrase du virage, phrase de la distance)"""
    if nt.get("c"):
        main = ([nt["pre"]] if nt.get("pre") else []) + [nt["c"]] + list(nt.get("m") or [])
    else:
        main = [t for t in (nt.get("m") or []) if t] or []
    dist = (["Dist%d" % nt["dist"]] + (["OverCrest"] if nt.get("dc") else [])) if nt.get("dist") else []
    return main, dist


def text(nt):
    a, b = toks(nt)
    t = R.phrase_text(a)
    return (t + (" · " + R.phrase_text(b) if b else "")).strip(" ·")


# ---------------------------------------------------------------- moteur
class AC1Notes:
    def __init__(self, base, pn_dir, ac_dir_fn, rn_fn):
        self.base, self.dir = base, os.path.join(pn_dir, "ac1")
        self.ac_dir, self.rn = ac_dir_fn, rn_fn
        self.cfg_path = os.path.join(base, "ac1notes.json")
        self.cfg = dict(CFG_DEF)
        try:
            with open(self.cfg_path, encoding="utf-8") as f:
                self.cfg.update(json.load(f))
        except (OSError, ValueError):
            pass
        self.cur = None                  # {key, tid, layout, ai, notes}
        self.idx, self.last_s, self.last_proj, self.proj_i = 0, None, 0, 0
        self.live = {"key": "", "s": None, "next": None}
        self.q = queue.Queue(maxsize=40)
        self.lock = threading.Lock()
        threading.Thread(target=self._player, daemon=True).start()

    # ---------- reglages / fichiers
    def save_cfg(self, upd):
        for k in ("on", "mineOnly", "auto"):
            if k in upd:
                self.cfg[k] = bool(upd[k])
        for k, lo, hi in (("lead", 1.5, 8.0), ("minLead", 15, 150)):
            if k in upd:
                try:
                    self.cfg[k] = max(lo, min(hi, float(upd[k])))
                except (TypeError, ValueError):
                    pass
        if isinstance(upd.get("track"), dict):
            self.cfg.setdefault("tracks", {})[upd["track"]["key"]] = bool(upd["track"].get("on"))
        with open(self.cfg_path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, ensure_ascii=False, indent=1)
        os.replace(self.cfg_path + ".tmp", self.cfg_path)
        return self.cfg

    @staticmethod
    def key(tid, layout=""):
        return tid + ("__" + layout if layout else "")

    def path(self, key):
        return os.path.join(self.dir, re.sub(r"[^\w.-]", "_", key) + ".json")

    def load_notes(self, key):
        try:
            with open(self.path(key), encoding="utf-8") as f:
                j = json.load(f)
            return j.get("notes") or [], j
        except (OSError, ValueError):
            return None, {}

    def save_notes(self, key, notes, edited=True):
        clean = []
        for nt in notes or []:
            try:
                c = nt.get("c") if nt.get("c") in CORNERS else ""
                m = [x for x in (nt.get("m") or []) if x in MODS or x in SOLO]
                clean.append({"at": int(round(float(nt.get("at", 0)))), "pre": nt.get("pre") if nt.get("pre") in ("And", "Into") and c else "",
                              "c": c, "m": m, "dist": int(nt.get("dist") or 0) if int(nt.get("dist") or 0) in DISTS else 0,
                              "dc": bool(nt.get("dc")) and int(nt.get("dist") or 0) in DISTS})
            except (TypeError, ValueError):
                continue
        clean.sort(key=lambda x: x["at"])
        os.makedirs(self.dir, exist_ok=True)
        with open(self.path(key) + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"key": key, "edited": edited, "saved": int(time.time()), "notes": clean}, f, ensure_ascii=False, indent=0)
        os.replace(self.path(key) + ".tmp", self.path(key))
        with self.lock:
            if self.cur and self.cur["key"] == key:
                self.cur["notes"] = clean
                self.reset_idx(self.last_s)
        return clean

    def track_info(self, tid, layout=""):
        ac = self.ac_dir() or ""
        ai = read_ai(ac, tid, layout)
        name = tid
        for f in ([os.path.join(ac, "content", "tracks", tid, "ui", layout, "ui_track.json")] if layout else []) + \
                [os.path.join(ac, "content", "tracks", tid, "ui", "ui_track.json")]:
            try:
                with open(f, encoding="utf-8", errors="ignore") as fh:
                    nm = re.search(r'"name"\s*:\s*"([^"]+)"', fh.read())
                if nm:
                    name = nm.group(1)
                    break
            except OSError:
                pass
        return ai, name

    def notes_for(self, tid, layout="", regen=False):
        key = self.key(tid, layout)
        ai, name = self.track_info(tid, layout)
        notes, meta = (None, {}) if regen else self.load_notes(key)
        if notes is None and ai:
            notes = generate(ai)
            self.save_notes(key, notes, edited=False)
            meta = {"edited": False}
        return {"key": key, "tid": tid, "layout": layout, "name": name, "len": round(ai["len"]) if ai else 0,
                "stage": bool(ai and ai["stage"]), "ai": bool(ai), "notes": notes or [], "edited": bool(meta.get("edited")),
                "on": self.track_on(key, ai)}

    def track_on(self, key, ai=None):
        t = self.cfg.get("tracks", {})
        if key in t:
            return bool(t[key])
        return bool(ai and ai["stage"] and self.cfg.get("auto", True))   # speciales A -> B : notes actives d'office ; circuits : a activer

    def tracks(self):
        ac = self.ac_dir() or ""
        out = []
        for d in sorted(glob.glob(os.path.join(ac, "content", "tracks", "*"))):
            tid = os.path.basename(d)
            lays = [os.path.basename(os.path.dirname(os.path.dirname(f))) for f in glob.glob(os.path.join(d, "*", "ai", "fast_lane.ai"))]
            if os.path.isfile(os.path.join(d, "ai", "fast_lane.ai")):
                lays = [""] + lays
            for lay in lays:
                key = self.key(tid, lay)
                out.append({"tid": tid, "layout": lay, "key": key, "has": os.path.isfile(self.path(key)), "on": self.cfg.get("tracks", {}).get(key)})
        return out

    # ---------- voix : phrase -> fichiers .wav (ta voix d'abord)
    def wavs(self, phrase):
        rn = self.rn()
        if not rn or not phrase:
            return [], "none"
        mine_only = self.cfg.get("mineOnly")
        pid = R.phrase_id(phrase)
        c = rn.clip(pid)
        if c:
            return [c], "mine"
        for drop_n in range(1, len(DROP) + 1):              # phrase un peu plus courte deja enregistree (sans « tard », « court »...)
            dropped = set(DROP[:drop_n])
            v = [t for t in phrase if t not in dropped]
            if v and v != phrase:
                c = rn.clip(R.phrase_id(v))
                if c:
                    return [c], "mine-"
        out, i, kind = [], 0, "mine"                         # sinon : morceaux enregistres + voix du pack pour le reste
        while i < len(phrase):
            for j in range(len(phrase), i, -1):
                c = rn.clip(R.phrase_id(phrase[i:j]))
                if c:
                    out.append(c)
                    i = j
                    break
            else:
                if phrase[i] not in ("And", "Into") and not mine_only:
                    out += rn.pack_wavs([phrase[i]])
                    kind = "mix"
                i += 1
        return out, (kind if out else "none")

    def note_wavs(self, nt):
        a, b = toks(nt)
        fa, ka = self.wavs(a)
        fb, kb = self.wavs(b) if b else ([], "mine")
        kind = "mine" if ka.startswith("mine") and kb.startswith("mine") else ("none" if not fa and not fb else "mix")
        return fa + fb, kind

    def say(self, files):
        for f in files:
            try:
                self.q.put_nowait(f)
            except queue.Full:
                pass

    def _player(self):
        while True:
            f = self.q.get()
            try:
                import winsound
                winsound.PlaySound(f, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
            except Exception:
                time.sleep(0.3)

    # ---------- en roulant
    def layout_now(self, tid):
        """Variante choisie dans AC (race.ini : CONFIG_TRACK), la memoire partagee ne la donne pas toujours."""
        h = os.path.expanduser("~")
        for f in (os.path.join(h, "Documents", "Assetto Corsa", "cfg", "race.ini"), os.path.join(h, "OneDrive", "Documents", "Assetto Corsa", "cfg", "race.ini")):
            try:
                with open(f, encoding="utf-8", errors="ignore") as fh:
                    t = fh.read()
                tr = re.search(r"^\s*TRACK\s*=\s*(.+?)\s*$", t, re.M)
                ct = re.search(r"^\s*CONFIG_TRACK\s*=\s*(.*?)\s*$", t, re.M)
                if tr and tr.group(1).strip().lower() == (tid or "").lower():
                    return ct.group(1).strip() if ct else ""
            except OSError:
                pass
        return ""

    def project(self, x, z):
        """position de la voiture -> distance sur la speciale (m), recherche autour de la derniere position."""
        P, S = self.cur["ai"]["pts"], self.cur["ai"]["s"]
        n = len(P)
        best, bi = 1e18, self.proj_i
        rng = range(max(0, self.proj_i - 60), min(n, self.proj_i + 120))
        for i in rng:
            d = (P[i][0] - x) ** 2 + (P[i][2] - z) ** 2
            if d < best:
                best, bi = d, i
        if best > 30 * 30:                                   # perdu (depart, retour au parc...) : recherche sur toute la speciale
            for i in range(0, n, 2):
                d = (P[i][0] - x) ** 2 + (P[i][2] - z) ** 2
                if d < best:
                    best, bi = d, i
        self.proj_i = bi
        return S[bi] if best < 40 * 40 else None

    def reset_idx(self, s):
        ns = (self.cur or {}).get("notes") or []
        self.idx = next((i for i, nt in enumerate(ns) if nt["at"] > (s or 0) + 5), len(ns))

    def feed(self, d, now=None):
        if not self.cfg.get("on") or (d.get("game") or "") != "Assetto Corsa" or not d.get("track"):
            return
        tid = d["track"].strip()
        with self.lock:
            if not self.cur or self.cur["tid"] != tid:
                lay = self.layout_now(tid)
                ai, _ = self.track_info(tid, lay)
                key = self.key(tid, lay)
                notes = None
                if ai and self.track_on(key, ai):
                    notes, _m = self.load_notes(key)
                    if notes is None:
                        notes = generate(ai)
                        self.save_notes_nolock(key, notes)
                        print("  > Notes AC : %d notes calculées pour %s" % (len(notes), key))
                self.cur = {"key": key, "tid": tid, "layout": lay, "ai": ai, "notes": notes or []}
                self.idx, self.last_s, self.proj_i = 0, None, 0
                self.live = {"key": key, "s": None, "next": None}
            cur = self.cur
            if not cur["ai"] or not cur["notes"] or not self.track_on(cur["key"], cur["ai"]):
                return
            if d.get("paused"):
                return
            x, z = d.get("posX"), d.get("posZ")
            s = self.project(x, z) if x is not None and z is not None else (d["lapPct"] * cur["ai"]["len"] if d.get("lapPct") is not None else None)
            if s is None:
                return
            if self.last_s is None or s < self.last_s - 40 or s > self.last_s + 200:   # depart, recommencer, teleportation
                self.reset_idx(s)
            self.last_s = s
            v = max(0.0, float(d.get("speed") or 0)) / 3.6
            lead = max(float(self.cfg.get("minLead", 45)), v * float(self.cfg.get("lead", 3.5)))
            ns = cur["notes"]
            self.live.update(s=round(s), next=self.idx if self.idx < len(ns) else None)
            if v < 1.5:                                      # a l'arret (ligne de depart) : on attend
                return
            while self.idx < len(ns) and ns[self.idx]["at"] < s - 10:   # note deja passee (sans la dire)
                self.idx += 1
            if self.idx < len(ns) and s >= ns[self.idx]["at"] - lead:
                files = []
                files += self.note_wavs(ns[self.idx])[0]
                self.idx += 1
                while self.idx < len(ns) and ns[self.idx].get("pre") and ns[self.idx]["at"] - ns[self.idx - 1]["at"] < 120:   # « et / dans » : enchaine
                    files += self.note_wavs(ns[self.idx])[0]
                    self.idx += 1
                self.say(files)

    def save_notes_nolock(self, key, notes):
        os.makedirs(self.dir, exist_ok=True)
        with open(self.path(key) + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"key": key, "edited": False, "saved": int(time.time()), "notes": notes}, f, ensure_ascii=False, indent=0)
        os.replace(self.path(key) + ".tmp", self.path(key))

    # ---------- pour la page
    def page(self, tid, layout="", regen=False):
        r = self.notes_for(tid, layout, regen)
        out = []
        for nt in r["notes"]:
            _f, kind = self.note_wavs(nt)
            out.append(dict(nt, text=text(nt), voice=kind))
        r["notes"] = out
        rn = self.rn()
        r["voiceOk"] = bool(rn and os.path.isdir(getattr(rn, "ph_dir", "")) and os.listdir(rn.ph_dir))
        return r

    def state(self):
        c = self.cur or {}
        return {"cfg": {k: self.cfg.get(k) for k in ("on", "lead", "minLead", "mineOnly", "auto")}, "key": c.get("key", ""), "tid": c.get("tid", ""),
                "layout": c.get("layout", ""), "s": self.live.get("s"), "next": self.live.get("next"), "n": len(c.get("notes") or [])}
