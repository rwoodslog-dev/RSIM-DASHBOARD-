# RSIM - radios (memes webradios que Notybat) : lecture sur le PC (fenetre cachee de l'appli), favori par categorie,
# favoris nommes (« ma radio du soir »), radios perso, et commandes vocales a l'ingenieur :
# « lance la radio », « radio reggae », « mets du rock », « radio suivante », « coupe la radio »,
# « mets le son à 70 pour cent », « monte / baisse le son », « lance <nom d'un favori> ».
import json
import os
import re
import threading
import time
import unicodedata

CATALOG = {
    "rock": {"label": "Rock", "emoji": "🎸", "say": ["rock", "du rock", "metal", "hard rock"], "stations": [
        {"id": "classic-rock", "name": "GotRadio — Classic Rock", "url": "https://pureplay.cdnstream1.com/6047_128.mp3"},
        {"id": "90s-alt", "name": "GotRadio — 90s Alternative", "url": "https://pureplay.cdnstream1.com/6039_64.aac"},
        {"id": "oldies-50s", "name": "GotRadio — Oldies 50s", "url": "https://pureplay.cdnstream1.com/6005_64.aac"},
        {"id": "pure-rock", "name": "Pure Rock Radio", "url": "https://s6.citrus3.com:8134/stream"},
        {"id": "crossroad-cafe", "name": "Crossroad Cafe", "url": "https://ecmanager3.pro-fhi.net/CROSSROADCAFE"},
        {"id": "radioking-370729", "name": "RadioKing Rock", "url": "https://listen.radioking.com/radio/370729/stream/422581"},
        {"id": "lagrosseradio-metal", "name": "La Grosse Radio Metal", "url": "https://hd.lagrosseradio.info/lagrosseradio-metal-192.mp3"}]},
    "country": {"label": "Country", "emoji": "🤠", "say": ["country"], "stations": [
        {"id": "country-hitz", "name": "100Hitz — Country Hitz", "url": "https://pureplay.cdnstream1.com/6030_128.mp3"},
        {"id": "puma-country", "name": "Puma Country", "url": "https://puma.streemlion.com:2125/stream"}]},
    "rap": {"label": "Rap / Hip-Hop", "emoji": "🎤", "say": ["rap", "du rap", "hip hop", "hiphop"], "stations": [
        {"id": "bigfm-oldschool", "name": "bigFM — Oldschool Rap & Hip-Hop", "url": "https://stream.bigfm.de/oldschoolrap/mp3-128/radiode/"},
        {"id": "mouv", "name": "Mouv'", "url": "https://icecast.radiofrance.fr/mouv-midfi.mp3"},
        {"id": "skyrock-klassiks", "name": "Skyrock Klassiks", "url": "https://icecast.skyrock.net/s/klassiks_aac_128k?tvr_name=mytuner&tvr_section1=64aac"}]},
    "reggae": {"label": "Reggae", "emoji": "🌴", "say": ["reggae", "du reggae", "regae", "reggie"], "stations": [
        {"id": "joint-radio-reggae", "name": "Joint Radio Reggae", "url": "https://betelgeuse.nucast.co.uk/stream/jrn-reggae"},
        {"id": "reggae-fr", "name": "Reggae.fr", "url": "https://listen.radioking.com/radio/50473/stream/87421"},
        {"id": "grosse-radio-reggae", "name": "La Grosse Radio — Reggae", "url": "https://hd.lagrosseradio.info/lagrosseradio-reggae-192.mp3"},
        {"id": "radioking-8918", "name": "Tropique Kompa", "url": "https://listen.radioking.com/radio/8918/stream/64360"}]},
    "commerciale": {"label": "Commerciale", "emoji": "📻", "say": ["commerciale", "hits", "variete", "nrj", "skyrock", "fun radio"], "stations": [
        {"id": "nrj", "name": "NRJ", "url": "https://streaming.nrjaudio.fm/oumvmk8fnozc?origine=mytuner"},
        {"id": "skyrock", "name": "Skyrock", "url": "https://icecast.skyrock.net/s/natio_mp3_128k?tvr_name=mytuner&tvr_section1=128mp3"},
        {"id": "fun-radio", "name": "Fun Radio", "url": "https://streaming-ice.audiomeans.fr/rtl/feed-funradio-mp3-128"}]},
    "electro": {"label": "Electro", "emoji": "🎧", "say": ["electro", "de l electro", "house", "techno"], "stations": [
        {"id": "house-nation-uk", "name": "House Nation UK", "url": "https://streaming.radio.co/s06bd9d805/listen"},
        {"id": "laut-house", "name": "laut.fm — House", "url": "https://house.stream.laut.fm/house"},
        {"id": "locodyno", "name": "Locodyno", "url": "https://channels.dinamo.fm/locodyno-mp3"}]},
}

