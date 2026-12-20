# RSIM - import des dashboards SimHub (.simhubdash) : converti en un format simple lu par web/simhub.js.
# simhub/<id>/dash.json (ecrans + elements), images (.png) et polices (.ttf) a cote, rsim.json (nom, voitures associees).
import io
import json
import os
import re
import struct
import zipfile


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "dash").lower()).strip("_")[:40] or "dash"


def _zip(data):
    """Ouvre le zip ; si c'est un zip qui contient un .simhubdash, ouvre celui-ci."""
    z = zipfile.ZipFile(io.BytesIO(data))
    inner = [n for n in z.namelist() if n.lower().endswith(".simhubdash")]
    if inner and not any(n.lower().endswith(".djson") for n in z.namelist()):
        return _zip(z.read(inner[0]))
    return z


def font_names(blob):
    """Familles d'une police TTF (table 'name', ids 1 et 16)."""
    out = set()
    try:
        n = struct.unpack(">H", blob[4:6])[0]
        for i in range(n):
            tag, _, off, ln = struct.unpack(">4sIII", blob[12 + i * 16:28 + i * 16])
            if tag != b"name":
                continue
            _, cnt, so = struct.unpack(">HHH", blob[off:off + 6])
            for k in range(cnt):
                pid, eid, lid, nid, l2, o2 = struct.unpack(">HHHHHH", blob[off + 6 + k * 12:off + 18 + k * 12])
                if nid not in (1, 4, 16):
                    continue
                raw = blob[off + so + o2:off + so + o2 + l2]
                s = raw.decode("utf-16-be", "ignore") if pid in (0, 3) else raw.decode("latin-1", "ignore")
                s = s.replace("\x00", "").strip()
                if s:
                    out.add(s)
    except Exception:
        pass
    return out


FONT_DIR = "_polices"


def shared_font(root, fam):
    """Fichier .ttf/.otf de simhub/_polices dont la famille correspond (insensible a la casse)."""
    d = os.path.join(root, FONT_DIR)
    if not os.path.isdir(d):
        return None
    want = fam.lower().strip()
    for fn in sorted(os.listdir(d)):
        if fn.lower().endswith((".ttf", ".otf")):
            p = os.path.join(d, fn)
            try:
                names = {n.lower() for n in font_names(open(p, "rb").read())}
            except OSError:
                continue
            if want in names:
                return p
    return None


def save_font(root, name, blob):
    d = os.path.join(root, FONT_DIR)
    os.makedirs(d, exist_ok=True)
    fn = re.sub(r'[<>:"/\\|?*]', "_", os.path.basename(name.replace("\\", "/")))
    with open(os.path.join(d, fn), "wb") as f:
        f.write(blob)
    return font_names(blob)


