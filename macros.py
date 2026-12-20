"""RSIM - Macros clavier par commandes vocales (RaceRoom, AC Rally, tous jeux a touches clavier).

« TC plus deux » -> 2 appuis rapides sur la touche TC+ ; « demarrage » -> Ignition puis Starter maintenu
jusqu'a RPM > seuil (lu dans la telemetrie) ; « regard gauche » -> touche maintenue ~1,5 s ; etc.

- Les touches sont dans macros.json (cree au 1er lancement, fichier perso, gitignore) : mets les MEMES touches
  que dans les reglages de commandes du jeu. Noms de touches = ceux de inputs.py (NUM9, F5, LCTRL+NUM1, VK_I = la
  touche marquee I sur ton clavier AZERTY...). Une touche peut etre propre a un jeu : {"RaceRoom": "NUM9", "*": "F9"}.
- Branche sur ingenieur.Engineer (meme micro, meme Vosk) : voir Engineer.hear. Lancement aussi par bouton :
  action « macro:tc_plus:2 », ou POST /api/macros/run.
"""
import json
import os
import queue
import re
import threading
import time
import unicodedata

NUMBERS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9,
           "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16}
WORDS = {v: k for k, v in NUMBERS.items() if k != "une"}

# id -> definition par defaut. kind : tap (appui, repetable avec « deux », « trois »...), hold (maintenu `s` secondes),
# start (macro demarrage), steps (suite libre). `says` = ce que Vosk doit entendre (sans accents, en minuscules).
DEFAULTS = {
    # ---- aides
    "tc_plus":   {"label": "TC +", "group": "aides", "kind": "tap", "key": "NUM9", "multi": True,
                  "says": ["tc plus", "t c plus", "traction plus"]},
    "tc_minus":  {"label": "TC -", "group": "aides", "kind": "tap", "key": "NUM7", "multi": True,
                  "says": ["tc moins", "t c moins", "traction moins"]},
    "abs_plus":  {"label": "ABS +", "group": "aides", "kind": "tap", "key": "NUM6", "multi": True,
                  "says": ["abs plus", "a b s plus"]},
    "abs_minus": {"label": "ABS -", "group": "aides", "kind": "tap", "key": "NUM4", "multi": True,
                  "says": ["abs moins", "a b s moins"]},
    "bb_plus":   {"label": "Répartiteur +", "group": "aides", "kind": "tap", "key": "NUM3", "multi": True,
                  "says": ["repartiteur plus", "repartiteur avant", "balance plus"]},
    "bb_minus":  {"label": "Répartiteur -", "group": "aides", "kind": "tap", "key": "NUM1", "multi": True,
                  "says": ["repartiteur moins", "repartiteur arriere", "balance moins"]},
    # ---- electronique
    "engine_map": {"label": "Cartographie moteur", "group": "electronique", "kind": "tap", "key": "NUM8", "multi": True,
                   "says": ["cartographie moteur", "cartographie", "map moteur"]},
    "p2p":        {"label": "Push-to-Pass", "group": "electronique", "kind": "tap", "key": "VK_O",
                   "says": ["push to pass", "push to pass maintenant"]},
    "ignition":   {"label": "Ignition", "group": "electronique", "kind": "tap", "key": "VK_I",
                   "says": ["ignition", "coupe contact"]},
    "start":      {"label": "Démarrage", "group": "electronique", "kind": "start", "key": "VK_I", "starter": "VK_S",
                   "says": ["demarrage", "demarre", "demarre le moteur"]},
    # ---- visibilite / cameras (touches maintenues le temps du regard)
    "look_left":  {"label": "Regard gauche", "group": "cameras", "kind": "hold", "key": "LEFT", "s": 1.5,
                   "says": ["regard gauche", "regarde a gauche"]},
    "look_right": {"label": "Regard droite", "group": "cameras", "kind": "hold", "key": "RIGHT", "s": 1.5,
                   "says": ["regard droite", "regarde a droite"]},
    "look_back":  {"label": "Regard arrière", "group": "cameras", "kind": "hold", "key": "DOWN", "s": 1.5,
                   "says": ["regard arriere", "regarde derriere"]},
    "mirror":     {"label": "Rétro virtuel", "group": "cameras", "kind": "tap", "key": "VK_R",
                   "says": ["retro virtuel", "retroviseur"]},
    # ---- stands
    "pit_limiter": {"label": "Limiteur pit", "group": "stands", "kind": "tap", "key": "VK_L",
                    "says": ["limiteur pit", "limiteur", "limiteur de vitesse"]},
    "pit_tyres":   {"label": "Stratégie pneus", "group": "stands", "kind": "tap", "key": "F5",
                    "says": ["strategie pneus", "pneus stand"]},
    "pit_fuel":    {"label": "Stratégie essence", "group": "stands", "kind": "tap", "key": "F6",
                    "says": ["strategie essence", "essence stand"]},
    # ---- pilotage (touches par defaut a aligner sur le jeu ; hold = maintenu `s` secondes)
    "handbrake":  {"label": "Frein à main", "group": "electronique", "kind": "hold", "key": "VK_H", "s": 1.0,
                   "says": ["frein a main", "handbrake"]},
    "drs":        {"label": "DRS", "group": "electronique", "kind": "tap", "key": "VK_D",
                   "says": ["drs", "d r s"]},
    "launch":     {"label": "Launch Control", "group": "electronique", "kind": "tap", "key": "VK_C",
                   "says": ["launch control", "launch"]},
    "headlights": {"label": "Phares", "group": "electronique", "kind": "tap", "key": "VK_J",
                   "says": ["phares", "allume les phares", "eteins les phares"]},
    "reverse":    {"label": "Marche arrière", "group": "electronique", "kind": "tap", "key": "VK_B",
                   "says": ["marche arriere", "recule"]},
    "neutral":    {"label": "Neutre", "group": "electronique", "kind": "tap", "key": "VK_N",
                   "says": ["neutre", "point mort"]},
    # ---- FFB (« ffb plus trois » = 3 appuis)
    "ffb_plus":   {"label": "FFB +", "group": "aides", "kind": "tap", "key": "NUM5", "multi": True,
                   "says": ["volant plus"]},
    "ffb_minus":  {"label": "FFB -", "group": "aides", "kind": "tap", "key": "NUM2", "multi": True,
                   "says": ["volant moins"]},
    "calib_ffb":  {"label": "Calibrage FFB", "group": "aides", "kind": "ffb_calib", "multi": True,
                   "says": ["calibrage volant", "calibration volant"]},
    "ffb_level":  {"label": "Volant niveau", "group": "aides", "kind": "ffb_level", "plus": "ffb_plus",
                   "minus": "ffb_minus", "multi": True, "says": ["volant"]},
    # ---- selection directe TC / ABS (niveau 1-6, appuis calcules depuis le niveau suivi) ; calibrage = niveau actuel du jeu
    "tc_level":   {"label": "TC niveau", "group": "aides", "kind": "level", "axis": "tc", "plus": "tc_plus",
                   "minus": "tc_minus", "multi": True, "says": ["tc", "t c", "traction"]},
    "abs_level":  {"label": "ABS niveau", "group": "aides", "kind": "level", "axis": "abs", "plus": "abs_plus",
                   "minus": "abs_minus", "multi": True, "says": ["abs", "a b s"]},
    "calib_tc":   {"label": "Calibrage TC", "group": "aides", "kind": "calib", "axis": "tc", "multi": True,
                   "says": ["calibrage tc", "calibrage t c", "calibration tc"]},
    "calib_abs":  {"label": "Calibrage ABS", "group": "aides", "kind": "calib", "axis": "abs", "multi": True,
                   "says": ["calibrage abs", "calibrage a b s", "calibration abs"]},
    # ---- HUD & controle
    "track_map":  {"label": "Carte du circuit", "group": "cameras", "kind": "tap", "key": "VK_M",
                   "says": ["carte du circuit", "carte circuit", "carte"]},
    "pause":      {"label": "Pause", "group": "cameras", "kind": "tap", "key": "VK_P",
                   "says": ["pause", "mets en pause"]},
    "restart":    {"label": "Recommencer", "group": "cameras", "kind": "hold", "key": "F9", "s": 2.0,
                   "says": ["recommencer", "recommence", "restart"]},
    "chat":       {"label": "Chat", "group": "cameras", "kind": "tap", "key": "VK_T",
                   "says": ["chat", "ouvre le chat"]},
    # ---- capture (RSIM Dash : video / photo de l'ecran du jeu, sans overlay)
    "cap_video":  {"label": "Vidéo : démarrer / arrêter", "group": "capture", "kind": "rsim", "do": "rec_toggle",
                   "says": ["video", "lance la video", "arrete la video", "enregistre la video"]},
    "cap_photo":  {"label": "Photo de l'écran", "group": "capture", "kind": "rsim", "do": "photo",
                   "says": ["photo", "prends une photo", "capture ecran"]},
    "cap_replay": {"label": "Garder les dernières secondes (replay)", "group": "capture", "kind": "rsim", "do": "clip",
                   "says": ["replay", "garde ca", "sauvegarde le replay"]},
    # ---- chrono boitier : afficher une valeur sur l'ecran du boitier
    "show_abs":   {"label": "Afficher l'ABS (chrono boîtier)", "group": "capture", "kind": "rsim", "do": "ltshow:abs",
                   "says": ["montre l'abs", "montre abs", "affiche l'abs", "niveau abs"]},
    "show_tc":    {"label": "Afficher le TC (chrono boîtier)", "group": "capture", "kind": "rsim", "do": "ltshow:tc",
                   "says": ["montre le tc", "affiche le tc", "niveau tc", "niveau antipatinage"]},
    "show_ffb":   {"label": "Afficher le FFB (chrono boîtier)", "group": "capture", "kind": "rsim", "do": "ltshow:ffb",
                   "says": ["montre le ffb", "affiche le ffb", "niveau ffb", "force du volant"]},
    "show_fps":   {"label": "Afficher les FPS (chrono boîtier)", "group": "capture", "kind": "rsim", "do": "ltshow:fps",
                   "says": ["montre les fps", "affiche les fps", "combien de fps", "fps"]},
}
LEVEL_KINDS = ("level", "calib")
FFB_KINDS = ("ffb_calib", "ffb_level")
FFB_STEP = 10                                             # % par appui FFB+ / FFB-
TENS = {"vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60}
T10 = ("", "dix", "vingt", "trente", "quarante", "cinquante", "soixante", "soixante dix", "quatre vingt", "quatre vingt dix")
LVL = (1, 6)                                              # niveaux TC / ABS
TRACK = {"tc_plus": ("tc", 1), "tc_minus": ("tc", -1), "abs_plus": ("abs", 1), "abs_minus": ("abs", -1)}
# exemple de suite libre, a mettre dans macros.json :
#   "pit_tyres": {"steps": [{"tap": "VK_P"}, {"wait": 0.3}, {"tap": "DOWN"}, {"tap": "RIGHT"}]}

CFG = {"enabled": True, "needWake": False, "minConf": 0.55, "maxCount": 10, "requireGame": True,
       "hold": 0.06, "gap": 0.12, "startRpm": 0, "startDelay": 0.8, "startTimeout": 8.0, "startRelease": 0.25,
       "cancel": ["annule la macro", "stop macro", "annule macro"]}


def norm(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t)).strip()


