#!/usr/bin/env python3
"""
Plattformübergreifende Editorial Render-Engine (Windows, macOS, Linux).
Rendert anhand von scenes/scene_specs.json (oder storyboard.json Fallback)
exakte 24-fps CoreGraphics-kompatible Karten, Charts, Diagramme, Cursor, Stempel,
Highlight-Marker, Charakter-Posen & SFX mit Pillow + NumPy + FFmpeg.

CLI (kompatibel mit EditorialBin):
  python py_renderer.py --info
  python py_renderer.py --frame <sec> <out.png>
  python py_renderer.py --scene <idx> <out.mp4> [preview.png]
  python py_renderer.py --sfx <out.wav>
"""
import json
import math
import os
import re
import struct
import subprocess
import sys
import wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
import platform_tools
import scene_planner

W = int(os.environ.get("EDITORIAL_W") or 1280)
H = int(os.environ.get("EDITORIAL_H") or 720)
IS_VERTICAL = H > W
FPS = 24
TRANS_DUR = 0.55

JOB_DIR = os.path.abspath(os.environ.get("EDITORIAL_JOB_DIR") or ".")


def resolve_project_path(raw):
    if not raw:
        return ROOT
    if os.path.isabs(raw):
        return raw
    return os.path.normpath(os.path.join(ROOT, raw))


def load_theme():
    cands = [
        os.environ.get("EDITORIAL_THEME", ""),
        os.path.join(ROOT, "brand", "theme.json"),
        os.path.join(ROOT, "themes", "demo", "theme.json"),
    ]
    for p in cands:
        if p and os.path.isfile(p):
            try:
                return json.load(open(p, encoding="utf-8"))
            except Exception:
                pass
    return {}


THEME = load_theme()
PALETTE_RAW = THEME.get("palette") or {}


def hex_rgba(hx, alpha=255, fallback=(30, 27, 24)):
    s = str(hx or "").strip().lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), int(alpha))
        except Exception:
            pass
    return (fallback[0], fallback[1], fallback[2], int(alpha))


def col(key, fallback_rgb, alpha=255):
    return hex_rgba(PALETTE_RAW.get(key), alpha=alpha, fallback=fallback_rgb)


BG_BASE = col("bgBase", (217, 178, 144))
BG_LIGHT = col("bgLight", (236, 212, 186))
BG_DARK = col("bgDark", (190, 149, 114))
PAPER_CREAM = col("paper", (250, 240, 226))
PAPER_EDGE = col("paperEdge", (200, 175, 145))
PAPER_SHADOW = (40, 26, 18, 38)
INK_BLACK = col("ink", (36, 24, 18))
INK_MUTED = col("inkMuted", (110, 90, 74))
ACCENT = col("accent", (224, 113, 60))
RED_MARKER = col("marker", (198, 67, 43))
YELLOW_STICKY = col("highlight", (242, 182, 73))
GREEN_OK = col("ok", (78, 122, 88))
WHITE_CARD = (255, 253, 249, 255)


def env_or_theme_dir(env_key, sec, key, fallback):
    if os.environ.get(env_key):
        return resolve_project_path(os.environ[env_key])
    val = (THEME.get(sec) or {}).get(key) or fallback
    return resolve_project_path(val)


POSES_DIR = env_or_theme_dir("EDITORIAL_POSES_DIR", "character", "posesDir", "themes/demo/posen")
REGAL_DIR = env_or_theme_dir("EDITORIAL_REGAL_DIR", "paths", "regalDir", "themes/demo/props")
PROPS_DIR = env_or_theme_dir("EDITORIAL_PROPS_DIR", "paths", "propsDir", "editorial/assets/props")
SFX_DIR = env_or_theme_dir("EDITORIAL_SFX_DIR", "paths", "sfxDir", "brand/sfx")


