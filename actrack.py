"""RSIM - vrai trace d'un circuit Assetto Corsa, lu dans le jeu (content/tracks/<id>[/<variante>]/ai/fast_lane.ai).
x, z du monde = posX / posZ de la telemetrie : le GPS / la carte marchent tout de suite, sans avoir a rouler un tour."""
import glob
import os
import re
import struct

_CACHE = {}


def fast_lane(ac_dir, tid, layout="", want_len=0):
    """layout vide : racine + toutes les variantes ; on garde celle dont la longueur est la plus proche de want_len (m)."""
    if not ac_dir or not re.match(r"^[\w.-]+$", tid or "") or (layout and not re.match(r"^[\w.-]+$", layout)):
        return None
    key = (ac_dir, tid, layout, round(want_len or 0))
    if key in _CACHE:
        return _CACHE[key]
    base = os.path.join(ac_dir, "content", "tracks", tid)
    cands = [os.path.join(base, layout, "ai", "fast_lane.ai")] if layout else \
        [os.path.join(base, "ai", "fast_lane.ai")] + sorted(glob.glob(os.path.join(base, "*", "ai", "fast_lane.ai")))
    best = None
    for f in cands:
        try:
            with open(f, "rb") as fh:
                b = fh.read()
            ver, n = struct.unpack_from("<ii", b, 0)
            if n < 20 or 16 + n * 20 > len(b):
                continue
            pts = [struct.unpack_from("<fff", b, 16 + i * 20) for i in range(n)]
            ln = struct.unpack_from("<f", b, 16 + (n - 1) * 20 + 12)[0]
            if not (100 < ln < 40000) or any(abs(pts[i][0] - pts[i - 1][0]) + abs(pts[i][2] - pts[i - 1][2]) > 80 for i in range(1, n, max(1, n // 200))):
                continue                            # format inattendu : on n'affiche pas n'importe quoi
        except (OSError, struct.error, ValueError):
            continue
        step = max(1, n // 1500)
        r = {"pts": [[round(p[0], 1), round(p[2], 1)] for p in pts[::step]], "len": round(ln), "done": 1, "src": "ai",
             "layout": os.path.basename(os.path.dirname(os.path.dirname(f))) if f != cands[0] or layout else ""}
        if not want_len:
            best = r
            break
        if best is None or abs(r["len"] - want_len) < abs(best["len"] - want_len):
            best = r
    _CACHE[key] = best
    return best


def _num(s, pos="NE", neg="SW"):
    """« 50.3356 N », « 6°56'51"E », « -6.94 », « lat 50.33 » -> float (None si illisible)."""
    s = re.sub(r"LAT(ITUDE)?|LON(GITUDE)?|LNG", " ", str(s or "").strip().upper())
    sign = -1 if re.search(r"(^|[^A-Z])[%s]([^A-Z]|$)" % neg, s) else 1
    m = re.findall(r"[-+]?\d+(?:[.,]\d+)?", s)
    if not m:
        return None
    v = [float(x.replace(",", ".")) for x in m]
    d = abs(v[0]) + (v[1] / 60 if len(v) > 1 and "°" in s else 0) + (v[2] / 3600 if len(v) > 2 and "°" in s else 0)
    if v[0] < 0:
        sign = -1
    return sign * d


def geo(ac_dir, tid):
    """Coordonnees GPS du circuit (ui_track.json : geotags) -> {lat, lon, name, city, country} ou None."""
    if not ac_dir or not re.match(r"^[\w.-]+$", tid or ""):
        return None
    base = os.path.join(ac_dir, "content", "tracks", tid, "ui")
    for f in [os.path.join(base, "ui_track.json")] + sorted(glob.glob(os.path.join(base, "*", "ui_track.json"))):
        try:
            raw = open(f, "rb").read().decode("utf-8-sig", "replace")
        except OSError:
            continue
        g = re.search(r'"geotags"\s*:\s*\[([^\]]*)\]', raw)
        if not g:
            continue
        tags = re.findall(r'"([^"]*)"', g.group(1)) or g.group(1).split(",")
        lat = lon = None
        for t in tags:
            T = t.upper().strip()
            if lat is None and ("LAT" in T or T.endswith(("N", "S"))):
                lat = _num(t, "N", "S")
            elif lon is None and ("LON" in T or "LNG" in T or T.endswith(("E", "W", "O"))):
                lon = _num(t, "E", "WO")
        if (lat is None or lon is None) and len(tags) >= 2:
            lat, lon = _num(tags[0], "N", "S"), _num(tags[1], "E", "WO")
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        out = {"lat": round(lat, 6), "lon": round(lon, 6)}
        for k in ("name", "city", "country"):
            m = re.search(r'"%s"\s*:\s*"([^"]*)"' % k, raw)
            if m:
                out[k] = m.group(1).strip()
        return out
    return None
