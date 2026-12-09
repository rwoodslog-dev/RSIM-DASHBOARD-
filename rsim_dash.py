# RSIM Dash (leger) : UNE appli a lancer. Le dash de ta voiture sur le telephone (Wi-Fi), les macros vocales,
# et en AC Rally le copilote (notes du pack, ta voix, overlay aux styles RSIM). Rien d'autre.
# Meme agent que RSIM (memes dashs, meme port 8888 : l'appli du telephone ne change pas), en mode leger :
# pas d'ingenieur, pas de capture, pas d'enregistrement, pas d'overlays. Les dashs se creent / modifient dans RSIM (editeur),
# ils sont dans le meme dossier : RSIM Dash les voit tout de suite.
import os
import sys
import threading
import time
import urllib.request

os.environ["RSIM_LITE"] = "1"
BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
os.chdir(BASE)
sys.path.insert(0, BASE)
if sys.stdout is None or getattr(sys, "frozen", False):
    sys.stdout = sys.stderr = open(os.path.join(BASE, "rsim_dash.log"), "a", encoding="utf-8", buffering=1)
PORT = 8888


def running():
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % PORT, timeout=0.6).read(1)
        return True
    except Exception:
        return False


def main():
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RSIM.DashLite")
    except Exception:
        pass
    import server                         # noqa : PyInstaller embarque l'agent
    import telemetry, inputs, macros, shimport, ingenieur  # noqa: F401
    if not running():
        sys.argv = [sys.argv[0], "--no-browser", "--port", str(PORT)]
        threading.Thread(target=server.main, daemon=True).start()
        for _ in range(150):
            if running():
                break
            time.sleep(0.1)
    import rsim_notes                     # copilote AC Rally dans la meme appli (port 8899)
    nurl = rsim_notes.start_backend()
    url = "http://localhost:%d/dash_home.html" % PORT
    try:
        import webview
    except ImportError:
        import webbrowser
        webbrowser.open(url)
        while True:
            time.sleep(3600)
    go = rsim_notes.setup_overlay(webview, nurl) if nurl else None
    w = webview.create_window("RSIM Dash", url, width=900, height=780, background_color="#0E0F12")
    rsim_notes.allow_mic(w)
    webview.start(go) if go else webview.start()


if __name__ == "__main__":
    main()
