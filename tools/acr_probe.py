# Sonde ponctuelle : comment acrdaily.com cale ses traces ACR sur l'imagerie satellite (format de FITS).
import json, re, urllib.request, urllib.parse
UA = {"User-Agent": "RSIM-Dash (probe)"}
g = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8", "replace")
html = g("https://acrdaily.com/lab/map")
out = {"len": len(html)}
i = html.find("FITS=")
if i >= 0:
    fits = json.JSONDecoder().raw_decode(html[i + 5:])[0]
    out["names"] = list(fits)
    out["fits_sample"] = {k: fits[k] for k in list(fits)[:3]}
    out["fits_all"] = fits
out["toLL"] = [html[max(0, m.start() - 200):m.start() + 900] for m in re.finditer(r"function toLL|toLL=|tileLayer", html)][:4]
out["uses"] = [html[max(0, m.start() - 700):m.start() + 900] for m in re.finditer(r"FITS\[|FITS\.", html)][:4]
out["scripts"] = re.findall(r'<script[^>]*src="([^"]+)"', html)
for s in out["scripts"][:6]:
    try:
        js = g(urllib.parse.urljoin("https://acrdaily.com/lab/map", s))
        out.setdefault("js", {})[s] = [js[max(0, m.start() - 700):m.start() + 900] for m in re.finditer(r"FITS|fit\.|lat|lng", js)][:6]
    except Exception as e:
        out.setdefault("jserr", {})[s] = str(e)
n0 = (out.get("names") or [None])[0]
if n0:
    r = json.loads(g("https://acrdaily.com/api/route?track=" + urllib.parse.quote(n0)))
    out["route_keys"] = list(r) if isinstance(r, dict) else str(type(r))
    out["route_head"] = {k: (v[:5] if isinstance(v, list) else v) for k, v in r.items()} if isinstance(r, dict) else None
json.dump(out, open("tools/_acr_probe.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok")
