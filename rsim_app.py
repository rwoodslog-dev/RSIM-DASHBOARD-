# RSIM - appli PC (RSIM.exe) : lance l'agent sans fenetre CMD et affiche RSIM dans sa propre fenetre (pas Edge).
# Les fichiers .py / web / cars.json poses a cote de RSIM.exe sont utilises en priorite :
# les mises a jour continuent de se faire en remplacant juste les fichiers, sans recompiler l'exe.
import os
import sys
import threading
import time
import urllib.request

BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
os.chdir(BASE)
sys.path.insert(0, BASE)                  # les .py du dossier passent avant ceux integres a l'exe

LOG = open(os.path.join(BASE, "rsim.log"), "a", encoding="utf-8", buffering=1)
if sys.stdout is None or getattr(sys, "frozen", False):
    sys.stdout = sys.stderr = LOG          # pas de console : tout va dans rsim.log

PORT = 8890                                   # 8888 = port de SimHub : RSIM a le sien (8890)
LITE = bool(os.environ.get("RSIM_LITE"))  # RSIM Dash : dash, editeur, overlays de dash, capture video, macros vocales
URL = "http://localhost:%d/pc.html" % PORT        # nouvelle interface PC (4 rubriques + Reglages) ; ancienne : index.html


def running():
    try:
        urllib.request.urlopen("http://127.0.0.1:%d/api/state" % PORT, timeout=0.6).read(1)
        return True
    except Exception:
        return False


def ov_ok():
    """Le RSIM deja lance a-t-il sa fenetre (donc l'overlay des notes) ?"""
    try:
        import json
        return bool(json.loads(urllib.request.urlopen("http://127.0.0.1:%d/api/overlay" % PORT, timeout=1).read()).get("app"))
    except Exception:
        return True                        # ancienne version / pas de reponse : on ne touche a rien


def win_icon(title):
    """Windows : icone RS sur la fenetre et dans la barre des taches (sinon c'est l'icone de Python)."""
    try:
        import ctypes
        u = ctypes.windll.user32
        ico = os.path.join(BASE, "rsc.ico")                    # logo RSC (RallySimCrew), sinon l'ancien
        if not os.path.isfile(ico):
            ico = os.path.join(BASE, "rsim.ico")
        if not os.path.isfile(ico):
            return
        big = u.LoadImageW(None, ico, 1, 256, 256, 0x10)       # IMAGE_ICON, LR_LOADFROMFILE
        small = u.LoadImageW(None, ico, 1, 32, 32, 0x10)
        for _ in range(60):                                    # on attend que la fenetre existe
            h = u.FindWindowW(None, title)
            if h:
                u.SendMessageW(h, 0x80, 1, big)               # WM_SETICON ICON_BIG
                u.SendMessageW(h, 0x80, 0, small)             # WM_SETICON ICON_SMALL
                return
            time.sleep(0.1)
    except Exception:
        pass


def clean_old_temp():
    """L'exe (PyInstaller) se decompresse dans %TEMP%\\_MEIxxxx a chaque lancement ; s'il est ferme de force (taskkill,
    plantage, extinction), le dossier reste (~250 Mo a chaque fois). On efface ceux qui ne servent plus :
    un dossier encore utilise (DLL chargees) ne peut pas etre renomme -> on n'y touche pas."""
    import shutil
    import tempfile
    time.sleep(20)                                # laisse l'appli demarrer d'abord
    own = os.path.normcase(getattr(sys, "_MEIPASS", "") or "")
    tmp = tempfile.gettempdir()
    try:
        names = [n for n in os.listdir(tmp) if n.startswith("_MEI")]
    except OSError:
        return
    freed = 0
    for n in names:
        p = os.path.join(tmp, n)
        if os.path.normcase(p) == own or not os.path.isdir(p) or time.time() - os.path.getmtime(p) < 3600:
            continue
        trash = p + "_x"
        try:
            os.rename(p, trash)                   # echoue si un programme lance l'utilise encore
        except OSError:
            continue
        for root, _, files in os.walk(trash):
            for f in files:
                try:
                    freed += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
        shutil.rmtree(trash, ignore_errors=True)
    if freed:
        print("  > Nettoyage : %.1f Go de fichiers temporaires d'anciens lancements effaces" % (freed / 1e9))


