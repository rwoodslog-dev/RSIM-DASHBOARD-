"""Overlays perso (par-dessus le jeu) : un overlay = un dash (st.dashes, edite dans l'editeur) affiche dans une
fenetre transparente sur le PC. Chaque overlay : position, taille, jeux ou il s'ouvre tout seul, dash par voiture (mode auto).
Fichier : overlays.json"""
import json
import os
import re
import time

GAMES = ["Assetto Corsa", "ACC", "AC Rally", "AC EVO", "Le Mans Ultimate", "Automobilista 2", "RaceRoom", "EA WRC", "Dirt Rally 2.0",
         "BeamNG.drive", "iRacing", "F1"]


def _id():
    return "ov_%d" % int(time.time() * 1000)


class Overlays:
    def __init__(self, base):
        self.file = os.path.join(base, "overlays.json")
        try:
            j = json.load(open(self.file, encoding="utf-8"))
        except Exception:
            j = {}
        self.list = [o for o in (j.get("list") or []) if isinstance(o, dict) and o.get("id")]
        self.master = j.get("on", True) is not False         # « Lancer l'overlay » (accueil) : tous les overlays on / off
        self.rev = 0

    def _save(self):
        self.rev += 1
        try:
            json.dump({"on": self.master, "list": self.list}, open(self.file, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except OSError:
            pass

    def get(self, oid):
        return next((o for o in self.list if o["id"] == oid), None)

    def out(self):
        return {"list": self.list, "games": GAMES, "rev": self.rev, "master": self.master}

    @staticmethod
    def _clean(o, b):
        if isinstance(b.get("name"), str):
            o["name"] = b["name"][:60]
        if isinstance(b.get("dash"), str) and re.match(r"^[\w:.-]{1,80}$", b["dash"]):
            o["dash"] = b["dash"]
        for k in ("on", "transparent", "lock"):
            if k in b:
                o[k] = bool(b[k])
        for k, lo, hi in (("scale", 0.2, 4.0), ("opacity", 0.1, 1.0)):
            if k in b:
                try:
                    o[k] = max(lo, min(hi, float(b[k])))
                except (TypeError, ValueError):
                    pass
        for k in ("x", "y"):
            if k in b:
                try:
                    o[k] = None if b[k] is None else int(b[k])
                except (TypeError, ValueError):
                    pass
        if "pos" in b and b["pos"] in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"):
            o["pos"], o["x"], o["y"] = b["pos"], None, None
        if b.get("kind") in ("dash", "pack", "packbtn"):       # pack = ecran complet de la voiture, packbtn = boutons contact / demarreur
            o["kind"] = b["kind"]
        if b.get("disc") in ("auto", "rally", "circuit"):
            o["disc"] = b["disc"]
        if b.get("mapStyle") in ("", "3d", "2d", "full", "trackmap"):
            o["mapStyle"] = b["mapStyle"]
        if b.get("notes") in (0, 1, 2, 3):                     # pack rallye : nombre de notes du copilote affichees (0 = aucune)
            o["notes"] = int(b["notes"])
        if b.get("pnStyle") in ("auto", "acr", "dr2", "classic", "arcade", "elegant", "real", "sign"):
            o["pnStyle"] = b["pnStyle"]
        if "sd" in b:
            o["sd"] = bool(b["sd"])
        if isinstance(b.get("fixedDash"), str) and re.match(r"^[\w:.-]{0,80}$", b["fixedDash"]):   # overlay principal « toujours le meme » (un de mes overlays)
            o["fixedDash"] = b["fixedDash"]
        for k in ("profile", "ign", "start"):
            if isinstance(b.get(k), str) and re.match(r"^[\w:. +-]{0,80}$", b[k]):
                o[k] = b[k]
        if isinstance(b.get("games"), list):
            o["games"] = [str(g)[:40] for g in b["games"]][:20]
        if isinstance(b.get("cars"), list):          # mode auto : [{"match": "audi", "dash": "dash_x"}]
            o["cars"] = [{"match": str(c.get("match", ""))[:40], "dash": str(c.get("dash", ""))[:80]}
                         for c in b["cars"] if isinstance(c, dict) and c.get("dash")][:30]
        return o

    def set(self, b):
        do = b.get("do")
        if do == "master":
            self.master = bool(b.get("on"))
            self._save()
            return {"ok": True, "master": self.master}
        if do == "add":
            o = self._clean({"id": _id(), "name": "Overlay", "dash": "", "on": True, "scale": 1.0, "opacity": 1.0, "transparent": True,
                             "pos": "bottomright", "x": None, "y": None, "games": ["*"], "cars": []}, b)
            self.list.append(o)
            self._save()
            return {"ok": True, "id": o["id"], "list": self.list}
        o = self.get(b.get("id", ""))
        if not o:
            return {"ok": False, "error": "overlay introuvable"}
        if do == "del":
            self.list.remove(o)
        elif do in ("up", "down"):
            i = self.list.index(o)
            j = i - 1 if do == "up" else i + 1
            if 0 <= j < len(self.list):
                self.list[i], self.list[j] = self.list[j], self.list[i]
        else:
            self._clean(o, b)
        self._save()
        return {"ok": True, "list": self.list}

    def want(self, o, game):
        """doit-il etre visible pour ce jeu ? (hors mode « placer »)"""
        if not self.master or not o.get("on") or not game:
            return False
        g = o.get("games") or []
        return "*" in g or game in g or any(x and x.lower() in game.lower() for x in g)

    def dash_for(self, o, car):
        """mode auto : le dash de la voiture (mot trouve dans le nom), sinon le dash de base"""
        c = (car or "").lower()
        for r in o.get("cars") or []:
            m = (r.get("match") or "").lower().strip()
            if m and m in c:
                return r["dash"]
        return o.get("dash") or ""
