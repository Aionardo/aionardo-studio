#!/usr/bin/env python3
"""
Schlichte 1-Seiten-Web-Oberfläche (nur lokal auf 127.0.0.1).
Aufnahme reinziehen -> 1 Knopf 'Fertiges Video erstellen' -> fertig.
"""
import base64
import http.server
import json
import mimetypes
import os
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ai_studio
import platform_tools
import scene_planner
PORT = int(os.environ.get("STUDIO_PORT", "4755"))
PIPELINE_PY = os.path.join(ROOT, "editorial", "engine", "pipeline.py")
SESSION_FILE = os.path.join(ROOT, "jobs", ".studio_session.json")
SAFE_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
SAFE_POSE_RE = re.compile(r"^[a-z0-9_]{1,32}$")
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

STYLE_PRESETS = {
    "alabaster": {
        "label": "Alabaster",
        "palette": {
            "bgBase": "#F2F0EC", "bgLight": "#FAF8F4", "bgDark": "#E2DDD4",
            "paper": "#FFFDF9", "paperEdge": "#D1C9BC",
            "ink": "#1E1B18", "inkMuted": "#6B635B",
            "accent": "#DC7859", "marker": "#C6432B", "highlight": "#E8B64C",
            "ok": "#4E7A58", "alert": "#D97757",
            "darkBg": "#1F1B18", "terminalBg": "#171412", "terminalHeader": "#2D2723",
        },
    },
    "sand": {
        "label": "Warm Sand",
        "palette": {
            "bgBase": "#E8D5BF", "bgLight": "#F4EADF", "bgDark": "#D6BDA0",
            "paper": "#FAF3E8", "paperEdge": "#C9B398",
            "ink": "#231914", "inkMuted": "#6E5A4C",
            "accent": "#D96839", "marker": "#C6432B", "highlight": "#F0B849",
            "ok": "#4A7A58", "alert": "#D96839",
            "darkBg": "#221914", "terminalBg": "#17110E", "terminalHeader": "#2E221C",
        },
    },
    "hell": {
        "label": "Hell",
        "palette": {
            "bgBase": "#F4F5F6", "bgLight": "#FFFFFF", "bgDark": "#E4E6E8",
            "paper": "#FFFFFF", "paperEdge": "#D0D4D9",
            "ink": "#16181A", "inkMuted": "#60666E",
            "accent": "#2E6F95", "marker": "#C94A38", "highlight": "#E8B948",
            "ok": "#3E7A58", "alert": "#D96E57",
            "darkBg": "#1A1D20", "terminalBg": "#131518", "terminalHeader": "#262A2F",
        },
    },
    "dunkel": {
        "label": "Dunkel",
        "palette": {
            "bgBase": "#2A2D32", "bgLight": "#34383E", "bgDark": "#212327",
            "paper": "#32363C", "paperEdge": "#4A4F57",
            "ink": "#F4F2ED", "inkMuted": "#B8B5AE",
            "accent": "#E07A56", "marker": "#E85D44", "highlight": "#E8B64C",
            "ok": "#5F966D", "alert": "#E07A56",
            "darkBg": "#17181B", "terminalBg": "#121316", "terminalHeader": "#26292E",
        },
    },
}

POSE_SLOTS = [
    (
        "standard",
        "Standard (Stehend)",
        "Haupt-Figur für den normalen Einstieg",
        "Use the exact character from the reference image: identical proportions, face, eyes, line weight, colors and outfit. Pose: standing calmly facing slightly forward, relaxed posture. Full body head to toe on a solid flat off-white background, no text, no drop shadow, clean 2D editorial vector illustration.",
    ),
    (
        "zeigen",
        "Erklärend / Zeigend",
        "Zeigt ruhig auf Diagramme & Karten",
        "Use the exact character from the reference image: identical proportions, face, eyes, line weight, colors and outfit. Pose: standing cleanly and pointing toward the left side with one hand as if explaining a chart. Full body head to toe on a solid flat off-white background, no text, no drop shadow, clean 2D editorial vector illustration.",
    ),
    (
        "nachdenklich",
        "Nachdenklich",
        "Hand am Kinn, prüfender Blick",
        "Use the exact character from the reference image: identical proportions, face, eyes, line weight, colors and outfit. Pose: thinking pose with one hand raised to the chin, calm skeptical expression. Full body head to toe on a solid flat off-white background, no text, no drop shadow, clean 2D editorial vector illustration.",
    ),
    (
        "schulterzucken",
        "Skeptisch",
        "Offene Hände, fragende Haltung",
        "Use the exact character from the reference image: identical proportions, face, eyes, line weight, colors and outfit. Pose: shrugging with both hands slightly open in a calm questioning gesture. Full body head to toe on a solid flat off-white background, no text, no drop shadow, clean 2D editorial vector illustration.",
    ),
    (
        "daumen_hoch",
        "Fazit / Zustimmung",
        "Ruhige Bestätigung am Kapitelende",
        "Use the exact character from the reference image: identical proportions, face, eyes, line weight, colors and outfit. Pose: calm confident thumbs-up gesture facing forward. Full body head to toe on a solid flat off-white background, no text, no drop shadow, clean 2D editorial vector illustration.",
    ),
]

TASK_LOCK = threading.Lock()
CURRENT_TASK = {
    "running": False,
    "step": "",
    "progress": 0,
    "job": "",
    "status": "idle",  # idle | running | analyzed | ok | error
    "error": "",
    "log": "",
    "storyboard": [],
    "format": "16:9",
}


def find_python():
    return platform_tools.find_python(ROOT)


def find_swiftc():
    return platform_tools.find_swiftc()


def find_ffmpeg():
    return platform_tools.find_ffmpeg()


def find_ffprobe():
    return platform_tools.find_ffprobe()


def active_theme_path():
    p = os.path.join(ROOT, "brand/theme.json")
    return p if os.path.isfile(p) else os.path.join(ROOT, "themes/demo/theme.json")


def load_theme():
    try:
        with open(active_theme_path(), encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data["_isPrivateBrand"] = os.path.isfile(os.path.join(ROOT, "brand/theme.json"))
    return data


CANDIDATES_DIR = os.path.join(ROOT, "brand/vorlagen/.candidates")


def extract_urls_recursive(obj):
    urls = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and v.startswith(("http://", "https://")):
                urls.append(v)
            else:
                urls.extend(extract_urls_recursive(v))
    elif isinstance(obj, list):
        for item in obj:
            urls.extend(extract_urls_recursive(item))
    elif isinstance(obj, str):
        urls.extend(re.findall(r"https?://[^\s\"'<>]+", obj))
    return [u for u in dict.fromkeys(urls) if any(x in u.lower() for x in (".png", ".jpg", ".jpeg", ".webp", "higgsfield", "cloudfront", "s3", "storage"))]


def generate_higgsfield_candidates(pose, prompt, ref_png, count=2):
    hf_bin = find_higgsfield()
    if not hf_bin:
        return "no_cli", [], ""
    env = build_env()
    st = subprocess.run([hf_bin, "account", "status"], env=env, capture_output=True, text=True, timeout=15)
    combined_st = (st.stdout or "") + "\n" + (st.stderr or "")
    if st.returncode != 0 and any(w in combined_st.lower() for w in ("not authenticated", "session expired", "login", "unauthorized")):
        return "needs_auth", [], "Higgsfield CLI ist nicht angemeldet ('higgsfield auth login')."

    os.makedirs(CANDIDATES_DIR, exist_ok=True)
    candidates = []
    last_err = ""
    for i in range(count):
        cmd = [
            hf_bin, "generate", "create", "nano_banana_flash",
            "--prompt", prompt,
            "--image", ref_png,
            "--wait", "--json",
        ]
        res = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=240)
        raw_out = (res.stdout or "") + "\n" + (res.stderr or "")
        if any(w in raw_out.lower() for w in ("not authenticated", "session expired")):
            return "needs_auth", [], "Higgsfield CLI ist abgelaufen ('higgsfield auth login')."
        if "not_enough_credits" in raw_out.lower():
            return "no_credits", [], "Im Higgsfield CLI sind keine API-Credits aktiv — erstelle das Bild einfach im Browser über higgsfield.ai."
        if res.returncode != 0:
            last_err = (res.stderr or res.stdout or "").strip()[:240]
            continue
        parsed = None
        try:
            parsed = json.loads(res.stdout)
        except Exception:
            parsed = res.stdout
        urls = extract_urls_recursive(parsed) or extract_urls_recursive(raw_out)
        if not urls:
            continue
        try:
            img_bytes = urllib.request.urlopen(urls[0], timeout=45).read()
            cid = f"cand_{pose}_{int(time.time())}_{i}.png"
            dst = os.path.join(CANDIDATES_DIR, cid)
            ok, err, _ = run_cutout_bytes(img_bytes, dst, cid)
            if ok:
                candidates.append({"id": cid, "pose": pose})
        except Exception as e:
            last_err = str(e)
    return ("candidates" if candidates else "cli_error"), candidates, last_err


