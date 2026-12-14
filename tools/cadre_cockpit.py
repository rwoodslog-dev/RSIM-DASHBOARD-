"""Cadre « interieur de voiture de rallye » 1920x1080 : pare-brise transparent (le jeu dedans),
arceau, montants, pavillon, haut de tableau de bord en suedine avec surpiqure, et zone basse transparente
(le vrai setup filme par la webcam). Dessin original RSIM."""
import math
import random
import sys
import cairocffi as cairo
from PIL import Image, ImageFilter
import numpy as np

W, H = 1920, 1080
ACC = tuple(int(sys.argv[2][i:i + 2], 16) / 255 for i in (0, 2, 4)) if len(sys.argv) > 2 else (0.86, 0.08, 0.1)
OUT = sys.argv[1] if len(sys.argv) > 1 else "cadre.png"
DASH_TOP, DASH_BOT = 0.475 * H, 0.585 * H          # haut / bas du tableau de bord (la webcam commence dessous)


def window(c):                                      # pare-brise : trapeze arrondi, plus large en bas
    tl, tr, br, bl = (0.115 * W, 0.075 * H), (0.885 * W, 0.075 * H), (0.972 * W, DASH_TOP + 6), (0.028 * W, DASH_TOP + 6)
    r = 46
    c.new_path()
    c.move_to(tl[0] + r, tl[1])
    c.curve_to(0.4 * W, tl[1] - 10, 0.6 * W, tr[1] - 10, tr[0] - r, tr[1])
    c.curve_to(tr[0] - r * 0.3, tr[1], tr[0] + r * 0.2, tr[1] + r * 0.4, tr[0] + r * 0.12, tr[1] + r)
    c.line_to(br[0] - 4, br[1] - r)
    c.curve_to(br[0], br[1] - r * 0.4, br[0], br[1], br[0] - r, br[1])
    c.curve_to(0.6 * W, br[1] + 14, 0.4 * W, bl[1] + 14, bl[0] + r, bl[1])
    c.curve_to(bl[0], bl[1], bl[0], bl[1] - r * 0.4, bl[0] + 4, bl[1] - r)
    c.line_to(tl[0] - r * 0.12, tl[1] + r)
    c.curve_to(tl[0] - r * 0.2, tl[1] + r * 0.4, tl[0] + r * 0.3, tl[1], tl[0] + r, tl[1])
    c.close_path()


def tube(c, pts, wid, base=(0.80, 0.81, 0.83)):     # tube d'arceau : degrade cylindrique
    for i in range(12, 0, -1):
        k = i / 12.0
        sh = 0.35 + 0.65 * math.sin(k * math.pi / 2)
        c.set_source_rgba(base[0] * sh, base[1] * sh, base[2] * sh, 1)
        c.set_line_width(wid * k)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_line_join(cairo.LINE_JOIN_ROUND)
        c.new_path()
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.stroke()
    c.set_source_rgba(1, 1, 1, 0.35)               # reflet
    c.set_line_width(wid * 0.12)
    c.new_path()
    c.move_to(pts[0][0] - wid * 0.18, pts[0][1])
    for p in pts[1:]:
        c.line_to(p[0] - wid * 0.18, p[1])
    c.stroke()


def pad(c, a, b, wid):                              # mousse de protection noire sur l'arceau, bagues couleur aux bouts
    tube(c, [a, b], wid * 1.7, base=(0.17, 0.17, 0.18))
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    for t in (0.0, 1.0):
        x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        tube(c, [(x - ux * 7, y - uy * 7), (x + ux * 7, y + uy * 7)], wid * 1.75, base=ACC)


surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
c = cairo.Context(surf)
# habitacle (pavillon + montants + tableau de bord) : noir mat avec degrade
g = cairo.LinearGradient(0, 0, 0, DASH_BOT)
g.add_color_stop_rgb(0, 0.10, 0.105, 0.115)
g.add_color_stop_rgb(0.5, 0.055, 0.058, 0.064)
g.add_color_stop_rgb(1, 0.035, 0.036, 0.04)
c.set_source(g)
c.rectangle(0, 0, W, DASH_BOT)
c.fill()
# montants : un peu plus clairs, bord interieur
for side in (0, 1):
    c.save()
    if side:
        c.translate(W, 0)
        c.scale(-1, 1)
    g = cairo.LinearGradient(0, 0, 0.14 * W, 0)
    g.add_color_stop_rgba(0, 0.16, 0.165, 0.18, 1)
    g.add_color_stop_rgba(1, 0.06, 0.06, 0.07, 1)
    c.set_source(g)
    c.move_to(0, 0)
    c.line_to(0.13 * W, 0)
    c.line_to(0.07 * W, DASH_TOP)
    c.line_to(0, DASH_TOP + 40)
    c.close_path()
    c.fill()
    c.restore()
