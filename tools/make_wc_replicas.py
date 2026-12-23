# -*- coding: utf-8 -*-
"""d312 : Wheel Center « répliques » des volants Rally2 / R5 d'Assetto Corsa Rally (disposition et couleurs des boutons)
    python tools/make_wc_replicas.py [dossier_sortie]
Touches : celles des box ACR de RSC (à assigner dans ACR > Paramètres > Commandes > Raccourcis, colonne CLAVIER).
Logo : pastille vide ; l'utilisateur pose son logo dessus (element Image dans l'editeur). Aucun logo de marque dans le depot."""
import json, os, sys
DST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'buttonboxes')
W, H, FONT = 1000, 462, "RSC Titre"
N = [0]
YEL, BLU, RED, WHT, TEA, GRN, ORA, LBL = "#ffd21a", "#2a7cff", "#ff2a1a", "#f2f4f8", "#18d4b4", "#22d04a", "#ff9a1a", "#9fd8ff"
LATCH = ("PHARES", "PH. ROUTE", "ESSUIE", "LIGHT", "WIPER")
# touches RSC pour ACR (memes que rsc_bb_acr_*)
K = {"START": "NUM0", "PHARES": "NUM1", "PH. ROUTE": "NUM2", "ESSUIE": "NUM3", "CLIGNO_G": "NUM4", "CLIGNO_D": "NUM5", "FREIN_MAIN": "NUM6",
     "SCT-": "NUM7", "SCT+": "NUM8", "ESS-": "NUM9", "ESS+": "NUMPLUS", "ABS-": "NUMMINUS", "ABS+": "NUMSTAR", "BB-": "NUMSLASH", "BB+": "NUMDOT",
     "CARTO-": "INSERT", "CARTO+": "DELETE", "N": "END", "R": "PGUP", "CAM": "PGDN", "ARRIERE": "LBRACKET", "": ""}


def wid(t, x, y, w, h, **k):
    N[0] += 1
    d = {"id": "p%04d" % N[0], "type": t, "x": round(x), "y": round(y), "w": round(w), "h": round(h)}
    d.update(k)
    return d


def btn(cx, cy, s, model, color, fn="", latch=None, **kw):
    d = wid("rscbtn", cx - s / 2, cy - s / 2, s, s, model=model, color=color, text="", font=FONT,
            latch=bool(latch) if latch is not None else any(x in fn for x in ("PHARES", "PH. ROUTE")), key=K.get(fn, ""), act="", when="press", **kw)
    return d


def knob(cx, cy, s, model, color, fn, pos=6):
    return wid("rscbtn", cx - s / 2, cy - s / 2, s, s, model=model, color=color, text="", font=FONT, latch=True, positions=pos, key=K.get(fn, ""), act="", when="press")


def roll(cx, cy, w, h, var, plus, minus, lo=1, hi=3):
    """molette a rouleau : haut = +1 (touche plus), bas = -1 (touche moins) ; compte la valeur (cases ABS / TC)"""
    return wid("dial", cx - w / 2, cy - h / 2, w, h, roller=True, field=var, var=var, min=lo, max=hi, wrap=True, plate=False, text="", color="#ffffff",
               keyPlus=K[plus], keyMinus=K[minus], key="")


def lab(cx, cy, w, t, h=34, model="etiquette"):
    return wid("rsctrim", cx - w / 2, cy - h / 2, w, h, model=model, text=t, font=FONT, textSize=100)


def logo(cx, cy, r, brand, oval=False):
    w, h = (r * 2.6, r * 1.3) if oval else (r * 2, r * 2)
    return [wid("rsctrim", cx - w / 2 - 8, cy - h / 2 - 8, w + 16, h + 16, model="pastille", text="")]   # logo : element Image ajoute par l'utilisateur


def dash(did, name, fond, light, widgets, note):
    return {"id": did, "name": name, "category": "Wheel Center", "w": W, "h": H, "bg": "#000000", "popup": False,
            "note": note, "pages": [{"widgets": [wid("rscfond", 0, 0, W, H, model=fond, light=light)] + widgets}]}


def skoda():
    N[0] = 0; S = 84; o = []
    o += logo(500, 150, 92, "skoda")
    o += [roll(345, 62, 54, 104, "sct", "SCT+", "SCT-"), lab(345, 134, 110, "SCT"),
          roll(655, 62, 54, 104, "abs", "ABS+", "ABS-"), lab(655, 134, 110, "ABS")]
    o += [btn(110, 80, S, "rond_rouge", YEL, "CLIGNO_G"), lab(215, 80, 110, "◀"),
          btn(890, 80, S, "rond_bleu", BLU, "CLIGNO_D"), lab(785, 80, 110, "▶")]
    o += [btn(110, 190, S, "rond_bleu", BLU, "PH. ROUTE", latch=True), lab(215, 236, 110, "PLEINS PH."),
          wid("rscbtn", 255, 172, 40, 40, model="b_carre", color=WHT, text="N", font=FONT, latch=False, stretch=True, key=K["N"], act="", when="press"),
          btn(890, 190, S, "rond_rouge", RED, "START"), lab(785, 236, 110, "START")]
    o += [btn(200, 300, S, "rond_bleu", WHT, "ESSUIE", latch=True), lab(200, 360, 110, "ESSUIE"),
          btn(500, 300, S + 6, "rond_rouge", RED, "FREIN_MAIN"), lab(500, 362, 140, "FREIN MAIN"),
          btn(800, 300, S, "rond_bleu", WHT, "PHARES", latch=True), lab(800, 360, 110, "PHARES")]
    o += [btn(300, 405, S - 6, "rond_vert", TEA, "CARTO-"), lab(170, 412, 110, "CARTO −"),
          btn(700, 405, S - 6, "rond_vert", TEA, "CARTO+"), lab(830, 412, 110, "CARTO +")]
    o += [btn(430, 425, 66, "rond_bleu", "#2a2d33", "BB-"), btn(570, 425, 66, "rond_rouge", YEL, "BB+")]
    return dash("rsc_wc_replique_fabia", "Wheel Center · Réplique Fabia Rally2", "anodise_noir", 0.55, o,
                "Disposition du volant Skoda Fabia Rally2 (ACR). Touches des box ACR de RSC. Logo : ajoute ton image sur la pastille.")


