# -*- coding: utf-8 -*-
"""d278 : fabrique les button box et dashboards « photo » RSC par jeu (tablette complet + telephone portrait simple).
Les touches reprennent celles des button box de base (buttonboxes/bbg_<jeu>.json) : a assigner une fois dans le jeu.
    python tools/make_rsc_boxes.py <dossier_sortie>
"""
import json, os, sys

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAMES = [("acr", "Assetto Corsa Rally", "ACR", "carbone_forge", True), ("acc", "Assetto Corsa Competizione", "ACC", "carbone_brillant", False),
         ("ac", "Assetto Corsa", "AC", "alu", False), ("lmu", "Le Mans Ultimate", "LMU", "anodise", False),
         ("r3e", "RaceRoom", "R3E", "carbone_mat", False), ("ams2", "Automobilista 2", "AMS2", "titane", False)]
FOND = {"carbone_forge": "carbone_forge", "carbone_brillant": "carbone_brillant", "alu": "alu_brosse", "anodise": "anodise_noir", "carbone_mat": "carbone_mat", "titane": "titane"}
RED, AMB, GRN, BLU = "#ff2a1a", "#ff8a1a", "#22d04a", "#2a7cff"
FONT = "RSC Titre"
NUM = [0]


def wid(t, x, y, w, h, **k):
    NUM[0] += 1
    d = {"id": "r%04d" % NUM[0], "type": t, "x": round(x), "y": round(y), "w": round(w), "h": round(h)}
    d.update(k)
    return d


def keyprops(key):
    return {"key": key, "act": "", "when": "press"}


def label(x, y, w, text, h=46):
    return wid("rsctrim", x, y, w, h, model="plaque_noire", text=text, font=FONT, textSize=100)


def extract(g):
    d = json.load(open(os.path.join(SRC, "buttonboxes", "bbg_%s.json" % g), encoding="utf-8-sig"))
    p = d["pages"][0]["widgets"]
    tog, caps, pm, nav = [], [], [], []
    for i, w in enumerate(p):
        t = w.get("text")
        if w["type"] == "button" and t == "−":
            mid, plus = p[i + 1], p[i + 2]
            pm.append((mid.get("label") or mid.get("text") or "", mid.get("field", ""), w.get("key"), plus.get("key")))
        elif w["type"] in ("switch", "button") and w.get("key") and t in ("▲", "▼", "◀", "▶", "OK"):
            nav.append((t, w["key"]))
        elif w["type"] in ("switch", "button") and w.get("key") and t not in ("−", "+"):
            (caps if w.get("style") in ("cap", "shift") else tog).append((w.get("style"), t, w["key"]))
    return tog, caps, pm, nav


def toggle_widget(style, text, key, x, y, s):
    """un interrupteur / bouton photo selon le role (cle de contact, demarrage, bascule, poussoir)"""
    t = text.upper()
    if style == "start" or t == "START":
        return wid("rscbtn", x, y, s, s, model="start_noir", color=RED, **keyprops(key))
    if style == "kill" and "IGNITION" in t:
        return wid("rscbtn", x, y, s * 0.72, s, model="securite", color=RED, **keyprops(key))
    if style == "kill":
        return wid("rscbtn", x, y, s * 0.6, s, model="levier", color=AMB, field="limiter" if "PIT" in t else "", **keyprops(key))
    if style == "rocker":
        return wid("rscbtn", x, y, s * 0.62, s, model="bascule_lum", color=GRN if "PHARE" in t else BLU, field="lights" if t == "PHARES" else "", **keyprops(key))
    return wid("rscbtn", x, y, s, s, model="b_carre", text=text.replace("APPEL PHARES", "APPEL").replace("DEMANDE STAND", "STAND"), font=FONT, color=AMB, latch=False, **keyprops(key))


def pm_block(out, x, y, w, h, lab, field, km, kp, mat, fmt="num", dec=0):
    b = min(h, w * 0.27)
    out.append(label(x, y - 52, w, lab))
    out.append(wid("rscbtn", x, y, b, h, model="b_carre", text="−", font=FONT, textSize=140, color="#ffffff", latch=False, stretch=True, **keyprops(km)))
    if field:
        out.append(wid("rscbox", x + b + 8, y, w - 2 * b - 16, h, model=mat, kind="ecran", field=field, format=fmt, decimals=dec, align="center", font=FONT, color=RED, textSize=100))
    else:
        out.append(wid("rsctrim", x + b + 8, y, w - 2 * b - 16, h, model="plaque_alu", text=lab, font=FONT))
    out.append(wid("rscbtn", x + w - b, y, b, h, model="b_carre", text="+", font=FONT, textSize=140, color="#ffffff", latch=False, stretch=True, **keyprops(kp)))


