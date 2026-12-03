"""RSIM - lecture / ecriture des preréglages de base MOZA Pit House (fichiers .mzpreset).
Pit House range ses preréglages de base dans Documents/MOZA Pit House/Presets/Motor/ :
un .mzpreset = une archive zip avec preset.json ({id, name, devices, deviceParams}) + metadata.json.
(Anciennes versions : .json nu, parfois dans Documents/MOZA Pit House/PresetLibrary/.)
On ne modifie jamais un preréglage existant : l'export cree un nouveau fichier a partir d'un modele
de l'utilisateur et ne touche qu'aux cles deja presentes dans ce modele (aucune cle inventee).
"""
import io
import json
import os
import re
import uuid
import zipfile


def _docs():
    out = []
    try:
        import winreg                                  # dossier Documents reel (redirection OneDrive)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            out.append(os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0]))
    except Exception:
        pass
    home = os.path.expanduser("~")
    out += [os.path.join(home, "Documents"), os.path.join(home, "OneDrive", "Documents"), os.path.join(home, "OneDrive", "Documenti")]
    return [d for i, d in enumerate(out) if d and d not in out[:i]]


def dirs():
    """Dossiers de preréglages de base trouves (le premier = celui de Pit House 1.4)."""
    res = []
    for d in _docs():
        for sub in (("Presets", "Motor"), ("PresetLibrary",)):
            p = os.path.join(d, "MOZA Pit House", *sub)
            if os.path.isdir(p):
                res.append(p)
    return res


def _read(path):
    with open(path, "rb") as f:
        raw = f.read()
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            return json.loads(z.read("preset.json").decode("utf-8-sig"))
    return json.loads(raw.decode("utf-8-sig"))


def listing():
    out, seen = [], set()
    for d in dirs():
        for root, _ds, fs in os.walk(d):
            for fn in fs:
                if not fn.lower().endswith((".mzpreset", ".json")) or fn.lower() in ("favorites.json",):
                    continue
                p = os.path.join(root, fn)
                try:
                    j = _read(p)
                except Exception:
                    continue
                if not isinstance(j, dict) or not isinstance(j.get("deviceParams"), dict) or p in seen:
                    continue
                seen.add(p)
                out.append({"file": os.path.relpath(p, d), "dir": d, "name": j.get("name") or fn, "id": j.get("id"),
                            "devices": j.get("devices") or [], "params": j["deviceParams"], "mtime": int(os.path.getmtime(p))})
    out.sort(key=lambda x: -x["mtime"])
    return {"dirs": dirs(), "presets": out}


def _find(file):
    for d in dirs():
        p = os.path.normpath(os.path.join(d, file))
        if p.startswith(os.path.normpath(d) + os.sep) and os.path.isfile(p):
            return d, p
    return None, None


def export(name, params, template):
    """Nouveau preréglage = copie du modele (un de tes preréglages Pit House) avec les valeurs RSIM."""
    name = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|]+', " ", str(name or ""))).strip()[:60] or "RSIM"
    d, src = _find(template or "")
    if not src:
        lst = [x for x in listing()["presets"] if x["file"].lower().endswith(".mzpreset")]
        if not lst:
            raise ValueError("Aucun preréglage Pit House trouvé sur ce PC : enregistre d'abord un préréglage dans Pit House (disquette), puis réessaie.")
        d, src = _find(lst[0]["file"])
    j = _read(src)
    dp = dict(j.get("deviceParams") or {})
    changed = {}
    for k, v in (params or {}).items():
        if k in dp and not isinstance(dp[k], (dict, list)):     # seulement les cles connues du modele
            if isinstance(dp[k], bool):
                v = bool(v)
            elif isinstance(dp[k], int) and not isinstance(dp[k], bool):
                v = int(round(float(v)))
            elif isinstance(dp[k], float):
                v = float(v)
            else:
                continue
            if dp[k] != v:
                changed[k] = [dp[k], v]
            dp[k] = v
    j.update(id=str(uuid.uuid4()), name=name, deviceParams=dp)
    folder = os.path.dirname(src)
    ext = ".mzpreset" if src.lower().endswith(".mzpreset") else ".json"
    dst, n = os.path.join(folder, name + ext), 2
    while os.path.exists(dst):
        dst, n = os.path.join(folder, "%s (%d)%s" % (name, n, ext)), n + 1
    data = json.dumps(j, ensure_ascii=False, indent=2).encode("utf-8")
    if ext == ".mzpreset":
        buf = io.BytesIO()
        with zipfile.ZipFile(src) as zi, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zo:
            for it in zi.infolist():
                zo.writestr(it, data if it.filename == "preset.json" else zi.read(it.filename))
        data = buf.getvalue()
    with open(dst, "wb") as f:
        f.write(data)
    return {"ok": True, "file": os.path.basename(dst), "folder": folder, "changed": changed, "template": j.get("name")}