def main():
    threading.Thread(target=lambda: clean_old_temp() if True else None, daemon=True).start()   # en fond : ne retarde pas l'ouverture
    # la radio (fenetre cachee) doit pouvoir jouer sans clic : autoplay autorise dans WebView2
    # Studio video : l'image ne doit jamais se figer quand le jeu passe par-dessus la fenetre RSIM
    os.environ.setdefault("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "--autoplay-policy=no-user-gesture-required "
                          "--disable-backgrounding-occluded-windows --disable-renderer-backgrounding --disable-background-timer-throttling")
    if "--moza-worker" in sys.argv:        # processus SDK MOZA (lance par l'agent, sans fenetre)
        import moza
        moza.worker_main(sys.argv[sys.argv.index("--moza-worker") + 1])
        return
    try:                                   # identite propre "RSIM" : barre des taches separee de Python, icone RS
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RSIM.Dashboard")
    except Exception:
        pass
    import server                          # import explicite = PyInstaller embarque tout ce dont l'agent a besoin
    import telemetry, recorder, capture, inputs, analysis, optimize, devices, shimport  # noqa: F401
    if "--no-browser" in sys.argv:         # demarrage auto avec Windows : agent seul, sans fenetre
        if not running():
            sys.argv = [sys.argv[0], "--no-browser", "--port", str(PORT)]
            server.main()
        return
    try:
        import webview                     # pywebview : fenetre native (moteur Edge WebView2 integre a Windows)
    except ImportError:                    # pywebview absent : agent + fenetre Edge mode appli (sans console)
        if not running():
            sys.argv = [sys.argv[0], "--port", str(PORT)]
            server.main()
        else:
            server.open_app_window(URL)
        return

    def micro_ok(w):                       # fenetre RSIM (WebView2) : autorise le micro (voix copilote / ingenieur, "Ingenieur...")
        if getattr(w, "_micro", False):
            return
        try:
            from System import Action
            from Microsoft.Web.WebView2.Core import CoreWebView2PermissionKind as K, CoreWebView2PermissionState as S
            form = w.native
            wv = getattr(getattr(form, "browser", None), "webview", None)
            if wv is None:
                return

            def autorise(sender, a):
                try:
                    if a.PermissionKind in (K.Microphone, K.Camera):
                        a.State = S.Allow
                except Exception:
                    pass

            def ajoute():
                core = wv.CoreWebView2
                if core is not None and not getattr(w, "_micro", False):
                    core.PermissionRequested += autorise
                    w._micro = True
            form.Invoke(Action(ajoute))
        except Exception:
            pass

    if running() and not ov_ok():          # un agent RSIM sans fenetre tourne deja : il n'a pas l'overlay -> la fenetre reprend la main
        try:
            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/api/app/quit" % PORT, data=b"{}",
                                                          headers={"Content-Type": "application/json"}), timeout=2).read()
        except Exception:
            pass
        for _ in range(50):
            if not running():
                break
            time.sleep(0.1)
    deja = running()                       # RSIM deja lance ? on ouvre juste une fenetre de plus
    if not deja:
        sys.argv = [sys.argv[0], "--no-browser", "--port", str(PORT)]
        threading.Thread(target=server.main, daemon=True).start()

    # la fenetre s'ouvre tout de suite (ecran de chargement) ; elle passe sur RSIM des que le serveur repond
    SPLASH = ("<html><body style='margin:0;background:#000;color:#fff;font:600 22px Segoe UI,sans-serif;display:flex;align-items:center;"
              "justify-content:center;height:100vh;flex-direction:column;gap:14px'><div style='font-size:46px;font-weight:900;font-style:italic;color:#fff'>RSC <span style=\"color:#e10600\">DASHBOARD</span></div>"
              "<div id=m>Démarrage…</div><script>let n=0;function t(){fetch('http://127.0.0.1:%d/api/state',{mode:'no-cors',cache:'no-store'})"
              ".then(()=>location.replace('%s')).catch(()=>{n++;document.getElementById('m').textContent='Démarrage'+'.'.repeat(1+n%%3);setTimeout(t,250)})}t()</script>"
              "</body></html>") % (PORT, URL)
    kw0 = dict(width=1360, height=820, min_size=(900, 560), background_color="#000000")
    win = (webview.create_window("RSC Dashboard" if LITE else "RSIM", URL, **kw0) if deja
           else webview.create_window("RSC Dashboard" if LITE else "RSIM", html=SPLASH, **kw0))
    win.events.loaded += lambda: micro_ok(win)

    def ouvrir(url):                       # galerie / telemetrie demandees depuis le telephone -> nouvelle fenetre RSIM
        titre = "RSIM - " + url.rsplit("/", 1)[-1].replace(".html", "").capitalize()
        w2 = webview.create_window(titre, url, width=1280, height=800, background_color="#000000")
        w2.events.loaded += lambda: micro_ok(w2)
        w2.events.shown += lambda: threading.Thread(target=win_icon, args=(titre,), daemon=True).start()
    server.APP["open"] = ouvrir

    OV = {"w": None, "cfg": {}}                # overlay des notes : fenetre transparente, sans bord, au-dessus du jeu

    def ov_size(c):
        k = float(c.get("scale") or 1)
        n = int(c.get("count") or 3)
        w, h = 165 * n + 60, 240                    # fleches cote a cote (tous les themes)
        return int(w * k), int(h * k)

    def ov_place(c, w, h):
        try:
            sc = webview.screens[0]
            sw, sh = sc.width, sc.height
        except Exception:
            sw, sh = 1920, 1080
        if c.get("pos") == "custom" and c.get("x") is not None:
            x, y = int(c["x"]), int(c["y"])
            try:                                    # position encore visible sur un des ecrans ? (sinon : fenetre perdue, ex. -32000 = minimisee)
                vis = any(s_.x - w + 60 <= x <= s_.x + s_.width - 60 and s_.y - 20 <= y <= s_.y + s_.height - 60 for s_ in webview.screens)
            except Exception:
                vis = -w + 60 <= x <= sw - 60 and -20 <= y <= sh - 60
            if vis:
                return x, y
        return {"top": ((sw - w) // 2, 40), "bottom": ((sw - w) // 2, sh - h - 90), "left": (30, (sh - h) // 3),
                "right": (sw - w - 30, (sh - h) // 3), "topleft": (30, 40), "topright": (sw - w - 30, 40)}.get(c.get("pos"), ((sw - w) // 2, 40))

    def ov_clickthrough(title, on):            # verrouillee = les clics traversent vers le jeu ; deverrouillee = on peut la deplacer
        try:
            import ctypes
            u = ctypes.windll.user32
            for _ in range(50):
                h = u.FindWindowW(None, title)
                if h:
                    ex = u.GetWindowLongW(h, -20) | 0x80000 | 0x80 | 0x8          # LAYERED + TOOLWINDOW (pas dans la barre) + TOPMOST
                    ex = ex | 0x20 if on else ex & ~0x20                         # TRANSPARENT = clic au travers
                    u.SetWindowLongW(h, -20, ex)
                    u.SetWindowPos(h, -1, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40)    # HWND_TOPMOST, sans bouger
                    return
                time.sleep(0.1)
        except Exception:
            pass

    def ov_moved(x, y):                         # deplacee a la main -> position gardee
        try:
            if not OV["cfg"].get("locked") and x > -10000 and y > -10000:     # -32000 = fenetre minimisee : on ignore
                server.overlay_set(server.APP["st"], {"pos": "custom", "x": x, "y": y})
        except Exception:
            pass

    def overlay(c):
        old, OV["cfg"] = OV["cfg"], c
        w = OV["w"]
        if not c.get("on"):
            if w:
                OV["w"] = None
                try:
                    w.destroy()
                except Exception:
                    pass
            return
        ww, hh = ov_size(c)
        x, y = ov_place(c, ww, hh)
        SO["xy"] = (x, y)
        if not w:
            sx, sy = (x, y) if sub_want(c) else (SOFF, SOFF)
            kw = dict(width=ww, height=hh, x=sx, y=sy, frameless=True, on_top=True, easy_drag=True, transparent=True,
                      background_color="#000000", resizable=False, focus=False)
            try:
                w = webview.create_window("RSIM Notes", URL.rsplit("/", 1)[0] + "/overlay.html", **kw)
            except TypeError:                   # pywebview ancien : sans focus / transparent
                kw.pop("focus", None)
                w = webview.create_window("RSIM Notes", URL.rsplit("/", 1)[0] + "/overlay.html", **kw)
            OV["w"] = w
            try:
                w.events.moved += ov_moved
            except Exception:
                pass
            w.events.shown += lambda: threading.Thread(target=ov_clickthrough, args=("RSIM Notes", c.get("locked", True)), daemon=True).start()
            return
        try:
            if (old.get("style"), old.get("scale"), old.get("count")) != (c.get("style"), c.get("scale"), c.get("count")):
                w.resize(ww, hh)
            if (old.get("pos"), old.get("x"), old.get("y"), old.get("style"), old.get("scale"), old.get("count")) != \
               (c.get("pos"), c.get("x"), c.get("y"), c.get("style"), c.get("scale"), c.get("count")) and c.get("pos") != "custom":
                w.move(x, y)
        except Exception:
            pass
        if old.get("locked") != c.get("locked"):
            threading.Thread(target=ov_clickthrough, args=("RSIM Notes", c.get("locked", True)), daemon=True).start()
    server.APP["overlay"] = overlay

    FSW = {"on": False}

    def win_fullscreen(on):                    # plein ecran de la fenetre RSIM (apercu de l'editeur : cache la barre des taches)
        on = bool(on)
        if FSW["on"] == on:
            return FSW["on"]
        try:
            win.toggle_fullscreen()
            FSW["on"] = on
        except Exception as e:
            print("  ! Plein ecran :", e)
        return FSW["on"]
    server.APP["fullscreen"] = win_fullscreen

    FO = {"w": None, "cfg": {}}                # overlay FFB : reglages FFB par-dessus le jeu (ffb.html?ov)

    def ffb_moved(x, y):
        try:
            if not FO["cfg"].get("locked") and x > -10000 and y > -10000:
                server.ffb_state_set(server.APP["st"], {"pos": "custom", "x": x, "y": y}, quiet=True)
        except Exception:
            pass

    def ffbov(c):
        old, FO["cfg"] = FO["cfg"], c
        w = FO["w"]
        if not c.get("on"):
            if w:
                FO["w"] = None
                try:
                    w.destroy()
                except Exception:
                    pass
            return
        k = float(c.get("scale") or 1)
        ww, hh = int(360 * k), int(700 * k)
        x, y = ov_place(c, ww, hh)
        SO["xy"] = (x, y)
        if not w:
            sx, sy = (x, y) if sub_want(c) else (SOFF, SOFF)
            kw = dict(width=ww, height=hh, x=sx, y=sy, frameless=True, on_top=True, easy_drag=True, transparent=True,
                      background_color="#000000", resizable=False, focus=False)
            url = URL.rsplit("/", 1)[0] + "/ffb.html?ov=%s" % k
            try:
                w = webview.create_window("RSIM FFB", url, **kw)
            except TypeError:
                kw.pop("focus", None)
                w = webview.create_window("RSIM FFB", url, **kw)
            FO["w"] = w
            try:
                w.events.moved += ffb_moved
            except Exception:
                pass
            w.events.shown += lambda: threading.Thread(target=ov_clickthrough, args=("RSIM FFB", c.get("locked", True)), daemon=True).start()
            return
        try:
            if old.get("scale") != c.get("scale"):
                w.resize(ww, hh)
            if (old.get("pos"), old.get("scale")) != (c.get("pos"), c.get("scale")) and c.get("pos") != "custom":
                w.move(x, y)
        except Exception:
            pass
        if old.get("locked") != c.get("locked"):
            threading.Thread(target=ov_clickthrough, args=("RSIM FFB", c.get("locked", True)), daemon=True).start()
    server.APP["ffbov"] = ffbov

    SO = {"w": None, "cfg": {}, "live": False, "xy": None}   # overlay radio : sous-titres de l'ingenieur + donnees (sub.html)
    SOFF = -31000                              # hors ecran (show/hide casse la transparence de WebView2)

    def sub_want(c):                           # visible : en jeu, ou deverrouillee pour la placer
        return SO["live"] or not c.get("locked", True)

    def sub_vis():
        w, c = SO["w"], SO["cfg"]
        if not w or not SO["xy"]:
            return
        try:
            w.move(*(SO["xy"] if sub_want(c) else (SOFF, SOFF)))
        except Exception:
            pass

    def sub_moved(x, y):
        try:
            if x > -10000 and y > -10000:
                SO["xy"] = (x, y)
            if not SO["cfg"].get("locked") and x > -10000 and y > -10000:
                server.sub_set(server.APP["st"], {"pos": "custom", "x": x, "y": y, "quiet": True})
        except Exception:
            pass

    def subov(c):
        old, SO["cfg"] = SO["cfg"], c
        w = SO["w"]
        if not c.get("on"):
            if w:
                SO["w"] = None
                try:
                    w.destroy()
                except Exception:
                    pass
            return
        k = float(c.get("scale") or 1)
        ww, hh = (int(880 * k), int(230 * k)) if c.get("size") == "large" else (int(400 * k), int(190 * k))
        x, y = ov_place(c, ww, hh)
        SO["xy"] = (x, y)
        if not w:
            sx, sy = (x, y) if sub_want(c) else (SOFF, SOFF)
            kw = dict(width=ww, height=hh, x=sx, y=sy, frameless=True, on_top=True, easy_drag=True, transparent=True,
                      background_color="#000000", resizable=False, focus=False)
            url = URL.rsplit("/", 1)[0] + "/sub.html?k=%s" % k
            try:
                w = webview.create_window("RSIM Radio", url, **kw)
            except TypeError:
                kw.pop("focus", None)
                w = webview.create_window("RSIM Radio", url, **kw)
            SO["w"] = w
            try:
                w.events.moved += sub_moved
            except Exception:
                pass
            w.events.shown += lambda: threading.Thread(target=ov_clickthrough, args=("RSIM Radio", c.get("locked", True)), daemon=True).start()
            return
        try:
            if (old.get("scale"), old.get("size")) != (c.get("scale"), c.get("size")):
                w.resize(ww, hh)
            if (old.get("pos"), old.get("scale"), old.get("size")) != (c.get("pos"), c.get("scale"), c.get("size")) and c.get("pos") != "custom":
                w.move(x, y)
        except Exception:
            pass
        if old.get("locked") != c.get("locked"):
            sub_vis()
        if old.get("locked") != c.get("locked"):
            threading.Thread(target=ov_clickthrough, args=("RSIM Radio", c.get("locked", True)), daemon=True).start()
    server.APP["subov"] = subov

    # overlays de course : barre de speciale (rallye), GPS, briefing de depart.
    # Fenetres creees UNE fois (cachees) puis montrees / cachees : ouverture instantanee, rien a l'ecran hors speciale (CPU du jeu).
    CO = {"bar": None, "brief": None, "gps": None, "cfg": {}, "vis": {}, "geo": {}}

    def co_screen():
        try:
            sc = webview.screens[0]
            return sc.width, sc.height
        except Exception:
            return 1920, 1080

    def co_win(title, url, ww, hh, x, y, hidden):
        kw = dict(width=ww, height=hh, x=x, y=y, frameless=True, on_top=True, easy_drag=True, transparent=True,
                  background_color="#000000", resizable=False, focus=False, hidden=hidden)
        for drop in ((), ("focus",), ("focus", "hidden")):
            for k_ in drop:
                kw.pop(k_, None)
            try:
                return webview.create_window(title, url, **kw)
            except TypeError:
                continue
        return None

    OFF = -32000 + 1000                        # « cachee » = posee hors ecran (show/hide casse la transparence de WebView2)

    def co_vis(name, on, poke=False):
        w = CO.get(name)
        if not w or CO["vis"].get(name) == on:
            return
        CO["vis"][name] = on
        g = CO["geo"].get(name)
        try:
            if on:
                w.move(g[2], g[3])
                if poke:                           # affichage immediat du briefing (sans attendre : evaluate_js peut bloquer)
                    def pk():
                        try:
                            w.evaluate_js("window.rsimPoke && rsimPoke()")
                        except Exception:
                            pass
                    threading.Thread(target=pk, daemon=True).start()
            else:
                w.move(OFF, OFF)
        except Exception:
            pass

    TITLES = {"bar": "RSIM Progression", "gps": "RSIM GPS", "brief": "RSIM Briefing"}
    CO["tm"] = {}

    def co_moved(name):
        def fn(x, y):                         # deplacee a la souris (mode « placer ») -> position gardee
            if not CO["cfg"].get("unlock") or x < -10000 or y < -10000 or not CO["vis"].get(name):
                return
            g = CO["geo"].get(name)
            if g:
                CO["geo"][name] = (g[0], g[1], x, y)
            t = CO["tm"].get(name)
            if t:
                t.cancel()

            def save():
                try:
                    server.APP["st"].course.set({name + "X": x, name + "Y": y, "quiet": True})
                except Exception:
                    pass
            CO["tm"][name] = threading.Timer(0.4, save)
            CO["tm"][name].start()
        return fn

    def co_slot(name, want, title, url, geo, clickthrough):
        """fenetre `name` : creee si voulue (cachee), detruite sinon, deplacee si la taille / position change"""
        w = CO.get(name)
        if not want:
            if w:
                CO[name] = None
                CO["vis"].pop(name, None)
                try:
                    w.destroy()
                except Exception:
                    pass
            return
        if not w:
            w = co_win(title, url, geo[0], geo[1], OFF, OFF, hidden=False)      # creee hors ecran, montree en la deplacant
            CO[name], CO["geo"][name], CO["vis"][name] = w, geo, False
            if w:
                try:
                    w.events.moved += co_moved(name)
                except Exception:
                    pass
            if w and clickthrough:
                w.events.shown += lambda: threading.Thread(target=ov_clickthrough, args=(title, not CO["cfg"].get("unlock")), daemon=True).start()
        elif CO["geo"].get(name) != geo:
            CO["geo"][name] = geo
            try:
                w.resize(geo[0], geo[1])
                if CO["vis"].get(name):
                    w.move(geo[2], geo[3])
            except Exception:
                pass

    CO_LOCK = threading.Lock()

    def course(c, brief, live=None):
        with CO_LOCK:                              # appels venus de fils differents : un a la fois
            course_(c, brief, live)

    def course_(c, brief, live=None):
        old_unlock = CO["cfg"].get("unlock")
        CO["cfg"] = c
        P = lambda n, x, y: (int(c[n + "X"]), int(c[n + "Y"])) if c.get(n + "X") is not None and c.get(n + "Y") is not None else (x, y)
        live = live or {}
        sw, sh = co_screen()
        root = URL.rsplit("/", 1)[0]
        k = float(c.get("barScale") or 1)
        bw = int(max(130, float(c.get("markerSize") or 44) * 2.6 + 20, float(c.get("barWidth") or 16) + 90) * k)   # large assez pour la voiture detouree
        bh = int(sh * float(c.get("barLen") or 0.8))
        co_slot("bar", c.get("bar"), "RSIM Progression", root + "/course.html?w=bar",
                (bw, bh) + P("bar", 12 if c.get("barSide") == "left" else sw - bw - 12, (sh - bh) // 2), True)
        gw = int(320 * float(c.get("gpsSize") or 1))
        gx, gy = {"topleft": (20, 60), "topright": (sw - gw - 20, 60), "bottomleft": (20, sh - gw - 90), "bottomright": (sw - gw - 20, sh - gw - 90),
                  "left": (20, (sh - gw) // 2), "right": (sw - gw - 20, (sh - gw) // 2)}.get(c.get("gpsPos"), (sw - gw - 20, 60))
        co_slot("gps", c.get("gps"), "RSIM GPS", root + "/course.html?w=gps", (gw, gw) + P("gps", gx, gy), True)
        kb = float(c.get("briefScale") or 1)
        ww, hh = min(sw - 40, int(1120 * kb)), min(sh - 40, int(640 * kb))
        co_slot("brief", c.get("brief"), "RSIM Briefing", root + "/course.html?w=brief", (ww, hh) + P("brief", (sw - ww) // 2, (sh - hh) // 2), False)
        un = bool(c.get("unlock"))                             # mode « placer » : tout visible, deplacable a la souris
        if bool(old_unlock) != un:
            for n in ("bar", "gps"):
                if CO.get(n):
                    threading.Thread(target=ov_clickthrough, args=(TITLES[n], not un), daemon=True).start()
        co_vis("bar", un or bool(live.get("rally")))           # seulement pendant une speciale
        co_vis("gps", un or bool(live.get("on")))              # seulement en jeu, sur une speciale / un circuit
        co_vis("brief", un or bool(brief), poke=True)
        lv = bool(live.get("on"))
        if lv != SO["live"]:
            SO["live"] = lv
            sub_vis()
    server.APP["course"] = course

    BG = {"on": False}

    def demande_fermeture():
        """Fermeture de la fenetre : Oui = RSIM Dash continue en arriere-plan (le dash du telephone marche, presque pas de CPU),
        Non = tout arreter, Annuler = rester."""
        if BG["on"]:
            return True
        try:
            import ctypes
            r = ctypes.windll.user32.MessageBoxW(0, "Garder RSC Dashboard en arrière-plan ?\n\n"
                                                 "OUI : la fenêtre se ferme mais le dash du téléphone, les boutons et les macros continuent "
                                                 "(très peu de processeur). Pour la rouvrir : relance RSC Dashboard.\n\n"
                                                 "NON : tout s'arrête (le dash du téléphone aussi).",
                                                 "RSC Dashboard", 0x23 | 0x40000)       # Oui/Non/Annuler + question, au premier plan
        except Exception:
            return True
        if r == 2:                                         # Annuler
            return False
        if r == 6:                                         # Oui : arriere-plan
            if deja:                                       # fenetre en plus : elle se ferme, le RSIM principal continue
                return True
            BG["on"] = True

            def cache():
                try:
                    win.load_url("about:blank")            # plus de page = plus de rendu ni de JS
                except Exception:
                    pass
                try:
                    win.hide()
                except Exception:
                    win.minimize()
            threading.Thread(target=cache, daemon=True).start()
            return False
        if deja:                                           # Non depuis une fenetre en plus : on arrete aussi le RSIM principal
            try:
                import json as _j
                urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/api/app/quit" % PORT, data=_j.dumps({"force": True}).encode(),
                                                              headers={"Content-Type": "application/json"}), timeout=2).read()
            except Exception:
                pass
        return True
    try:
        win.events.closing += demande_fermeture
    except Exception:
        pass

    def fin():                             # fenetre principale fermee -> on arrete proprement (video sauvee, ffmpeg ferme)
        if not deja:
            try:
                server.APP["st"].cap.shutdown()
            except Exception:
                pass
        LOG.flush()
        os._exit(0)
    win.events.closed += fin
    win.events.shown += lambda: threading.Thread(target=win_icon, args=("RSIM",), daemon=True).start()

    RB = {"w": None, "vis": None, "un": None}
    ROFF = -31000

    def radio_bar():
        """Bandeau radio en jeu : la meme fenetre joue le son. Visible quand une radio joue (ou en mode « Placer »), hors ecran sinon."""
        try:
            import ctypes
            sw = ctypes.windll.user32.GetSystemMetrics(0)
        except Exception:
            sw = 1920
        st = server.APP.get("st")
        rd = getattr(st, "radio", None)
        if not rd:
            return
        kw = dict(width=380, height=74, x=ROFF, y=ROFF, frameless=True, on_top=True, easy_drag=True, transparent=True,
                  background_color="#000000", resizable=False, focus=False)
        url = URL.rsplit("/", 1)[0] + "/radio.html?player"
        try:
            try:
                w = webview.create_window("RSIM Musique", url, **kw)
            except TypeError:
                kw.pop("focus", None)
                w = webview.create_window("RSIM Musique", url, **kw)
        except Exception as e:
            print("  ! Radio :", e)
            return
        RB["w"] = w

        def moved(x, y):
            try:
                if RB["un"] and x > -10000 and y > -10000:
                    rd.cfg["barX"], rd.cfg["barY"] = int(x), int(y)
                    rd._save()
            except Exception:
                pass
        try:
            w.events.moved += moved
        except Exception:
            pass
        time.sleep(2)
        while True:
            try:
                un = bool(getattr(st, "course", None) and st.course.cfg.get("unlock"))
                vis = un or (rd.on and rd.cfg.get("bar", True))
                if un != RB["un"]:
                    RB["un"] = un
                    threading.Thread(target=ov_clickthrough, args=("RSIM Musique", not un), daemon=True).start()
                if vis != RB["vis"]:
                    RB["vis"] = vis
                    x, y = rd.cfg.get("barX"), rd.cfg.get("barY")
                    if x is None or y is None:
                        x, y = sw - 400, 110
                    w.move(*((x, y) if vis else (ROFF, ROFF)))
            except Exception:
                pass
            time.sleep(0.7)

    def nocapture_loop():
        """Les overlays RSIM restent visibles pour toi mais n'apparaissent pas dans les videos / photos
        (SetWindowDisplayAffinity WDA_EXCLUDEFROMCAPTURE, Windows 10 2004+)."""
        try:
            import ctypes
            from ctypes import wintypes
            u, k = ctypes.windll.user32, ctypes.windll.kernel32
            pid = k.GetCurrentProcessId()
            PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        except Exception:
            return
        done = {}
        while True:
            try:
                st = server.APP.get("st")
                cap = getattr(st, "cap", None)
                hide = bool(cap.cfg.get("hideOverlays", True)) if cap else True
                found = []

                def cb(h, _):
                    p = wintypes.DWORD()
                    u.GetWindowThreadProcessId(h, ctypes.byref(p))
                    if p.value == pid:
                        n = u.GetWindowTextLengthW(h)
                        if n:
                            b = ctypes.create_unicode_buffer(n + 1)
                            u.GetWindowTextW(h, b, n + 1)
                            t = b.value
                            if t.startswith("RSIM ") and not t.startswith("RSIM - "):
                                found.append(h)
                    return True
                u.EnumWindows(PROC(cb), 0)
                for h in found:
                    if done.get(h) != hide:
                        u.SetWindowDisplayAffinity(h, 0x11 if hide else 0)
                        done[h] = hide
            except Exception:
                pass
            time.sleep(2)

    CB = {"w": None, "vis": False, "un": None}
    CBOFF = -30800

    def capture_bar():
        """Bouton d'enregistrement en jeu : ⏺ video / 📷 photo / ⏪ replay, en un clic (cache des captures)."""
        try:
            import ctypes
            sw = ctypes.windll.user32.GetSystemMetrics(0)
        except Exception:
            sw = 1920
        st = server.APP.get("st")
        cap = getattr(st, "cap", None)
        if not cap:
            return
        kw = dict(width=196, height=58, x=CBOFF, y=CBOFF, frameless=True, on_top=True, easy_drag=True, transparent=True,
                  background_color="#000000", resizable=False, focus=False)
        url = URL.rsplit("/", 1)[0] + "/capbar.html"
        try:
            try:
                w = webview.create_window("RSIM Capture", url, **kw)
            except TypeError:
                kw.pop("focus", None)
                w = webview.create_window("RSIM Capture", url, **kw)
        except Exception as e:
            print("  ! Barre de capture :", e)
            return
        CB["w"] = w

        def moved(x, y):
            try:
                if x > -10000 and y > -10000 and CB["vis"]:
                    cap.save_cfg({"barX": int(x), "barY": int(y)})
            except Exception:
                pass
        try:
            w.events.moved += moved
        except Exception:
            pass
        time.sleep(2)
        while True:
            try:
                fr = st.frame or {}
                un = bool(getattr(st, "course", None) and st.course.cfg.get("unlock"))
                vis = cap.cfg.get("bar", True) and (un or bool(fr.get("connected")) or bool(cap.rec))
                if vis != CB["vis"]:
                    CB["vis"] = vis
                    x, y = cap.cfg.get("barX", -1), cap.cfg.get("barY", -1)
                    if x is None or y is None or x < 0 or y < 0:
                        x, y = sw // 2 - 98, 12
                    w.move(*((x, y) if vis else (CBOFF, CBOFF)))
            except Exception:
                pass
            time.sleep(0.8)

    DV = {}                                    # overlays perso : id -> {"w", "geo", "vis", "title"}
    DVOFF = -30500

    def dov_geo(o, st, sw, sh):
        if o.get("kind") == "pack":                # pack : tout l'ecran (fond transparent, clics vers le jeu)
            return (sw, sh, 0, 0)
        if o.get("kind") == "packbtn":             # boutons contact / demarreur : petite fenetre cliquable
            k = float(o.get("scale") or 1)
            ww, hh = int(340 * k), int(170 * k)
            x, y = o.get("x"), o.get("y")
            if x is None or y is None:
                x, y = 24, sh - hh - 64
            return (ww, hh, int(x), int(y))
        dsh = st.dashes.get((o.get("dash") or "").replace("custom:", "")) or {}
        k = float(o.get("scale") or 1)
        ww, hh = max(60, int((dsh.get("w") or 400) * k)), max(40, int((dsh.get("h") or 200) * k))
        x, y = o.get("x"), o.get("y")
        if x is None or y is None:
            m = 24
            p = o.get("pos") or "bottomright"
            x = m if "left" in p else sw - ww - m if "right" in p else (sw - ww) // 2
            y = m + 40 if p.startswith("top") else sh - hh - m - 40 if p.startswith("bottom") else (sh - hh) // 2
        return (ww, hh, int(x), int(y))

    def dash_overlays():
        """Overlays perso : une fenetre transparente par overlay, montree quand son jeu tourne (ou en mode « placer »)."""
        try:
            import ctypes
            sw, sh = ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
        except Exception:
            sw, sh = 1920, 1080
        root = URL.rsplit("/", 1)[0]
        un_old = None
        while True:
            try:
                st = server.APP.get("st")
                dv = getattr(st, "dov", None) if st else None
                if not dv:
                    time.sleep(1)
                    continue
                fr = st.frame or {}
                game = fr.get("game") if fr.get("connected") else ""
                un = bool(st.course.cfg.get("unlock"))
                ids = set()
                for o in list(dv.list):
                    oid = o["id"]
                    ids.add(oid)
                    want = (un and o.get("on") and getattr(dv, "master", True)) or dv.want(o, game)
                    geo = dov_geo(o, st, sw, sh)
                    e = DV.get(oid)
                    if not e and want:
                        title = "RSIM Overlay " + oid[-6:]
                        kw = dict(width=geo[0], height=geo[1], x=DVOFF, y=DVOFF, frameless=True, on_top=True, easy_drag=True, transparent=True,
                                  background_color="#000000", resizable=False, focus=False)
                        try:
                            try:
                                w = webview.create_window(title, root + "/dashov.html?id=" + oid, **kw)
                            except TypeError:
                                kw.pop("focus", None)
                                w = webview.create_window(title, root + "/dashov.html?id=" + oid, **kw)
                        except Exception as ex:
                            print("  ! Overlay :", ex)
                            continue
                        e = DV[oid] = {"w": w, "geo": geo, "vis": False, "title": title, "un": None}

                        def moved(x, y, oid=oid):
                            ee = DV.get(oid)
                            if not ee or not ee["vis"] or x < -10000 or y < -10000 or not st.course.cfg.get("unlock"):
                                return
                            ee["geo"] = (ee["geo"][0], ee["geo"][1], int(x), int(y))
                            try:
                                dv.set({"id": oid, "x": int(x), "y": int(y)})
                            except Exception:
                                pass
                        try:
                            w.events.moved += moved
                        except Exception:
                            pass
                        time.sleep(1.2)                 # laisse WebView2 creer la fenetre
                    if not e:
                        continue
                    w = e["w"]
                    if e["geo"][:2] != geo[:2]:
                        try:
                            w.resize(geo[0], geo[1])
                        except Exception:
                            pass
                    if want and (not e["vis"] or e["geo"][2:] != geo[2:]):
                        try:
                            w.move(geo[2], geo[3])
                        except Exception:
                            pass
                    elif not want and e["vis"]:
                        try:
                            w.move(DVOFF, DVOFF)
                        except Exception:
                            pass
                    e["geo"], e["vis"] = geo, want
                    ct = True if o.get("kind") == "pack" else (False if o.get("kind") == "packbtn" else not un)
                    if e["un"] != ct:
                        e["un"] = ct
                        threading.Thread(target=ov_clickthrough, args=(e["title"], ct), daemon=True).start()
                for oid in [k for k in DV if k not in ids]:          # overlay supprime -> fenetre fermee
                    try:
                        DV.pop(oid)["w"].destroy()
                    except Exception:
                        pass
            except Exception as ex:
                print("  ! Overlays :", ex)
            time.sleep(0.7)
    server.APP["dov"] = True

    def ov_start():                            # overlay deja active la derniere fois -> on le rouvre
        for _ in range(900):                   # la fenetre s'ouvre avant le serveur : on l'attend (jusqu'a 90 s)
            st = server.APP.get("st")
            if st:
                if st.ov.get("on") and not LITE:
                    overlay(dict(st.ov))
                if st.ffbs.get("on") and not LITE:
                    ffbov(dict(st.ffbs))
                if getattr(st, "subs", {}).get("on"):
                    subov(dict(st.subs))
                # overlays de course : rien au lancement, ils se creent quand un jeu demarre (course.feed -> notify)
                if not LITE:
                    threading.Thread(target=radio_bar, daemon=True).start()   # lecteur radio = bandeau en jeu (visible quand une radio joue)
                if not LITE:                                   # RSIM Dash : plus d'overlays de dash par-dessus le jeu
                    threading.Thread(target=dash_overlays, daemon=True).start()   # overlays perso (crees quand leur jeu tourne)
                if not LITE:                                   # RSIM Dash : pas de barre ⏺/📷 a l'ecran (raccourcis volant / voix a la place)
                    threading.Thread(target=capture_bar, daemon=True).start()     # bouton ⏺ / 📷 en jeu
                threading.Thread(target=nocapture_loop, daemon=True).start()  # overlays invisibles dans les captures
                return
            time.sleep(0.1)
    if not deja:
        win.events.shown += lambda: threading.Thread(target=ov_start, daemon=True).start()

    ico = os.path.join(BASE, "rsc.ico") if os.path.isfile(os.path.join(BASE, "rsc.ico")) else os.path.join(BASE, "rsim.ico")
    try:
        webview.start(icon=ico if os.path.isfile(ico) else None, private_mode=False,
                      storage_path=os.path.join(BASE, ".appwindow"))
    except TypeError:                      # anciennes versions de pywebview
        webview.start()

    fin()

if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc(file=LOG)
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, "RSIM n'a pas pu demarrer.\nDetail dans rsim.log", "RSIM", 0x10)
        except Exception:
            pass
