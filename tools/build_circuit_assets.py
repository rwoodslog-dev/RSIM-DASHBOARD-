# Integre dans l'appli, pour chaque circuit reel de web/circuits.json :
#  - sa position (Wikipedia, ou centre impose dans make_circuits.py),
#  - son trace reel (OpenStreetMap, routes highway=raceway, sans stands / karting) -> "osm" (coordonnees image 1500 x 1000),
#  - une vue satellite cadree sur ce trace -> web/circuits/<id>.jpg (Sentinel-2 cloudless 2016 par EOX, licence CC BY 4.0).
# Tourne sur GitHub (Actions > "Circuits : satellite + traces") : rien n'est telecharge par le telephone ensuite.
import io
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CJ = os.path.join(ROOT, "web", "circuits.json")
IMG = os.path.join(ROOT, "web", "circuits")
UA = {"User-Agent": "RSIM-Dash/1.0 (https://github.com/rwoodslog-dev ; outil de construction des vignettes circuits)"}
TILE = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg"
W, H = 900, 600


def get(url, data=None, tries=2, timeout=25):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=UA)
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception as e:
            print("   ! %s (%s)" % (url[:80], e))
            time.sleep(2 * (i + 1))
    return None


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return re.sub(r"[^a-z0-9]+", "_", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip("_")


def wiki(lang, q):
    b = get("https://%s.wikipedia.org/w/api.php?format=json&redirects=1&%s" % (lang, q))
    try:
        return sorted(json.loads(b)["query"]["pages"].values(), key=lambda p: p.get("index", 0))
    except Exception:
        return []


def coords(c):
    if c.get("c"):
        return c["c"]
    if c.get("w"):
        p = (wiki("fr", "action=query&prop=coordinates|langlinks&lllang=en&titles=" + urllib.parse.quote(c["w"])) or [{}])[0]
        if p.get("coordinates"):
            return [p["coordinates"][0]["lat"], p["coordinates"][0]["lon"]]
        if p.get("langlinks"):
            e = (wiki("en", "action=query&prop=coordinates&titles=" + urllib.parse.quote(p["langlinks"][0]["*"])) or [{}])[0]
            if e.get("coordinates"):
                return [e["coordinates"][0]["lat"], e["coordinates"][0]["lon"]]
    words = [w for w in norm(c["n"]).split("_") if len(w) > 3]
    for lang, extra in (("en", " race track"), ("fr", " circuit automobile"), ("pt", " autódromo")):
        for p in wiki(lang, "action=query&generator=search&gsrlimit=5&prop=coordinates&gsrsearch=" + urllib.parse.quote(c["n"] + extra)):
            if p.get("coordinates") and words and any(w in norm(p["title"]) for w in words):
                return [p["coordinates"][0]["lat"], p["coordinates"][0]["lon"]]
    return None


def box(c, km):
    dy = km / 111.32
    dx = km * 1.5 / (111.32 * math.cos(math.radians(c[0])))
    return [c[1] - dx, c[0] - dy, c[1] + dx, c[0] + dy]


SKIP = re.compile(r"pit|kart|paddock|drag|parking|service|test|skid|offroad|motocross|oval_infield", re.I)


def _keep(t):
    return t.get("highway") == "raceway" and t.get("area") != "yes" and not SKIP.search(json.dumps(t))


def raceways(b):
    """Routes « raceway » d'OpenStreetMap dans le cadre : Overpass, sinon l'API principale d'OSM (meme donnees)."""
    q = '[out:json][timeout:25];way["highway"="raceway"](%f,%f,%f,%f);out geom;' % (b[1], b[0], b[3], b[2])
    for ep in ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"):
        raw = get(ep, data=urllib.parse.urlencode({"data": q}).encode(), tries=1, timeout=30)
        if raw and raw.lstrip().startswith(b"{"):
            try:
                return [[(p["lat"], p["lon"]) for p in w["geometry"]] for w in json.loads(raw)["elements"]
                        if _keep(w.get("tags") or {}) and len(w.get("geometry") or []) > 1]
            except Exception:
                pass
        log("   overpass indisponible :", ep.split("/")[2])
    ways = {}
    _osm_api(b, ways, 0, time.time() + 120)
    return list(ways.values())


def _osm_api(b, ways, depth, deadline):
    """API OSM : trop de donnees dans le cadre (erreur 400) -> on le coupe en 4 (2 fois au plus, 2 min par circuit)."""
    import urllib.error
    import xml.etree.ElementTree as ET
    if time.time() > deadline:
        return
    raw = None
    try:
        req = urllib.request.Request("https://api.openstreetmap.org/api/0.6/map?bbox=%f,%f,%f,%f" % (b[0], b[1], b[2], b[3]), headers=UA)
        raw = urllib.request.urlopen(req, timeout=40).read()
    except urllib.error.HTTPError as e:
        if e.code != 400:
            log("   osm api : erreur", e.code)
            return
    except Exception as e:
        log("   osm api :", e)
        return
    if not raw or not raw.lstrip().startswith(b"<"):
        if depth >= 2:
            return
        mx_, my_ = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        for q in ([b[0], b[1], mx_, my_], [mx_, b[1], b[2], my_], [b[0], my_, mx_, b[3]], [mx_, my_, b[2], b[3]]):
            time.sleep(1)
            _osm_api(q, ways, depth + 1, deadline)
        return
    root = ET.fromstring(raw)
    nodes = {n.get("id"): (float(n.get("lat")), float(n.get("lon"))) for n in root.iter("node")}
    for w in root.iter("way"):
        t = {x.get("k"): x.get("v") for x in w.iter("tag")}
        if _keep(t) and w.get("id") not in ways:
            pts = [nodes[nd.get("ref")] for nd in w.iter("nd") if nd.get("ref") in nodes]
            if len(pts) > 1:
                ways[w.get("id")] = pts


mx = lambda lon, z: (lon + 180) / 360 * 256 * 2 ** z
my = lambda lat, z: (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * 256 * 2 ** z


def frame(c, km, ways):
    """Cadre (lon0, lat0, lon1, lat1) : le trace entier + 10 %, format 3:2. Sans trace : la taille de la base."""
    if not ways:
        return box(c, km)
    pts = [p for w in ways for p in w]
    z = 20
    xs, ys = [mx(p[1], z) for p in pts], [my(p[0], z) for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 1.12, (y1 - y0) * 1.12
    h = max(h, w / 1.5, 270)
    w = h * 1.5
    inv_x = lambda x: x / (256 * 2 ** z) * 360 - 180
    inv_y = lambda y: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / (256 * 2 ** z)))))
    return [inv_x(cx - w / 2), inv_y(cy + h / 2), inv_x(cx + w / 2), inv_y(cy - h / 2)]


