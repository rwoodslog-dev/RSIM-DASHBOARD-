# Carte GPS du CarPlay : le PC va chercher OpenStreetMap (Overpass) et les tuiles (plan / sombre / satellite)
# pour le telephone, et les garde en cache sur le disque (marche ensuite meme sans internet).
import hashlib
import os
import threading
import urllib.request
from urllib.parse import urlencode

UA = "RSIM-Dash/1.0 (carte circuit)"
OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
            "https://maps.mail.ru/osm/tools/overpass/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]
STYLES = {"plan": "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}@2x.png",
          "sombre": "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}@2x.png",
          "satellite": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"}


class GeoNet:
    def __init__(self, base):
        self.dir = os.path.join(base, "cache", "carte")
        self.lock = threading.Semaphore(6)
        self.last_err = ""

    def _get(self, url, data=None, timeout=30):
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()

    def overpass(self, q):
        """Requete Overpass (JSON brut). Cache disque par requete. None si aucun serveur ne repond."""
        h = hashlib.sha1(q.encode()).hexdigest()[:20]
        fp = os.path.join(self.dir, "osm", h + ".json")
        if os.path.isfile(fp) and os.path.getsize(fp) > 20:
            with open(fp, "rb") as f:
                return f.read()
        body = urlencode({"data": q}).encode()
        for u in OVERPASS:
            try:
                b = self._get(u, body, 60)
                if b[:1] == b"{":
                    os.makedirs(os.path.dirname(fp), exist_ok=True)
                    with open(fp, "wb") as f:
                        f.write(b)
                    self.last_err = ""
                    return b
            except Exception as e:
                self.last_err = "%s : %s" % (u.split("/")[2], e)
        return None

    def tile(self, sty, z, x, y):
        """Tuile image (bytes, type) ou (None, None)."""
        if sty not in STYLES or not (0 <= z <= 20) or not (0 <= x < 2 ** z) or not (0 <= y < 2 ** z):
            return None, None
        ext = "jpg" if sty == "satellite" else "png"
        fp = os.path.join(self.dir, sty, str(z), str(x), "%d.%s" % (y, ext))
        if os.path.isfile(fp) and os.path.getsize(fp) > 100:
            with open(fp, "rb") as f:
                return f.read(), "image/" + ("jpeg" if ext == "jpg" else "png")
        url = STYLES[sty].replace("{s}", "abcd"[(x + y) % 4]).replace("{z}", str(z)).replace("{x}", str(x)).replace("{y}", str(y))
        with self.lock:
            try:
                b = self._get(url, None, 15)
            except Exception as e:
                self.last_err = "tuiles : %s" % e
                return None, None
        if len(b) < 100:
            return None, None
        try:
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            with open(fp, "wb") as f:
                f.write(b)
        except Exception:
            pass
        return b, "image/" + ("jpeg" if ext == "jpg" else "png")
