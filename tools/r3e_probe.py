# Sonde : format des donnees de la boutique RaceRoom (voitures + circuits) pour le catalogue de l'appli.
import json, urllib.request
out = {}
H = [{"User-Agent": "Mozilla/5.0 RSIM-Dash"},
     {"User-Agent": "Mozilla/5.0 RSIM-Dash", "Accept": "application/json", "X-Requested-With": "XMLHttpRequest"}]
for u in ["https://game.raceroomracing.com/store/cars/?json", "https://game.raceroomracing.com/store/tracks/?json",
          "https://game.raceroomracing.com/store/cars/", "https://game.raceroomracing.com/store/tracks/",
          "https://raw.githubusercontent.com/sector3studios/r3e-spectator-overlay/master/r3e-data.json"]:
    for i, h in enumerate(H):
        k = "%s #%d" % (u, i)
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=60)
            b = r.read().decode("utf-8", "replace")
            out[k] = {"status": r.status, "type": r.headers.get("content-type"), "len": len(b), "head": b[:4000]}
            try:
                j = json.loads(b)
                out[k]["keys"] = list(j)[:30] if isinstance(j, dict) else "list %d" % len(j)
            except Exception:
                pass
        except Exception as e:
            out[k] = {"err": str(e)}
json.dump(out, open("tools/_r3e_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