def voyants(out, x, y, s, gap, rally):
    L = [("v_rond", "mdi:car-brake-abs", AMB, "absActive"), ("v_rond", "mdi:car-traction-control", AMB, "tcActive"),
         ("v_rect", "", AMB, "limiter"), ("v_carre", "mdi:car-light-dimmed", GRN, "lights")]
    if rally:
        L[2] = ("v_rond", "mdi:car-brake-parking", RED, "handbrake")
    for i, (m, ic, col, f) in enumerate(L):
        out.append(wid("rscvoyant", x + i * (s + gap), y, s * (1.6 if m == "v_rect" else 1), s, model=m, icon=ic, text="PIT" if m == "v_rect" else "", font=FONT, color=col, field=f,
                       op=">" if f == "handbrake" else "==", v=0.5 if f == "handbrake" else 1))


def box_tablet(g, name, short, mat, rally):
    tog, caps, pm, nav = extract(g)
    W, H, out = 1600, 900, []
    out.append(wid("rscfond", 0, 0, W, H, model=FOND[mat], light=0.75))
    out.append(wid("rscbox", 20, 18, 380, 92, model=mat, kind="matrice", content="auto", color=RED))
    out.append(wid("rscbox", 420, 30, 760, 64, model=mat, kind="shift"))
    voyants(out, 1200, 24, 78, 12, rally)
    n = min(7, len(tog)); slot = 1560 / max(n, 1)
    for i, (st, t, k) in enumerate(tog[:7]):
        s = 170; x = 20 + i * slot + (slot - s) / 2
        wdg = toggle_widget(st, t, k, x + (s - min(s, s)) / 2, 150, s)
        wdg["x"] = round(20 + i * slot + (slot - wdg["w"]) / 2)
        out.append(wdg)
        out.append(label(20 + i * slot + 10, 335, slot - 20, t.replace("APPEL PHARES", "APPEL PH.")))
    m = min(5, len(pm)); slot = 1560 / max(m, 1)
    for i, (lab, f, km, kp) in enumerate(pm[:5]):
        pm_block(out, 20 + i * slot + 10, 462, slot - 20, 120, lab, f, km, kp, mat, dec=1 if f == "bb" else 0)
    cx = 20; cw, ch, cy = 172, 104, 620
    per = 6 if nav else 8
    for i, (st, t, k) in enumerate(caps[:per * 2]):
        r, c = divmod(i, per)
        out.append(wid("rscbtn", cx + c * (cw + 12), cy + r * (ch + 14), cw, ch, model="b_carre", text=t, font=FONT, textSize=70, color=AMB, latch=False, stretch=True, **keyprops(k)))
    if nav:
        N = dict(nav); bx, by, b = 1330, 610, 78
        for t, dx, dy in (("▲", 1, 0), ("◀", 0, 1), ("OK", 1, 1), ("▶", 2, 1), ("▼", 1, 2)):
            if t in N:
                out.append(wid("rscbtn", bx + dx * (b + 8), by + dy * (b + 8), b, b, model="b_carre", text=t, font=FONT, color="#ffffff", latch=False, **keyprops(N[t])))
    return {"id": "rsc_bb_%s_tab" % g, "name": "RSC %s · button box tablette" % short, "game": short, "category": "Button box", "w": W, "h": H, "bg": "#000000",
            "note": "Touches à assigner dans %s (voir la liste RSC)." % name, "pages": [{"name": "Box", "widgets": out}]}