def active_poses_dir(theme=None):
    t = theme or load_theme()
    rel = t.get("character", {}).get("posesDir") or "brand/posen"
    return rel if os.path.isabs(rel) else os.path.join(ROOT, rel)


def list_active_poses(theme=None):
    pdir = active_poses_dir(theme)
    if not os.path.isdir(pdir):
        return []
    names = [
        f[:-4] for f in sorted(os.listdir(pdir))
        if f.endswith(".png") and not f.endswith("_raster.png")
    ]
    if "standard" in names:
        names.remove("standard")
        names.insert(0, "standard")
    return names


POSE_LABELS = {pid: title for pid, title, _, _ in POSE_SLOTS}
POSE_LABELS["standard"] = "Ruhiger Einstieg / Erzählen"


def pose_label(pose_id):
    return POSE_LABELS.get(pose_id, pose_id.replace("_", " ").title())


def default_pose_prompt(pose_id):
    slot = next((s for s in POSE_SLOTS if s[0] == pose_id), None)
    if slot:
        return slot[3]
    action = pose_id.replace("_", " ")
    return (
        f"Use the exact character from the reference image: identical proportions, face, eyes, line weight, colors and outfit. "
        f"New pose: {action}. Full body head to toe on a solid flat off-white background, no text, no drop shadow, clean 2D editorial vector illustration."
    )


def suggest_pose_for_text(text, idx=0, total=1):
    t = (text or "").lower()
    if "?" in t or any(w in t for w in ("warum", "wieso", "weshalb", "eigentlich", "überleg", "ueberleg", "frag", "denk", "komisch", "rätsel", "raetsel", "woher")):
        return "nachdenklich", "Frage / Nachdenken"
    if any(w in t for w in ("aber ", "problem", "risiko", "achtung", "leider", "schwierig", "vorsicht", "haken", "teuer", "gefahr", "fehler", "schlecht", "trotzdem")):
        return "schulterzucken", "Kritik / Haken"
    if any(w in t for w in ("fazit", "lösung", "loesung", "perfekt", "klappt", "genau so", "zusammengefasst", "deshalb", "fertig", "vorteil", "erfolg")):
        return "daumen_hoch", "Fazit / Schluss"
    if re.search(r"\d", t) or any(w in t for w in ("%", "€", "$", "schau", "hier", "beispiel", "fakt", "studie", "schritt", "tabelle", "zahl", "daten", "vergleich")):
        return "zeigen", "Erklärung / Zahlen"
    if idx == total - 1 and total > 1:
        return "daumen_hoch", "Fazit / Schluss"
    return "standard", "Ruhiger Einstieg / Erzählen"


def find_higgsfield():
    for cand in [
        shutil.which("higgsfield") or "",
        os.path.expanduser("~/.local/bin/higgsfield"),
        "/opt/homebrew/bin/higgsfield",
        "/usr/local/bin/higgsfield",
    ]:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def probe_draw_things():
    try:
        with socket.create_connection(("127.0.0.1", 7860), timeout=0.15):
            return True
    except OSError:
        return False


def get_system_status():
    py = find_python()
    has_pkgs = subprocess.run([py, "-c", "import numpy, PIL, scipy"], capture_output=True).returncode == 0
    whisper_backend = platform_tools.find_whisper_backend(py)
    has_whisper = bool(whisper_backend)
    has_ffmpeg = bool(find_ffmpeg())
    theme = load_theme()
    poses_rel = theme.get("character", {}).get("posesDir", "")
    poses = list_active_poses(theme)
    has_brand = (
        os.path.isfile(os.path.join(ROOT, "brand/theme.json"))
        and not poses_rel.startswith("themes/demo")
        and len(poses) > 0
    )
    return {
        "ready": bool(has_ffmpeg and has_pkgs),
        "engine": "swift" if (find_swiftc() and os.environ.get("EDITORIAL_ENGINE", "").lower() != "python") else "python",
        "platform": "windows" if platform_tools.is_windows() else ("macos" if platform_tools.is_macos() else "linux"),
        "whisper": has_whisper,
        "whisperBackend": whisper_backend or "none",
        "hasBrand": has_brand,
        "drawThings": probe_draw_things(),
        "higgsfieldCli": bool(find_higgsfield()),
        "ai": ai_studio.key_status(),
        "rules": ai_studio.load_rules()["rules"],
        "prefs": ai_studio.load_rules()["prefs"],
        "poseLabels": POSE_LABELS,
        "visualTypes": [{"id": k, "label": v} for k, v in scene_planner.VISUAL_LABELS.items()],
        "theme": theme,
        "poses": poses if has_brand else [],
        "poseSlots": [
            {"id": pid, "title": title, "hint": hint, "prompt": prompt}
            for pid, title, hint, prompt in POSE_SLOTS
        ],
        "presets": [
            {
                "id": k,
                "label": v["label"],
                "bgBase": v["palette"]["bgBase"],
                "paper": v["palette"]["paper"],
                "ink": v["palette"]["ink"],
                "accent": v["palette"]["accent"],
            }
            for k, v in STYLE_PRESETS.items()
        ],
    }


def ensure_python_ready():
    py = find_python()
    if subprocess.run([py, "-c", "import numpy, PIL, scipy"], capture_output=True).returncode == 0:
        return py
    setup_py = os.path.join(ROOT, "setup.py")
    if os.path.isfile(setup_py):
        subprocess.run([sys.executable, setup_py, "--no-demo"], cwd=ROOT, env=build_env(), capture_output=True)
    return find_python()


def ensure_brand_audio_assets(py):
    os.makedirs(os.path.join(ROOT, "brand/sfx"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "brand/musik"), exist_ok=True)
    if not os.path.isfile(os.path.join(ROOT, "brand/sfx/paper.wav")):
        sfx_script = os.path.join(ROOT, "scripts/build_sfx_library.py")
        if os.path.isfile(sfx_script):
            subprocess.run([py, sfx_script], cwd=ROOT, env=build_env(), capture_output=True)
    if not os.path.isfile(os.path.join(ROOT, "brand/musik/tension.wav")) and not os.path.isfile(os.path.join(ROOT, "brand/musik/bed.wav")):
        mus_script = os.path.join(ROOT, "scripts/build_editorial_music.py")
        if os.path.isfile(mus_script):
            subprocess.run([py, mus_script], cwd=ROOT, env=build_env(), capture_output=True)