def _unrar(data):
    """Contenu d'un .rar -> {nom: octets}. unrar-cffi, sinon 7-Zip / WinRAR / tar de Windows."""
    try:
        from unrar.cffi import rarfile
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".rar", delete=False) as t:
            t.write(data)
        try:
            r = rarfile.RarFile(t.name)
            return {i.filename: r.read(i) for i in r.infolist() if not i.filename.endswith(("/", "\\")) and i.file_size}
        finally:
            os.remove(t.name)
    except ImportError:
        pass
    import shutil, subprocess, tempfile
    pf = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432")]
    tools = [shutil.which("7z")] + [os.path.join(p, "7-Zip", "7z.exe") for p in pf if p] + \
            [shutil.which("unrar")] + [os.path.join(p, "WinRAR", "UnRAR.exe") for p in pf if p] + [shutil.which("tar")]
    tmp = tempfile.mkdtemp(prefix="rsim_rar_")
    src = os.path.join(tmp, "a.rar")
    with open(src, "wb") as f:
        f.write(data)
    dst = os.path.join(tmp, "x")
    os.makedirs(dst)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        for t in tools:
            if not t or not os.path.isfile(t):
                continue
            n = os.path.basename(t).lower()
            cmd = [t, "x", "-y", "-o" + dst, src] if n.startswith("7z") else [t, "x", "-y", src, dst + os.sep] if n.startswith("unrar") else [t, "-xf", src, "-C", dst]
            try:
                subprocess.run(cmd, capture_output=True, timeout=120, creationflags=flags)
            except Exception:
                continue
            out = {}
            for base, _, files in os.walk(dst):
                for fn in files:
                    p = os.path.join(base, fn)
                    if os.path.getsize(p):
                        out[os.path.relpath(p, dst)] = open(p, "rb").read()
            if out:
                return out
        raise ValueError("impossible d'ouvrir ce .rar (installe 7-Zip, ou extrais-le et importe les fichiers)")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def import_any(data, root, match=None, fname=""):
    """Importe un .simhubdash, un .zip/.rar de dashs et/ou de polices, ou une police seule.
    Renvoie (liste des fiches importees, polices ajoutees, erreurs)."""
    files = {}
    low = fname.lower()
    if data[:4] == b"Rar!":
        files = _unrar(data)
    elif low.endswith((".ttf", ".otf")):
        files = {fname: data}
    else:
        z = zipfile.ZipFile(io.BytesIO(data))
        nm = z.namelist()
        if any(n.lower().endswith(".djson") for n in nm):
            return [convert(data, root, match=match)], [], []
        files = {n: z.read(n) for n in nm if not n.endswith("/")}
    dashes, fonts, errs, later = [], [], [], []
    for n, b in files.items():                             # polices d'abord (les dashs s'en servent)
        if n.lower().endswith((".ttf", ".otf")):
            fonts += sorted(save_font(root, n, b))[:1]
        elif n.lower().endswith((".zip", ".rar")):
            try:
                inner = _unrar(b) if b[:4] == b"Rar!" else {x: zipfile.ZipFile(io.BytesIO(b)).read(x) for x in zipfile.ZipFile(io.BytesIO(b)).namelist() if not x.endswith("/")}
            except Exception as e:
                errs.append("%s : %s" % (os.path.basename(n), e)); continue
            if any(x.lower().endswith(".djson") for x in inner):
                later.append((n, b))
            for x, xb in inner.items():
                if x.lower().endswith((".ttf", ".otf")):
                    fonts += sorted(save_font(root, x, xb))[:1]
                elif x.lower().endswith(".simhubdash"):
                    later.append((x, xb))
        elif n.lower().endswith(".simhubdash"):
            later.append((n, b))
    for n, b in later:
        try:
            dashes.append(convert(b, root, match=match))
        except Exception as e:
            errs.append("%s : %s" % (os.path.basename(n), e))
    if not dashes and not fonts:
        raise ValueError("aucun dashboard SimHub ni police trouve dans ce fichier" + (" (" + "; ".join(errs) + ")" if errs else ""))
    return dashes, fonts, errs


def _col(c):
    return c if isinstance(c, str) else None


def _bind(b, key):
    x = (b or {}).get(key)
    if not x:
        return None
    f = x.get("Formula") or {}
    e = f.get("Expression")
    js = f.get("JSExt") or f.get("JSExpression") or f.get("Javascript")
    if f.get("Interpreter") == 1 and e:                  # formule ecrite en JavaScript
        js, e = e, None
    if not e and not js:
        return None
    r = {"e": e} if e else {"js": js}
    if x.get("FormatString"):
        r["f"] = x["FormatString"]
    if x.get("Mode") == 4 and x.get("StartColor"):         # couleur selon la valeur (degrade)
        r["grad"] = [x.get("StartColorValue", 0), x.get("StartColor"), x.get("MiddleColorValue") if x.get("EnableMiddleColor") else None,
                     x.get("MiddleColor"), x.get("EndColorValue", 100), x.get("EndColor")]
    return r