def render(b, path):
    for z in range(16, 8, -1):
        if mx(b[2], z) - mx(b[0], z) <= W * 1.2:
            break
    x0, x1, y0, y1 = mx(b[0], z), mx(b[2], z), my(b[3], z), my(b[1], z)
    tx0, tx1, ty0, ty1 = int(x0 // 256), int(x1 // 256), int(y0 // 256), int(y1 // 256)
    canvas = Image.new("RGB", ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
    from concurrent.futures import ThreadPoolExecutor
    cells = [(tx, ty) for tx in range(tx0, tx1 + 1) for ty in range(ty0, ty1 + 1)]
    with ThreadPoolExecutor(12) as ex:                   # tuiles en parallele
        raws = list(ex.map(lambda c: get(TILE.format(z=z, x=c[0], y=c[1])), cells))
    for (tx, ty), raw in zip(cells, raws):
        if raw:
            canvas.paste(Image.open(io.BytesIO(raw)).convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
    crop = canvas.crop((int(x0 - tx0 * 256), int(y0 - ty0 * 256), int(x1 - tx0 * 256), int(y1 - ty0 * 256)))
    from PIL import ImageEnhance, ImageOps
    im = ImageOps.autocontrast(crop.resize((W, H), Image.LANCZOS), cutoff=1)       # Sentinel-2 est sombre : couleurs reelles ravivees
    im = ImageEnhance.Color(ImageEnhance.Brightness(im).enhance(1.12)).enhance(1.15)
    im.save(path, "JPEG", quality=80, optimize=True, progressive=True)


def project(ways, b):
    z = 20
    X0, X1, Y0, Y1 = mx(b[0], z), mx(b[2], z), my(b[3], z), my(b[1], z)
    out = []
    for w in ways:
        st = max(1, len(w) // 250)
        pts = w[::st] + ([w[-1]] if (len(w) - 1) % st else [])
        out.append([[round((mx(lon, z) - X0) / (X1 - X0) * 1500), round((my(lat, z) - Y0) / (Y1 - Y0) * 1000)] for lat, lon in pts])
    return out


# ------------------------------------------------------------------ speciales Assetto Corsa Rally (traces + calage satellite d'acrdaily.com)
ACR_KEEP = ("Alsace", "Greece", "Monte Carlo", "Wales", "Sweden")          # rallyes du jeu (pas les speciales de mods / evenements)
ACR_FR = [("Greece", "Grèce"), ("Monte Carlo", "Monte-Carlo"), ("Wales", "Pays de Galles"), ("Sweden", "Suède")]


def to_ll(fit, x, z):
    """Meme conversion que la carte satellite d'acrdaily : metres du jeu -> [lat, lon]."""
    k = fit.get("scale") or 1
    xm = (-x if fit.get("mirror") == "x" else x) * k
    zm = (-z if fit.get("mirror") == "z" else z) * k
    a = math.radians(fit["rotDeg"])
    e, n = xm * math.cos(a) - zm * math.sin(a), xm * math.sin(a) + zm * math.cos(a)
    return fit["lat"] + n / 111132.954, fit["lon"] + e / (111319.49 * math.cos(math.radians(fit["lat"])))


def acr(data):
    html = (get("https://acrdaily.com/lab/map") or b"").decode("utf-8", "replace")
    i = html.find("FITS=")
    if i < 0:
        print("! acrdaily : pas de FITS")
        return
    fits = json.JSONDecoder().raw_decode(html[i + 5:])[0]
    ids = []
    for name, fit in fits.items():
        if not fit.get("ok") or not name.startswith(ACR_KEEP):
            continue
        raw = get("https://acrdaily.com/api/route?track=" + urllib.parse.quote(name))
        try:
            route = json.loads(raw)["route"]
        except Exception:
            continue
        if len(route) < 10:
            continue
        ll = [to_ll(fit, p[0], p[1]) for p in route]
        fr = name
        for en, f in ACR_FR:
            fr = fr.replace(en, f, 1) if fr.startswith(en) else fr
        cid = "acr_" + norm(name)
        print("-", fr)
        b = frame(ll[0], 1, [ll])
        try:
            render(b, os.path.join(IMG, cid + ".jpg"))
        except Exception as e:
            print("   ! image :", e)
            continue
        data["circuits"][cid] = {"n": fr, "d": "rally", "img": 1, "osm": project([ll], b), "bb": [round(v, 6) for v in b], "geo": [round(ll[0][0], 5), round(ll[0][1], 5)],
                                 "a": sorted({norm(name), norm(fr), norm(name.split(" ", 1)[-1])}), "km": None}
        ids.append(cid)
    if ids:
        data["games"]["AC Rally"] = {"disc": "rally", "ids": ids}
        for k in [k for k, c in data["circuits"].items() if c.get("d") == "rally" and k not in ids]:
            del data["circuits"][k]                     # anciennes entrees « lieu » remplacees par les vraies speciales
    log("speciales ACR :", len(ids))


CACHE = os.path.join(ROOT, "tools", "_assets_cache.json")      # deja fait (reprise si le travail est interrompu)
LOG = []


def log(*a):
    t = " ".join(str(x) for x in a)
    print(t, flush=True)
    LOG.append(time.strftime("%H:%M:%S ") + t)


def checkpoint(data, cache, final=False):
    """Enregistre et pousse le travail deja fait (visible dans l'appli meme si la suite echoue)."""
    json.dump(data, open(CJ, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(cache, open(CACHE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    open(os.path.join(ROOT, "tools", "_assets_log.txt"), "w", encoding="utf-8").write("\n".join(LOG[-400:]))
    if os.environ.get("COMMIT"):
        import subprocess
        sh = lambda *c: subprocess.run(c, cwd=ROOT, capture_output=True, text=True)
        sh("git", "add", "web/circuits.json", "web/circuits", "tools/_assets_cache.json", "tools/_assets_log.txt")
        if sh("git", "diff", "--cached", "--quiet").returncode:
            sh("git", "commit", "-m", "Circuits : vues satellite et traces integres (auto%s)" % ("" if final else ", en cours"))
            for _ in range(3):
                sh("git", "pull", "--rebase", "origin", "main")
                if sh("git", "push").returncode == 0:
                    break


def main():
    only = set(sys.argv[1:])
    data = json.load(open(CJ, encoding="utf-8"))
    os.makedirs(IMG, exist_ok=True)
    try:
        cache = json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        cache = {}
    done = 0
    if not only or "acr" in only:
        if cache.get("_acr", {}).get("v") == 2 and all(os.path.isfile(os.path.join(IMG, i + ".jpg")) for i in cache["_acr"]["ids"]):
            data["circuits"] = {k: v for k, v in data["circuits"].items() if v.get("d") != "rally"}
            data["circuits"].update(cache["_acr"]["circuits"])
            data["games"]["AC Rally"] = {"disc": "rally", "ids": cache["_acr"]["ids"]}
            log("speciales ACR : reprises du cache")
        else:
            acr(data)
            ids = data["games"]["AC Rally"]["ids"]
            cache["_acr"] = {"v": 2, "ids": ids, "circuits": {i: data["circuits"][i] for i in ids if i in data["circuits"]}}
        checkpoint(data, cache)
    for cid, c in list(data["circuits"].items()):
        if cid in cache and "bb" in cache[cid] and (cache[cid].get("osm") or cache[cid].get("tries", 0) >= 2) and os.path.isfile(os.path.join(IMG, cid + ".jpg")) and not only:
            c.update(cache[cid])
            continue
        if c.get("f") or c.get("d") != "gt3" or (only and cid not in only):
            continue
        log("-", c["n"])
        g = coords(c)
        if not g:
            log("   pas de position", c["n"])
            continue
        c["geo"] = [round(g[0], 5), round(g[1], 5)]
        ways = raceways(box(g, max(1.6, (c.get("km") or 1.3) * 1.3)))
        time.sleep(4)
        b = frame(g, c.get("km") or 1.3, ways)
        try:
            render(b, os.path.join(IMG, cid + ".jpg"))
            c["img"] = 1
        except Exception as e:
            print("   ! image :", e)
            continue
        c["osm"] = project(ways, b) if ways else []
        c["bb"] = [round(v, 6) for v in b]
        log("ok", c["n"], "%d trace(s)" % len(c["osm"]))
        cache[cid] = dict({k: c[k] for k in ("geo", "img", "osm", "bb") if k in c}, tries=(cache.get(cid) or {}).get("tries", 0) + (0 if c["osm"] else 1))
        done += 1
        if done % 6 == 0:
            checkpoint(data, cache)
    data["assets"] = {"made": time.strftime("%Y-%m-%d"), "imagery": "Sentinel-2 cloudless 2016 by EOX IT Services GmbH (CC BY 4.0)",
                      "traces": "© OpenStreetMap contributors (ODbL)", "positions": "Wikipédia"}
    log("termine :", done, "nouveaux circuits")
    checkpoint(data, cache, final=True)


if __name__ == "__main__":
    main()