def polo():
    N[0] = 0; S = 86; o = []
    o += logo(500, 190, 100, "vw")
    o += [btn(95, 80, S, "rond_vert", GRN, "ESS+"), lab(200, 80, 110, "ESSUIE +"),
          btn(110, 180, S, "rond_vert", GRN, "ESSUIE", latch=True), lab(215, 180, 110, "ESSUIE"),
          btn(160, 280, S, "rond_rouge", RED, "START"), lab(160, 345, 130, "START")]
    o += [lab(300, 40, 80, "◀"), btn(300, 112, S - 4, "rond_rouge", ORA, "CLIGNO_G"),
          lab(700, 40, 80, "▶"), btn(700, 112, S - 4, "rond_rouge", ORA, "CLIGNO_D")]
    o += [btn(905, 80, S, "rond_bleu", LBL, "SCT+"), lab(795, 80, 120, "SCT +"),
          btn(890, 180, S, "rond_bleu", BLU, "PHARES"), lab(785, 180, 110, "PHARES"),
          btn(840, 280, S, "rond_bleu", LBL, "ABS+"), lab(840, 345, 120, "ABS +")]
    o += [knob(340, 390, 100, "molette_noire", WHT, "CARTO+", 6), lab(340, 318, 150, "ENGINE MAP"),
          knob(660, 390, 100, "molette_noire", WHT, "PH. ROUTE", 2), lab(660, 318, 150, "PLEINS PH.")]
    return dash("rsc_wc_replique_polo", "Wheel Center · Réplique Polo GTI R5", "anodise_noir", 0.8, o,
                "Disposition du volant VW Polo GTI R5 (ACR). Touches des box ACR de RSC. Logo : ajoute ton image sur la pastille.")


def i20():
    N[0] = 0; S = 76; G = "#30343a"; o = []
    o += logo(500, 330, 70, "hyundai", oval=True)
    o += [roll(40, 85, 50, 120, "sct", "SCT+", "SCT-"), lab(40, 165, 70, "SCT"),
          roll(960, 85, 50, 120, "abs", "ABS+", "ABS-"), lab(960, 165, 70, "ABS"),
          knob(265, 70, 96, "molette_noire", WHT, "ESSUIE", 4), lab(150, 60, 110, "WIPER"),
          knob(735, 70, 96, "molette_noire", WHT, "PHARES", 3), lab(850, 60, 110, "LIGHT")]
    o += [btn(300, 195, S, "rond_bleu", G, "CLIGNO_G"), lab(380, 195, 70, "◀"),
          btn(700, 195, S, "rond_bleu", G, "CLIGNO_D"), lab(620, 195, 70, "▶")]
    o += [btn(95, 225, S, "rond_bleu", G, "CARTO+"), lab(95, 280, 120, "LAUNCH"),
          btn(905, 225, S, "rond_bleu", G, "PH. ROUTE", latch=False), lab(905, 280, 120, "FLASH")]
    o += [btn(305, 290, S + 4, "start_noir", RED, "START"), lab(305, 352, 110, "START"),
          btn(695, 290, S, "rond_bleu", G, "BB-"), lab(695, 352, 110, "BB −")]
    o += [btn(150, 328, S, "rond_bleu", G, "CARTO-"), lab(150, 380, 100, "RPM"),
          btn(850, 328, S, "rond_bleu", G, "BB+"), lab(850, 380, 100, "SHIFT")]
    o += [btn(330, 420, S - 6, "rond_bleu", G, "FREIN_MAIN"), lab(220, 425, 120, "ALARM"),
          btn(670, 420, S - 6, "rond_bleu", G, "N"), lab(780, 425, 120, "HORN")]
    return dash("rsc_wc_replique_i20", "Wheel Center · Réplique i20 N Rally2", "anodise_noir", 0.45, o,
                "Disposition du volant Hyundai i20 N Rally2 (ACR). Touches des box ACR de RSC. Logo : ajoute ton image sur la pastille.")


if __name__ == "__main__":
    os.makedirs(DST, exist_ok=True)
    for d in (skoda(), polo(), i20()):
        with open(os.path.join(DST, d["id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print(d["id"])
