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