# =========================================================================
# FONTS (Cross-Platform Windows + macOS + Linux)
# =========================================================================
_FONT_CANDIDATES = {
    "display": [
        r"C:\Windows\Fonts\georgiab.ttf",
        r"C:\Windows\Fonts\timesbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
        "/Library/Fonts/Georgia Bold.ttf",
        "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    ],
    "heading": [
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
    "mono": [
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\lucon.ttf",
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    ],
    "impact": [
        r"C:\Windows\Fonts\impact.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        "/System/Library/Fonts/Supplemental/Impact.ttf",
        "/Library/Fonts/Impact.ttf",
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ],
}
_FONT_PATH_CACHE = {}
_FONT_OBJ_CACHE = {}


def _resolve_font_path(role):
    if role in _FONT_PATH_CACHE:
        return _FONT_PATH_CACHE[role]
    for p in _FONT_CANDIDATES.get(role, []):
        if os.path.isfile(p):
            _FONT_PATH_CACHE[role] = p
            return p
    for role_fb in ("heading", "display", "mono", "impact"):
        for p in _FONT_CANDIDATES.get(role_fb, []):
            if os.path.isfile(p):
                _FONT_PATH_CACHE[role] = p
                return p
    _FONT_PATH_CACHE[role] = None
    return None


def get_font(role, size_px):
    sz = max(8, int(round(size_px)))
    key = (role, sz)
    if key in _FONT_OBJ_CACHE:
        return _FONT_OBJ_CACHE[key]
    fp = _resolve_font_path(role)
    f = None
    if fp:
        try:
            idx = 1 if (fp.endswith("HelveticaNeue.ttc") or fp.endswith("Menlo.ttc")) else 0
            f = ImageFont.truetype(fp, sz, index=idx)
        except Exception:
            try:
                f = ImageFont.truetype(fp, sz, index=0)
            except Exception:
                f = None
    if f is None:
        f = ImageFont.load_default()
    _FONT_OBJ_CACHE[key] = f
    return f


# =========================================================================
# TIMING & EASING HELPERS
# =========================================================================
def clamp01(t):
    return 0.0 if t <= 0.0 else (1.0 if t >= 1.0 else float(t))


def ease_out(t):
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in(t):
    t = clamp01(t)
    return t ** 3


def ease_in_out(t):
    t = clamp01(t)
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) / 2.0


def ease_back(t):
    t = clamp01(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def lerp(a, b, t):
    return a + (b - a) * t


def py_y(cg_y):
    """Wandelt CoreGraphics Y (unten=0) in Pillow Y (oben=0)."""
    return H - cg_y


def cg_box(x, y, w, h):
    """Wandelt CoreGraphics CGRect(x,y,w,h) in Pillow (x0,y0,x1,y1)."""
    return (float(x), float(H - (y + h)), float(x + w), float(H - y))


# =========================================================================
# BACKGROUND CACHE (ONCE)
# =========================================================================
def _build_bg():
    base = Image.new("RGBA", (W, H), BG_BASE)
    rng = np.random.default_rng(1337)
    arr = np.array(base, dtype=np.int16)
    # Dezente Papierstruktur & leichte Vignette
    noise = rng.integers(-6, 7, size=(H, W, 1), dtype=np.int16)
    arr[..., :3] = np.clip(arr[..., :3] + noise, 0, 255)
    yy, xx = np.mgrid[0:H, 0:W]
    dx = (xx - W * 0.48) / (W * 0.65)
    dy = (yy - H * 0.48) / (H * 0.65)
    rad = np.clip(dx * dx + dy * dy, 0.0, 1.4)
    vig = (1.0 - 0.07 * np.maximum(0.0, rad - 0.55))[..., None]
    arr[..., :3] = np.clip(arr[..., :3] * vig, 0, 255)
    arr[..., 3] = 255
    img = Image.fromarray(arr.astype(np.uint8), "RGBA")
    # Feine Druckpunkte
    d = ImageDraw.Draw(img, "RGBA")
    pxs = rng.integers(0, W, size=900)
    pys = rng.integers(0, H, size=900)
    for i in range(900):
        c = (255, 255, 255, 28) if (i % 2 == 0) else (45, 34, 24, 18)
        sz = 1 + (i % 2)
        d.rectangle([int(pxs[i]), int(pys[i]), int(pxs[i]) + sz, int(pys[i]) + sz], fill=c)
    return img


BG_IMAGE = _build_bg()


# =========================================================================
# POSE & PROP CACHE
# =========================================================================
_POSE_CACHE = {}
_PROP_CACHE = {}


def load_pose_image(pose_name, target_h):
    key = (pose_name, int(round(target_h)))
    if key in _POSE_CACHE:
        return _POSE_CACHE[key]
    p = os.path.join(POSES_DIR, f"{pose_name}.png")
    if not os.path.isfile(p):
        fb = os.path.join(POSES_DIR, "standard.png")
        if os.path.isfile(fb):
            p = fb
        else:
            avail = sorted(f for f in os.listdir(POSES_DIR) if f.endswith(".png")) if os.path.isdir(POSES_DIR) else []
            p = os.path.join(POSES_DIR, avail[0]) if avail else ""
    if not p or not os.path.isfile(p):
        _POSE_CACHE[key] = None
        return None
    im = Image.open(p).convert("RGBA")
    sc = float(target_h) / max(1, im.height)
    nw, nh = max(1, int(round(im.width * sc))), max(1, int(round(target_h)))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    _POSE_CACHE[key] = im
    return im


def load_prop_image(name, tw, th):
    key = (name, int(tw), int(th))
    if key in _PROP_CACHE:
        return _PROP_CACHE[key]
    p = None
    for cand in (
        os.path.join(REGAL_DIR, f"{name}.png"),
        os.path.join(PROPS_DIR, f"{name}.png"),
    ):
        if os.path.isfile(cand):
            p = cand
            break
    if not p:
        _PROP_CACHE[key] = None
        return None
    im = Image.open(p).convert("RGBA")
    sc = min(tw / max(1, im.width), th / max(1, im.height))
    im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.Resampling.LANCZOS)
    _PROP_CACHE[key] = im
    return im


def draw_character_pose(canvas, pose_name, cx, bottom_y, height):
    im = load_pose_image(pose_name, height)
    if im is None:
        return
    d = ImageDraw.Draw(canvas, "RGBA")
    # Kontaktschatten
    sh_y = py_y(bottom_y)
    sh_rx = height * 0.14
    d.ellipse([cx - sh_rx, sh_y - 6, cx + sh_rx, sh_y + 8], fill=(60, 46, 36, 48))
    x0 = int(round(cx - im.width * 0.5))
    y0 = int(round(py_y(bottom_y) - im.height))
    canvas.paste(im, (x0, y0), im)


# =========================================================================
# VECTOR / PAPER PRIMITIVES
# =========================================================================
def fill_rounded(draw, x, y, w, h, radius=8, fill=None, stroke=None, lw=2):
    x0, y0, x1, y1 = cg_box(x, y, w, h)
    if x1 <= x0 or y1 <= y0:
        return
    r = max(1, min(int(radius), int((x1 - x0) / 2), int((y1 - y0) / 2)))
    draw.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=fill, outline=stroke, width=max(1, int(round(lw))) if stroke else 0)


def draw_paper_card(draw, x, y, w, h, radius=10, fill=PAPER_CREAM, stroke=PAPER_EDGE, lw=2.0, shadow=8):
    fill_rounded(draw, x + shadow * 0.65, y - shadow, w, h, radius=radius, fill=PAPER_SHADOW)
    fill_rounded(draw, x, y, w, h, radius=radius, fill=fill, stroke=stroke, lw=lw)