def box_phone(g, name, short, mat, rally):
    tog, caps, pm, nav = extract(g)
    W, H, out = 900, 1600, []
    out.append(wid("rscfond", 0, 0, W, H, model=FOND[mat], light=0.75))
    out.append(wid("rscbox", 40, 30, 820, 70, model=mat, kind="shift"))
    out.append(wid("rscbox", 40, 120, 820, 150, model=mat, kind="matrice", content="auto", color=RED))
    main = [x for x in tog if x[1].upper() in ("START", "IGNITION", "PIT LIMIT", "PHARES", "FREIN À MAIN", "PH. ROUTE")][:4]
    for i, (st, t, k) in enumerate(main):
        r, c = divmod(i, 2); s = 250
        wdg = toggle_widget(st, t, k, 0, 0, s); wdg["x"] = round(40 + c * 420 + (400 - wdg["w"]) / 2); wdg["y"] = 320 + r * 330
        out.append(wdg); out.append(label(60 + c * 420, 320 + r * 330 + 260, 360, t))
    y0 = 320 + ((len(main) + 1) // 2) * 330 + 60
    for i, (lab, f, km, kp) in enumerate([p for p in pm if p[1]][:3]):
        pm_block(out, 40, y0 + i * 190, 820, 120, lab, f, km, kp, mat, dec=1 if f == "bb" else 0)
    return {"id": "rsc_bb_%s_tel" % g, "name": "RSC %s · button box téléphone" % short, "game": short, "category": "Button box", "w": W, "h": H, "bg": "#000000",
            "note": "Version simple, portrait.", "pages": [{"name": "Box", "widgets": out}]}


def dash_tablet(g, name, short, mat, rally):
    W, H, out = 1600, 900, []
    out.append(wid("rscfond", 0, 0, W, H, model=FOND[mat], light=0.65))
    out.append(wid("rscbox", 350, 22, 900, 72, model=mat, kind="shift"))
    out.append(wid("rscgear", 650, 120, 300, 500, frame=mat, inner="m1", color=RED))
    out.append(wid("rscinstr", 40, 120, 380, 380, model="compteur", field="rpm", max=9000, maxField="maxRpm", div=1000, ticks=9, unit="x1000", font=FONT, stretch=False))
    out.append(wid("rscbox", 40, 520, 380, 150, model=mat, kind="ecran", field="speed", align="center", font=FONT, color=RED, suffix=""))
    rows = [("STAGE" if rally else "TOUR", "cur", "time"), ("MEILLEUR" if not rally else "DERNIER", "best" if not rally else "last", "time"), ("DELTA", "delta", "delta")]
    for i, (lab, f, fm) in enumerate(rows):
        out.append(label(1180, 112 + i * 170, 380, lab, 40))
        out.append(wid("rscbox", 1180, 156 + i * 170, 380, 110, model=mat, kind="ecran", field=f, format=fm, decimals=2 if f == "delta" else 0, align="center", font=FONT,
                       color=GRN if f == "delta" else RED))
    voyants(out, 40, 720, 80, 14, rally)
    out.append(wid("rscbox", 460, 690, 680, 140, model=mat, kind="matrice", content="auto", color=RED))
    if rally:
        out.append(wid("rsccar", 1180, 640, 300, 240, model="rallye_wrc", lights="auto", halo="barre", font=FONT))
    else:
        out.append(wid("rsctyres", 1180, 650, 290, 230, tyre="", center="chassis", font=FONT))
    out.append(wid("rscbox", 1495, 650, 70, 230, model=mat, kind="jauge", field="fuelFrac", min=0, max=1, color=GRN))
    return {"id": "rsc_dash_%s_tab" % g, "name": "RSC %s · dash tablette" % short, "game": short, "category": "Dashs RSC", "w": W, "h": H, "bg": "#000000",
            "note": "Version complète, paysage.", "pages": [{"name": "Course", "widgets": out}]}


def dash_phone(g, name, short, mat, rally):
    W, H, out = 900, 1600, []
    out.append(wid("rscfond", 0, 0, W, H, model=FOND[mat], light=0.65))
    out.append(wid("rscbox", 40, 40, 820, 72, model=mat, kind="shift"))
    out.append(wid("rscgear", 250, 150, 400, 660, frame=mat, inner="m1", color=RED))
    out.append(wid("rscbox", 40, 850, 820, 210, model=mat, kind="ecran", field="speed", align="center", font=FONT, color=RED))
    out.append(label(40, 1090, 400, "STAGE" if rally else "TOUR", 40)); out.append(label(460, 1090, 400, "DELTA", 40))
    out.append(wid("rscbox", 40, 1136, 400, 150, model=mat, kind="ecran", field="cur", format="time", align="center", font=FONT, color=RED))
    out.append(wid("rscbox", 460, 1136, 400, 150, model=mat, kind="ecran", field="delta", format="delta", decimals=2, align="center", font=FONT, color=GRN))
    out.append(wid("rscbox", 40, 1320, 690, 130, model=mat, kind="matrice", content="auto", color=RED))
    out.append(wid("rscbox", 770, 1310, 90, 250, model=mat, kind="jauge", field="fuelFrac", min=0, max=1, color=GRN))
    voyants(out, 40, 1475, 90, 20, rally)
    return {"id": "rsc_dash_%s_tel" % g, "name": "RSC %s · dash téléphone" % short, "game": short, "category": "Dashs RSC", "w": W, "h": H, "bg": "#000000",
            "note": "Version simple, portrait.", "pages": [{"name": "Course", "widgets": out}]}


def main():
    dst = sys.argv[1]
    os.makedirs(dst, exist_ok=True)
    keys = {}
    for g, name, short, mat, rally in GAMES:
        for fn in (box_tablet, box_phone, dash_tablet, dash_phone):
            NUM[0] = 0
            d = fn(g, name, short, mat, rally)
            json.dump(d, open(os.path.join(dst, d["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        tog, caps, pm, nav = extract(g)
        keys[short] = {"name": name, "toggles": [(t, k) for _, t, k in tog], "caps": [(t, k) for _, t, k in caps], "pm": [(l, km, kp) for l, f, km, kp in pm], "nav": nav}
    json.dump(keys, open(os.path.join(dst, "_touches.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__" and len(sys.argv) <= 2:
    main()


# ---------------- d279 : manettes (telephone a l'horizontale) ----------------
FP = json.load(open(os.path.join(SRC, "tools", "manette_facades.json"), encoding="utf-8")) if os.path.exists(os.path.join(SRC, "tools", "manette_facades.json")) else {}


def manette(model, mode):
    NUM[0] = 0
    W, H, out = 2000, 900, []
    m = FP[model]; k = 1900 / m["w"]; pw, ph = m["w"] * k, m["h"] * k; px, py = (W - pw) / 2, (H - ph) / 2
    out.append(wid("rscfond", 0, 0, W, H, model="carbone_forge", light=0.3))
    out.append(wid("rscmanette", px, py, pw, ph, model=model))
    hl, hr = [[px + h[0] * k, py + h[1] * k, h[2] * k, h[3] * k] for h in m["holes"]]
    def inset(h, f):
        s = min(h[2], h[3]) * f
        return h[0] + (h[2] - s) / 2, h[1] + (h[3] - s) / 2, s
    def buttons(cx, cy, r, s):
        for (t, key, dx, dy, v) in (("MENU", "TAB", 0, -1, 1), ("RETOUR", "ESC", -1, 0, 2), ("OK", "ENTER", 1, 0, 3), ("ESPACE", "SPACE", 0, 1, 4)):
            out.append(wid("rscpadbtn", cx + dx * r - s / 2, cy + dy * r - s / 2, s, s, text=t, font=FONT, color="#ffffff", textSize=100, variant=v, key=key, act="", when="press"))
    def stick(h):
        x, y, s = inset(h, 0.9); out.append(wid("stick", x, y, s, s, skin="rsc", color="#ff2a1a", dead=0.3))
    def dpad(h):
        x, y, s = inset(h, 0.86); out.append(wid("rscdpad", x, y, s, s, keyUp="UP", keyDown="DOWN", keyLeft="LEFT", keyRight="RIGHT", keyOk="ENTER"))
    def btns_in(h):
        cx, cy = h[0] + h[2] / 2, h[1] + h[3] / 2; s = min(h[2], h[3]) * 0.34; buttons(cx, cy, min(h[2], h[3]) * 0.3, s)
    if mode == "joy":
        stick(hl); btns_in(hr)
    elif mode == "dpad":
        dpad(hl); btns_in(hr)
    elif mode == "both":
        stick(hl); dpad(hr)
        s = 120; cx = W / 2; cy = py + ph * 0.78
        for i, (t, key, v) in enumerate((("RETOUR", "ESC", 2), ("MENU", "TAB", 1), ("ESPACE", "SPACE", 4), ("OK", "ENTER", 3))):
            out.append(wid("rscpadbtn", cx - 2 * (s + 14) + i * (s + 14) + 7, cy - s / 2, s, s, text=t, font=FONT, color="#ffffff", variant=v, key=key, act="", when="press"))
    else:   # trackpad
        dpad(hl); btns_in(hr)
        tw = (hr[0] - (hl[0] + hl[2])) * 0.8; th = ph * 0.36
        out.append(wid("pad", W / 2 - tw / 2, py + ph * 0.58, tw, th, skin="rsc", color="#ff2a1a", mode="mouse", sens=2.2, text="SOURIS"))
    lab = {"joy": "joystick + boutons", "dpad": "flèches + boutons", "both": "joystick + flèches", "pad": "trackpad + flèches + boutons"}[mode]
    nm = {"sport": "sport", "minimal": "minimaliste", "futur": "futuriste"}[model]
    return {"id": "rsc_manette_%s_%s" % (model, mode), "name": "RSC Manette · %s (%s)" % (lab, nm), "category": "Manettes", "w": W, "h": H, "bg": "#000000",
            "note": "Téléphone à l'horizontale : se balader dans les menus des jeux (flèches, Entrée, Échap, Tab, Espace).", "pages": [{"name": "Manette", "widgets": out}]}


def main_manettes(dst):
    for model, mode in (("sport", "joy"), ("minimal", "joy"), ("futur", "joy"), ("sport", "dpad"), ("sport", "both"), ("sport", "pad")):
        d = manette(model, mode)
        json.dump(d, open(os.path.join(dst, d["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[2] == "manettes":
    main_manettes(sys.argv[1])