UNITS = {"zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
         "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30,
         "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100, "et": 0}


def norm(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9%]+", " ", t)).strip()


def number(words):
    """« soixante dix » -> 70, « quatre vingt » -> 80, « 70 » -> 70, « cent » -> 100. None si pas de nombre."""
    m = re.search(r"\b(\d{1,3})\b", words)
    if m:
        return int(m.group(1))
    tot, cur, seen = 0, 0, False
    for w in words.split():
        if w not in UNITS:
            if seen:
                break
            continue
        seen = True
        v = UNITS[w]
        if w in ("vingt", "vingts") and cur in (4,):       # quatre vingt
            cur = 80
        elif v == 100:
            cur = (cur or 1) * 100
        elif v >= 20 and cur:
            tot, cur = tot + cur, v
        else:
            cur += v
    return tot + cur if seen else None


class Radio:
    def __init__(self, base):
        self.path = os.path.join(base, "radio.json")
        self.lock = threading.Lock()
        try:
            j = json.load(open(self.path, encoding="utf-8"))
        except Exception:
            j = {}
        self.cfg = {"volume": int(j.get("volume", 60)), "station": j.get("station") or "", "favGenre": j.get("favGenre") or {},
                    "named": j.get("named") or [], "custom": j.get("custom") or [], "duck": j.get("duck", True)}
        self.on = False
        self.since = 0
        self.speaking = lambda: False
        self.rev = 0

    def _save(self):
        try:
            with self.lock:
                json.dump(self.cfg, open(self.path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception:
            pass

    # -------------------------------------------------------------- catalogue
    def genres(self):
        G = json.loads(json.dumps(CATALOG))
        for c in self.cfg["custom"]:
            g = c.get("genre") if c.get("genre") in G else "perso"
            if g == "perso" and "perso" not in G:
                G["perso"] = {"label": "Mes radios", "emoji": "⭐", "say": ["perso", "mes radios"], "stations": []}
            G[g]["stations"].append({"id": c["id"], "name": c["name"], "url": c["url"], "custom": True})
        return G

    def find(self, sid):
        for g, G in self.genres().items():
            for s in G["stations"]:
                if s["id"] == sid:
                    return g, s
        return None, None

    # -------------------------------------------------------------- lecture
    def play(self, sid=None, genre=None):
        G = self.genres()
        if genre and genre in G:
            sid = self.cfg["favGenre"].get(genre) or G[genre]["stations"][0]["id"]
        if not sid:
            sid = self.cfg["station"] or next(iter(self.cfg["favGenre"].values()), None) or G["rock"]["stations"][0]["id"]
        g, s = self.find(sid)
        if not s:
            return None
        self.cfg["station"], self.on, self.since = sid, True, time.time()
        self.rev += 1
        self._save()
        return s

    def stop(self):
        self.on = False
        self.rev += 1

    def next(self, step=1):
        g, s = self.find(self.cfg["station"])
        if not g:
            return self.play()
        L = self.genres()[g]["stations"]
        i = next((k for k, x in enumerate(L) if x["id"] == s["id"]), 0)
        return self.play(L[(i + step) % len(L)]["id"])

    def volume(self, v=None, delta=None):
        if delta is not None:
            v = self.cfg["volume"] + delta
        if v is not None:
            self.cfg["volume"] = max(0, min(100, int(v)))
            self.rev += 1
            self._save()
        return self.cfg["volume"]

    # -------------------------------------------------------------- reglages (page)
    def set(self, b):
        c = self.cfg
        if "favGenre" in b and isinstance(b["favGenre"], dict):
            for g, sid in b["favGenre"].items():
                if sid:
                    c["favGenre"][str(g)] = str(sid)
                else:
                    c["favGenre"].pop(str(g), None)
        if b.get("addNamed"):
            n = b["addNamed"]
            name, sid = str(n.get("name") or "").strip()[:40], str(n.get("id") or "")
            if name and self.find(sid)[1]:
                c["named"] = [x for x in c["named"] if norm(x["name"]) != norm(name)] + [{"name": name, "id": sid}]
        if b.get("delNamed"):
            c["named"] = [x for x in c["named"] if x["name"] != b["delNamed"]]
        if b.get("addCustom"):
            n = b["addCustom"]
            name, url = str(n.get("name") or "").strip()[:60], str(n.get("url") or "").strip()
            if name and re.match(r"^https?://", url):
                c["custom"].append({"id": "perso-%d" % int(time.time() * 1000), "name": name, "url": url[:500], "genre": str(n.get("genre") or "perso")})
        if b.get("delCustom"):
            c["custom"] = [x for x in c["custom"] if x["id"] != b["delCustom"]]
        if "duck" in b:
            c["duck"] = bool(b["duck"])
        if "bar" in b:
            c["bar"] = bool(b["bar"])
        if b.get("barReset"):
            c.pop("barX", None)
            c.pop("barY", None)
        if "volume" in b:
            self.volume(b["volume"])
        if b.get("do") == "play":
            self.play(b.get("id"), b.get("genre"))
        elif b.get("do") == "stop":
            self.stop()
        elif b.get("do") == "next":
            self.next()
        self._save()
        return self.out()

    def now(self):
        """Pour le lecteur (fenetre cachee) : quoi jouer, a quel volume (baisse pendant que l'ingenieur parle)."""
        g, s = self.find(self.cfg["station"])
        duck = bool(self.cfg.get("duck") and self.on and self.speaking())
        G = self.genres().get(g) or {}
        return {"on": self.on and bool(s), "url": s["url"] if s else "", "name": s["name"] if s else "", "volume": self.cfg["volume"],
                "duck": duck, "rev": self.rev, "genre": G.get("label", ""), "emoji": G.get("emoji", "📻")}

    def out(self):
        g, s = self.find(self.cfg["station"])
        return {"genres": self.genres(), "cfg": self.cfg, "on": self.on, "station": s, "genre": g, "rev": self.rev}

    # -------------------------------------------------------------- voix
    def cmd(self, t):
        """Phrase reconnue -> texte a dire, ou None si ce n'est pas une commande radio."""
        t = norm(t)
        if not t:
            return None
        has_radio = "radio" in t
        snd = re.search(r"\b(son|volume)\b", t)
        # volume : « mets le son a 70 pour cent », « volume 50 », « radio a 40 », « monte le son », « baisse le son »
        if snd or (has_radio and re.search(r"\b(a|au)\b.*(pour ?cent|%|\d)", t)):
            if re.search(r"\b(monte|augmente|plus fort)\b", t):
                return "Volume %d pour cent." % self.volume(delta=+10) if self.on or has_radio else None
            if re.search(r"\b(baisse|diminue|moins fort)\b", t):
                return "Volume %d pour cent." % self.volume(delta=-10) if self.on or has_radio else None
            v = number(t.split("son", 1)[-1] if "son" in t else t)
            if v is not None and (self.on or has_radio or "pour cent" in t or "%" in t):
                return "Volume radio à %d pour cent." % self.volume(v)
            return None
        if has_radio and re.search(r"\b(coupe|arrete|stop|stoppe|eteins|eteint|ferme|pause)\b", t):
            self.stop()
            return "Radio coupée."
        if has_radio and re.search(r"\b(suivante|change|autre|zappe)\b", t):
            s = self.next()
            return "%s." % s["name"] if s else None
        verb = re.search(r"\b(lance|mets|met|joue|allume|demarre|ecoute|passe)\b", t)
        if not (has_radio or verb):
            return None
        rest = re.sub(r"\b(lance|mets|met|joue|allume|demarre|ecoute|passe|la|le|les|l|de|du|des|une|un|ma|mon|radio|moi|nous|stp|s il te plait)\b", " ", t)
        rest = re.sub(r"\s+", " ", rest).strip()
        for n in self.cfg["named"]:                                   # favori nomme
            if norm(n["name"]) and norm(n["name"]) in t:
                s = self.play(n["id"])
                return "%s." % (n["name"]) if s else None
        G = self.genres()
        for g, G1 in G.items():                                        # categorie : favori de la categorie
            keys = [norm(x) for x in G1.get("say", [])] + [norm(G1["label"]), g]
            if any(k and re.search(r"\b%s\b" % re.escape(k), " " + rest + " ") for k in keys):
                s = self.play(genre=g)
                return "Radio %s : %s." % (G1["label"].split(" /")[0].lower(), s["name"]) if s else None
        for g, G1 in G.items():                                        # nom d'une station
            for s in G1["stations"]:
                if rest and len(rest) > 2 and rest in norm(s["name"]):
                    self.play(s["id"])
                    return "%s." % s["name"]
        if has_radio and verb and not rest:                            # « lance la radio »
            s = self.play()
            return "%s." % s["name"] if s else None
        return None


NUMW = {10: ["dix"], 20: ["vingt"], 25: ["vingt cinq", "vingt-cinq"], 30: ["trente"], 40: ["quarante"], 50: ["cinquante"], 60: ["soixante"],
        70: ["soixante-dix", "soixante dix"], 75: ["soixante-quinze", "soixante quinze"], 80: ["quatre-vingts", "quatre vingt", "quatre-vingt"],
        90: ["quatre-vingt-dix", "quatre vingt dix"], 100: ["cent"]}


def phrases(r):
    """Phrases a ajouter a la grammaire du micro (Vosk ne reconnait que ce qu'on lui donne)."""
    out = {"lance la radio", "mets la radio", "allume la radio", "radio", "la radio", "coupe la radio", "arrête la radio", "éteins la radio",
           "stop radio", "stop la radio", "radio suivante", "change de radio", "autre radio", "monte le son", "baisse le son",
           "monte la radio", "baisse la radio", "plus fort", "moins fort"}
    for n, ws in NUMW.items():
        for w in ws:
            for p in ("mets le son à %s pour cent", "son à %s pour cent", "volume à %s pour cent", "volume %s", "radio à %s pour cent", "mets la radio à %s pour cent"):
                out.add(p % w)
    for g, G in r.genres().items():
        for w in set(G.get("say", []) + [G["label"].split(" /")[0].lower()]):
            for p in ("radio %s", "lance la radio %s", "lance radio %s", "mets la radio %s", "mets %s", "mets du %s", "lance du %s", "lance %s",
                      "lance le %s", "joue %s", "joue du %s", "mets moi du %s", "mets-moi du %s", "passe %s", "passe du %s"):
                out.add(p % w)
    for n in r.cfg.get("named") or []:
        nm = n["name"].lower()
        out |= {"lance %s" % nm, "mets %s" % nm, "radio %s" % nm, nm}
    return out
