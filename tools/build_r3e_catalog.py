# Catalogue officiel RaceRoom (voitures, categories, circuits + traces) -> web/catalogue_r3e.json
# Source : r3e-data.json publie par Sector3 Studios (github.com/sector3studios/r3e-spectator-overlay).
# Les photos ne sont pas copiees : l'appli les affiche depuis les serveurs RaceRoom quand le telephone est en ligne.
import json, os, re, urllib.request
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
UA = {"User-Agent": "Mozilla/5.0 RSIM-Dash"}
get = lambda u, t=60: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
d = json.loads(get("https://raw.githubusercontent.com/sector3studios/r3e-spectator-overlay/master/r3e-data.json").read())
cls = {str(k): v.get("Name", "") for k, v in d["classes"].items()}
cars = []
for k, c in d["cars"].items():
    if not c.get("Name"):
        continue
    cars.append({"id": c["Id"], "n": c["Name"], "b": c.get("BrandName", ""), "c": cls.get(str(c.get("Class")), ""), "l": c.get("DefaultLivery")})
cars.sort(key=lambda x: (x["b"].lower(), x["n"].lower()))
tracks = []
for k, t in d["tracks"].items():
    lays = [{"id": l["Id"], "n": l.get("Name", "")} for l in t.get("layouts", [])] if isinstance(t.get("layouts"), list) else []
    if not lays:
        lays = [{"id": l["Id"], "n": l.get("Name", "")} for l in d.get("layouts", {}).values() if l.get("Track") == t["Id"]]
    tracks.append({"id": t["Id"], "n": t.get("Name", ""), "lay": lays})
tracks.sort(key=lambda x: x["n"].lower())
# quelle adresse d'image la boutique accepte (essai sur une voiture et un circuit)
img = {}
c0, t0 = cars[0], tracks[0]
for kind, ident in (("car", c0["l"] or c0["id"]), ("car_id", c0["id"]), ("track", t0["id"]), ("layout", (t0["lay"] or [{"id": 0}])[0]["id"])):
    for size in ("small", "big", "thumb"):
        u = "https://game.raceroomracing.com/store/image_redirect?id=%s&size=%s" % (ident, size)
        try:
            r = get(u, 30)
            ok = (r.headers.get("content-type") or "").startswith("image")
            img.setdefault(kind, []).append({"size": size, "ok": ok, "type": r.headers.get("content-type"), "final": r.geturl()[:160]})
        except Exception as e:
            img.setdefault(kind, []).append({"size": size, "err": str(e)[:120]})
out = {"v": 1, "source": "r3e-data.json (Sector3 Studios)", "classes": sorted(set(c["c"] for c in cars if c["c"])), "cars": cars, "tracks": tracks, "imgprobe": img}
json.dump(out, open(os.path.join(ROOT, "web", "catalogue_r3e.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(cars), "voitures", len(tracks), "circuits", json.dumps(img)[:800])
