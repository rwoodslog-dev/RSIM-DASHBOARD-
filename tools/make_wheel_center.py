# -*- coding: utf-8 -*-
"""d298 : presets « Wheel Center » (telephone au centre du volant, iPhone 11 19,5:9) -> buttonboxes/rsc_wc_*.json
    python tools/make_wheel_center.py [dossier_sortie]"""
import json, os, re, sys
DST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'buttonboxes')
sys.argv = ['x']; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_rsc_boxes as M
from make_rsc_boxes import wid, RED, AMB, GRN, BLU, FONT
W, H = 1000, 462
FONDS = {"carbone_forge": "carbone_forge", "carbone_brillant": "carbone_brillant", "alu": "alu_brosse", "anodise": "anodise_noir", "carbone_mat": "carbone_mat", "titane": "titane"}
LATCHY = re.compile(r"pit|limit|phare|light|essuie|wiper|warning|feux|drs|ventil", re.I)   # d310 : restent allumes apres l'appui
def k(): return {"key": "", "act": "", "when": "press"}
def btn(model, x, y, s, color=RED, text="", ratio=1.0, **kw):
    return wid("rscbtn", x, y, s * ratio, s, model=model, color=color, text=text, font=FONT, latch=bool(LATCHY.search(model + " " + text)), **k(), **kw)
def side(out, x, models):
    """colonne de 3 boutons (pouces) : (model, couleur, ratio)"""
    s = 128; gap = (H - 3 * s) / 4
    for i, (m, col, r) in enumerate(models):
        w = s * r
        out.append(btn(m, x + (180 - w) / 2, gap + i * (s + gap), s, col, ratio=r))
def frame(out, mat):
    out.append(wid("rscfond", 0, 0, W, H, model=FONDS[mat], light=0.6))
def scr(mat, x, y, w, h, field, fmt="num", dec=0, col=RED):
    return wid("rscbox", x, y, w, h, model=mat, kind="ecran", field=field, format=fmt, decimals=dec, align="center", font=FONT, color=col)
def lab(x, y, w, t): return wid("rsctrim", x, y, w, 30, model="plaque_noire", text=t, font=FONT, textSize=100)
LEFT_A = [("rond_vert", GRN, 1), ("rond_rouge", RED, 1), ("levier", AMB, 0.6)]
RIGHT_A = [("rond_bleu", BLU, 1), ("start_noir", RED, 1), ("bascule_lum", GRN, 0.62)]
LEFT_F = [("f_phares", GRN, 1), ("f_essuie_glace", BLU, 1), ("f_warning", AMB, 1)]
RIGHT_F = [("f_klaxon", AMB, 1), ("f_ventilation", BLU, 1), ("f_carburant", GRN, 1)]
LEFT_R = [("securite", RED, 0.72), ("cle", AMB, 1), ("levier", AMB, 0.6)]
RIGHT_R = [("start", RED, 1), ("f_phares", GRN, 1), ("bascule", BLU, 0.62)]
LEFT_G = [("pit", AMB, 1), ("drs", GRN, 1), ("radio", BLU, 1)]
RIGHT_G = [("molette_anneau", RED, 1), ("alarm", RED, 1), ("power_noir", BLU, 1)]
CX, CW = 190, 620          # zone centrale

def center_gear(mat, col=RED):
    return [wid("rscbox", CX + 10, 14, CW - 20, 50, model=mat, kind="shift"),
            wid("rscgear", CX + (CW - 220) / 2, 78, 220, 320, frame=mat, inner="m1", color=col),
            scr(mat, CX + 10, 100, 170, 80, "speed"), lab(CX + 10, 190, 170, "KM/H"),
            scr(mat, CX + CW - 180, 100, 170, 80, "delta", "delta", 2, GRN), lab(CX + CW - 180, 190, 170, "DELTA"),
            wid("rscbox", CX + 10, 404, CW - 20, 50, model=mat, kind="matrice", content="auto", color=RED)]
def center_tyres(mat):
    return [wid("rscbox", CX + 10, 14, CW - 20, 50, model=mat, kind="shift"),
            wid("rsctyres", CX + 150, 74, 320, 320, tyre="", center="chassis", font=FONT),
            scr(mat, CX + 10, 90, 130, 90, "gear", col=RED), lab(CX + 10, 186, 130, "RAPPORT"),
            scr(mat, CX + CW - 140, 90, 130, 90, "speed"), lab(CX + CW - 140, 186, 130, "KM/H"),
            wid("rscbox", CX + 10, 404, CW - 20, 50, model=mat, kind="matrice", content="auto", color=RED)]