def parse_count(rest):
    """« deux », « 2 », « trois fois », « x3 » -> (entier, mots consommes) ; rien -> (1, 0).
    S'arrete au premier mot qui n'est pas un nombre (la suite peut etre une autre commande)."""
    n, used = 0, 0
    for w in norm(rest).split():
        w = re.sub(r"^x(?=\d)", "", w)
        if w in ("fois", "de", "cran", "crans", "coup", "coups"):
            used += 1
        elif w in NUMBERS:
            n, used = n + NUMBERS[w], used + 1
        elif w.isdigit():
            n, used = n + int(w), used + 1
        else:
            break
    return (n or 1), used


def parse_num(rest):
    """« 150 », « cent cinquante », « quatre vingt dix » -> (entier, mots consommes) ; rien -> (0, 0)."""
    cur = used = 0
    for w in norm(rest).split():
        w = "cent" if w == "cents" else w
        if w.isdigit() and not used:
            return int(w), 1
        if w == "cent":
            cur = max(cur, 1) * 100
        elif w == "vingt" and cur % 100 == 4:              # quatre vingt
            cur += 76
        elif w in TENS or w in NUMBERS:
            cur += TENS.get(w) or NUMBERS[w]
        else:
            break
        used += 1
    return cur, used


def fr_words(n):
    """150 -> « cent cinquante » (multiples de 10, pour la grammaire Vosk)."""
    h, t = divmod(n // 10, 10)
    return " ".join(x for x in (WORDS[h] if h > 1 else "", "cent" if h else "", T10[t]) if x)


class Macros:
    def __init__(self, base, frame_fn, inp):
        """frame_fn() -> trame telemetrie courante ({connected, game, rpm...}) ; inp = module inputs (key_state)."""
        self.path = os.path.join(base, "macros.json")
        self.frame_fn, self.inp = frame_fn, inp
        self.q = queue.Queue(maxsize=20)
        self.cancel_ev = threading.Event()
        self.gen = 0                              # incremente a chaque annulation : les macros deja en file sont ignorees
        self.running = False
        self.down = set()                         # touches actuellement enfoncees par une macro (relachees a l'annulation)
        self.lock = threading.Lock()
        self.last = {"id": None, "count": 0, "ok": None, "msg": "", "t": 0, "heard": ""}
        self.log = []
        self.current_ffb = None                   # % FFB suivi en interne (None = a calibrer : « calibrage volant cent cinquante »)
        self.levels = {"tc": None, "abs": None}   # niveau TC / ABS suivi (None = a calibrer : « calibrage TC trois »)
        self.cfg, self.defs = self._load()
        self.ac = None                            # acsuite.ACSuite : en jeu sur Assetto Corsa, ses phrases passent en premier
        self._index()
        threading.Thread(target=self._worker, daemon=True).start()

    # ------------------------------------------------------------------ config
    def _load(self):
        cfg, defs, user = dict(CFG), {k: dict(v) for k, v in DEFAULTS.items()}, {}
        exists = os.path.exists(self.path)
        try:
            with open(self.path, encoding="utf-8") as f:
                user = json.load(f)
            if not isinstance(user, dict):
                raise ValueError("objet JSON attendu")
        except Exception as e:
            if exists:                                 # fichier present mais illisible : on le garde en .bad
                try:
                    os.replace(self.path, self.path + ".bad")
                except Exception:
                    pass
                print("  ! macros.json illisible (%s) : copie dans macros.json.bad, valeurs par defaut" % e)
            self._save(cfg, defs, create=True)
            return cfg, defs
        cfg.update({k: v for k, v in (user.get("cfg") or {}).items() if k in CFG})
        for a, v in (user.get("levels") or {}).items():
            if a in self.levels and isinstance(v, int):
                self.levels[a] = v
        if isinstance(user.get("ffb"), int):
            self.current_ffb = user["ffb"]
        for mid, o in (user.get("macros") or {}).items():
            if mid in defs and isinstance(o, dict):
                defs[mid].update(o)
            elif isinstance(o, dict) and o.get("says") and (o.get("key") or o.get("steps")):   # macro perso
                defs[mid] = {"label": o.get("label", mid), "group": "perso", "kind": "tap", **o}
        return cfg, defs

    def _save(self, cfg=None, defs=None, create=False):
        cfg, defs = cfg or self.cfg, defs or self.defs
        out = {"_aide": "Mets les touches du jeu. cle : nom inputs.py ou {\"RaceRoom\": \"NUM9\", \"*\": \"F9\"}. "
                        "multi=true -> « tc plus deux » = 2 appuis. steps = suite libre. says = phrases (sans accents).",
               "cfg": cfg, "levels": self.levels, "ffb": self.current_ffb, "macros": {k: {a: b for a, b in v.items() if a not in ("group",)} for k, v in defs.items()}}
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False, indent=1)
        except Exception as e:
            self._note(False, "macros.json non ecrit : %s" % e)

    def set_cfg(self, data):
        """Reglages modifiables depuis l'API : cfg (bool/nombres) et touches/phrases par macro."""
        for k, v in (data.get("cfg") or {}).items():
            if k not in CFG or isinstance(v, bool) != isinstance(CFG[k], bool):
                continue
            if isinstance(CFG[k], (int, float)) and not isinstance(CFG[k], bool) and isinstance(v, (int, float)):
                self.cfg[k] = type(CFG[k])(v)
            elif isinstance(v, type(CFG[k])):
                self.cfg[k] = v
        for mid, o in (data.get("macros") or {}).items():
            if mid in self.defs and isinstance(o, dict):
                for k in ("key", "starter", "says", "s", "steps", "multi"):
                    if k in o:
                        self.defs[mid][k] = o[k]
        self._index()
        self._save()

    def save_custom(self, o):
        """Cree ou modifie une macro perso : {id?, label, says (liste ou texte), mode: tap|hold, key, s?, multi?} -> (ok, id | erreur)."""
        says, seen = [], set()
        raw = o.get("says") or []
        for s in (re.split(r"[,;\n]", raw) if isinstance(raw, str) else raw):
            s = re.sub(r"\s+", " ", str(s).strip().lower())
            if norm(s) and norm(s) not in seen:
                seen.add(norm(s))
                says.append(s)
        label = str(o.get("label") or "").strip()[:40] or (says[0] if says else "")
        if not says:
            return False, "écris au moins une phrase à dire"
        key = "+".join(p.strip().upper() for p in str(o.get("key") or "").split("+") if p.strip())
        code = getattr(self.inp, "_code", None)
        if not key or (code and not all(code(p) for p in key.split("+"))):
            return False, "touche inconnue : « %s »" % (o.get("key") or "")
        mid = o.get("id")
        if not (mid in self.defs and mid not in DEFAULTS):                 # nouvelle macro (les macros d'origine ne se remplacent pas)
            base = "perso_" + (re.sub(r"[^a-z0-9]+", "_", norm(label)).strip("_")[:24] or "macro")
            mid, i = base, 2
            while mid in self.defs:
                mid, i = "%s_%d" % (base, i), i + 1
        for other, d in self.defs.items():                                  # une phrase = une seule macro
            if other == mid:
                continue
            for s in d.get("says") or []:
                if norm(s) in seen:
                    return False, "« %s » est déjà utilisé par « %s »" % (s, d.get("label", other))
        if o.get("mode") == "hold":
            try:
                s_ = max(0.1, min(30.0, float(o.get("s") or 1.0)))
            except (TypeError, ValueError):
                return False, "durée invalide"
            d = {"label": label, "group": "perso", "kind": "hold", "key": key, "s": s_, "says": says}
        else:
            d = {"label": label, "group": "perso", "kind": "tap", "key": key, "multi": bool(o.get("multi")), "says": says}
        self.defs[mid] = d
        self._index()
        self._save()
        return True, mid

    def delete_custom(self, mid):
        if mid not in self.defs or mid in DEFAULTS:
            return False
        del self.defs[mid]
        self._index()
        self._save()
        return True

    def enabled(self):
        return bool(self.cfg.get("enabled"))

    def need_wake(self):
        return bool(self.cfg.get("needWake"))

    def _index(self):
        """Phrases -> macro, de la plus longue a la plus courte (« repartiteur plus » avant « repartiteur »)."""
        pairs = [(norm(s), mid) for mid, d in self.defs.items() for s in (d.get("says") or []) if norm(s)]
        pairs += [(norm(s), "_cancel") for s in self.cfg.get("cancel", []) if norm(s)]
        self.idx = sorted(pairs, key=lambda p: -len(p[0]))

    def grammar(self):
        """Phrases a ajouter a la grammaire Vosk (chaque phrase seule + avec un nombre pour les macros repetables)."""
        mx = max(1, min(16, int(self.cfg.get("maxCount", 10))))
        out = set()
        for mid, d in self.defs.items():
            for s in d.get("says") or []:
                out.add(s)
                if d.get("kind") in FFB_KINDS:
                    out |= {"%s %s" % (s, fr_words(i)) for i in range(10, 710, 10)}
                elif d.get("kind") in LEVEL_KINDS:
                    out |= {"%s %s" % (s, WORDS[i]) for i in range(LVL[0], LVL[1] + 1)}
                elif d.get("multi"):
                    out |= {"%s %s" % (s, WORDS[i]) for i in range(2, mx + 1) if i in WORDS}
                    out |= {"%s %s fois" % (s, WORDS[i]) for i in range(2, min(mx, 6) + 1) if i in WORDS}
        out |= set(self.cfg.get("cancel", []))
        if self.ac:
            out |= set(self.ac.grammar())
        return sorted(out)

    def key_for(self, d, key, game):
        k = d.get(key)
        if isinstance(k, dict):
            gl = (game or "").lower()
            hits = sorted((n for n in k if n != "*" and n.lower() in gl), key=len, reverse=True)
            return k[hits[0]] if hits else k.get("*")
        return k

    # ------------------------------------------------------------------ reconnaissance
    def parse_all(self, text):
        """Texte entendu -> liste [(id, count), ...] dans l'ordre dit. « tc plus deux abs moins » -> 2 commandes."""
        t, out, mx = " " + norm(text) + " ", [], max(1, int(self.cfg.get("maxCount", 10)))
        while True:
            best = None                            # commande qui commence le plus tot ; a egalite, phrase la plus longue
            for s, mid in self.idx:
                m = re.search(r"(?<![a-z0-9]) ?%s(?![a-z0-9])" % re.escape(s), t)
                if m and (best is None or m.start() < best[0].start()):
                    best = (m, mid)
            if not best:
                return out
            m, mid = best
            if mid == "_cancel":
                return [("_cancel", 0)]
            n, rest_pos = 1, m.end()
            if self.defs[mid].get("multi"):
                fc = self.defs[mid].get("kind") in FFB_KINDS
                c, used = (parse_num if fc else parse_count)(t[m.end():])
                if (fc or self.defs[mid].get("kind") in LEVEL_KINDS) and not used:     # « tc » seul : pas de niveau -> ignore
                    t = " " + t[m.end():].lstrip()
                    if not t.strip():
                        return out
                    continue
                n = max(1, min(1000 if fc else mx, c))
                rest_pos = m.end() + len(" ".join(t[m.end():].split()[:used])) + (1 if used else 0)
                rest_pos = min(rest_pos, len(t))
            out.append((mid, n))
            t = " " + t[rest_pos:].lstrip()
            if not t.strip():
                return out

    def parse(self, text):
        """Premiere commande entendue -> (id, count) ou None. « tc plus deux » -> ('tc_plus', 2)."""
        r = self.parse_all(text)
        return r[0] if r else None

    def handle(self, text, conf=1.0):
        """Appele par Engineer.hear. True si la phrase etait une macro (meme refusee : on ne la passe pas a l'ingenieur)."""
        if not self.enabled():
            return False
        if self.ac and self.ac.active() and self.ac.handle(text):     # mode Assetto Corsa : phares, klaxon, NeckFX...
            self.last["heard"] = text
            return True
        cmds = self.parse_all(text)
        if not cmds:
            return False
        self.last["heard"] = text
        if conf < float(self.cfg.get("minConf", 0)):
            self._note(False, "'%s' ignoré (confiance %.2f)" % (text, conf), cmds[0][0])
            return True
        for mid, n in cmds[:4]:                    # 4 ordres enchaines maximum par phrase
            if mid == "_cancel":
                self.cancel()
                return True
            self.run(mid, n)
        return True

    # ------------------------------------------------------------------ execution
    def run(self, mid, count=1, force=False):
        """File d'attente : une macro a la fois. force=True : sans verifier qu'un jeu tourne (test, bouton)."""
        d = self.defs.get(mid)
        if not d:
            return self._note(False, "macro inconnue : %s" % mid, mid)
        f = self.frame_fn() or {}
        if self.cfg.get("requireGame") and not force and not f.get("connected"):
            return self._note(False, "aucun jeu détecté : macro non envoyée", mid)
        try:
            self.q.put_nowait((mid, max(1, int(count or 1)), force, self.gen))
            return True
        except queue.Full:
            return self._note(False, "trop de macros en attente", mid)

    def cancel(self):
        self.gen += 1
        self.cancel_ev.set()
        while not self.q.empty():
            try:
                self.q.get_nowait()
            except queue.Empty:
                break
        self._release_all()
        self._note(True, "annulé", None)

    def _worker(self):
        while True:
            mid, n, force, gen = self.q.get()
            if gen != self.gen:                    # annulee entre-temps
                continue
            self.cancel_ev.clear()
            self.running = True
            try:
                ok, msg = self._exec(mid, n, force)
            except Exception as e:
                ok, msg = False, "erreur : %s" % e
            finally:
                self.running = False
                self._release_all()
            self._note(ok, msg, mid, n)

    def _wait(self, s):
        """Attente interruptible par cancel(). False si annule."""
        return not self.cancel_ev.wait(max(0.0, s))

    def _down(self, combo, up=False):
        self.inp.key_state(combo, up)
        with self.lock:
            (self.down.discard if up else self.down.add)(combo)

    def _tap(self, combo):
        self._down(combo)
        try:
            self._wait(float(self.cfg["hold"]))
        finally:
            self._down(combo, True)

    def _release_all(self):
        with self.lock:
            held = list(self.down)
        for c in held:
            try:
                self._down(c, True)
            except Exception:
                pass

    def _exec(self, mid, n, force):
        d, game = self.defs[mid], (self.frame_fn() or {}).get("game", "")
        if d.get("steps"):
            return self._steps(d["steps"], n)
        kind = d.get("kind", "tap")
        if kind == "rsim":                         # action de RSIM (capture video / photo), pas de touche
            fn = getattr(self, "rsim_action", None)
            if not fn:
                return False, "action RSIM indisponible"
            return fn(d.get("do", ""))
        if kind == "ffb_level":                    # « volant 110 » : appuis FFB+/FFB- jusqu'a 110
            return self._ffb_level(d, n, game)
        if kind == "ffb_calib":                    # « calibrage volant 150 » : current_ffb = 150, aucun appui
            self._set_ffb(n)
            return True, "FFB calibré à %d %%" % self.current_ffb
        if kind in LEVEL_KINDS:
            return self._level(d, n, game, kind == "calib")
        k = self.key_for(d, "key", game)
        if not k:
            return False, "pas de touche pour %s (%s)" % (mid, game or "jeu ?")
        kind = d.get("kind", "tap")
        if kind == "start":
            return self._start(d, game)
        if kind == "hold":
            self._down(k)
            ok = self._wait(float(d.get("s", 1.5)))
            self._down(k, True)
            return ok, ("%s maintenu %.1f s" % (k, float(d.get("s", 1.5)))) if ok else "annulé pendant le maintien de %s" % k
        reps = n if d.get("multi") else 1
        for i in range(reps):
            if self.cancel_ev.is_set():
                return False, "annulé après %d appui(s)" % i
            self._tap(k)
            self._track(mid, 1)
            if i < reps - 1:
                self._wait(float(self.cfg["gap"]))
        return True, "%s x%d" % (k, reps)

    def _set_level(self, ax, v):
        self.levels[ax] = max(LVL[0], min(LVL[1], int(v)))
        self._save()

    def _set_ffb(self, v):
        self.current_ffb = max(0, int(v))
        self._save()

    def _ffb_level(self, d, n, game):
        cur = self.current_ffb
        if cur is None:
            return False, "FFB inconnu : dis « calibrage volant » + valeur actuelle"
        delta = int(round((n - cur) / FFB_STEP))
        if not delta:
            return True, "FFB déjà à %d %%" % cur
        pid = d["plus"] if delta > 0 else d["minus"]
        k = self.key_for(self.defs[pid], "key", game)
        if not k:
            return False, "pas de touche pour %s (%s)" % (pid, game or "jeu ?")
        for i in range(abs(delta)):
            if self.cancel_ev.is_set():
                return False, "annulé : FFB à %d %%" % self.current_ffb
            self._tap(k)
            self._track(pid, 1)
            if i < abs(delta) - 1:
                self._wait(float(self.cfg["gap"]))
        return True, "FFB %d -> %d %% (%d appui(s) %s)" % (cur, self.current_ffb, abs(delta), k)

    def track_ffb(self, k):
        """Bouton physique FFB+/FFB- (touche liee dans le jeu, RSIM ne l'envoie pas) : on suit juste le % (k = +1 / -1)."""
        if self.current_ffb is None:
            return False                           # pas calibre : dis « calibrage volant » + valeur actuelle
        self._set_ffb(self.current_ffb + FFB_STEP * k)
        return True

    def track_key(self, combo):
        """Touche envoyee depuis un bouton / voyant du dash (key:NUM5...) : si c'est la touche FFB+/FFB-/TC+/TC-/ABS+/ABS-
        du jeu, le niveau suivi bouge comme pour la macro (le % FFB affiche reste juste)."""
        nk = lambda v: "+".join(x.strip().upper() for x in str(v or "").split("+") if x.strip())
        c = nk(combo)
        if not c:
            return
        try:
            game = (self.frame_fn() or {}).get("game") or ""
        except Exception:
            game = ""
        for mid in ("ffb_plus", "ffb_minus") + tuple(TRACK):
            d = self.defs.get(mid)
            if d and nk(self.key_for(d, "key", game)) == c:
                self._track(mid, 1)
                return

    def _track(self, mid, k):
        """Un appui sur TC+/TC-/ABS+/ABS-/FFB+/FFB- fait evoluer le niveau suivi (borne comme le jeu)."""
        if mid in ("ffb_plus", "ffb_minus") and self.current_ffb is not None:
            self._set_ffb(self.current_ffb + (FFB_STEP if mid == "ffb_plus" else -FFB_STEP) * k)
        a = TRACK.get(mid)
        if a and self.levels.get(a[0]) is not None:
            self._set_level(a[0], self.levels[a[0]] + a[1] * k)

    def _level(self, d, n, game, calib):
        """calib : « calibrage TC trois » = le jeu est actuellement au niveau 3 (aucun appui).
        level : « TC cinq » = nombre d'appuis TC+/TC- calcule entre le niveau suivi et la cible."""
        ax, name = d["axis"], d["axis"].upper()
        if not LVL[0] <= n <= LVL[1]:
            return False, "%s : niveau %d hors limites (%d à %d)" % (name, n, LVL[0], LVL[1])
        if calib:
            self._set_level(ax, n)
            return True, "%s calibré au niveau %d" % (name, n)
        cur = self.levels.get(ax)
        if cur is None:
            return False, "%s inconnu : dis « calibrage %s » + niveau actuel" % (name, name)
        delta = n - cur
        if not delta:
            return True, "%s déjà au niveau %d" % (name, n)
        pid = d["plus"] if delta > 0 else d["minus"]
        k = self.key_for(self.defs[pid], "key", game)
        if not k:
            return False, "pas de touche pour %s (%s)" % (pid, game or "jeu ?")
        for i in range(abs(delta)):
            if self.cancel_ev.is_set():
                return False, "annulé : %s au niveau %d" % (name, self.levels[ax])
            self._tap(k)
            self._track(pid, 1)
            if i < abs(delta) - 1:
                self._wait(float(self.cfg["gap"]))
        return True, "%s %d -> %d (%d appui(s) %s)" % (name, cur, n, abs(delta), k)

    def _steps(self, steps, n):
        for st in steps:
            if self.cancel_ev.is_set():
                return False, "annulé"
            if "tap" in st:
                self._tap(st["tap"])
            elif "wait" in st:
                self._wait(float(st["wait"]))
            elif "hold" in st:
                self._down(st["hold"])
                self._wait(float(st.get("s", 1.0)))
                self._down(st["hold"], True)
            elif "down" in st:
                self._down(st["down"])
            elif "up" in st:
                self._down(st["up"], True)
            self._wait(float(self.cfg["gap"]) / 2)
        return True, "%d étape(s)" % len(steps)

    def _start(self, d, game):
        """Ignition (appui) -> Starter maintenu jusqu'a RPM > seuil (telemetrie) ou delai depasse. Starter toujours relache."""
        def rpm():
            f = self.frame_fn() or {}
            for k in ("rpm", "rpms", "engineRpm"):
                try:
                    if f.get(k) is not None:
                        return float(f[k])
                except (TypeError, ValueError):
                    pass
            return 0.0
        thr = float(self.cfg["startRpm"])
        if not (self.frame_fn() or {}).get("connected"):
            return False, "démarrage impossible : pas de télémétrie (RPM illisible)"
        if rpm() > thr:
            return True, "moteur déjà en marche"
        ign, starter = self.key_for(d, "key", game), self.key_for(d, "starter", game)
        if not ign or not starter:
            return False, "touches Ignition / Starter manquantes"
        self._tap(ign)
        if not self._wait(float(self.cfg["startDelay"])):
            return False, "annulé"
        t0 = time.time()
        self._down(starter)
        try:
            while time.time() - t0 < float(self.cfg["startTimeout"]):
                if self.cancel_ev.is_set():
                    return False, "annulé"
                if rpm() > thr:
                    self._wait(float(self.cfg["startRelease"]))
                    return True, "moteur démarré (%.1f s)" % (time.time() - t0)
                time.sleep(0.03)
            return False, "pas de RPM après %.0f s : starter relâché" % float(self.cfg["startTimeout"])
        finally:
            self._down(starter, True)

    # ------------------------------------------------------------------ etat
    def _note(self, ok, msg, mid=None, n=0):
        self.last.update(id=mid, count=n, ok=ok, msg=msg, t=int(time.time()))
        self.log = ([{"t": self.last["t"], "id": mid, "n": n, "ok": ok, "msg": msg}] + self.log)[:30]
        print("  > macro %s : %s" % (mid or "-", msg))
        return ok

    def state(self):
        return {"cfg": self.cfg, "levels": self.levels, "ffb": self.current_ffb, "last": self.last, "log": self.log[:10], "busy": self.running or not self.q.empty(),
                "macros": [{"id": k, "label": d.get("label", k), "group": d.get("group", "perso"), "kind": d.get("kind", "tap"),
                            "multi": bool(d.get("multi")), "key": d.get("key"), "starter": d.get("starter"),
                            "says": d.get("says", []), "steps": d.get("steps"), "s": d.get("s"),
                            "custom": k not in DEFAULTS} for k, d in self.defs.items()]}