def _item(o):
    t = o.get("$type", "").split(",")[0].split(".")[-1]
    b = o.get("Bindings") or {}
    it = {"x": o.get("Left", 0), "y": o.get("Top", 0), "w": o.get("Width", 0), "h": o.get("Height", 0)}
    if o.get("Name"):
        it["n"] = o["Name"]
    if o.get("Visible") is False:
        it["hide"] = 1
    v = _bind(b, "Visible")
    if v:
        it["vis"] = v
    op = o.get("Opacity")
    if op is not None and op < 100:
        it["op"] = op / 100.0
    if t == "Layer":
        it["t"] = "layer"
        it["ch"] = [_item(c) for c in (o.get("Childrens") or [])]
        return it
    bg = _col(o.get("BackgroundColor"))
    if bg and not bg.upper().startswith("#00"):
        it["bg"] = bg
    bgb = _bind(b, "BackgroundColor")
    if bgb:
        it["bgb"] = bgb
    bst = o.get("BorderStyle") or {}
    if any(bst.get(k) for k in ("BorderTop", "BorderRight", "BorderBottom", "BorderLeft")):
        it["bd"] = [bst.get("BorderTop", 0), bst.get("BorderRight", 0), bst.get("BorderBottom", 0), bst.get("BorderLeft", 0)]
        it["bdc"] = bst.get("BorderColor") or o.get("BorderColor") or "#FFFFFFFF"
    if bst.get("RadiusTopLeft"):
        it["r"] = bst["RadiusTopLeft"]
    if t == "IntegratedLedItem":
        segs, blink = [], True
        try:
            for c in o["Settings"]["Profiles"][0]["LedContainers"]:
                if "RPMSegments" in c.get("$type", c.get("ContainerType", "")) or c.get("Segments"):
                    blink = c.get("BlinkEnabled", True)
                    for sg in c.get("Segments") or []:
                        for _ in range(int(sg.get("LedCount", 1))):
                            segs.append([sg.get("StartValue", 0), sg.get("NormalColor", "Orange"), sg.get("BlinkingColor", "Red") if sg.get("UseBlinkingColor") else None])
                    break
        except Exception:
            pass
        n = int(o.get("LedCount") or len(segs) or 10)
        if not segs:
            segs = [[(i + 1) * 100.0 / n, "Lime" if i < n * 0.4 else "Yellow" if i < n * 0.8 else "Red", None] for i in range(n)]
        it.update(t="leds", segs=segs[:n] if len(segs) >= n else segs, vert=bool(o.get("Vertical")), blink=blink)
        return it
    if t == "ToggleImageItem":
        it.update(t="img", img=o.get("OffImage") or o.get("Image") or "")
        on = _bind(b, "Value")
        if on and o.get("OnImage"):
            it["toggle"] = {"on": o.get("OnImage"), "off": o.get("OffImage"), "b": on}
        return it
    if o.get("IsTextItem") or t.endswith("Text") or t == "TextItem":
        it.update(t="text", text=o.get("Text") or o.get("DesignerText") or o.get("NoDataText") or "", font=o.get("Font", "Arial"),
                  size=o.get("FontSize", 20), col=o.get("TextColor", "#FFFFFFFF"), ha=o.get("HorizontalAlignment", 0), va=o.get("VerticalAlignment", 1))
        fw, fs = str(o.get("FontWeight") or ""), str(o.get("FontStyle") or "")
        wmap = {"Thin": 100, "ExtraLight": 200, "Light": 300, "Medium": 500, "SemiBold": 600, "DemiBold": 600, "Bold": 700, "ExtraBold": 800, "Black": 900, "Heavy": 900}
        if fw in wmap:
            it["fw"] = wmap[fw]
        if fs in ("Italic", "Oblique"):
            it["it"] = 1
        if o.get("TextBeforeValue") or o.get("TextAfterValue"):
            it["pre"], it["post"] = o.get("TextBeforeValue") or "", o.get("TextAfterValue") or ""
        tb = _bind(b, "Text")
        builtin = {"RPMText": "Rpms", "SpeedText": "SpeedKmh", "GearText": "Gear", "WaterTemperatureText": "WaterTemperature",
                   "OilTemperatureText": "OilTemperature", "FuelText": "Fuel", "TurboText": "Turbo", "PositionText": "Position",
                   "CurrentLapText": "CurrentLap", "BrakeBiasText": "BrakeBias"}.get(t)
        if not builtin and t.endswith("Text") and t not in ("TextItem",):
            builtin = t[:-4]
        if not tb and builtin:
            tb = {"e": "[%s]" % builtin, "f": o.get("Format") or ("0" if builtin != "Gear" else None)}
        if tb:
            it["txt"] = tb
        cb = _bind(b, "TextColor")
        if cb:
            it["colb"] = cb
        return it
    if t == "ImageItem":
        it.update(t="img", img=o.get("Image", ""))
        ib = _bind(b, "Image")
        if ib:
            it["imgb"] = ib
        return it
    if t == "LinearGaugeItem":
        it.update(t="gauge", min=o.get("Minimum", 0), max=o.get("Maximum", 100), val=o.get("Value", 0), gimg=o.get("GaugeImage"),
                  gcol=o.get("GaugeColor"), orient=o.get("GaugeOrientation", 0), align=o.get("GaugeAlignment", 0),
                  bimg=o.get("BackgroundImage"))
        vb = _bind(b, "Value")
        if vb:
            it["valb"] = vb
        return it
    it["t"] = "rect"
    bs = o.get("BorderStyle") or {}
    if any(bs.get(k) for k in ("BorderTop", "BorderRight", "BorderBottom", "BorderLeft")):
        it["bd"] = [bs.get("BorderTop", 0), bs.get("BorderRight", 0), bs.get("BorderBottom", 0), bs.get("BorderLeft", 0)]
        it["bdc"] = bs.get("BorderColor") or o.get("BorderColor") or "#FFFFFFFF"
    if o.get("CornerRadius"):
        it["r"] = o["CornerRadius"]
    return it