# pare-brise : trou + liseré
window(c)
c.set_operator(cairo.OPERATOR_CLEAR)
c.fill_preserve()
c.set_operator(cairo.OPERATOR_OVER)
c.set_source_rgba(0, 0, 0, 1)
c.set_line_width(14)
c.stroke_preserve()
c.set_source_rgba(0.22, 0.23, 0.25, 1)
c.set_line_width(3)
c.stroke()
# haut de tableau de bord (suedine) : bande legerement bombee
def dash_path(c):
    c.new_path()
    c.move_to(0, DASH_TOP + 26)
    c.curve_to(0.3 * W, DASH_TOP - 6, 0.7 * W, DASH_TOP - 6, W, DASH_TOP + 26)
    c.line_to(W, DASH_BOT + 10)
    c.curve_to(0.7 * W, DASH_BOT - 8, 0.3 * W, DASH_BOT - 8, 0, DASH_BOT + 10)
    c.close_path()


dash_path(c)
g = cairo.LinearGradient(0, DASH_TOP, 0, DASH_BOT)
g.add_color_stop_rgb(0, 0.16, 0.16, 0.17)
g.add_color_stop_rgb(0.18, 0.085, 0.085, 0.09)
g.add_color_stop_rgb(1, 0.045, 0.045, 0.05)
c.set_source(g)
c.fill()
# surpiqure couleur
c.save()
dash_path(c)
c.clip()
c.set_source_rgba(*ACC, 0.95)
c.set_line_width(3.2)
c.set_dash([14, 8])
for off in (0.62, 0.70):
    y0 = DASH_TOP + (DASH_BOT - DASH_TOP) * off
    c.new_path()
    c.move_to(0, y0 + 26)
    c.curve_to(0.3 * W, y0 - 6, 0.7 * W, y0 - 6, W, y0 + 26)
    c.stroke()
c.restore()
c.set_dash([])
# bord inferieur : liseré lumineux (cache la coupe avec la webcam)
for wdt, a in ((22, 0.10), (10, 0.25), (3, 0.9)):
    c.set_source_rgba(*ACC, a)
    c.set_line_width(wdt)
    c.new_path()
    c.move_to(0, DASH_BOT + 10)
    c.curve_to(0.3 * W, DASH_BOT - 8, 0.7 * W, DASH_BOT - 8, W, DASH_BOT + 10)
    c.stroke()
# arceau : barre de pavillon + montants qui descendent sur les cotes
tw = 34
tube(c, [(-40, 0.018 * H), (W + 40, 0.018 * H)], tw)
tube(c, [(0.095 * W, -20), (0.055 * W, 0.30 * H), (0.018 * W, 1.05 * H)], tw)
tube(c, [(0.905 * W, -20), (0.945 * W, 0.30 * H), (0.982 * W, 1.05 * H)], tw)
pad(c, (0.083 * W, 0.08 * H), (0.060 * W, 0.26 * H), tw)
pad(c, (0.917 * W, 0.08 * H), (0.940 * W, 0.26 * H), tw)
pad(c, (0.35 * W, 0.018 * H), (0.65 * W, 0.018 * H), tw)
# logo discret sur le tableau de bord
c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_ITALIC, cairo.FONT_WEIGHT_BOLD)
c.set_font_size(30)
c.set_source_rgba(0.55, 0.56, 0.6, 0.55)
c.move_to(0.835 * W, DASH_TOP + 62)
c.show_text("RSIM")
c.set_source_rgba(*ACC, 0.7)
c.rectangle(0.835 * W + 92, DASH_TOP + 40, 6, 22)
c.fill()
surf.write_to_png(OUT)

# texture suedine (grain) sur la partie opaque
im = Image.open(OUT).convert("RGBA")
a = np.array(im).astype(np.int16)
rng = np.random.default_rng(3)
n = rng.normal(0, 5, (H, W)).astype(np.int16)
op = a[..., 3] > 0
for k in range(3):
    a[..., k] = np.where(op, np.clip(a[..., k] + n, 0, 255), a[..., k])
Image.fromarray(a.astype(np.uint8), "RGBA").save(OUT)