def draw_text(draw, text, x, y, size, role="display", color=INK_BLACK, centered=False):
    if not text:
        return 0.0
    font = get_font(role, size)
    # CoreGraphics y war Baseline-nähe -> anchor="ls" auf py_y(y) hält exakte Position
    py = py_y(y)
    bbox = draw.textbbox((0, 0), text, font=font, anchor="ls")
    tw = bbox[2] - bbox[0]
    tx = (x - tw * 0.5) if centered else x
    draw.text((tx, py), text, font=font, fill=color, anchor="ls")
    return float(tw)


def draw_highlighter(draw, x, y, w, h, prog, color=YELLOW_STICKY, alpha=145):
    p = ease_out(prog)
    if p <= 0.01:
        return
    x0, y0, _, y1 = cg_box(x, y, w, h)
    cur_w = max(4.0, w * p)
    skew = 6.0
    poly = [
        (x0, y0 + 2),
        (x0 + cur_w + skew, y0),
        (x0 + cur_w, y1),
        (x0 - skew * 0.4, y1 - 2),
    ]
    c = (color[0], color[1], color[2], int(alpha))
    draw.polygon(poly, fill=c)


def format_counter(val, prefix, suffix, decimals):
    if decimals > 0:
        num_s = f"{val:.{decimals}f}".replace(".", ",")
    else:
        num_s = str(int(round(val)))
    return f"{prefix}{num_s}{suffix.strip() if suffix.strip() == '%' else suffix}"


