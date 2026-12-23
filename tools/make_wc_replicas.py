# -*- coding: utf-8 -*-
"""d312/d314 : Wheel Center « répliques » des volants Rally2 / R5 d'Assetto Corsa Rally
    python tools/make_wc_replicas.py [dossier_sortie]
- disposition, couleurs des boutons, molettes et rouleaux comme sur les volants
- étiquettes / pictos autour des boutons dessinés en vectoriel (image SVG intégrée au dash)
- touches : celles des box ACR de RSC (ACR > Paramètres > Commandes > Raccourcis, colonne CLAVIER)
- logo de marque : pastille vide ; l'utilisateur pose son image dessus (aucun logo de marque dans le dépôt)"""
import base64, json, os, sys
DST = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'buttonboxes')
W, H, FONT = 1000, 462, "RSC Titre"
N = [0]
K = {"START": "NUM0", "PHARES": "NUM1", "PH. ROUTE": "NUM2", "ESSUIE": "NUM3", "CLIGNO_G": "NUM4", "CLIGNO_D": "NUM5", "FREIN_MAIN": "NUM6",
     "SCT-": "NUM7", "SCT+": "NUM8", "ESS-": "NUM9", "ESS+": "NUMPLUS", "ABS-": "NUMMINUS", "ABS+": "NUMSTAR", "BB-": "NUMSLASH", "BB+": "NUMDOT",
     "CARTO-": "INSERT", "CARTO+": "DELETE", "N": "END", "R": "PGUP", "CAM": "PGDN", "ARRIERE": "LBRACKET", "": ""}
LATCHY = ("PHARES", "PH. ROUTE", "ESSUIE")


def wid(t, x, y, w, h, **k):
    N[0] += 1
    d = {"id": "p%04d" % N[0], "type": t, "x": round(x), "y": round(y), "w": round(w), "h": round(h)}
    d.update(k)
    return d


HUE = {"rond_rouge": "#ff2a1a", "rond_vert": "#22d04a", "rond_bleu": "#2a7cff"}   # boutons d'origine teintes : leur vraie couleur


def btn(cx, cy, s, model, fn="", latch=None, text="", color=None):
    color = color or HUE.get(model, "#ffffff")
    return wid("rscbtn", cx - s / 2, cy - s / 2, s, s, model=model, color=color, text=text, font=FONT,
               latch=bool(latch) if latch is not None else fn in LATCHY, key=K.get(fn, ""), act="", when="press")


def knob(cx, cy, s, model, fn, pos=6, color="#ffffff"):
    return wid("rscbtn", cx - s / 2, cy - s / 2, s, s, model=model, color=color, text="", font=FONT, latch=True, positions=pos, key=K.get(fn, ""), act="", when="press")


def roll(cx, cy, w, h, var, plus, minus, lo=1, hi=3):
    """molette a rouleau : haut = +1 (touche plus), bas = -1 (touche moins) ; compte la valeur (cases ABS / TC)"""
    return wid("dial", cx - w / 2, cy - h / 2, w, h, roller=True, field=var, var=var, min=lo, max=hi, wrap=True, plate=False, text="", color="#ffffff",
               keyPlus=K[plus], keyMinus=K[minus], key="")


def pastille(cx, cy, r, oval=False):
    w, h = (r * 2.6, r * 1.3) if oval else (r * 2, r * 2)
    return wid("rsctrim", cx - w / 2, cy - h / 2, w, h, model="pastille", text="")   # logo : element Image ajoute par l'utilisateur


