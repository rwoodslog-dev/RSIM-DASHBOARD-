"""Ecrit web/version.json : numero de version (= nombre de commits), date et journal des dernieres mises a jour.
Utilise par les builds GitHub (site de test + APK). Usage : python3 tools/version.py [web/version.json]"""
import json, subprocess, sys, datetime
out = sys.argv[1] if len(sys.argv) > 1 else "web/version.json"
git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
n = int(git("rev-list", "--count", "HEAD") or 0)
log = []
for i, l in enumerate(git("log", "-25", "--format=%cI|%h|%s").splitlines()):
    d, h, m = (l.split("|", 2) + ["", ""])[:3]
    log.append({"b": n - i, "d": d, "h": h, "m": m})
v = {"build": n, "sha": git("rev-parse", "--short", "HEAD"), "date": log[0]["d"] if log else datetime.datetime.utcnow().isoformat(), "log": log}
json.dump(v, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("version", n, v["sha"])
