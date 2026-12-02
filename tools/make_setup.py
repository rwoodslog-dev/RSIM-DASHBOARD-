"""Fabrique RSIM-Setup.exe (installateur pour un autre PC) a partir de CE dossier RSIM, sur le Bureau.
Embarque : RSIM.exe, pages web, dashs (SimHub inclus), button box, profils voitures + attributions.
N'embarque PAS tes donnees perso : telemetrie, voix, videos, photos, appareils, logs, sauvegardes.
Usage (dans C:\\rsim-dash) : creer_setup_ami.bat   (ou python tools\\make_setup.py)"""
import os, subprocess, sys, zipfile

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["RSIM.exe", "rsim.ico", "cars.json", "assignments.json", "live_pages.json", "tools/PresentMon.exe"]
DIRS = ["web", "simhub", "dashboards", "buttonboxes", "demo"]
SKIP_EXT = (".pyc", ".log", ".zip")
SKIP_NAMES = {"pack.json", "update.zip", "__pycache__"}


def main():
    os.chdir(BASE)
    if not os.path.isfile("RSIM.exe"):
        sys.exit("RSIM.exe introuvable : lance d'abord build_exe.bat")
    out = os.path.join(BASE, "build_setup")
    os.makedirs(out, exist_ok=True)
    zp = os.path.join(out, "rsim_pack.zip")
    n, size = 0, 0
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in FILES:
            if os.path.isfile(f):
                z.write(f, f); n += 1; size += os.path.getsize(f)
        for d in DIRS:
            for dp, dns, fns in os.walk(d):
                dns[:] = [x for x in dns if x not in SKIP_NAMES and not x.startswith(".")]
                for fn in fns:
                    if fn in SKIP_NAMES or fn.endswith(SKIP_EXT):
                        continue
                    p = os.path.join(dp, fn)
                    z.write(p, p.replace(os.sep, "/")); n += 1; size += os.path.getsize(p)
    print("Pack : %d fichiers, %.0f Mo (dashs SimHub : %s)" % (n, size / 1e6, "oui" if os.path.isdir("simhub") else "AUCUN"))
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders")
        desk = winreg.QueryValueEx(k, "Desktop")[0]
    except Exception:
        desk = os.path.join(os.path.expanduser("~"), "Desktop")
    sep = ";" if os.name == "nt" else ":"
    r = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed", "--name", "RSIM-Setup",
                        "--icon", "rsim.ico", "--add-data", zp + sep + ".", "--distpath", desk,
                        "--workpath", os.path.join(out, "work"), "--specpath", out, os.path.join("tools", "setup_rsim.py")])
    if r.returncode:
        sys.exit("ECHEC de la fabrication de l'installateur")
    print("\nTermine : RSIM-Setup.exe est sur le Bureau (%s)." % desk)


if __name__ == "__main__":
    main()