# ---------------- pictos vectoriels (SVG) ----------------
def icon(nm, cx, cy, s=1.0, col="#ffffff", sw=2.4):
    g = '<g transform="translate(%g %g) scale(%g)" fill="none" stroke="%s" stroke-width="%g" stroke-linecap="round" stroke-linejoin="round">' % (cx, cy, s, col, sw / s)
    ws = '<path d="M-17 9 L-13 -7 Q0 -11 13 -7 L17 9 Z"/>'
    P = {
        "washer": ws + '<path d="M0 6 L0 -3 M-2 6 L-8 -2 M2 6 L8 -2" stroke-dasharray="2 2.5"/>',
        "wiper": ws + '<path d="M0 8 L-10 -5"/>',
        "wiperfast": ws + '<path d="M0 8 L-10 -5 M0 8 L4 -7"/>',
        "demist": ws + '<path d="M-7 5 q2 -3 0 -6 q-2 -3 0 -6 M0 5 q2 -3 0 -6 q-2 -3 0 -6 M7 5 q2 -3 0 -6 q-2 -3 0 -6"/>',
        "arrowL": '<path d="M-15 0 L-4 -10 L-4 -4 L15 -4 L15 4 L-4 4 L-4 10 Z"/>',
        "arrowR": '<path d="M15 0 L4 -10 L4 -4 L-15 -4 L-15 4 L4 4 L4 10 Z"/>',
        "speedo": '<path d="M-13 6 A13 13 0 1 1 13 6"/><path d="M-9 -1 L-6 0 M0 -9 L0 -6 M9 -1 L6 0 M0 4 L7 -6"/><circle cx="0" cy="4" r="2" fill="%s"/>' % col,
        "rocket": '<path d="M0 -14 Q7 -6 6 6 L-6 6 Q-7 -6 0 -14 Z" fill="%s"/><path d="M-6 0 L-11 8 L-5 6 M6 0 L11 8 L5 6 M-3 9 L0 15 L3 9"/>' % col,
        "highbeam": '<path d="M1 -10 Q15 -10 15 0 Q15 10 1 10 Z"/><path d="M-15 -7 L-4 -7 M-15 -2.3 L-4 -2.3 M-15 2.3 L-4 2.3 M-15 7 L-4 7"/>',
        "lowbeam": '<path d="M1 -10 Q15 -10 15 0 Q15 10 1 10 Z"/><path d="M-15 -4 L-4 -7 M-15 1 L-4 -2 M-15 6 L-4 3"/>',
        "horn": '<path d="M-15 -3 L-5 -3 L8 -11 L8 11 L-5 3 L-15 3 Z"/>',
        "turbo": '<circle cx="0" cy="0" r="11"/><path d="M0 -5 A5 5 0 1 1 -5 0 M11 0 L16 0 L16 -6 L9 -6"/>',
        "lightpod": '<path d="M-16 8 L16 8"/><circle cx="-10" cy="1" r="3.5"/><circle cx="-3.5" cy="-2" r="3.5"/><circle cx="3.5" cy="-2" r="3.5"/><circle cx="10" cy="1" r="3.5"/>'
                    '<path d="M-12 -7 L-14 -11 M-4 -9 L-5 -14 M4 -9 L5 -14 M12 -7 L14 -11"/>',
        "ledbar": '<rect x="-3" y="-14" width="6" height="5" fill="%s"/><rect x="-3" y="-7" width="6" height="5" fill="%s"/><rect x="-3" y="0" width="6" height="5" fill="%s"/><rect x="-3" y="7" width="6" height="5"/>' % (col, col, col),
    }
    return g + P[nm] + '</g>'


def text(t, x, y, size=15, col="#ffffff", anchor="middle"):
    lines = t.split("\n"); out = ""
    for i, l in enumerate(lines):
        yy = y + (i - (len(lines) - 1) / 2) * size * 1.05
        out += '<text x="%g" y="%g" font-family="Arial, Helvetica, sans-serif" font-weight="bold" font-size="%g" fill="%s" text-anchor="%s" dominant-baseline="central">%s</text>' % (x, yy, size, col, anchor, l)
    return out


def poly(pts, col="#ffffff", sw=2.2, fill="none"):
    return '<path d="M%s Z" fill="%s" stroke="%s" stroke-width="%g" stroke-linejoin="round"/>' % (" L".join("%g %g" % p for p in pts), fill, col, sw)


def rrect(x, y, w, h, r=8, col="#ffffff", sw=2.2, fill="none"):
    return '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s" stroke="%s" stroke-width="%g"/>' % (x, y, w, h, r, fill, col, sw)


def svg_layer(body):
    s = '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">%s</svg>' % (W, H, W, H, body)
    return wid("image", 0, 0, W, H, src="data:image/svg+xml;base64," + base64.b64encode(s.encode("utf-8")).decode(), fit="stretch", lock=True)


def dash(did, name, fond, light, widgets, note):
    return {"id": did, "name": name, "category": "Wheel Center", "w": W, "h": H, "bg": "#000000", "popup": False,
            "note": note, "pages": [{"widgets": [wid("rscfond", 0, 0, W, H, model=fond, light=light)] + widgets}]}