def center_map(mat):
    return [wid("trackmap", CX + 10, 14, 400, 434, color=""),
            wid("rscgear", CX + 420, 20, 190, 270, frame=mat, inner="m1", color=RED),
            scr(mat, CX + 420, 300, 190, 70, "pos"), lab(CX + 420, 374, 190, "POSITION"), scr(mat, CX + 420, 408, 190, 44, "cur", "time")]
def center_delta(mat):
    return [wid("rscbox", CX + 10, 14, CW - 20, 50, model=mat, kind="shift"),
            lab(CX + 10, 76, CW - 20, "DELTA"), scr(mat, CX + 10, 110, CW - 20, 130, "delta", "delta", 2, GRN),
            lab(CX + 10, 252, 295, "TOUR"), scr(mat, CX + 10, 286, 295, 80, "cur", "time"),
            lab(CX + 315, 252, 295, "MEILLEUR"), scr(mat, CX + 315, 286, 295, 80, "best", "time", col="#b23cff"),
            scr(mat, CX + 10, 380, 295, 70, "gear", col=RED), scr(mat, CX + 315, 380, 295, 70, "speed")]
def center_rally(mat):
    return [wid("rscinstr", CX + 10, 10, 300, 300, model="compteur", field="rpm", max=9000, maxField="maxRpm", div=1000, ticks=9, unit="x1000", font=FONT, stretch=False),
            wid("rscgear", CX + 330, 14, 190, 280, frame=mat, inner="m1", color=RED),
            wid("rscbox", CX + 530, 14, 80, 280, model=mat, kind="jauge", field="fuelFrac", min=0, max=1, color=GRN),
            scr(mat, CX + 10, 320, 300, 80, "speed"), scr(mat, CX + 330, 320, 280, 80, "cur", "time"),
            wid("rscvoyant", CX + 10, 410, 44, 44, model="v_rond", icon="mdi:car-brake-parking", color=RED, field="handbrake", op=">", v=0.5),
            wid("rscvoyant", CX + 64, 410, 44, 44, model="v_carre", icon="mdi:car-light-dimmed", color=GRN, field="lights", op="==", v=1),
            wid("rscbox", CX + 120, 410, 490, 44, model=mat, kind="matrice", content="auto", color=RED)]
def center_gt3set(mat):
    o = [wid("rscbox", CX + 10, 14, CW - 20, 50, model=mat, kind="shift"),
         wid("rscgear", CX + (CW - 170) / 2, 76, 170, 250, frame=mat, inner="m1", color=RED)]
    for i, (t, f, c, d) in enumerate((("TC", "tc", AMB, 0), ("ABS", "abs", AMB, 0), ("BB", "bb", BLU, 1), ("MAP", "map", GRN, 0))):
        x = CX + 10 if i < 2 else CX + CW - 215; y = 80 + (i % 2) * 125
        o += [lab(x, y, 205, t), scr(mat, x, y + 34, 205, 80, f, dec=d, col=c)]
    o += [scr(mat, CX + 10, 340, 295, 110, "delta", "delta", 2, GRN), scr(mat, CX + 315, 340, 295, 110, "fuelLaps", dec=1, col=GRN)]
    return o
def center_vintage(mat):
    return [wid("rscdial", CX + 10, 10, 300, 300, model="blanc", field="rpm", min=0, max=8000, div=1000, ticks=8, redFrom=2, unit="tr/min", stretch=False),
            wid("rscdial", CX + 310, 10, 300, 300, model="blanc", field="speed", min=0, max=240, ticks=8, redFrom=0, unit="km/h", stretch=False),
            wid("rscinstr", CX + 20, 318, 200, 136, model="compteur_p", field="water", min=40, max=130, unit="°C eau", font=FONT, stretch=False),
            wid("rscgear", CX + 255, 314, 110, 145, frame=mat, inner="m1", color=AMB),
            wid("rscinstr", CX + 400, 318, 200, 136, model="compteur_p", field="oil", min=40, max=150, unit="°C huile", font=FONT, stretch=False)]
def center_chauffe(mat):           # comme son ancien panneau : chronos en haut, pneus au milieu
    return [scr(mat, CX + 10, 14, 295, 80, "delta", "delta", 3, GRN), scr(mat, CX + 315, 14, 295, 80, "last", "time"),
            wid("rsctyres", CX + 150, 104, 320, 300, tyre="", center="chassis", font=FONT),
            scr(mat, CX + 10, 150, 130, 90, "gear", col=RED), lab(CX + 10, 246, 130, "RAPPORT"),
            scr(mat, CX + CW - 140, 150, 130, 90, "fuelLaps", dec=1, col=GRN), lab(CX + CW - 140, 246, 130, "CARBU TOURS"),
            wid("rscbox", CX + 10, 410, CW - 20, 44, model=mat, kind="shift")]

