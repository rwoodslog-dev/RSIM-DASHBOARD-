(function () {
"use strict";
/* RSC Dashboard : cadres photo qui remplissent l'ecran sans deformation.
   Le cadre garde ses proportions ; seule une bande etroite au centre (la ou le bord est plat) est repetee en miroir
   pour l'allonger jusqu'au format de l'ecran. Un detail central (plaque, bouton) est retire de l'image et recolle au milieu. */
function tiles(c, img, sx, sy, sw, sh, dx, dy, dw, dh, horiz, n) {          // n tuiles alternees miroir / normal
  const step = (horiz ? dw : dh) / n;
  for (let i = 0; i < n; i++) { const flip = i % 2 === 0; c.save();
    if (horiz) { const x = dx + i * step; if (flip) { c.translate(x + step, dy); c.scale(-1, 1); c.drawImage(img, sx, sy, sw, sh, 0, 0, step + 0.6, dh); } else c.drawImage(img, sx, sy, sw, sh, x - 0.3, dy, step + 0.6, dh); }
    else { const y = dy + i * step; if (flip) { c.translate(dx, y + step); c.scale(1, -1); c.drawImage(img, sx, sy, sw, sh, 0, 0, dw, step + 0.6); } else c.drawImage(img, sx, sy, sw, sh, dx, y - 0.3, dw, step + 0.6); }
    c.restore(); }
}
function draw(c, img, m, X, Y, W, H, ov) {
  if (!img || !img.complete || !img.naturalWidth) return; const iw = img.naturalWidth, ih = img.naturalHeight;
  let s = H / ih, horiz = iw * s < W - 0.5; if (!horiz) s = W / iw;
  const ext = horiz ? W - iw * s : H - ih * s;
  c.save(); c.imageSmoothingEnabled = true; c.imageSmoothingQuality = "high";
  if (ext < 1) c.drawImage(img, X, Y, iw * s, ih * s);
  else if (horiz) { const cx = (m && m.sx) || Math.round(iw / 2), bw = Math.max(8, Math.round(iw * 0.03)), n = 2 * Math.max(1, Math.ceil(ext / (2 * bw * s)));
    c.drawImage(img, 0, 0, cx, ih, X, Y, cx * s + 0.3, H);
    tiles(c, img, cx - bw, 0, bw, ih, X + cx * s, Y, ext, H, true, n);
    c.drawImage(img, cx, 0, iw - cx, ih, X + cx * s + ext - 0.3, Y, (iw - cx) * s + 0.3, H); }
  else { const cy = Math.round(ih / 2), bh = Math.max(8, Math.round(ih * 0.03)), n = 2 * Math.max(1, Math.ceil(ext / (2 * bh * s)));
    c.drawImage(img, 0, 0, iw, cy, X, Y, W, cy * s + 0.3);
    tiles(c, img, 0, cy - bh, iw, bh, X, Y + cy * s, W, ext, false, n);
    c.drawImage(img, 0, cy, iw, ih - cy, X, Y + cy * s + ext - 0.3, W, (ih - cy) * s + 0.3); }
  if (m && m.ov && ov && ov.complete && ov.naturalWidth) { const [ox, oy, ow, oh] = m.ov, w = ow * s, h = oh * s;
    const y = horiz ? Y + oy * s : Y + (oy > ih / 2 ? oy * s + ext : oy * s);
    c.drawImage(ov, X + W / 2 - w / 2, y, w, h); }
  c.restore();
}
window.RSCCADRE = { draw };
})();