def normalize(o):
    """Anciens dashs SimHub (Json.NET) : listes dans {"$values": [...]} et references {"$ref": id}."""
    ids = {}

    def collect(x):
        if isinstance(x, dict):
            if "$id" in x:
                ids[x["$id"]] = x
            for v in x.values():
                collect(v)
        elif isinstance(x, list):
            for v in x:
                collect(v)
    collect(o)

    def fix(x, depth=0):
        if depth > 60:
            return None
        if isinstance(x, dict):
            if "$ref" in x and len(x) == 1:
                return fix(ids.get(x["$ref"], {}), depth + 1)
            if "$values" in x:
                return [fix(v, depth + 1) for v in x["$values"]]
            return {k: fix(v, depth + 1) for k, v in x.items() if k != "$id"}
        if isinstance(x, list):
            return [fix(v, depth + 1) for v in x]
        return x
    return fix(o)


def convert(data, root, match=None, name=None):
    """data = octets du .simhubdash (ou d'un .zip qui le contient). Renvoie la fiche rsim.json."""
    z = _zip(data)
    names = z.namelist()
    dj = [n for n in names if n.lower().endswith(".djson") and not os.path.basename(n.replace("\\", "/")).lower().startswith("d.djson")]
    if not dj:
        raise ValueError("pas de fichier .djson dans ce dashboard")
    dj.sort(key=lambda n: -z.getinfo(n).file_size)
    main = dj[0]
    d = normalize(json.loads(z.read(main).decode("utf-8-sig")))
    meta = {}
    if main + ".metadata" in names:
        try:
            meta = json.loads(z.read(main + ".metadata").decode("utf-8-sig"))
        except Exception:
            pass
    title = name or meta.get("Title") or os.path.basename(main.replace("\\", "/"))[:-6]
    did = slug(title)
    out = os.path.join(root, did)
    os.makedirs(out, exist_ok=True)
    # images (fichier .ressources = zip de png)
    imgs = {}
    if main + ".ressources" in names:
        rz = zipfile.ZipFile(io.BytesIO(z.read(main + ".ressources")))
        for n in rz.namelist():
            base = os.path.basename(n.replace("\\", "/"))
            if not base:
                continue
            fn = "img_%d%s" % (len(imgs), os.path.splitext(base)[1].lower() or ".png")
            with open(os.path.join(out, fn), "wb") as f:
                f.write(rz.read(n))
            imgs[os.path.splitext(base)[0]] = fn
    import base64
    for im in d.get("Images") or []:                     # anciens dashs : images dans le .djson (base64)
        if isinstance(im, dict) and im.get("Data") and im.get("Name") and im["Name"] not in imgs:
            fn = "img_%d%s" % (len(imgs), (im.get("Extension") or ".png").lower())
            try:
                with open(os.path.join(out, fn), "wb") as f:
                    f.write(base64.b64decode(im["Data"]))
                imgs[im["Name"]] = fn
            except Exception:
                pass
    # polices
    fonts = {}
    nf = 0
    for n in names:
        if n.lower().endswith((".ttf", ".otf")):
            blob = z.read(n)
            fn = "font_%d%s" % (nf, os.path.splitext(n)[1].lower())
            nf += 1
            with open(os.path.join(out, fn), "wb") as f:
                f.write(blob)
            for fam in font_names(blob):
                fonts.setdefault(fam, fn)
    screens = []
    for i, s in enumerate(d.get("Screens") or []):
        screens.append({"name": s.get("Name") or "Ecran %d" % (i + 1), "bg": s.get("BackgroundColor"),
                        "ingame": bool(s.get("InGameScreen", True)), "items": [_item(o) for o in (s.get("Items") or [])]})
    used = set()

    def walk(items):
        for it in items:
            if it.get("font"):
                used.add(it["font"])
            walk(it.get("ch") or [])
    for s in screens:
        walk(s["items"])
    for fam in sorted(used - set(fonts)):                 # police absente du dash : polices importees a part (simhub/_polices)
        fp = shared_font(root, fam)
        if fp:
            fn = "font_%d%s" % (nf, os.path.splitext(fp)[1].lower())
            nf += 1
            with open(fp, "rb") as src, open(os.path.join(out, fn), "wb") as f:
                f.write(src.read())
            fonts[fam] = fn
    keep = {k: v for k, v in fonts.items() if k in used}
    for fn in os.listdir(out):
        if fn.startswith("font_") and fn not in set(keep.values()):
            try:
                os.remove(os.path.join(out, fn))
            except OSError:
                pass
    fonts = keep
    dash = {"w": d.get("BaseWidth") or meta.get("Width") or 1280, "h": d.get("BaseHeight") or meta.get("Height") or 720,
            "bg": d.get("BackgroundColor", "#FF000000"), "images": imgs, "fonts": fonts, "screens": screens}
    with open(os.path.join(out, "dash.json"), "w", encoding="utf-8") as f:
        json.dump(dash, f, ensure_ascii=False, separators=(",", ":"))
    info = {"id": did, "title": title, "author": meta.get("Author", "") or "", "w": dash["w"], "h": dash["h"],
            "screens": [s["name"] for s in screens], "match": match or [], "games": []}
    info.update(auto_screens(screens))
    old = os.path.join(out, "rsim.json")
    if os.path.isfile(old):                              # reimport : on garde voitures associees et branchements RSIM
        try:
            prev = json.load(open(old, encoding="utf-8"))
            if match is None:
                info["match"] = prev.get("match", [])
            for k in ("bind", "games", "gameSet", "gameLabel", "add", "glyphCenter"):
                if prev.get(k):
                    info[k] = prev[k]
        except Exception:
            pass
    with open(old, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    return info


def auto_screens(screens):
    """Ecran avant le depart (route / liaison) et ecran de speciale, d'apres les noms ; ecran d'attente (jeu ferme)."""
    pre = run = idle = None
    for i, s in enumerate(screens):
        n = (s.get("name") or "").lower()
        if not s.get("ingame", True):
            idle = i if idle is None else idle
        elif re.search(r"road|route|liaison|pre|start|depart|grid|launch", n) and pre is None:
            pre = i
        elif re.search(r"stage|special|race|course|run|drive", n) and run is None:
            run = i
    ing = [i for i, s in enumerate(screens) if s.get("ingame", True)]
    if run is None:
        run = next((i for i in ing if i != pre), ing[0] if ing else 0)
    out = {"run": run}
    if pre is not None and pre != run:
        out["pre"] = pre
    if idle is not None:
        out["idle"] = idle
    return out


def load_all(root):
    res = []
    if not os.path.isdir(root):
        return res
    for did in sorted(os.listdir(root)):
        p = os.path.join(root, did, "rsim.json")
        if os.path.isfile(p):
            try:
                info = json.load(open(p, encoding="utf-8"))
                if "run" not in info:                    # dash importe avant l'enchainement auto des ecrans
                    ds = json.load(open(os.path.join(root, did, "dash.json"), encoding="utf-8"))
                    info.update(auto_screens(ds.get("screens") or []))
                    info.pop("main", None)
                    with open(p, "w", encoding="utf-8") as f:
                        json.dump(info, f, ensure_ascii=False, indent=1)
                res.append(info)
            except Exception:
                pass
    return res


ALL = "Tous les jeux"
GAMES = [ALL, "AC Rally", "ACC", "Assetto Corsa", "AC EVO", "Le Mans Ultimate", "AMS2", "RaceRoom"]


def guess_game(*names):
    """Jeu probable d'un dash SimHub d'apres son nom / dossier (sinon "Autres")."""
    n = " ".join(x or "" for x in names).lower().replace("-", "_").replace(" ", "_")
    if "rally" in n or n.startswith("acr_") or "_acr_" in n or re.search(r"(^|_)(r5|r4|rally\d|wrc|s1600|gr_?a)(_|$)", n): return "AC Rally"
    if "evo" in n.split("_") or "acevo" in n: return "AC EVO"
    if n.startswith("acc_") or "_acc_" in n or "competizione" in n: return "ACC"
    if "lmu" in n or "le_mans" in n or "lemans" in n: return "Le Mans Ultimate"
    if "ams2" in n or "automobilista" in n: return "AMS2"
    if "r3e" in n or "raceroom" in n: return "RaceRoom"
    if n.startswith("ac_") or "assetto" in n: return "Assetto Corsa"
    return "Autres"


def set_game(root, did, game):
    p = os.path.join(root, os.path.basename(did), "rsim.json")
    info = json.load(open(p, encoding="utf-8"))
    info["games"] = [game] if game and game not in ("Autres", ALL) else []
    info["gameLabel"] = game or "Autres"                 # rangement dans le panneau
    info["gameSet"] = True                               # choisi a la main (meme "Autres")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    return info


def profiles(root):
    """Un profil RSIM par dash SimHub : les ecrans s'enchainent tout seuls (avant le depart -> speciale, jeu ferme -> attente)."""
    out = []
    for info in load_all(root):
        out.append({"id": "sh:%s" % info["id"], "name": info["title"], "family": "simhub", "theme": {"sh": info["id"]},
                    "cat": "Dashs SimHub", "aspect": "16:9", "games": info.get("games") or [], "match": info.get("match") or [],
                    "game": info.get("gameLabel") or (info.get("games") or [None])[0] or ("Autres" if info.get("gameSet") else guess_game(info["id"], info["title"]))})
        if info.get("mode"):                              # module force dans rsim.json : "rally" / "gt3" / "both"
            out[-1]["mode"] = info["mode"]
    return out



# ---- reinstaller ses dashs SimHub : dossier de SimHub (DashTemplates), fichiers .simhubdash du PC, sauvegarde RSC
def _home():
    return os.path.expanduser("~")


def find_sources(root):
    """Liste ce qu'on peut (re)importer : [{key, title, src, kind, have}]."""
    have = set(os.listdir(root)) if os.path.isdir(root) else set()
    out, seen = [], set()

    def add(key, title, src, kind):
        if key in seen:
            return
        seen.add(key)
        out.append({"key": key, "title": title, "src": src, "kind": kind, "have": slug(title) in have})
    # 1. SimHub installe : chaque dossier de DashTemplates = un dash
    bases = []
    for env in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432"):
        if os.environ.get(env):
            bases.append(os.path.join(os.environ[env], "SimHub"))
    for drv in "CDEFG":
        bases += [drv + r":\SimHub", drv + r":\Program Files (x86)\SimHub", drv + r":\Program Files\SimHub", drv + r":\Jeux\SimHub", drv + r":\Games\SimHub"]
    for b in bases:
        dt = os.path.join(b, "DashTemplates")
        if not os.path.isdir(dt):
            continue
        for did in sorted(os.listdir(dt)):
            f = os.path.join(dt, did)
            try:
                if os.path.isdir(f) and any(n.lower().endswith(".djson") for n in os.listdir(f)):
                    add("dir:" + os.path.normcase(f), did, f, "SimHub")
            except OSError:
                pass
    # 2. fichiers .simhubdash rangés sur le PC (Téléchargements, Bureau, Documents)
    h = _home()
    for top in ("Downloads", "Desktop", "Documents", "OneDrive\\Bureau", "OneDrive\\Desktop", "OneDrive\\Documents", "Téléchargements"):
        d0 = os.path.join(h, top)
        if not os.path.isdir(d0):
            continue
        for dp, dn, fn in os.walk(d0):
            if dp[len(d0):].count(os.sep) >= 3:
                dn[:] = []
            dn[:] = [x for x in dn if not x.startswith(".") and x.lower() not in ("node_modules", "simhub")]
            for n in fn:
                if n.lower().endswith(".simhubdash"):
                    add("file:" + os.path.normcase(os.path.join(dp, n)), n[:-11], os.path.join(dp, n), "Fichier")
    # 3. sauvegarde RSC (Documents\RSC_sauvegarde\*.zip qui contiennent simhub/<dash>/rsim.json)
    sv = os.path.join(h, "Documents", "RSC_sauvegarde")
    if os.path.isdir(sv):
        for n in sorted(os.listdir(sv), reverse=True):
            if not n.lower().endswith(".zip"):
                continue
            try:
                z = zipfile.ZipFile(os.path.join(sv, n))
                for m in z.namelist():
                    pm = m.replace("\\", "/").split("/")
                    if len(pm) >= 3 and pm[-1] == "rsim.json" and pm[-3].lower() == "simhub":
                        try:
                            t = json.loads(z.read(m).decode("utf-8-sig")).get("title") or pm[-2]
                        except Exception:
                            t = pm[-2]
                        add("bak:" + pm[-2], t, os.path.join(sv, n) + "|" + "/".join(pm[:-1]), "Sauvegarde")
            except Exception:
                pass
    return out


def import_source(root, src, kind):
    """Importe une source de find_sources. Renvoie la fiche rsim.json."""
    if kind == "Sauvegarde":
        zp, pre = src.split("|", 1)
        z = zipfile.ZipFile(zp)
        did = pre.rsplit("/", 1)[-1]
        out = os.path.join(root, did)
        for m in z.namelist():
            mm = m.replace("\\", "/")
            if mm.startswith(pre + "/") and not mm.endswith("/"):
                fp = os.path.normpath(os.path.join(out, mm[len(pre) + 1:]))
                if not fp.startswith(os.path.normpath(out)):
                    continue
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                with open(fp, "wb") as f:
                    f.write(z.read(m))
        return json.load(open(os.path.join(out, "rsim.json"), encoding="utf-8"))
    if kind == "SimHub":                                   # dossier de SimHub -> zip en memoire
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for dp, dn, fn in os.walk(src):
                for n in fn:
                    fp = os.path.join(dp, n)
                    z.write(fp, os.path.relpath(fp, os.path.dirname(src)))
        return convert(buf.getvalue(), root, name=os.path.basename(src))
    with open(src, "rb") as f:
        return import_any(f.read(), root, fname=os.path.basename(src))[0][0]

if __name__ == "__main__":
    import sys
    print(convert(open(sys.argv[1], "rb").read(), sys.argv[2], match=sys.argv[3:] or None))