def run_cutout_bytes(raw_bytes, dst_png, filename_hint="avatar.png"):
    py = ensure_python_ready()
    ext = os.path.splitext(filename_hint)[1].lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        ext = ".png"
    os.makedirs(os.path.dirname(dst_png), exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".cut_", suffix=ext, dir=os.path.dirname(dst_png))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw_bytes)
        res = subprocess.run(
            [py, os.path.join(ROOT, "scripts/auto_cutout.py"), tmp_path, dst_png],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0 or not os.path.isfile(dst_png):
            return False, "Bild konnte nicht verarbeitet werden (bitte PNG oder JPEG nutzen).", None
        m = re.search(r"accent=(#[0-9a-fA-F]{6})", res.stdout or "")
        return True, "", (m.group(1).upper() if m else None)
    finally:
        if os.path.isfile(tmp_path):
            os.remove(tmp_path)


def write_brand_theme(brand_name, preset_id="alabaster", accent_hex=None):
    os.makedirs(os.path.join(ROOT, "brand/posen"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "brand/regal/requisit"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "brand/logos"), exist_ok=True)
    theme_path = os.path.join(ROOT, "brand/theme.json")

    data = {}
    if os.path.isfile(theme_path):
        try:
            with open(theme_path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}

    preset = STYLE_PRESETS.get(preset_id, STYLE_PRESETS["alabaster"])
    palette = dict(preset["palette"])
    if accent_hex and HEX_COLOR_RE.match(accent_hex):
        palette["accent"] = accent_hex.upper()
    palette["characterAccent"] = palette["accent"]

    data["brandName"] = (brand_name or "Mein Kanal").strip()[:48] or "Mein Kanal"
    data["preset"] = preset_id if preset_id in STYLE_PRESETS else "alabaster"
    data["palette"] = palette
    data.setdefault("fonts", {
        "display": "Georgia-Bold",
        "italic": "Georgia-Italic",
        "heading": "HelveticaNeue-Bold",
        "mono": "Menlo-Bold",
        "monoRegular": "Menlo-Regular",
        "impact": "Impact",
    })
    ch = data.setdefault("character", {})
    ch["posesDir"] = "brand/posen"
    ch.setdefault("talkDefault", True)
    ch.setdefault("shadowDefault", True)
    ch.setdefault("bobbing", False)
    paths = data.setdefault("paths", {})
    paths["regalDir"] = "brand/regal/requisit"
    paths.setdefault("propsDir", "editorial/assets/props")
    paths["logosDir"] = "brand/logos"
    paths["sfxDir"] = "brand/sfx"
    paths["musicDir"] = "brand/musik"
    paths.setdefault("outroFile", "brand/outro/end.mp4")

    with open(theme_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    frame_path = os.path.join(ROOT, "brand/frame.md")
    if not os.path.isfile(frame_path):
        frame_txt = (
            f"# Brand Frame — {data['brandName']}\n\n"
            f"- **Kanal / Projekt:** {data['brandName']}\n"
            f"- **Hintergrund:** `{palette['bgBase']}`\n"
            f"- **Karten:** `{palette['paper']}`\n"
            f"- **Akzent:** `{palette['accent']}`\n"
            "- **Charakter-Referenz:** `brand/posen/standard.png`\n"
        )
        with open(frame_path, "w", encoding="utf-8") as f:
            f.write(frame_txt)
    return data


def load_session():
    if os.path.isfile(SESSION_FILE):
        try:
            d = json.load(open(SESSION_FILE, encoding="utf-8"))
            if isinstance(d, dict):
                return {"activeJob": str(d.get("activeJob") or ""), "model": str(d.get("model") or "gemini-4-neon"), "_explicit": True}
        except Exception:
            pass
    return {"activeJob": None, "model": "gemini-4-neon", "_explicit": False}


def save_session(active_job=None, model=None):
    cur = load_session()
    out = {
        "activeJob": ("" if cur["activeJob"] is None else cur["activeJob"]) if active_job is None else str(active_job),
        "model": cur["model"] if model is None else str(model),
    }
    os.makedirs(os.path.dirname(SESSION_FILE), exist_ok=True)
    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    return out


def load_job_meta(jdir):
    mp = os.path.join(jdir, "studio_meta.json")
    if os.path.isfile(mp):
        try:
            d = json.load(open(mp, encoding="utf-8"))
            if isinstance(d, dict):
                return d
        except Exception:
            pass
    return {}


def save_job_meta(jdir, **updates):
    meta = load_job_meta(jdir)
    for k, v in updates.items():
        if v is not None:
            meta[k] = v
    os.makedirs(jdir, exist_ok=True)
    with open(os.path.join(jdir, "studio_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    return meta


def append_job_chat(jdir, role, text, saved_rules=None, updated_count=0):
    meta = load_job_meta(jdir)
    chat = list(meta.get("chat") or [])
    chat.append({
        "role": role,
        "text": str(text),
        "savedRules": list(saved_rules or []),
        "updatedCount": int(updated_count or 0),
    })
    meta["chat"] = chat[-60:]
    return save_job_meta(jdir, **meta)


def list_finished_jobs():
    items = []
    jobs_root = os.path.join(ROOT, "jobs")
    if os.path.isdir(jobs_root):
        for name in sorted(os.listdir(jobs_root), key=lambda n: os.path.getmtime(os.path.join(jobs_root, n)), reverse=True):
            if name.startswith("."):
                continue
            p = os.path.join(jobs_root, name)
            if not os.path.isdir(p) or not SAFE_NAME_RE.match(name):
                continue
            has_final = os.path.isfile(os.path.join(p, "outputs", "final.mp4"))
            has_sb = os.path.isfile(os.path.join(p, "storyboard.json"))
            has_aud = os.path.isfile(os.path.join(p, "audio.m4a"))
            if has_final or has_sb or has_aud:
                items.append({
                    "name": name,
                    "hasAudio": has_aud,
                    "hasStoryboard": has_sb,
                    "hasFinal": has_final,
                    "format": "9:16" if os.path.isfile(os.path.join(p, "format.env")) else "16:9",
                })
    return items[:12]


def get_job_payload(job_name):
    if not job_name or not SAFE_NAME_RE.match(job_name):
        return None
    jdir = os.path.join(ROOT, "jobs", job_name)
    if not os.path.isdir(jdir):
        return None
    meta = load_job_meta(jdir)
    sb_path = os.path.join(jdir, "storyboard.json")
    chapters = []
    if os.path.isfile(sb_path):
        try:
            chapters = json.load(open(sb_path, encoding="utf-8"))
        except Exception:
            chapters = []
    fmt = meta.get("format") or ("9:16" if os.path.isfile(os.path.join(jdir, "format.env")) else "16:9")
    audio_name = meta.get("audioFilename") or ""
    if not audio_name:
        raw_dir = os.path.join(jdir, "raw")
        if os.path.isdir(raw_dir):
            raws = [f for f in os.listdir(raw_dir) if not f.startswith(".")]
            if raws:
                audio_name = raws[0]
        elif os.path.isfile(os.path.join(jdir, "audio.m4a")):
            audio_name = f"{job_name}.m4a"
    return {
        "job": job_name,
        "format": fmt,
        "audioName": audio_name,
        "hasFinal": os.path.isfile(os.path.join(jdir, "outputs", "final.mp4")),
        "chapters": chapters,
        "chat": list(meta.get("chat") or []),
    }


def swift_str(s):
    return (
        str(s)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", " ")
        .replace("\r", " ")
        .strip()
    )


def probe_duration(path):
    return platform_tools.probe_duration(path, find_ffprobe(), find_ffmpeg()) or 8.0


def parse_srt_segments(srt_path, total_dur):
    if not os.path.isfile(srt_path):
        return []
    txt = open(srt_path, encoding="utf-8").read().strip()
    if not txt:
        return []
    raw_blocks = re.split(r"\n\s*\n", txt)
    cues = []

    def p_ts(ts):
        h, m, s = ts.replace(",", ".").split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)

    for b in raw_blocks:
        ls = [x.strip() for x in b.splitlines() if x.strip()]
        if len(ls) >= 3 and "-->" in ls[1]:
            t0_s, t1_s = ls[1].split("-->")
            cues.append((p_ts(t0_s.strip()), p_ts(t1_s.strip()), " ".join(ls[2:])))

    if not cues:
        return []

    # Group spoken lines into clean ~9-13s chapters so visuals stay lively
    chapters = []
    cur_start = 0.0
    cur_texts = []
    for t0, t1, text in cues:
        cur_texts.append(text)
        if t1 - cur_start >= 9.5 or t1 >= total_dur - 1.5:
            chapters.append((cur_start, min(total_dur, t1), " ".join(cur_texts)))
            cur_start = min(total_dur, t1)
            cur_texts = []
    if cur_texts and cur_start < total_dur - 0.5:
        chapters.append((cur_start, total_dur, " ".join(cur_texts)))
    if chapters:
        chapters[0] = (0.0, chapters[0][1], chapters[0][2])
        chapters[-1] = (chapters[-1][0], total_dur, chapters[-1][2])
    return chapters


def wrap_two_lines(text, max_chars=26):
    words = text.split()
    if not words:
        return ("", "")
    l1, l2 = [], []
    for w in words:
        if len(" ".join(l1 + [w])) <= max_chars and not l2:
            l1.append(w)
        elif len(" ".join(l2 + [w])) <= max_chars:
            l2.append(w)
        else:
            break
    line1 = " ".join(l1) or words[0][:max_chars]
    line2 = " ".join(l2)
    if len(words) > len(l1) + len(l2) and line2:
        line2 = line2.rstrip(".,") + "…"
    return (line1, line2)


def build_chapters_for_job(jdir, job_name):
    audio_m4a = os.path.join(jdir, "audio.m4a")
    dur = probe_duration(audio_m4a)
    srt_chapters = parse_srt_segments(os.path.join(jdir, "transcript.srt"), dur)

    pretty_name = job_name.replace("-", " ").replace("_", " ").strip().title()
    if not srt_chapters:
        step = 10.0 if dur > 14.0 else dur
        srt_chapters = []
        t = 0.0
        while t < dur - 0.1:
            end_t = dur if (dur - t) <= step * 1.35 else round(t + step, 2)
            srt_chapters.append((round(t, 2), round(end_t, 2), pretty_name))
            t = end_t

    avail = set(list_active_poses())
    chapters = []
    total = len(srt_chapters)
    for i, (st, en, raw_txt) in enumerate(srt_chapters):
        pose_id, reason = suggest_pose_for_text(raw_txt, i, total)
        vtype, vlabel = scene_planner.analyze_chapter_visual(raw_txt, i, total)
        chapters.append({
            "idx": i,
            "start": round(st, 2),
            "end": round(en, 2),
            "text": raw_txt.strip() or pretty_name,
            "pose": pose_id,
            "poseLabel": pose_label(pose_id),
            "reason": reason,
            "hasPose": pose_id in avail,
            "visualType": vtype,
            "visualLabel": vlabel,
        })
    return chapters


def _write_if_changed(path, text):
    if os.path.isfile(path):
        try:
            if open(path, encoding="utf-8").read() == text:
                return
        except Exception:
            pass
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def write_scenes_from_chapters(jdir, job_name, fmt, chapters):
    pretty_name = job_name.replace("-", " ").replace("_", " ").strip().title()
    scenes_dir = os.path.join(jdir, "scenes")
    os.makedirs(scenes_dir, exist_ok=True)
    keep_custom = {
        f"Scene{i:02d}_Auto.swift"
        for i, ch in enumerate(chapters)
        if ch.get("customSwift") and os.path.isfile(os.path.join(scenes_dir, f"Scene{i:02d}_Auto.swift"))
    }
    for old in os.listdir(scenes_dir):
        if old.endswith(".swift") and old not in keep_custom:
            os.remove(os.path.join(scenes_dir, old))

    avail_poses = list_active_poses()
    fallback_pose = "standard" if "standard" in avail_poses else (avail_poses[0] if avail_poses else "standard")
    ch_defs = []
    cases = []
    is_short = fmt == "9:16"
    heights = [540, 490] if not is_short else [580, 520]
    cxs = [360, 385] if is_short else [1035, 995]
    total = len(chapters)

    specs_list = []
    for i, ch in enumerate(chapters):
        st = float(ch.get("start", 0.0))
        en = float(ch.get("end", st + 5.0))
        req_pose = str(ch.get("pose") or fallback_pose).strip().lower()
        pose = req_pose if req_pose in avail_poses else fallback_pose

        pad = f"{i:02d}"
        label = f"KAPITEL {i + 1}/{total}" if total > 1 else pretty_name
        ch_defs.append(
            f'        Chapter(start: {st:.2f}, end: {en:.2f}, title: "{swift_str(label)}", transitionOut: "whip_left")'
        )
        cases.append(
            f"    case {i}: renderScene{pad}(ctx, t: localT, dur: chDur, globalT: globalT, amp: amp)"
        )
        ch_h = heights[i % len(heights)]
        cx = cxs[i % len(cxs)]

        ch_copy = dict(ch)
        ch_copy["idx"] = i
        ch_copy["_resolved_pose"] = pose
        scene_code, scene_spec = scene_planner.build_scene_code_and_spec(pad, label, ch_copy, is_short, cx, ch_h)
        specs_list.append(scene_spec)
        if f"Scene{pad}_Auto.swift" not in keep_custom:
            _write_if_changed(os.path.join(scenes_dir, f"Scene{pad}_Auto.swift"), scene_code)

    _write_if_changed(
        os.path.join(scenes_dir, "scene_specs.json"),
        json.dumps(specs_list, indent=2, ensure_ascii=False),
    )

    tl_code = f"""import Foundation
import CoreGraphics

func jobChapters() -> [Chapter] {{
    return [
{",\n".join(ch_defs)}
    ]
}}
func jobWhooshEvents() -> [StampEvent] {{ [] }}
func jobStampEvents() -> [StampEvent] {{ [] }}
func renderJobChapter(_ ctx: CGContext, idx: Int, localT: Double, chDur: Double, globalT: Double, amp: Double) {{
    switch idx {{
{chr(10).join(cases)}
    default: renderScene00(ctx, t: localT, dur: chDur, globalT: globalT, amp: amp)
    }}
}}
"""
    _write_if_changed(os.path.join(jdir, "timeline.swift"), tl_code)


def render_storyboard_previews(jdir, job_name, fmt, chapters, env, only_idx=None):
    write_scenes_from_chapters(jdir, job_name, fmt, chapters)
    cache_dir = os.path.join(jdir, "cache")
    os.makedirs(cache_dir, exist_ok=True)
    py = env.get("EDITORIAL_PY") or find_python()
    targets = [c for c in chapters if only_idx is None or int(c.get("idx", -1)) == int(only_idx)]
    swift_targets = [c for c in targets if c.get("customSwift")]
    fast_targets = [c for c in targets if not c.get("customSwift")]

    if fast_targets:
        batch = []
        for ch in fast_targets:
            i = int(ch.get("idx", 0))
            st = float(ch.get("start", 0.0))
            en = float(ch.get("end", st + 3.0))
            t_sample = round(min(max(st + 0.3, en - 0.12), st + 1.85), 2)
            batch.append({"sec": t_sample, "idx": i, "out": os.path.join(cache_dir, f"sb_{i:02d}.png")})
        sys.path.insert(0, os.path.join(ROOT, "editorial", "engine"))
        import pipeline as ed_pipe
        job_env = ed_pipe.load_job_env(jdir)
        subprocess.run(
            [py, os.path.join(ROOT, "editorial", "engine", "py_renderer.py"), "--frames-batch", json.dumps(batch)],
            cwd=ROOT,
            env=job_env,
            capture_output=True,
        )

    for ch in swift_targets:
        i = int(ch.get("idx", 0))
        st = float(ch.get("start", 0.0))
        en = float(ch.get("end", st + 3.0))
        t_sample = round(min(max(st + 0.3, en - 0.12), st + 1.85), 2)
        out_png = os.path.join(cache_dir, f"sb_{i:02d}.png")
        subprocess.run(
            [py, PIPELINE_PY, job_name, "frame", f"{t_sample:.2f}", out_png],
            cwd=ROOT,
            env=env,
            capture_output=True,
        )


def generate_auto_scenes(jdir, job_name, fmt):
    chapters = build_chapters_for_job(jdir, job_name)
    write_scenes_from_chapters(jdir, job_name, fmt, chapters)


def set_task(step, progress, log_line=None):
    with TASK_LOCK:
        CURRENT_TASK["step"] = step
        CURRENT_TASK["progress"] = progress
        if log_line:
            CURRENT_TASK["log"] += log_line + "\n"


def run_cmd(cmd, env):
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out_lines = []
    for line in proc.stdout:
        out_lines.append(line)
        with TASK_LOCK:
            CURRENT_TASK["log"] += line
    rc = proc.wait()
    return rc, "".join(out_lines)


def build_env():
    return platform_tools.build_env(ROOT)


def prepare_job_dir(job_name, fmt, env):
    jdir = os.path.join(ROOT, "jobs", job_name)
    mode = "new-short" if fmt == "9:16" else "new"
    py = env.get("EDITORIAL_PY") or find_python()
    if not os.path.isdir(jdir):
        rc, _ = run_cmd([py, PIPELINE_PY, mode, job_name], env)
        if rc != 0:
            raise RuntimeError("Projekt konnte nicht angelegt werden.")
    elif fmt == "9:16":
        open(os.path.join(jdir, "format.env"), "w", encoding="utf-8").write("export EDITORIAL_W=720\nexport EDITORIAL_H=1280\n")
    elif os.path.isfile(os.path.join(jdir, "format.env")):
        os.remove(os.path.join(jdir, "format.env"))
    return jdir


def clean_and_transcribe(job_name, raw_audio_path, py, env):
    if platform_tools.find_whisper_backend(py):
        rc, _ = run_cmd([py, os.path.join(ROOT, "scripts/audio_schnitt.py"), raw_audio_path, "--job", job_name], env)
        if rc == 0:
            return
    rc, _ = run_cmd([py, PIPELINE_PY, job_name, "prep", raw_audio_path, "--master"], env)
    if rc != 0:
        raise RuntimeError("Audio konnte nicht verarbeitet werden.")


def start_analyze_audio(job_name, fmt, raw_audio_path):
    with TASK_LOCK:
        if CURRENT_TASK["running"]:
            return False, "Es läuft gerade noch ein Vorgang. Bitte kurz warten."
        CURRENT_TASK.update({
            "running": True,
            "step": "Stimme wird gesäubert & in Szenen aufgeteilt…",
            "progress": 25,
            "job": job_name,
            "format": fmt,
            "status": "running",
            "error": "",
            "log": "",
            "storyboard": [],
        })

    def worker():
        env = build_env()
        py = env["EDITORIAL_PY"]
        try:
            jdir = prepare_job_dir(job_name, fmt, env)
            set_task("Stimme wird gesäubert & transkribiert…", 50)
            clean_and_transcribe(job_name, raw_audio_path, py, env)
            set_task("Szenen & gecodete Grafik-Vorschauen werden gerendert…", 85)
            chapters = build_chapters_for_job(jdir, job_name)
            chapters = ai_studio.apply_rules_to_new_chapters(chapters, fmt)
            render_storyboard_previews(jdir, job_name, fmt, chapters, env)
            save_job_meta(jdir, audioFilename=os.path.basename(raw_audio_path), format=fmt)
            save_session(active_job=job_name)
            with open(os.path.join(jdir, "storyboard.json"), "w", encoding="utf-8") as f:
                json.dump(chapters, f, indent=2, ensure_ascii=False)
            with TASK_LOCK:
                CURRENT_TASK.update({
                    "running": False,
                    "step": "Vorschau bereit!",
                    "progress": 100,
                    "status": "analyzed",
                    "storyboard": chapters,
                })
        except Exception as e:
            with TASK_LOCK:
                CURRENT_TASK.update({
                    "running": False,
                    "step": "Analyse fehlgeschlagen",
                    "progress": 0,
                    "status": "error",
                    "error": str(e),
                })

    threading.Thread(target=worker, daemon=True).start()
    return True, "Analyse gestartet"


def start_build_from_storyboard(job_name, fmt, chapters):
    with TASK_LOCK:
        if CURRENT_TASK["running"]:
            return False, "Es wird gerade noch ein Video erstellt. Bitte kurz warten."
        CURRENT_TASK.update({
            "running": True,
            "step": "Szenen mit deinen Avatar-Posen werden vorbereitet…",
            "progress": 35,
            "job": job_name,
            "format": fmt,
            "status": "running",
            "error": "",
            "log": "",
            "storyboard": chapters,
        })

    def worker():
        env = build_env()
        py = env.get("EDITORIAL_PY") or find_python()
        try:
            jdir = prepare_job_dir(job_name, fmt, env)
            write_scenes_from_chapters(jdir, job_name, fmt, chapters)
            with open(os.path.join(jdir, "storyboard.json"), "w", encoding="utf-8") as f:
                json.dump(chapters, f, indent=2, ensure_ascii=False)
            save_job_meta(jdir, format=fmt)
            save_session(active_job=job_name)
            set_task("Video, Stimme & Musik werden zusammengebaut…", 75)
            rc, _ = run_cmd([py, PIPELINE_PY, job_name, "assemble", "--force", "--skip-qa"], env)
            if rc != 0:
                raise RuntimeError("Video konnte nicht zusammengebaut werden.")
            with TASK_LOCK:
                CURRENT_TASK.update({
                    "running": False,
                    "step": "Fertig!",
                    "progress": 100,
                    "status": "ok",
                })
        except Exception as e:
            with TASK_LOCK:
                CURRENT_TASK.update({
                    "running": False,
                    "step": "Fehlgeschlagen",
                    "progress": 0,
                    "status": "error",
                    "error": str(e),
                })

    threading.Thread(target=worker, daemon=True).start()
    return True, "Bau gestartet"


def start_one_click(job_name, fmt, raw_audio_path):
    with TASK_LOCK:
        if CURRENT_TASK["running"]:
            return False, "Es wird gerade noch ein Video erstellt. Bitte kurz warten."
        CURRENT_TASK.update({
            "running": True,
            "step": "Projekt wird vorbereitet…",
            "progress": 10,
            "job": job_name,
            "format": fmt,
            "status": "running",
            "error": "",
            "log": "",
        })

    def worker():
        env = build_env()
        py = env["EDITORIAL_PY"]
        try:
            jdir = prepare_job_dir(job_name, fmt, env)
            set_task("1/3 · Stimme wird gesäubert & Pausen gekürzt…", 30)
            clean_and_transcribe(job_name, raw_audio_path, py, env)
            set_task("2/3 · Szenen & Figuren werden vorbereitet…", 60)
            generate_auto_scenes(jdir, job_name, fmt)
            set_task("3/3 · Video, Stimme & Musik werden zusammengebaut…", 80)
            rc, _ = run_cmd([py, PIPELINE_PY, job_name, "assemble", "--force", "--skip-qa"], env)
            if rc != 0:
                raise RuntimeError("Video konnte nicht zusammengebaut werden.")

            with TASK_LOCK:
                CURRENT_TASK.update({
                    "running": False,
                    "step": "Fertig!",
                    "progress": 100,
                    "status": "ok",
                })
        except Exception as e:
            with TASK_LOCK:
                CURRENT_TASK.update({
                    "running": False,
                    "step": "Fehlgeschlagen",
                    "progress": 0,
                    "status": "error",
                    "error": str(e),
                })

    threading.Thread(target=worker, daemon=True).start()
    return True, "Gestartet"


def start_setup_task():
    with TASK_LOCK:
        if CURRENT_TASK["running"]:
            return False, "Es läuft bereits ein Vorgang."
        CURRENT_TASK.update({
            "running": True,
            "step": "Einrichtung läuft (einmalig)…",
            "progress": 30,
            "job": "",
            "status": "running",
            "error": "",
            "log": "",
        })

    def worker():
        rc, _ = run_cmd([sys.executable, os.path.join(ROOT, "setup.py"), "--no-demo"], build_env())
        with TASK_LOCK:
            CURRENT_TASK.update({
                "running": False,
                "step": "Einrichtung abgeschlossen!" if rc == 0 else "Einrichtung fehlgeschlagen",
                "progress": 100 if rc == 0 else 0,
                "status": "ok" if rc == 0 else "error",
                "error": "" if rc == 0 else "Bitte prüfen, ob Python-Pakete & FFmpeg installiert sind.",
            })

    threading.Thread(target=worker, daemon=True).start()
    return True, "Gestartet"


class StudioHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path):
        if not os.path.isfile(path):
            self.send_error(404)
            return
        ctype, _ = mimetypes.guess_type(path)
        ctype = ctype or "application/octet-stream"
        size = os.path.getsize(path)
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            part = rng.split("=", 1)[1].split(",")[0].strip()
            s_str, e_str = part.split("-", 1)
            start = int(s_str) if s_str else 0
            end = min(int(e_str) if e_str else size - 1, size - 1)
            if start > end or start >= size:
                self.send_error(416)
                return
            length = end - start + 1
            self.send_response(206)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(length))
            self.end_headers()
            with open(path, "rb") as f:
                f.seek(start)
                self.wfile.write(f.read(length))
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(size))
        self.end_headers()
        with open(path, "rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if p in ("/", "/index.html"):
            return self.send_file(os.path.join(APP_DIR, "index.html"))
        if p == "/api/state":
            with TASK_LOCK:
                task = dict(CURRENT_TASK)
            jobs = list_finished_jobs()
            sess = load_session()
            act_job = sess["activeJob"]
            if act_job is None:
                act_job = jobs[0]["name"] if jobs else ""
            if act_job and not os.path.isdir(os.path.join(ROOT, "jobs", act_job)):
                act_job = ""
            active_data = get_job_payload(act_job) if act_job else None
            return self.send_json({
                "status": get_system_status(),
                "jobs": jobs,
                "task": task,
                "session": {"activeJob": act_job or "", "model": sess.get("model") or "gemini-4-neon"},
                "activeJobData": active_data,
            })
        if p == "/api/task":
            with TASK_LOCK:
                return self.send_json(dict(CURRENT_TASK))
        if p == "/api/job-storyboard":
            job = qs.get("job", [""])[0]
            if not SAFE_NAME_RE.match(job):
                return self.send_error(400)
            jdir = os.path.join(ROOT, "jobs", job)
            sb_path = os.path.join(jdir, "storyboard.json")
            chapters = []
            if os.path.isfile(sb_path):
                try:
                    chapters = json.load(open(sb_path, encoding="utf-8"))
                except Exception:
                    chapters = []
            elif os.path.isfile(os.path.join(jdir, "audio.m4a")):
                chapters = build_chapters_for_job(jdir, job)
            fmt = "9:16" if os.path.isfile(os.path.join(jdir, "format.env")) else "16:9"
            if chapters and not os.path.isfile(os.path.join(jdir, "cache/sb_00.png")):
                render_storyboard_previews(jdir, job, fmt, chapters, build_env())
            save_session(active_job=job)
            payload = get_job_payload(job) or {"job": job, "format": fmt, "chapters": chapters, "chat": [], "audioName": "", "hasFinal": False}
            return self.send_json({"ok": True, **payload})
        if p == "/media/job":
            job = qs.get("job", [""])[0]
            kind = qs.get("kind", [""])[0]
            if not SAFE_NAME_RE.match(job):
                return self.send_error(400)
            jdir = os.path.join(ROOT, "jobs", job)
            if kind == "final":
                return self.send_file(os.path.join(jdir, "outputs/final.mp4"))
            if kind == "audio":
                return self.send_file(os.path.join(jdir, "audio.m4a"))
            if kind == "sb":
                idx_s = qs.get("idx", ["0"])[0]
                if not idx_s.isdigit():
                    return self.send_error(400)
                return self.send_file(os.path.join(jdir, "cache", f"sb_{int(idx_s):02d}.png"))
        if p == "/media/pose":
            raw_f = os.path.basename(qs.get("file", [""])[0])
            stem = raw_f[:-4] if raw_f.endswith(".png") else raw_f
            if not SAFE_POSE_RE.match(stem):
                return self.send_error(400)
            return self.send_file(os.path.join(active_poses_dir(), f"{stem}.png"))
        if p == "/media/candidate":
            raw_f = os.path.basename(qs.get("file", [""])[0])
            if not re.match(r"^[a-zA-Z0-9_.-]+\.png$", raw_f):
                return self.send_error(400)
            return self.send_file(os.path.join(CANDIDATES_DIR, raw_f))
        self.send_error(404)

    def receive_audio_upload(self, qs):
        raw_job = qs.get("job", ["mein-video"])[0].strip()
        job = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw_job).strip("-")[:48] or "mein-video"
        if job == "demo":
            job = "mein-video"
        fmt = qs.get("format", ["16:9"])[0]
        if fmt not in ("16:9", "9:16"):
            fmt = "16:9"
        fname = os.path.basename(qs.get("filename", ["aufnahme.wav"])[0])
        fname = re.sub(r"[^a-zA-Z0-9._-]", "_", fname) or "aufnahme.wav"

        ln = int(self.headers.get("Content-Length", "0"))
        if ln <= 0 or ln > 600 * 1024 * 1024:
            return None, None, None, "Bitte zuerst eine gültige Audio-Datei auswählen."

        jdir = os.path.join(ROOT, "jobs", job)
        raw_dir = os.path.join(jdir, "raw")
        os.makedirs(raw_dir, exist_ok=True)
        dst = os.path.join(raw_dir, fname)
        with open(dst, "wb") as f:
            rem = ln
            while rem > 0:
                chunk = self.rfile.read(min(65536, rem))
                if not chunk:
                    break
                f.write(chunk)
                rem -= len(chunk)
        return job, fmt, dst, ""

    def read_raw_body(self, max_bytes):
        ln = int(self.headers.get("Content-Length", "0"))
        if ln <= 0 or ln > max_bytes:
            return None
        chunks = []
        rem = ln
        while rem > 0:
            chunk = self.rfile.read(min(65536, rem))
            if not chunk:
                break
            chunks.append(chunk)
            rem -= len(chunk)
        return b"".join(chunks)

    def read_json_body(self):
        raw = self.read_raw_body(2 * 1024 * 1024)
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if p == "/api/setup":
            ok, msg = start_setup_task()
            return self.send_json({"ok": ok, "message": msg}, 200 if ok else 409)

        if p == "/api/setup-brand":
            img_bytes = self.read_raw_body(30 * 1024 * 1024)
            if not img_bytes:
                return self.send_json({"ok": False, "message": "Bitte zuerst dein avatar.png auswählen."}, 400)
            name = qs.get("name", ["Mein Kanal"])[0].strip() or "Mein Kanal"
            preset_id = qs.get("preset", ["alabaster"])[0].strip()
            accent = qs.get("accent", ["auto"])[0].strip()
            fname = os.path.basename(qs.get("filename", ["avatar.png"])[0])

            dst = os.path.join(ROOT, "brand/posen/standard.png")
            ok, err, detected = run_cutout_bytes(img_bytes, dst, fname)
            if not ok:
                return self.send_json({"ok": False, "message": err}, 400)

            chosen_accent = detected if accent == "auto" else accent
            write_brand_theme(name, preset_id, chosen_accent)
            ensure_brand_audio_assets(find_python())
            return self.send_json({"ok": True, "detectedAccent": detected, "status": get_system_status()})

        if p == "/api/set-style":
            data = self.read_json_body()
            brand_name = (data.get("brandName") or load_theme().get("brandName") or "Mein Kanal").strip()
            preset_id = data.get("preset") or load_theme().get("preset") or "alabaster"
            accent = data.get("accent")
            write_brand_theme(brand_name, preset_id, accent)
            return self.send_json({"ok": True, "status": get_system_status()})

        if p == "/api/add-pose":
            raw_pose = re.sub(r"[^a-z0-9_]+", "_", qs.get("pose", ["standard"])[0].strip().lower()).strip("_")
            if not SAFE_POSE_RE.match(raw_pose):
                return self.send_json({"ok": False, "message": "Ungültiger Pose-Name."}, 400)
            img_bytes = self.read_raw_body(30 * 1024 * 1024)
            if not img_bytes:
                return self.send_json({"ok": False, "message": "Bitte zuerst ein Bild auswählen."}, 400)
            fname = os.path.basename(qs.get("filename", [f"{raw_pose}.png"])[0])
            dst = os.path.join(ROOT, "brand/posen", f"{raw_pose}.png")
            ok, err, detected = run_cutout_bytes(img_bytes, dst, fname)
            if not ok:
                return self.send_json({"ok": False, "message": err}, 400)
            raster_copy = os.path.join(ROOT, "brand/posen", f"{raw_pose}_raster.png")
            if os.path.isfile(raster_copy):
                os.remove(raster_copy)
            with TASK_LOCK:
                cur_job = CURRENT_TASK.get("job") or ""
                cur_fmt = CURRENT_TASK.get("format") or "16:9"
                cur_sb = list(CURRENT_TASK.get("storyboard") or [])
            if cur_job and cur_sb and SAFE_NAME_RE.match(cur_job):
                jdir = os.path.join(ROOT, "jobs", cur_job)
                if os.path.isdir(jdir):
                    env = build_env()
                    for ch in cur_sb:
                        if ch.get("pose") == raw_pose:
                            ch["hasPose"] = True
                            render_storyboard_previews(jdir, cur_job, cur_fmt, cur_sb, env, only_idx=ch.get("idx"))
                    with TASK_LOCK:
                        CURRENT_TASK["storyboard"] = cur_sb
            return self.send_json({"ok": True, "pose": raw_pose, "detectedAccent": detected, "status": get_system_status()})

        if p == "/api/delete-pose":
            data = self.read_json_body()
            pose = (data.get("pose") or "").strip().lower()
            if pose == "standard" or not SAFE_POSE_RE.match(pose):
                return self.send_json({"ok": False, "message": "Die Standard-Pose bleibt immer erhalten."}, 400)
            for suf in (".png", "_raster.png"):
                target = os.path.join(ROOT, "brand/posen", f"{pose}{suf}")
                if os.path.isfile(target):
                    os.remove(target)
            return self.send_json({"ok": True, "status": get_system_status()})

        if p == "/api/generate-pose":
            data = self.read_json_body()
            pose = re.sub(r"[^a-z0-9_]+", "_", (data.get("pose") or "zeigen").strip().lower()).strip("_") or "zeigen"
            prompt = (data.get("prompt") or "").strip() or default_pose_prompt(pose)
            std_png = os.path.join(ROOT, "brand/posen/standard.png")
            if not os.path.isfile(std_png):
                avail = list_active_poses()
                if avail:
                    std_png = os.path.join(active_poses_dir(), f"{avail[0]}.png")
                else:
                    return self.send_json({"ok": False, "message": "Bitte zuerst die Standard-Figur hochladen."}, 400)

            hf_status, candidates, hf_msg = generate_higgsfield_candidates(pose, prompt, std_png, count=2)
            if hf_status == "candidates":
                return self.send_json({
                    "ok": True,
                    "method": "higgsfield_candidates",
                    "pose": pose,
                    "prompt": prompt,
                    "candidates": candidates,
                })

            if not data.get("preferHiggsfieldWeb") and probe_draw_things():
                try:
                    # Composite standard.png onto neutral paper canvas so Draw Things img2img preserves silhouettes cleanly
                    py = ensure_python_ready()
                    comp_code = (
                        "import base64, io, sys; from PIL import Image; "
                        "fg = Image.open(sys.argv[1]).convert('RGBA'); "
                        "bg = Image.new('RGB', (768, 768), (244, 242, 238)); "
                        "fg.thumbnail((640, 680), Image.Resampling.LANCZOS); "
                        "bg.paste(fg, ((768-fg.width)//2, (768-fg.height)//2), fg); "
                        "buf = io.BytesIO(); bg.save(buf, format='PNG'); "
                        "print(base64.b64encode(buf.getvalue()).decode())"
                    )
                    b64_in = subprocess.check_output([py, "-c", comp_code, std_png], text=True).strip()
                    payload = json.dumps({
                        "init_images": [b64_in],
                        "prompt": prompt,
                        "negative_prompt": "text, watermark, dark shadow, multiple figures, blurry",
                        "steps": 22,
                        "denoising_strength": 0.55,
                        "width": 768,
                        "height": 768,
                    }).encode("utf-8")
                    req = urllib.request.Request(
                        "http://127.0.0.1:7860/sdapi/v1/img2img",
                        data=payload,
                        headers={"Content-Type": "application/json"},
                    )
                    with urllib.request.urlopen(req, timeout=90) as resp:
                        out = json.loads(resp.read().decode("utf-8"))
                    imgs = out.get("images") or []
                    if imgs:
                        raw_gen = base64.b64decode(imgs[0].split(",", 1)[-1])
                        dst = os.path.join(ROOT, "brand/posen", f"{pose}.png")
                        ok, err, _ = run_cutout_bytes(raw_gen, dst, f"{pose}.png")
                        if ok:
                            return self.send_json({"ok": True, "method": "drawthings", "pose": pose, "status": get_system_status()})
                except Exception:
                    pass

            return self.send_json({
                "ok": True,
                "method": "higgsfield_web",
                "pose": pose,
                "poseLabel": pose_label(pose),
                "prompt": prompt,
                "url": "https://higgsfield.ai?fpr=ainardo",
                "cliStatus": hf_status,
                "message": hf_msg,
            })

        if p == "/api/accept-candidate":
            data = self.read_json_body()
            cid = os.path.basename(data.get("candidate") or "")
            pose = re.sub(r"[^a-z0-9_]+", "_", (data.get("pose") or "").strip().lower()).strip("_")
            src = os.path.join(CANDIDATES_DIR, cid)
            if not SAFE_POSE_RE.match(pose) or not os.path.isfile(src):
                return self.send_json({"ok": False, "message": "Kandidat nicht gefunden."}, 400)
            dst = os.path.join(ROOT, "brand/posen", f"{pose}.png")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            raster_copy = os.path.join(ROOT, "brand/posen", f"{pose}_raster.png")
            if os.path.isfile(raster_copy):
                os.remove(raster_copy)
            for fn in os.listdir(CANDIDATES_DIR):
                if fn.startswith(f"cand_{pose}_"):
                    os.remove(os.path.join(CANDIDATES_DIR, fn))
            return self.send_json({"ok": True, "pose": pose, "status": get_system_status()})

        if p == "/api/analyze-audio":
            job, fmt, dst, err = self.receive_audio_upload(qs)
            if err:
                return self.send_json({"ok": False, "message": err}, 400)
            ok, msg = start_analyze_audio(job, fmt, dst)
            return self.send_json({"ok": ok, "job": job, "message": msg}, 200 if ok else 409)

        if p == "/api/refresh-scene":
            data = self.read_json_body()
            job = (data.get("job") or "").strip()
            fmt = data.get("format") or "16:9"
            idx = data.get("idx")
            chapters = data.get("chapters") or []
            if not SAFE_NAME_RE.match(job) or not chapters:
                return self.send_json({"ok": False, "message": "Ungültige Szenen-Daten."}, 400)
            jdir = os.path.join(ROOT, "jobs", job)
            if not os.path.isdir(jdir):
                return self.send_json({"ok": False, "message": "Projekt nicht gefunden."}, 404)
            env = build_env()
            prepare_job_dir(job, fmt, env)
            render_storyboard_previews(jdir, job, fmt, chapters, env, only_idx=idx)
            with open(os.path.join(jdir, "storyboard.json"), "w", encoding="utf-8") as f:
                json.dump(chapters, f, indent=2, ensure_ascii=False)
            save_job_meta(jdir, format=fmt)
            save_session(active_job=job)
            with TASK_LOCK:
                CURRENT_TASK["storyboard"] = chapters
            return self.send_json({"ok": True, "idx": idx})

        if p == "/api/set-session":
            data = self.read_json_body()
            aj = data.get("activeJob")
            if aj is not None and aj != "" and not SAFE_NAME_RE.match(str(aj)):
                aj = ""
            mod = data.get("model")
            sess = save_session(active_job=aj, model=mod)
            return self.send_json({"ok": True, "session": sess})

        if p == "/api/save-storyboard":
            data = self.read_json_body()
            job = (data.get("job") or "").strip()
            fmt = data.get("format") or "16:9"
            chapters = data.get("chapters") or []
            if not SAFE_NAME_RE.match(job) or not chapters:
                return self.send_json({"ok": False}, 400)
            jdir = os.path.join(ROOT, "jobs", job)
            if os.path.isdir(jdir):
                with open(os.path.join(jdir, "storyboard.json"), "w", encoding="utf-8") as f:
                    json.dump(chapters, f, indent=2, ensure_ascii=False)
                save_job_meta(jdir, format=fmt)
            return self.send_json({"ok": True})

        if p == "/api/save-keys":
            data = self.read_json_body()
            res = ai_studio.save_api_keys(
                gemini_key=data.get("gemini"),
                anthropic_key=data.get("anthropic"),
            )
            return self.send_json({"ok": True, "ai": ai_studio.key_status(), **res})

        if p == "/api/delete-rule":
            data = self.read_json_body()
            idx = int(data.get("idx", -1))
            updated = ai_studio.delete_rule_at(idx)
            job = (data.get("job") or "").strip()
            fmt = data.get("format") or "16:9"
            chapters = data.get("chapters") or []
            if SAFE_NAME_RE.match(job) and chapters and os.path.isdir(os.path.join(ROOT, "jobs", job)):
                render_storyboard_previews(os.path.join(ROOT, "jobs", job), job, fmt, chapters, build_env())
            return self.send_json({"ok": True, "rules": updated["rules"], "prefs": updated["prefs"]})

        if p == "/api/ai-chat":
            data = self.read_json_body()
            model_id = (data.get("model") or "gemini-4-neon").strip()
            message = (data.get("message") or "").strip()
            job = (data.get("job") or "").strip()
            fmt = data.get("format") or "16:9"
            chapters = list(data.get("chapters") or [])
            if not message:
                return self.send_json({"ok": False, "message": "Bitte gib zuerst eine Nachricht ein."}, 400)

            res = ai_studio.run_studio_chat(model_id, message, job, fmt, chapters)
            if not res.get("ok"):
                return self.send_json(res, 400)

            changed_idxs = set()
            avail = set(list_active_poses())
            for upd in res.get("chapterUpdates") or []:
                cidx = int(upd.get("idx", -1))
                if 0 <= cidx < len(chapters):
                    if upd.get("pose") and SAFE_POSE_RE.match(str(upd["pose"])):
                        chapters[cidx]["pose"] = str(upd["pose"])
                        chapters[cidx]["poseLabel"] = pose_label(chapters[cidx]["pose"])
                        chapters[cidx]["hasPose"] = chapters[cidx]["pose"] in avail
                    if upd.get("visualType") in scene_planner.VISUAL_LABELS:
                        chapters[cidx]["visualType"] = upd["visualType"]
                        chapters[cidx]["visualLabel"] = scene_planner.VISUAL_LABELS[upd["visualType"]]
                        chapters[cidx].pop("customSwift", None)
                    if upd.get("text"):
                        chapters[cidx]["text"] = str(upd["text"])
                        chapters[cidx].pop("customSwift", None)
                    changed_idxs.add(cidx)

            pref_changed = bool(res.get("prefUpdates"))
            jdir = os.path.join(ROOT, "jobs", job) if (job and SAFE_NAME_RE.match(job)) else ""
            if jdir and os.path.isdir(jdir) and chapters:
                env = build_env()
                if pref_changed:
                    render_storyboard_previews(jdir, job, fmt, chapters, env)
                    changed_idxs = set(range(len(chapters)))
                elif changed_idxs:
                    for ci in changed_idxs:
                        render_storyboard_previews(jdir, job, fmt, chapters, env, only_idx=ci)

                custom_scenes = res.get("customSwiftScenes") or []
                if custom_scenes:
                    ok_sw, c_idxs, sw_err = ai_studio.apply_custom_swift_safely(jdir, custom_scenes)
                    if ok_sw:
                        render_sh = os.path.join(ROOT, "editorial/render.sh")
                        cache_dir = os.path.join(jdir, "cache")
                        for ci in c_idxs:
                            ch = next((c for c in chapters if int(c.get("idx", -1)) == ci), None)
                            if ch:
                                ch["customSwift"] = True
                                t_s = round(min(max(ch["start"] + 0.3, ch["end"] - 0.12), ch["start"] + 1.85), 2)
                                subprocess.run(["bash", render_sh, job, "frame", f"{t_s:.2f}", os.path.join(cache_dir, f"sb_{ci:02d}.png")], cwd=ROOT, env=env, capture_output=True)
                            changed_idxs.add(ci)
                    else:
                        res["reply"] += f"\n(Hinweis: Eine manuelle Code-Anpassung hatte einen Syntaxfehler und wurde sicher verworfen.)"

                with open(os.path.join(jdir, "storyboard.json"), "w", encoding="utf-8") as f:
                    json.dump(chapters, f, indent=2, ensure_ascii=False)
                with TASK_LOCK:
                    CURRENT_TASK["storyboard"] = chapters

            if jdir and os.path.isdir(jdir):
                save_session(active_job=job, model=model_id)
                append_job_chat(jdir, "user", message)
                append_job_chat(
                    jdir,
                    "ai",
                    res.get("reply") or "Übernommen.",
                    saved_rules=res.get("savedRules") or [],
                    updated_count=len(changed_idxs),
                )
            else:
                save_session(model=model_id)

            return self.send_json({
                "ok": True,
                "mode": res.get("mode"),
                "reply": res.get("reply"),
                "savedRules": res.get("savedRules") or [],
                "rules": res.get("rules") or [],
                "prefs": res.get("prefs") or {},
                "chapters": chapters,
                "updatedIdxs": sorted(changed_idxs),
                "needsRebuild": bool(changed_idxs),
            })

        if p == "/api/build-video":
            data = self.read_json_body()
            job = (data.get("job") or "").strip()
            fmt = data.get("format") or "16:9"
            chapters = data.get("chapters") or []
            if not SAFE_NAME_RE.match(job) or not chapters:
                return self.send_json({"ok": False, "message": "Keine Szenen zum Bauen gefunden."}, 400)
            ok, msg = start_build_from_storyboard(job, fmt, chapters)
            return self.send_json({"ok": ok, "job": job, "message": msg}, 200 if ok else 409)

        if p == "/api/one-click":
            job, fmt, dst, err = self.receive_audio_upload(qs)
            if err:
                return self.send_json({"ok": False, "message": err}, 400)
            ok, msg = start_one_click(job, fmt, dst)
            return self.send_json({"ok": ok, "job": job, "message": msg}, 200 if ok else 409)

        if p == "/api/open-finder":
            ln = int(self.headers.get("Content-Length", "0"))
            data = json.loads(self.rfile.read(ln).decode("utf-8")) if ln > 0 else {}
            job = data.get("job", "")
            if not SAFE_NAME_RE.match(job):
                return self.send_json({"ok": False}, 400)
            out_dir = os.path.join(ROOT, "jobs", job, "outputs")
            if os.path.isdir(out_dir):
                platform_tools.open_folder(out_dir)
            return self.send_json({"ok": True})

        self.send_error(404)


class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    no_open = "--no-open" in sys.argv
    with ReusableTCPServer(("127.0.0.1", PORT), StudioHandler) as httpd:
        url = f"http://127.0.0.1:{PORT}/"
        print(f"Studio läuft im Browser: {url}")
        if not no_open:
            threading.Timer(0.5, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