PRESETS = [
 ("gear_forge", "Rapport · carbone forgé", "carbone_forge", LEFT_A, RIGHT_A, center_gear),
 ("pneus_brillant", "Pneus · carbone brillant", "carbone_brillant", LEFT_A, RIGHT_A, center_tyres),
 ("map_anodise", "Carte du circuit · anodisé", "anodise", LEFT_G, RIGHT_G, center_map),
 ("delta_mat", "Delta · carbone mat", "carbone_mat", LEFT_G, RIGHT_G, center_delta),
 ("rallye_forge", "Rallye · compte-tours", "carbone_forge", LEFT_R, RIGHT_R, center_rally),
 ("gt3_titane", "GT3 réglages TC/ABS/BB · titane", "titane", LEFT_G, RIGHT_A, center_gt3set),
 ("vintage_alu", "Vintage cadrans · alu", "alu", LEFT_F, RIGHT_F, center_vintage),
 ("chauffe_forge", "Pneus + chronos (comme ton ancien) · carbone forgé", "carbone_forge", LEFT_A, RIGHT_A, center_chauffe),
 ("gear_alu_fonctions", "Rapport · alu + boutons fonctions", "alu", LEFT_F, RIGHT_F, lambda m: center_gear(m, AMB)),
]
def simple3(out, mat, col):
    side(out, 5, [("rond_vert", GRN, 1), ("levier", AMB, 0.6), ("rond_rouge", RED, 1)])
    side(out, W - 185, [("rond_vert", GRN, 1), ("levier", AMB, 0.6), ("rond_rouge", RED, 1)])
    out.append(wid("rscgear", (W - 260) / 2, 40, 260, 382, frame=mat, inner="m1", color=col))
def simple6(out, mat, col):
    s = 112; gy = (H - 3 * s) / 4
    cols = [[("power_chrome", "#ffffff", 1), ("levier", AMB, 0.6), ("rond_rouge", RED, 1)],
            [("rond_vert", GRN, 1), ("start_noir", RED, 1), ("rond_bleu", BLU, 1)]]
    for side_ in (0, 1):
        for ci, colm in enumerate(cols):
            cx = 70 + ci * 130 if side_ == 0 else W - 70 - ci * 130      # miroir : colonne exterieure au bord
            for i, (m, c, r) in enumerate(colm):
                w = s * r; out.append(btn(m, cx - w / 2, gy + i * (s + gy), s, c, ratio=r))
    out.append(wid("rscgear", (W - 230) / 2, 50, 230, 362, frame=mat, inner="m1", color=col))
SIMPLE = [("simple_forge", "Simple · carbone forgé", "carbone_forge", simple6, RED), ("simple_brillant", "Simple · carbone brillant", "carbone_brillant", simple3, RED),
          ("simple_mat", "Simple · carbone mat", "carbone_mat", simple6, "#ffffff"), ("simple_titane", "Simple · titane", "titane", simple3, AMB),
          ("simple_alu", "Simple · alu brossé", "alu", simple6, RED), ("simple_anodise", "Simple · anodisé noir", "anodise", simple3, GRN)]
out_ids = []
for pid, name, mat, L, R, C in PRESETS:
    M.NUM[0] = 0; ws = []; frame(ws, mat)
    side(ws, 5, L); side(ws, W - 185, R); ws += C(mat)
    d = {"id": "rsc_wc_" + pid, "name": "Wheel Center · " + name, "category": "Wheel Center", "w": W, "h": H, "bg": "#000000",
         "note": "Téléphone au centre du volant (iPhone 11 / 19,5:9). Boutons à assigner dans le jeu.", "pages": [{"name": "Wheel Center", "widgets": ws}]}
    json.dump(d, open(os.path.join(DST, d['id'] + '.json'), "w", encoding="utf-8"), ensure_ascii=False, indent=1); out_ids.append(d["id"])
for pid, name, mat, fn, col in SIMPLE:
    M.NUM[0] = 0; ws = []; frame(ws, mat); fn(ws, mat, col)
    d = {"id": "rsc_wc_" + pid, "name": "Wheel Center · " + name, "category": "Wheel Center", "w": W, "h": H, "bg": "#000000",
         "note": "Téléphone au centre du volant : boutons symétriques et le rapport au milieu.", "pages": [{"name": "Wheel Center", "widgets": ws}]}
    json.dump(d, open(os.path.join(DST, d['id'] + '.json'), "w", encoding="utf-8"), ensure_ascii=False, indent=1); out_ids.append(d["id"])
print(json.dumps(out_ids))
