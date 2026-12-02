"""RSIM-Setup.exe : installe RSIM Dash sur un autre PC (sans droits administrateur).
Contenu embarque : rsim_pack.zip (fait par tools/make_setup.py). Installe dans %LOCALAPPDATA%\\Programs\\RSIM,
garde les reglages deja presents (reinstallation = mise a jour), cree les raccourcis Bureau + menu Demarrer, lance RSIM."""
import ctypes, os, subprocess, sys, time, zipfile

APP = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Programs", "RSIM")
KEEP = {"assignments.json", "live_pages.json"}          # reglages de l'utilisateur : pas ecrases a la mise a jour


def box(msg, title="RSIM Dash", flags=0x40):
    try:
        return ctypes.windll.user32.MessageBoxW(None, msg, title, flags)
    except Exception:
        print(msg)
        return 1


def shortcut(path, target, workdir, icon):
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%s');$s.TargetPath='%s';$s.WorkingDirectory='%s';"
          "$s.IconLocation='%s';$s.Save()") % (path.replace("'", "''"), target.replace("'", "''"), workdir.replace("'", "''"), icon.replace("'", "''"))
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000)


def main():
    src = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "rsim_pack.zip")
    if box("Installer RSIM Dash sur ce PC ?\n\nDossier : %s\n\nRSIM se lancera tout seul à la fin." % APP, flags=0x21) != 1:
        return
    subprocess.run(["taskkill", "/f", "/im", "RSIM.exe"], capture_output=True, creationflags=0x08000000)   # mise a jour : RSIM ouvert
    time.sleep(1)
    os.makedirs(APP, exist_ok=True)
    try:
        with zipfile.ZipFile(src) as z:
            for it in z.infolist():
                dst = os.path.join(APP, it.filename)
                if it.filename in KEEP and os.path.exists(dst):
                    continue
                z.extract(it, APP)
    except Exception as e:
        box("Installation impossible :\n%s\n\nFerme RSIM s'il est ouvert, puis relance l'installation." % e, flags=0x10)
        return
    exe, ico = os.path.join(APP, "RSIM.exe"), os.path.join(APP, "rsim.ico")
    desk = os.path.join(os.path.expanduser("~"), "Desktop")
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders")
        desk = winreg.QueryValueEx(k, "Desktop")[0]
    except Exception:
        pass
    start = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs")
    for d in (desk, start):
        if os.path.isdir(d):
            shortcut(os.path.join(d, "RSIM.lnk"), exe, APP, ico)
    box("RSIM Dash est installé ✔\n\n"
        "• Raccourci « RSIM » sur le Bureau.\n"
        "• Si Windows demande l'accès réseau (pare-feu), coche « Réseaux privés » et autorise : c'est ce qui permet au téléphone de se connecter.\n"
        "• Sur le téléphone : installe l'APK RSIM, même Wi-Fi que le PC, puis « Rechercher le PC ».\n\n"
        "RSIM va se lancer.")
    subprocess.Popen([exe], cwd=APP)


if __name__ == "__main__":
    main()
