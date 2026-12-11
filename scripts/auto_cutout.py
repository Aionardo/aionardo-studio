#!/usr/bin/env python3
"""
Automatisches Freistellen für Charakter-Posen & Avatare (mit einfarbigem/hellem Hintergrund).
Entfernt den Außenhintergrund per Ecken-Flood-Fill sowie geschlossene Arm-/Bein-Zwischenräume
unterhalb des Kopfes, ohne helle Augen zu beschädigen.

Nutzung: python3 scripts/auto_cutout.py <eingang> <ausgang.png>
"""
import os
import sys
import numpy as np
from PIL import Image
from scipy import ndimage


def auto_cutout(src_path, dst_path):
    im = Image.open(src_path).convert("RGBA")
    arr = np.array(im)
    h, w = arr.shape[:2]

    border_alpha = np.concatenate([arr[0, :, 3], arr[-1, :, 3], arr[:, 0, 3], arr[:, -1, 3]])
    if (border_alpha < 30).mean() > 0.70:
        bbox = im.getbbox()
        out_im = im
        if bbox:
            x0, y0, x1, y1 = bbox
            pad = 16
            out_im = im.crop((max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)))
        os.makedirs(os.path.dirname(os.path.abspath(dst_path)), exist_ok=True)
        out_im.save(dst_path)
        return "already_transparent"

    rgb = arr[..., :3].astype(np.float32)
    corners = np.array([rgb[4, 4], rgb[4, w - 5], rgb[h - 5, 4], rgb[h - 5, w - 5]])
    bg = np.median(corners, axis=0)
    dist = np.sqrt(((rgb - bg) ** 2).sum(axis=-1))

    bg_mask = dist < 44.0
    lab, _ = ndimage.label(bg_mask)
    corner_labels = set()
    for cy, cx in [(0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1), (4, 4), (4, w - 5), (h - 5, 4), (h - 5, w - 5)]:
        if lab[cy, cx] > 0:
            corner_labels.add(lab[cy, cx])
    outer = np.isin(lab, list(corner_labels))

    # Auch echte geschlossene Hintergrund-Inseln (z. B. zwischen Arm und Hüfte / zwischen Beinen) entfernen,
    # aber nur Inseln mit deutlicher dunkler Kontur-Umrandung unterhalb des Kopfes — schützt Highlights & Kleidung.
    luma = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    yy = np.arange(h)[:, None]
    cand = (dist < 38.0) & (~outer) & (yy > int(h * 0.30))
    ilab, inum = ndimage.label(cand)
    inner_pockets = np.zeros((h, w), dtype=bool)
    max_pocket_area = int(0.06 * h * w)
    for k in range(1, inum + 1):
        m = ilab == k
        area = int(m.sum())
        if area < 150 or area > max_pocket_area:
            continue
        rim = ndimage.binary_dilation(m, iterations=4) & (~m)
        dark_rim = float((luma[rim] < 95).mean())
        if dark_rim >= 0.22 and float(dist[m].mean()) < 22.0 and float(dist[m].min()) < 6.0:
            inner_pockets |= m
    remove_mask = outer | inner_pockets

    fringe = ndimage.binary_dilation(remove_mask, iterations=2) & (~remove_mask) & (dist < 85.0)
    alpha = arr[..., 3].astype(np.float32)
    alpha[remove_mask] = 0.0
    alpha[fringe] = np.clip((dist[fringe] - 30.0) / 55.0 * 255.0, 0.0, 255.0)
    arr[..., 3] = alpha.astype(np.uint8)

    out_im = Image.fromarray(arr)
    bbox = out_im.getbbox()
    if bbox:
        x0, y0, x1, y1 = bbox
        pad = 16
        out_im = out_im.crop((max(0, x0 - pad), max(0, y0 - pad), min(w, x1 + pad), min(h, y1 + pad)))
    os.makedirs(os.path.dirname(os.path.abspath(dst_path)), exist_ok=True)
    out_im.save(dst_path)
    return "cutout_ok"


def detect_accent_hex(png_path, fallback="#DC7859"):
    arr = np.array(Image.open(png_path).convert("RGBA"))
    a = arr[..., 3] > 200
    if not a.any():
        return fallback
    pts = arr[a][:, :3].astype(np.float32) / 255.0
    cmax = pts.max(axis=1)
    cmin = pts.min(axis=1)
    delta = cmax - cmin
    sat = np.divide(delta, cmax, out=np.zeros_like(delta), where=cmax > 1e-4)
    # Ignore desaturated grey/white/black pixels; keep vivid character accent (e.g. sash/shirt)
    vivid = (sat > 0.32) & (cmax > 0.25) & (cmax < 0.96)
    if vivid.sum() < 50:
        return fallback
    med = np.median(pts[vivid] * 255.0, axis=0).astype(int)
    return "#{:02X}{:02X}{:02X}".format(*med)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Usage: auto_cutout.py <input> <output.png>")
    status = auto_cutout(sys.argv[1], sys.argv[2])
    print(f"AUTO-CUTOUT ({status}): {sys.argv[2]} | accent={detect_accent_hex(sys.argv[2])}")