def draw_rubber_stamp(canvas, text, cx, cy, angle_rad, prog, color=RED_MARKER):
    p = ease_back(prog)
    if p <= 0.02:
        return
    sc = lerp(1.35, 1.0, clamp01(prog))
    sw, sh = 176, 62
    stamp = Image.new("RGBA", (sw + 16, sh + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(stamp, "RGBA")
    d.rounded_rectangle([8, 8, sw + 8, sh + 8], radius=8, fill=(255, 250, 245, 232), outline=color, width=4)
    d.rounded_rectangle([14, 14, sw + 2, sh + 2], radius=5, outline=color, width=2)
    font = get_font("impact", 28)
    d.text((8 + sw * 0.5, 8 + sh * 0.5), text, font=font, fill=color, anchor="mm")
    if abs(sc - 1.0) > 0.01:
        stamp = stamp.resize((max(4, int(stamp.width * sc)), max(4, int(stamp.height * sc))), Image.Resampling.BICUBIC)
    rot = stamp.rotate(math.degrees(angle_rad), expand=True, resample=Image.Resampling.BICUBIC)
    alpha_mult = clamp01(prog * 2.5)
    if alpha_mult < 0.99:
        r, g, b, a = rot.split()
        a = a.point(lambda v: int(v * alpha_mult))
        rot = Image.merge("RGBA", (r, g, b, a))
    px = int(round(cx - rot.width * 0.5))
    py = int(round(py_y(cy) - rot.height * 0.5))
    canvas.paste(rot, (px, py), rot)


def draw_sticky_note(canvas, tag, lines, rect, prog, tilt_rad=0.03):
    p = ease_back(prog)
    if p <= 0.02:
        return
    rx, ry, rw, rh = [int(round(v)) for v in rect]
    note = Image.new("RGBA", (rw + 12, rh + 12), (0, 0, 0, 0))
    d = ImageDraw.Draw(note, "RGBA")
    d.rounded_rectangle([6, 8, rw + 6, rh + 8], radius=6, fill=(40, 28, 18, 42))
    d.rounded_rectangle([4, 4, rw + 4, rh + 4], radius=6, fill=(252, 230, 146, 255), outline=(204, 174, 88, 255), width=2)
    d.text((14, 14), tag, font=get_font("mono", 11), fill=INK_MUTED, anchor="lt")
    for li, ln in enumerate(lines[:2]):
        d.text((14, 34 + li * 20), ln, font=get_font("display", 17), fill=INK_BLACK, anchor="lt")
    rot = note.rotate(math.degrees(tilt_rad), expand=True, resample=Image.Resampling.BICUBIC)
    px = int(round(rx + rw * 0.5 - rot.width * 0.5))
    py = int(round(py_y(ry + rh * 0.5) - rot.height * 0.5))
    canvas.paste(rot, (px, py), rot)


def draw_trim_arrow(draw, x0, y0, x1, y1, prog, color=ACCENT, width=3.5, bend=14.0):
    p = ease_out(prog)
    if p <= 0.01:
        return
    p0 = (x0, py_y(y0))
    p2 = (x1, py_y(y1))
    mx = (p0[0] + p2[0]) * 0.5
    my = (p0[1] + p2[1]) * 0.5 - bend
    steps = max(6, int(round(20 * p)))
    pts = []
    for k in range(steps + 1):
        t = (k / steps) * p
        u = 1.0 - t
        qx = u * u * p0[0] + 2 * u * t * mx + t * t * p2[0]
        qy = u * u * p0[1] + 2 * u * t * my + t * t * p2[1]
        pts.append((qx, qy))
    if len(pts) >= 2:
        draw.line(pts, fill=color, width=max(2, int(round(width))), joint="curve")
    if p > 0.72 and len(pts) >= 2:
        ex, ey = pts[-1]
        bx, by = pts[-2]
        ang = math.atan2(ey - by, ex - bx)
        sz = 10.0
        a1 = (ex - sz * math.cos(ang - 0.45), ey - sz * math.sin(ang - 0.45))
        a2 = (ex - sz * math.cos(ang + 0.45), ey - sz * math.sin(ang + 0.45))
        draw.polygon([(ex, ey), a1, a2], fill=color)


def draw_accent_burst(draw, cx, cy, scale, global_t, color=ACCENT):
    if scale <= 0.02:
        return
    px, py = cx, py_y(cy)
    rot0 = math.sin(global_t * 1.1) * 0.08
    for i in range(10):
        ang = i * (math.pi * 2.0 / 10.0) + rot0
        r1 = 7.0 * scale
        r2 = (24.0 if i % 2 == 0 else 19.0) * scale
        draw.line(
            [(px + math.cos(ang) * r1, py + math.sin(ang) * r1), (px + math.cos(ang) * r2, py + math.sin(ang) * r2)],
            fill=color,
            width=max(2, int(round(5 * scale))),
        )


def draw_cursor(draw, x, y, click_prog=0.0):
    px, py = x, py_y(y)
    if 0.0 < click_prog < 1.0:
        r = 6.0 + click_prog * 26.0
        al = int(255 * (1.0 - click_prog))
        draw.ellipse([px - r, py - r, px + r, py + r], outline=(RED_MARKER[0], RED_MARKER[1], RED_MARKER[2], al), width=3)
    # In CG zeigte die Spitze auf (0,0) und Körper ging nach (0,+24 down in PIL -> y + dy)
    poly = [
        (px, py),
        (px, py + 24),
        (px + 7, py + 18),
        (px + 12, py + 27),
        (px + 16, py + 25),
        (px + 11, py + 16),
        (px + 19, py + 16),
    ]
    draw.polygon(poly, fill=INK_BLACK, outline=PAPER_CREAM, width=2)


def draw_line_chart(canvas, draw, spec, local_t):
    cx, cy, cw, ch = spec["cardRect"]
    draw_paper_card(draw, cx, cy, cw, ch, radius=14, fill=WHITE_CARD, stroke=PAPER_EDGE, lw=2.0, shadow=10)
    draw_text(draw, spec.get("chartTitle", ""), cx + 30, cy + ch - 46, size=24, role="mono", color=INK_BLACK)

    pts = spec.get("points") or [["Start", 100], ["Aktuell", 75]]
    vals = [p[1] for p in pts]
    v_min = min(vals)
    v_max = max(vals)
    span = max(1.0, v_max - v_min)
    y_lo = math.floor((v_min - span * 0.18) / 5.0) * 5.0
    y_hi = math.ceil((v_max + span * 0.18) / 5.0) * 5.0
    if y_hi <= y_lo:
        y_hi = y_lo + 10.0

    px0, py0 = cx + 82, cy + 72
    pw, ph = cw - 116, ch - 150
    pref = spec.get("unitPrefix", "")
    suf = spec.get("unitSuffix", "")
    line_col = RED_MARKER if spec.get("lineCol") == "redMarker" else (GREEN_OK if spec.get("lineCol") == "greenOk" else ACCENT)

    # Horizontale Rasterlinien & Y-Werte
    for gi in range(5):
        frac = gi / 4.0
        yv = y_lo + (y_hi - y_lo) * frac
        gy = py_y(py0 + frac * ph)
        draw.line([(px0, gy), (px0 + pw, gy)], fill=(215, 205, 195, 160), width=1)
        lbl = f"{pref}{int(round(yv))}{suf}"
        draw.text((px0 - 12, gy), lbl, font=get_font("mono", 13), fill=INK_MUTED, anchor="rm")

    coords = []
    n = max(1, len(pts) - 1)
    for idx_p, (xlbl, val) in enumerate(pts):
        nx = px0 + (idx_p / n) * pw
        ny_cg = py0 + ((val - y_lo) / (y_hi - y_lo)) * ph
        coords.append((nx, py_y(ny_cg), xlbl, val))
        draw.text((nx, py_y(py0 - 26)), xlbl, font=get_font("mono", 13), fill=INK_BLACK, anchor="mt")

    prog = ease_out(clamp01((local_t - 0.15) / 1.55))
    if len(coords) >= 2 and prog > 0.01:
        total_segs = len(coords) - 1
        exact_idx = prog * total_segs
        cur_seg = min(total_segs - 1, int(exact_idx))
        seg_t = exact_idx - cur_seg
        active = [(coords[k][0], coords[k][1]) for k in range(cur_seg + 1)]
        p_a, p_b = coords[cur_seg], coords[cur_seg + 1]
        end_pt = (lerp(p_a[0], p_b[0], seg_t), lerp(p_a[1], p_b[1], seg_t))
        active.append(end_pt)

        base_pil_y = py_y(py0)
        area_poly = active + [(end_pt[0], base_pil_y), (active[0][0], base_pil_y)]
        area_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ad = ImageDraw.Draw(area_layer, "RGBA")
        ad.polygon(area_poly, fill=(line_col[0], line_col[1], line_col[2], 42))
        canvas.alpha_composite(area_layer)
        # Re-bind draw after alpha_composite mutates underlying image? Pillow ImageDraw writes directly to canvas!
        draw.line(active, fill=line_col, width=4, joint="curve")
        draw.ellipse([end_pt[0] - 6, end_pt[1] - 6, end_pt[0] + 6, end_pt[1] + 6], fill=line_col, outline=WHITE_CARD, width=2)

        if prog > 0.85:
            last_x, last_y, _, last_v = coords[-1]
            v_str = f"{pref}{int(round(last_v)) if float(last_v).is_integer() else str(round(last_v,1)).replace('.',',')}{suf}"
            bw, bh = 86, 30
            bx0, by0 = last_x - bw * 0.5, last_y - 44
            draw.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=8, fill=line_col)
            draw.text((last_x, by0 + bh * 0.5), v_str, font=get_font("impact", 16), fill=WHITE_CARD, anchor="mm")

    if spec.get("stampText"):
        stx, sty = spec["stampCenter"]
        draw_rubber_stamp(canvas, spec["stampText"], stx, sty, spec.get("stampAngle", -0.10), clamp01((local_t - 1.35) / 0.35))


def draw_chrome(canvas, ch_num, total_ch, title, global_prog):
    d = ImageDraw.Draw(canvas, "RGBA")
    bar_h = 8
    d.rectangle([0, 0, W, bar_h], fill=(40, 30, 22, 48))
    d.rectangle([0, 0, max(2, int(round(W * clamp01(global_prog)))), bar_h], fill=ACCENT)
    pill_txt = title if total_ch <= 1 else f"KAPITEL {ch_num}/{total_ch}"
    tw = d.textlength(pill_txt, font=get_font("mono", 14))
    pw = max(112, int(tw) + 30)
    d.rounded_rectangle([22, 22, 22 + pw, 54], radius=16, fill=ACCENT)
    d.text((22 + pw * 0.5, 38), pill_txt, font=get_font("mono", 14), fill=WHITE_CARD, anchor="mm")


# =========================================================================
# SCENE RENDERING
# =========================================================================
def load_job_timeline():
    specs_path = os.path.join(JOB_DIR, "scenes", "scene_specs.json")
    if os.path.isfile(specs_path):
        try:
            data = json.load(open(specs_path, encoding="utf-8"))
            if isinstance(data, list) and data:
                return data
        except Exception:
            pass
    sb_path = os.path.join(JOB_DIR, "storyboard.json")
    if os.path.isfile(sb_path):
        try:
            chs = json.load(open(sb_path, encoding="utf-8"))
            is_short = IS_VERTICAL
            heights = [580, 520] if is_short else [540, 490]
            cxs = [360, 385] if is_short else [1035, 995]
            total = len(chs)
            out = []
            for i, c in enumerate(chs):
                label = f"KAPITEL {i + 1}/{total}" if total > 1 else os.path.basename(JOB_DIR).title()
                out.append(scene_planner.plan_scene_spec(f"{i:02d}", label, c, is_short, cxs[i % 2], heights[i % 2]))
            return out
        except Exception:
            pass
    return [scene_planner.plan_scene_spec("00", "KAPITEL 1/1", {"idx": 0, "start": 0.0, "end": 8.0, "text": "Neues Video"}, IS_VERTICAL, 360 if IS_VERTICAL else 1035, 540)]


SPECS = load_job_timeline()
AMP_PATH = os.path.join(JOB_DIR, "cache", "amp_24fps.bin")
AMP_DATA = open(AMP_PATH, "rb").read() if os.path.isfile(AMP_PATH) else b""
TOTAL_DURATION = (len(AMP_DATA) / float(FPS)) if AMP_DATA else float(SPECS[-1]["end"] if SPECS else 10.0)
TOTAL_FRAMES = max(1, int(round(TOTAL_DURATION * FPS)))


def chapter_frame_range(idx):
    ch = SPECS[idx]
    f0 = int(round(ch["start"] * FPS))
    f1 = TOTAL_FRAMES if idx == len(SPECS) - 1 else int(round(ch["end"] * FPS))
    return f0, max(f0 + 1, f1)


def render_scene_raw(spec, t, global_t):
    canvas = BG_IMAGE.copy()
    d = ImageDraw.Draw(canvas, "RGBA")
    vtype = spec.get("vtype", "quote_highlight")
    cx, cy, cw, ch = spec["cardRect"]
    is_short = bool(spec.get("isShort"))
    fscale = float(spec.get("fscale") or 1.0)
    p_card = ease_out(clamp01(t / 0.35))

    if vtype == "demo_intro":
        draw_paper_card(d, cx, cy, cw, ch, radius=14, fill=WHITE_CARD, stroke=INK_BLACK, lw=2.4, shadow=12)
        draw_accent_burst(d, cx + 74, cy + 270, ease_back(t / 0.45), global_t)
        draw_text(d, "OPEN-SOURCE DEMO", cx + 120, cy + 260, size=17, role="mono", color=ACCENT)
        tw = draw_text(d, "Technik teilen.", cx + 48, cy + 164, size=54, role="display", color=INK_BLACK)
        prog_u = ease_out(clamp01((t - 0.65) / 0.6))
        if prog_u > 0.01:
            uy = py_y(cy + 148)
            d.line([(cx + 48, uy), (cx + 48 + tw * prog_u, uy)], fill=RED_MARKER, width=4)
        draw_text(d, "Stil bleibt privat.", cx + 48, cy + 78, size=42, role="display", color=ACCENT)
        nb = load_prop_image("notebook", 96, 96)
        if nb:
            canvas.paste(nb, (int(cx + cw - 130), int(py_y(cy + 38 + nb.height))), nb)
        pose_now = "standard" if t < 2.2 else "zeigen"
        draw_character_pose(canvas, pose_now, spec["cx"], spec["bottomY"], spec["charHeight"])
        return canvas

    if vtype == "chart_line":
        draw_line_chart(canvas, d, spec, t)
    elif vtype == "stat_bars":
        draw_paper_card(d, cx, cy, cw, ch, radius=16, fill=WHITE_CARD, stroke=INK_BLACK, lw=2.4, shadow=12)
        fill_rounded(d, cx + 26, cy + ch - 56, 250, 32, radius=8, fill=ACCENT)
        draw_text(d, spec.get("tag", "FAKT"), cx + 151, cy + ch - 46, size=14, role="mono", color=WHITE_CARD, centered=True)
        mid_y = cy + ch * 0.5
        if not spec.get("noHighlighter"):
            draw_highlighter(d, cx + 32, mid_y + 24, cw - 140, 84, clamp01((t - 0.25) / 0.55))
        cnt_p = ease_out(clamp01((t - 0.15) / 1.15))
        disp_val = float(spec.get("val", 100.0)) * cnt_p
        cnt_txt = format_counter(disp_val, spec.get("prefix", ""), spec.get("suffix", "%"), spec.get("decimals", 0))
        draw_text(d, cnt_txt, cx + 42, mid_y + 38, size=(84 if not is_short else 68) * fscale, role="impact", color=INK_BLACK)

        track_y = mid_y - 36
        fill_rounded(d, cx + 32, track_y, cw - 64, 28, radius=9, fill=(220, 212, 202, 160), stroke=PAPER_EDGE, lw=1.2)
        fill_p = ease_out(clamp01((t - 0.35) / 1.0))
        bar_w = max(18.0, (cw - 64) * float(spec.get("barFrac", 0.75)) * fill_p)
        fill_rounded(d, cx + 32, track_y, bar_w, 28, radius=9, fill=ACCENT)

        draw_text(d, spec.get("s1", ""), cx + 32, cy + 102, size=(28 if not is_short else 22) * fscale, role="display", color=INK_BLACK)
        if spec.get("s2"):
            draw_text(d, spec["s2"], cx + 32, cy + 62, size=(21 if not is_short else 18) * fscale, role="display", color=INK_MUTED)
        if spec.get("stickyDisp"):
            draw_sticky_note(canvas, "VERGLEICH", [spec["stickyDisp"]], (cx + cw - 188, cy + ch - 82, 176, 74), clamp01((t - 0.9) / 0.45), 0.03)
    elif vtype == "duel_cards":
        gap = 28.0
        half_w = (cw - gap) * 0.5
        ly0 = cy + 40.0
        lh = ch - 60.0
        p_l = ease_back(clamp01((t - 0.10) / 0.45))
        p_r = ease_back(clamp01((t - 0.55) / 0.45))
        if p_l > 0.02:
            draw_paper_card(d, cx, ly0, half_w, lh, radius=14, fill=WHITE_CARD, stroke=RED_MARKER, lw=2.4, shadow=10)
            fill_rounded(d, cx + 16, ly0 + lh - 50, half_w - 32, 32, radius=7, fill=RED_MARKER)
            draw_text(d, "RISIKO / FRAGE", cx + half_w * 0.5, ly0 + lh - 40, size=13, role="mono", color=WHITE_CARD, centered=True)
            for li, ln in enumerate(spec.get("leftLines") or []):
                draw_text(d, ln, cx + 22, ly0 + lh - 110 - li * 32, size=22 if not is_short else 19, role="display", color=INK_BLACK)
        if p_r > 0.02:
            rx = cx + half_w + gap
            draw_paper_card(d, rx, ly0, half_w, lh, radius=14, fill=WHITE_CARD, stroke=GREEN_OK, lw=2.4, shadow=10)
            fill_rounded(d, rx + 16, ly0 + lh - 50, half_w - 32, 32, radius=7, fill=GREEN_OK)
            draw_text(d, "GEGENTHESE", rx + half_w * 0.5, ly0 + lh - 40, size=13, role="mono", color=WHITE_CARD, centered=True)
            for li, ln in enumerate(spec.get("rightLines") or []):
                draw_text(d, ln, rx + 22, ly0 + lh - 110 - li * 32, size=22 if not is_short else 19, role="display", color=INK_BLACK)
        vs_p = ease_back(clamp01((t - 0.75) / 0.35))
        if vs_p > 0.02:
            vx, vy = cx + cw * 0.5, ly0 + lh * 0.5
            fill_rounded(d, vx - 46, vy - 18, 92, 36, radius=10, fill=YELLOW_STICKY, stroke=INK_BLACK, lw=2)
            draw_text(d, "VS ?", vx, vy - 7, size=18, role="impact", color=INK_BLACK, centered=True)
    elif vtype == "flow_diagram":
        box_w = (cw - 64.0) / 3.0 if not is_short else (cw - 40.0) / 3.0
        box_gap = 32.0 if not is_short else 20.0
        show_hdr = bool(spec.get("showHdr"))
        box_h = (255.0 if not show_hdr else 220.0) if not is_short else 195.0
        top_y = cy + ch - 86.0
        box_y = (top_y - box_h - 48.0) if show_hdr else (cy + (ch - box_h) * 0.5)
        if show_hdr:
            draw_paper_card(d, cx, top_y, cw, 70, radius=12, fill=WHITE_CARD, stroke=PAPER_EDGE, lw=1.8, shadow=8)
            draw_text(d, spec.get("headTxt", ""), cx + cw * 0.5, top_y + 27, size=25 if not is_short else 20, role="display", color=INK_BLACK, centered=True)
        cols = [ACCENT, INK_BLACK, GREEN_OK]
        for ni, (t0, t1) in enumerate(spec.get("nodes") or []):
            delay = 0.15 + ni * 0.45
            pn = ease_back(clamp01((t - delay) / 0.42))
            nx = cx + ni * (box_w + box_gap)
            ny = box_y + (26.0 if ni == 1 else 0.0)
            if pn > 0.02:
                draw_paper_card(d, nx, ny, box_w, box_h, radius=13, fill=WHITE_CARD, stroke=INK_BLACK, lw=2.2, shadow=10)
                fill_rounded(d, nx + 14, ny + box_h - 44, 34, 28, radius=7, fill=cols[ni % 3])
                draw_text(d, str(ni + 1), nx + 31, ny + box_h - 36, size=15, role="impact", color=WHITE_CARD, centered=True)
                draw_text(d, t0, nx + box_w * 0.5, ny + box_h * 0.5 + (10 if t1.strip() else -4), size=22 if not is_short else 18, role="display", color=INK_BLACK, centered=True)
                if t1.strip():
                    draw_text(d, t1, nx + box_w * 0.5, ny + box_h * 0.5 - 26, size=16 if not is_short else 14, role="display", color=INK_MUTED, centered=True)
            if ni < 2:
                ny_next = box_y + (26.0 if (ni + 1) == 1 else 0.0)
                draw_trim_arrow(d, nx + box_w + 2.0, ny + box_h * 0.5, cx + (ni + 1) * (box_w + box_gap) - 2.0, ny_next + box_h * 0.5, clamp01((t - delay - 0.30) / 0.35))
        if spec.get("showSticky"):
            draw_sticky_note(canvas, "SYSTEM", [spec.get("tag", "SYSTEM")], (cx + cw - 200, cy, 185, 84), clamp01((t - 1.35) / 0.4), -0.025)
    elif vtype == "subscribe_cta":
        draw_paper_card(d, cx, cy, cw, ch, radius=16, fill=WHITE_CARD, stroke=INK_BLACK, lw=2.4, shadow=12)
        draw_text(d, spec.get("s1", ""), cx + cw * 0.5, cy + ch - 96, size=28 if not is_short else 22, role="display", color=INK_BLACK, centered=True)
        if spec.get("s2"):
            draw_text(d, spec["s2"], cx + cw * 0.5, cy + ch - 140, size=22 if not is_short else 18, role="display", color=INK_MUTED, centered=True)
        clicked = t >= 1.15
        btn_col = GREEN_OK if clicked else RED_MARKER
        btn_txt = "✓ ABONNIERT" if clicked else "ABONNIEREN"
        bx, by, bw, bh = cx + cw * 0.5 - 155, cy + ch * 0.5 - 60, 310, 74
        fill_rounded(d, bx, by, bw, bh, radius=16, fill=btn_col, stroke=INK_BLACK, lw=2.2)
        draw_text(d, btn_txt, bx + bw * 0.5, by + 25, size=28, role="impact", color=WHITE_CARD, centered=True)
        if clicked:
            draw_accent_burst(d, bx + bw + 26, by + bh - 10, ease_back((t - 1.15) / 0.35), global_t)
        cur_p = ease_in_out(clamp01((t - 0.35) / 0.70))
        cur_x = lerp(cx + 80, bx + bw * 0.5 + 40, cur_p)
        cur_y = lerp(cy + 40, by + bh * 0.5 - 10, cur_p)
        draw_cursor(d, cur_x, cur_y, clamp01((t - 1.15) / 0.25) if clicked else 0.0)
    else:
        draw_paper_card(d, cx, cy, cw, ch, radius=12, fill=WHITE_CARD, stroke=INK_BLACK, lw=2.2, shadow=10)
        fill_rounded(d, cx + 24, cy + ch - 46, 175, 26, radius=5, fill=INK_BLACK)
        draw_text(d, "PRIMÄRQUELLE", cx + 111, cy + ch - 39, size=12, role="mono", color=WHITE_CARD, centered=True)
        lines = spec.get("lines") or [spec.get("tag", "FAKT")]
        hl_idx = int(spec.get("highlightIdx", 0))
        start_y = cy + ch - 110
        for li, ln in enumerate(lines):
            ly = start_y - li * 48
            if li == hl_idx and not spec.get("noHighlighter"):
                draw_highlighter(d, cx + 24, ly - 10, cw - 60, 42, clamp01((t - 0.55) / 0.75))
            draw_text(d, ln, cx + 32, ly, size=28 if not is_short else 22, role="display", color=INK_BLACK)
        if spec.get("source"):
            draw_text(d, spec["source"], cx + 32, cy + 28, size=14, role="mono", color=INK_MUTED)
        if not spec.get("noStamps"):
            draw_rubber_stamp(canvas, "FAKT", cx + cw - 115, cy + 76, 0.08, clamp01((t - 1.10) / 0.35))

    if p_card > 0.01:
        pass
    draw_character_pose(canvas, spec.get("pose", "standard"), spec["cx"], spec["bottomY"], spec["charHeight"])
    return canvas


def render_frame_image(frame_idx, forced_ch=None):
    global_t = frame_idx / float(FPS)
    cur_idx = forced_ch if forced_ch is not None else 0
    if forced_ch is None:
        for i in range(len(SPECS)):
            f0, f1 = chapter_frame_range(i)
            if f0 <= frame_idx < f1:
                cur_idx = i
                break
            if i == len(SPECS) - 1:
                cur_idx = i
    ch = SPECS[cur_idx]
    local_t = max(0.0, global_t - ch["start"])
    if cur_idx > 0 and local_t < TRANS_DUR:
        prev = SPECS[cur_idx - 1]
        prev_dur = max(1.0, prev["end"] - prev["start"])
        u = ease_in_out(local_t / TRANS_DUR)
        im_prev = render_scene_raw(prev, prev_dur - 0.01, global_t)
        im_cur = render_scene_raw(ch, local_t, global_t)
        comp = BG_IMAGE.copy()
        comp.paste(im_prev, (int(round(-u * W)), 0))
        comp.paste(im_cur, (int(round((1.0 - u) * W)), 0))
        canvas = comp
    else:
        canvas = render_scene_raw(ch, local_t, global_t)
    draw_chrome(canvas, cur_idx + 1, len(SPECS), ch.get("label", ""), global_t / max(0.1, TOTAL_DURATION))
    return canvas


def load_sfx_wav(name):
    p = os.path.join(SFX_DIR, f"{name}.wav")
    if not os.path.isfile(p):
        return None
    try:
        with wave.open(p, "rb") as wf:
            ch = wf.getnchannels()
            raw = wf.readframes(wf.getnframes())
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
        if ch > 1:
            arr = arr.reshape(-1, ch).mean(axis=1)
        return arr
    except Exception:
        return None


def write_sfx(out_path):
    sr = 48000
    n_samples = max(1, int(round(TOTAL_DURATION * sr)))
    mix = np.zeros(n_samples, dtype=np.float64)
    wav_cache = {}

    def mix_wav(name, sec, vol):
        if name not in wav_cache:
            wav_cache[name] = load_sfx_wav(name)
        buf = wav_cache[name]
        if buf is None:
            return False
        s0 = max(0, int(sec * sr))
        end = min(n_samples, s0 + len(buf))
        if end > s0:
            mix[s0:end] += buf[: end - s0] * vol
        return True

    def add_whoosh(sec, dur=0.45, vol=0.22):
        if mix_wav("whoosh", sec, vol):
            return
        s0 = max(0, int(sec * sr))
        ln = min(n_samples - s0, int(dur * sr))
        if ln <= 1:
            return
        u = np.linspace(0, 1, ln)
        env = np.sin(u * np.pi) * (np.sin(u * np.pi) ** 0.5)
        tone = np.sin(2.0 * np.pi * (145.0 + np.sin(u * np.pi) * 250.0) * (np.arange(ln) / sr)) * 0.25
        mix[s0 : s0 + ln] += tone * env * vol

    def add_sub_bass(sec, vol=0.44):
        if mix_wav("sub_bass", sec, vol):
            return
        s0 = max(0, int(sec * sr))
        ln = min(n_samples - s0, int(0.55 * sr))
        if ln <= 1:
            return
        t = np.arange(ln) / float(sr)
        f = 46.0 + 40.0 * np.exp(-t * 11.0)
        ph = np.cumsum(2.0 * np.pi * f / sr)
        env = np.exp(-t * 5.2) * np.minimum(1.0, t / 0.012)
        mix[s0 : s0 + ln] += np.sin(ph) * env * vol

    for i in range(1, len(SPECS)):
        tc = max(0.0, SPECS[i]["start"] - 0.05)
        add_sub_bass(tc, 0.44)
        add_whoosh(tc, 0.45, 0.22)

    snd_path = os.path.join(JOB_DIR, "sounds.json")
    if os.path.isfile(snd_path):
        try:
            for e in json.load(open(snd_path, encoding="utf-8")):
                t = float(e.get("t", 0.0))
                kind = str(e.get("kind", ""))
                vol = float(e.get("vol", 0.30))
                if kind in ("paper", "marker", "click", "coin", "sub_bass", "stamp", "whoosh"):
                    mix_wav(kind, t, vol)
        except Exception:
            pass

    pcm = np.clip(np.tanh(mix) * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: py_renderer.py --info | --frame <sec> <out.png> | --scene <idx> <out.mp4> [preview.png] | --sfx <out.wav>")
    cmd = sys.argv[1]
    if cmd == "--info":
        print(f"COUNT={len(SPECS)}")
        for i, ch in enumerate(SPECS):
            f0, f1 = chapter_frame_range(i)
            print(f"{i:02d}|{ch['start']:.2f}|{ch['end']:.2f}|{f0}|{f1}|{ch.get('label', '')}")
    elif cmd == "--sfx":
        write_sfx(sys.argv[2])
        print(f"SFX OK: {sys.argv[2]}")
    elif cmd == "--frame":
        sec = float(sys.argv[2])
        out_png = sys.argv[3]
        f = max(0, min(TOTAL_FRAMES - 1, int(round(sec * FPS))))
        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        render_frame_image(f).save(out_png, "PNG")
        print(f"FRAME OK: {out_png}")
    elif cmd == "--frames-batch":
        pairs = json.loads(sys.argv[2])
        for item in pairs:
            sec = float(item["sec"])
            out_png = item["out"]
            ch_i = item.get("idx")
            f = max(0, min(TOTAL_FRAMES - 1, int(round(sec * FPS))))
            os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
            render_frame_image(f, forced_ch=ch_i).save(out_png, "PNG")
        print(f"BATCH FRAMES OK: {len(pairs)}")
    elif cmd == "--scene":
        idx = int(sys.argv[2])
        out_mp4 = sys.argv[3]
        preview_path = sys.argv[4] if len(sys.argv) >= 5 else None
        f0, f1 = chapter_frame_range(idx)
        count = f1 - f0
        ffmpeg = platform_tools.find_ffmpeg() or "ffmpeg"
        os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
        proc = subprocess.Popen(
            [
                ffmpeg, "-nostdin", "-y",
                "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-g", str(FPS), "-video_track_timescale", "12288",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                out_mp4,
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        p_frames = {
            f0 + int(count * 0.15),
            f0 + int(count * 0.45),
            f0 + int(count * 0.72),
            f0 + int(count * 0.92),
        }
        p_imgs = []
        for f in range(f0, f1):
            im = render_frame_image(f, forced_ch=idx)
            if preview_path and f in p_frames:
                p_imgs.append(im.resize((480, 270), Image.Resampling.LANCZOS))
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            sys.exit(f"FFmpeg encode failed ({rc}) for {out_mp4}")
        if preview_path and p_imgs:
            grid = Image.new("RGBA", (960, 540), BG_BASE)
            slots = [(0, 0), (480, 0), (0, 270), (480, 270)]
            for i, pim in enumerate(p_imgs[:4]):
                grid.paste(pim, slots[i])
            grid.save(preview_path, "PNG")
        print(f"SCENE {idx:02d} OK ({count} frames -> {out_mp4})")


if __name__ == "__main__":
    main()
