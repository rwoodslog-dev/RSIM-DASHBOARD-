# -*- coding: utf-8 -*-
"""Fabrique la copie publique « RSC Dashboard » (dossier a publier dans le depot GitHub RSC-Dashboard).

    python tools/make_public.py <dossier_destination> [dashs_retires.json]

Copie separee de l'appli privee, sans ce qui reste a Remi :
  - pas de Pacenote Pal (« Ma voix pour Pacenote Pal », outils de patch, voix enregistrees) ;
  - pas de « Assembler la derniere video » (montage camera du telephone) ;
  - pas d'images extraites des jeux ni de logos de marques (photos de speciales, logos voitures / sponsors) ;
  - les dashs de base retires dans le panneau « Trier les dashs de base » (dashs_retires.json) ne sont pas copies.
Ajoute le README, le workflow GitHub qui fabrique l'APK + la version Windows a chaque version (tag vX.Y.Z).
Relancer ce script ecrase les fichiers de la copie, mais ne touche pas a son .git.
"""
import json
import os
import shutil
import subprocess
import sys

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

EXCLURE = (                                    # chemins (debut) jamais copies dans la version publique
    "tools/pacenote_pal/", "tools/_", "tools/acr_probe.py", "tools/build_r3e_catalog.py", "tools/build_circuit_assets.py",
    "tools/make_circuits.py", "tools/make_public.py", "tools/setup_rsim.py", "tools/make_setup.py", "tools/pithouse_presets.py",
    "web/notes.html", "web/pnrec.js", "web/circuits/", "web/img/", "demo/telemetry/pacenotes/",
    "RECAP_RSIM.md", "r3e-voice.patch", "creer_setup_ami.bat", "creer_raccourcis.bat", "ranger.bat", "build_exe.bat",
    ".github/", "README.md",
)
GARDER_IMG = ("web/img/cadres/", "web/img/rsc_logo.png", "web/img/rsc_logo_w.png", "web/img/car-top.png")


def tracked():
    out = subprocess.run(["git", "-C", SRC, "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
    return [f for f in out if f]


def keep(f):
    if f.startswith(GARDER_IMG):
        return True
    return not f.startswith(EXCLURE)


def patch(path, pairs):
    with open(path, encoding="utf-8", newline="") as fh:
        s = fh.read()
    for a, b in pairs:
        if a not in s:
            raise SystemExit("motif introuvable dans %s : %s" % (path, a[:70]))
        s = s.replace(a, b)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(s)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    dst = os.path.abspath(sys.argv[1])
    retires = set()
    if len(sys.argv) > 2 and os.path.isfile(sys.argv[2]):
        retires = set(json.load(open(sys.argv[2], encoding="utf-8")))
    os.makedirs(dst, exist_ok=True)
    for name in os.listdir(dst):                # on repart propre (sauf l'historique git de la copie)
        if name != ".git":
            p = os.path.join(dst, name)
            shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    n = 0
    for f in tracked():
        if not keep(f):
            continue
        data = subprocess.run(["git", "-C", SRC, "show", "HEAD:" + f], capture_output=True, check=True).stdout   # version enregistree (pas les essais en cours)
        os.makedirs(os.path.dirname(os.path.join(dst, f)) or dst, exist_ok=True)
        with open(os.path.join(dst, f), "wb") as fh:
            fh.write(data)
        n += 1

    # dashs de base retires
    cars = json.load(open(os.path.join(dst, "cars.json"), encoding="utf-8"))
    avant = len(cars.get("profiles", []))
    cars["profiles"] = [p for p in cars.get("profiles", []) if p.get("id") not in retires]
    ok = {p["id"] for p in cars["profiles"]}
    for k, v in list(cars.get("defaults", {}).items()):       # dash par defaut retire -> un dash garde
        if v not in ok:
            alts = (["d169_rally", "rally_generic"] if "rally" in k.lower() else []) + ["gt3_generic", "universal", "d169_minimal"]
            cars["defaults"][k] = next((a for a in alts if a in ok), next(iter(sorted(ok)), v))
    json.dump(cars, open(os.path.join(dst, "cars.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for d in ("dashboards", "buttonboxes"):
        for fn in os.listdir(os.path.join(dst, d)) if os.path.isdir(os.path.join(dst, d)) else []:
            if "custom:" + os.path.splitext(fn)[0] in retires:
                os.remove(os.path.join(dst, d, fn))

    # pages : sans Pacenote Pal, sans « Assembler »
    for page in ("web/index.html", "web/dash_home.html"):
        p = os.path.join(dst, page)
        with open(p, encoding="utf-8", newline="") as fh:
            lines = fh.read().split("\n")
        with open(p, "w", encoding="utf-8", newline="") as fh:
            fh.write("\n".join(l for l in lines if 'href="notes.html"' not in l))
    patch(os.path.join(dst, "web/videos.html"), [
        ('if (!v.recording && phoneCam(v)) {', 'if (false && !v.recording && phoneCam(v)) {   /* version publique : pas d\'assemblage */'),
        ('$("asmBox").style.display = last ? "block" : "none";', '$("asmBox").style.display = "none";   /* version publique */'),
    ])
    # appli Android publique : identifiant a part (s'installe a cote de l'appli privee)
    patch(os.path.join(dst, "app-android/capacitor.config.json"), [('"appId": "com.rsim33.rsim"', '"appId": "com.rallysimcrew.rscdashboard"')])

    # fichiers propres a la version publique
    pub = os.path.join(SRC, "tools", "public")
    for root, _, files in os.walk(pub):
        for fn in files:
            rel = os.path.relpath(os.path.join(root, fn), pub)
            os.makedirs(os.path.dirname(os.path.join(dst, rel)) or dst, exist_ok=True)
            shutil.copy2(os.path.join(root, fn), os.path.join(dst, rel))
    # site GitHub Pages (docs/) : la page « Dashs en ligne » + ce qu'il lui faut
    docs = os.path.join(dst, "docs")
    os.makedirs(os.path.join(docs, "img"), exist_ok=True)
    os.makedirs(os.path.join(docs, "fonts", "rsc"), exist_ok=True)
    shutil.copy2(os.path.join(dst, "web", "enligne.html"), os.path.join(docs, "index.html"))
    for f in ("rsc-config.js", "rsc.css", "icon-192.png", "img/rsc_logo.png", "img/rsc_logo_w.png"):
        shutil.copy2(os.path.join(dst, "web", f), os.path.join(docs, f))
    for f in os.listdir(os.path.join(dst, "web", "fonts", "rsc")):
        shutil.copy2(os.path.join(dst, "web", "fonts", "rsc", f), os.path.join(docs, "fonts", "rsc", f))
    open(os.path.join(docs, ".nojekyll"), "w").close()
    print("Copie publique : %d fichiers -> %s (dashs de base : %d gardes / %d)" % (n, dst, len(cars["profiles"]), avant))


if __name__ == "__main__":
    main()