# ---------------- Skoda Fabia Rally2 ----------------
def fabia():
    N[0] = 0; S = 66; B = "#ffffff"; o = []
    def lab_l(cx, cy, w, h, ic):      # etiquette a droite d'un bouton de gauche : cote droit en biais
        x0, y0 = cx - w / 2, cy - h / 2
        return poly([(x0, y0), (x0 + w - 14, y0), (x0 + w + 8, y0 + h), (x0, y0 + h)], B) + icon(ic, cx + 4, cy, 1.05)
    def lab_r(cx, cy, w, h, ic):      # etiquette a gauche d'un bouton de droite : cote gauche en biais
        x0, y0 = cx - w / 2, cy - h / 2
        return poly([(x0 + 14, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0 - 8, y0 + h)], B) + icon(ic, cx - 4, cy, 1.05)
    svg = ""
    svg += lab_l(180, 88, 120, 52, "washer") + lab_l(186, 176, 120, 52, "wiper") + lab_l(290, 262, 116, 52, "demist") + lab_l(362, 330, 110, 52, "arrowL")
    svg += lab_r(820, 76, 120, 52, "highbeam") + lab_r(808, 158, 120, 52, "rocket") + lab_r(718, 244, 116, 52, "speedo") + lab_r(642, 330, 110, 52, "arrowR")
    svg += poly([(436, 304), (564, 304), (544, 376), (456, 376)], B)          # route + damier sous le bouton rouge central
    svg += '<path d="M452 314 L466 366 M476 314 L484 366" stroke="%s" stroke-width="2" stroke-dasharray="7 5"/>' % B
    for r in range(3):
        for c in range(4):
            if (r + c) % 2 == 0:
                svg += '<rect x="%g" y="%g" width="15" height="17" fill="%s"/>' % (494 + c * 15 - r * 5, 310 + r * 17, B)
    svg += poly([(430, 388), (570, 388), (566, 436), (434, 436)], B) + icon("horn", 478, 412, 0.95) + icon("lowbeam", 524, 412, 0.95)
    svg += poly([(370, 22), (632, 22), (632, 70), (370, 70)], B) + icon("turbo", 432, 46, 1.0) + icon("lightpod", 572, 46, 1.0)
    svg += '<path d="M270 98 L322 22" stroke="%s" stroke-width="2"/>' % B
    o.append(svg_layer(svg))
    o.append(pastille(500, 170, 74))
    o += [knob(316, 52, 76, "molette_rally", "CARTO+", 6), knob(684, 52, 76, "molette_rally", "PHARES", 3)]
    o += [btn(84, 88, S, "dome_jaune", "ESS+"), btn(92, 176, S, "dome_bleuciel", "ESSUIE", latch=True), btn(196, 262, S, "dome_blanc", "ARRIERE"),
          btn(272, 330, S, "dome_bleuciel", "CLIGNO_G")]
    o += [btn(916, 76, S, "dome_bleuciel", "PH. ROUTE", latch=True), btn(904, 158, S, "rond_rouge", "SCT+"), btn(812, 244, S, "dome_blanc", "ABS+"),
          btn(730, 330, S, "dome_bleuciel", "CLIGNO_D")]
    o += [btn(500, 262, S, "rond_rouge", "START")]
    o += [btn(398, 412, 58, "dome_gris", "FREIN_MAIN"), btn(602, 412, 58, "dome_jaune", "PH. ROUTE", latch=False)]
    o += [wid("rscbtn", 262, 160, 40, 24, model="b_carre", color="#ffffff", text="", font=FONT, latch=False, stretch=True, key=K["N"], act="", when="press")]
    return dash("rsc_wc_replique_fabia", "Wheel Center · Réplique Fabia Rally2", "anodise_noir", 0.5, o,
                "Réplique du volant Skoda Fabia Rally2. Touches des box ACR de RSC (renommables). Logo : ajoute ton image sur la pastille.")


# ---------------- VW Polo GTI R5 ----------------
def polo():
    N[0] = 0; S = 74; B = "#ffffff"; o = []
    svg = ""
    svg += rrect(140, 58, 86, 44, 6, B) + icon("wiperfast", 183, 80, 1.0)
    svg += rrect(152, 148, 86, 44, 6, B) + icon("wiper", 195, 170, 1.0)
    svg += rrect(208, 236, 96, 50, 6, B) + text("START\nLAUNCH", 256, 261, 14)
    svg += poly([(262, 18), (330, 18), (330, 62), (306, 62), (296, 72), (286, 62), (262, 62)], B) + icon("arrowL", 296, 40, 0.95)
    svg += poly([(670, 18), (738, 18), (738, 62), (714, 62), (704, 72), (694, 62), (670, 62)], B) + icon("arrowR", 704, 40, 0.95)
    svg += rrect(770, 54, 92, 50, 6, B) + text("RESET\nTRIP", 816, 79, 14)
    svg += rrect(760, 148, 86, 44, 6, B) + icon("lowbeam", 803, 170, 1.0)
    svg += rrect(700, 236, 96, 50, 6, B) + text("START\nRPM", 748, 261, 14)
    svg += rrect(296, 300, 92, 46, 6, B) + text("ENGINE\nMAP", 342, 323, 13)
    svg += rrect(612, 300, 92, 46, 6, B) + icon("lowbeam", 658, 323, 0.95)
    o.append(svg_layer(svg))
    o.append(pastille(500, 190, 86))
    o += [btn(84, 80, S, "rond_vert", "ESS+"), btn(96, 170, S, "rond_vert", "ESSUIE", latch=True), btn(150, 261, S, "rond_rouge", "START")]
    o += [btn(296, 120, S - 6, "dome_orange", "CLIGNO_G"), btn(704, 120, S - 6, "dome_orange", "CLIGNO_D")]
    o += [btn(916, 79, S, "dome_blanc", "SCT+"), btn(904, 170, S, "dome_bleuciel", "PHARES"), btn(852, 261, S, "dome_blanc", "ABS+")]
    o += [knob(342, 400, 104, "molette_graduee", "CARTO+", 6), knob(658, 400, 104, "molette_graduee", "PH. ROUTE", 2)]
    return dash("rsc_wc_replique_polo", "Wheel Center · Réplique Polo GTI R5", "anodise_noir", 0.85, o,
                "Réplique du volant VW Polo GTI R5. Touches des box ACR de RSC (renommables). Logo : ajoute ton image sur la pastille.")


