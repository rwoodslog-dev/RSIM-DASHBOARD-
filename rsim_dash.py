# RSIM Dash : l'appli a lancer. Dashs (telephone + editeur), overlays de dash par-dessus le jeu,
# capture video / photo en jeu, macros vocales (avec sous-titres). Ta voix pour Pacenote Pal s'enregistre ici aussi.
# C'est l'appli RSIM en mode leger : ingenieur, radio, chrono, coaching, FFB, profils volant, serveur AC... ne tournent plus.
import os
import sys

os.environ["RSIM_LITE"] = "1"
BASE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
os.chdir(BASE)
sys.path.insert(0, BASE)                  # les .py du dossier passent avant ceux integres a l'exe

import rsim_app                           # noqa: E402  (fenetre, overlays de dash, barre de capture, sous-titres)
import server, telemetry, capture, inputs, macros, shimport, ingenieur, realnotes, overlays  # noqa: E402,F401

if __name__ == "__main__":
    try:
        rsim_app.main()
    except Exception:
        import traceback
        traceback.print_exc(file=rsim_app.LOG)