# ---------------- Hyundai i20 N Rally2 ----------------
def i20():
    N[0] = 0; S = 70; B = "#ffffff"; o = []
    def lab(x, y, w, t, h=34, sz=14):  # etiquette blanche arrondie (vide = case pleine)
        return rrect(x, y - h / 2, w, h, 8, B) + (text(t, x + w / 2, y, sz) if t else '<rect x="%g" y="%g" width="%g" height="%g" rx="4" fill="%s"/>' % (x + 8, y - h / 2 + 7, w - 16, h - 14, B))
    svg = ""
    svg += lab(130, 180, 96, "LAUNCH") + lab(330, 222, 92, "START") + lab(150, 270, 80, "RPM") + lab(200, 330, 70, "") + lab(260, 425, 96, "ALARM")
    svg += lab(774, 180, 96, "FLASH") + lab(578, 222, 70, "") + lab(770, 270, 86, "SHIFT") + lab(730, 330, 70, "") + lab(644, 425, 96, "HORN")
    svg += poly([(332, 120), (392, 120), (392, 158), (332, 158)], B) + icon("arrowL", 362, 139, 0.85)
    svg += poly([(608, 120), (668, 120), (668, 158), (608, 158)], B) + icon("arrowR", 638, 139, 0.85)
    svg += rrect(96, 22, 96, 34, 8, B) + text("WIPER", 144, 39, 14) + icon("ledbar", 178, 100, 1.6)
    svg += rrect(808, 22, 96, 34, 8, B) + text("LIGHT", 856, 39, 14) + icon("ledbar", 822, 100, 1.6)
    svg += rrect(316, 12, 86, 30, 8, B) + text("BOOST", 359, 27, 13) + rrect(598, 12, 86, 30, 8, B) + text("ALS", 641, 27, 13)
    svg += '<circle cx="290" cy="222" r="38" fill="none" stroke="#ff2a1a" stroke-width="5"/>'      # START : bague rouge
    o.append(svg_layer(svg))
    o.append(pastille(500, 345, 70, oval=True))
    o += [roll(36, 100, 52, 120, "sct", "SCT+", "SCT-"), roll(964, 100, 52, 120, "abs", "ABS+", "ABS-")]
    o += [knob(250, 82, 100, "molette_graduee", "ESSUIE", 4), knob(750, 82, 100, "molette_graduee", "PHARES", 3)]
    o += [btn(296, 139, S, "rond_chrome", "CLIGNO_G"), btn(704, 139, S, "rond_chrome", "CLIGNO_D")]
    o += [btn(92, 180, S, "rond_chrome", "CARTO+"), btn(908, 180, S, "rond_chrome", "PH. ROUTE", latch=False)]
    o += [btn(290, 222, S, "rond_chrome", "START"), btn(682, 222, S, "rond_chrome", "BB-")]
    o += [btn(112, 270, S, "rond_chrome", "CARTO-"), btn(888, 270, S, "rond_chrome", "BB+")]
    o += [btn(160, 330, S, "rond_chrome", "N"), btn(840, 330, S, "rond_chrome", "R")]
    o += [btn(392, 425, S - 4, "rond_chrome", "FREIN_MAIN"), btn(608, 425, S - 4, "rond_chrome", "ARRIERE")]
    return dash("rsc_wc_replique_i20", "Wheel Center · Réplique i20 N Rally2", "anodise_noir", 0.45, o,
                "Réplique du volant Hyundai i20 N Rally2. Touches des box ACR de RSC (renommables). Logo : ajoute ton image sur la pastille.")


if __name__ == "__main__":
    os.makedirs(DST, exist_ok=True)
    for d in (fabia(), polo(), i20()):
        with open(os.path.join(DST, d["id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print(d["id"])
