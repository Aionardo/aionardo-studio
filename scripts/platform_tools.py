#!/usr/bin/env python3
"""
Plattformübergreifende Werkzeug- & Pfad-Suche (Windows, macOS, Linux).
Findet Python (.venv), FFmpeg (inkl. imageio-ffmpeg Fallback), FFprobe,
Whisper-Backends (mlx_whisper / faster_whisper / openai_whisper) und Dateimanager.
"""
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def is_windows():
    return sys.platform.startswith("win")


def is_macos():
    return sys.platform == "darwin"


def find_python(root=ROOT):
    cands = [
        os.path.join(root, ".venv", "Scripts", "python.exe"),
        os.path.join(root, ".venv", "bin", "python3"),
        os.path.join(root, ".venv", "bin", "python"),
        shutil.which("python3") or "",
        shutil.which("python") or "",
        "/opt/homebrew/bin/python3",
        "/usr/local/bin/python3",
        sys.executable,
    ]
    seen = []
    for c in cands:
        if c and c not in seen and os.path.isfile(c):
            seen.append(c)
    for cand in seen:
        try:
            r = subprocess.run([cand, "-c", "import numpy, PIL, scipy"], capture_output=True)
            if r.returncode == 0:
                return cand
        except Exception:
            pass
    return seen[0] if seen else sys.executable


def find_ffmpeg():
    env_ff = os.environ.get("EDITORIAL_FFMPEG", "").strip()
    cands = [
        env_ff,
        shutil.which("ffmpeg") or "",
        shutil.which("ffmpeg.exe") or "",
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/usr/bin/ffmpeg",
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.isfile(exe):
            return exe
    except Exception:
        pass
    return None


def find_ffprobe():
    env_fp = os.environ.get("EDITORIAL_FFPROBE", "").strip()
    cands = [
        env_fp,
        shutil.which("ffprobe") or "",
        shutil.which("ffprobe.exe") or "",
        "/opt/homebrew/bin/ffprobe",
        "/usr/local/bin/ffprobe",
        "/usr/bin/ffprobe",
        r"C:\ffmpeg\bin\ffprobe.exe",
    ]
    ff = find_ffmpeg()
    if ff:
        sibling = os.path.join(os.path.dirname(ff), "ffprobe.exe" if is_windows() else "ffprobe")
        cands.insert(2, sibling)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def probe_duration(path, ffprobe=None, ffmpeg=None):
    """Ermittelt Audio-/Video-Dauer über FFprobe oder fallbackweise FFmpeg-Info."""
    if not path or not os.path.isfile(path):
        return 0.0
    fp = ffprobe or find_ffprobe()
    if fp:
        try:
            out = subprocess.check_output(
                [fp, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip()
            if out and out != "N/A":
                return max(0.0, float(out))
        except Exception:
            pass
    ff = ffmpeg or find_ffmpeg()
    if ff:
        try:
            res = subprocess.run([ff, "-nostdin", "-i", path], capture_output=True, text=True)
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr or "")
            if m:
                h, mn, sec = int(m.group(1)), int(m.group(2)), float(m.group(3))
                return max(0.0, h * 3600.0 + mn * 60.0 + sec)
        except Exception:
            pass
    return 0.0


def find_swiftc():
    if not is_macos():
        return None
    c = shutil.which("swiftc")
    if c and os.path.isfile(c):
        return c
    p = "/Library/Developer/CommandLineTools/usr/bin/swiftc"
    return p if os.path.isfile(p) and os.access(p, os.X_OK) else None


def find_whisper_backend(py=None):
    py = py or sys.executable
    code = (
        "import importlib.util\n"
        "for mod in ('mlx_whisper', 'faster_whisper', 'whisper'):\n"
        "    if importlib.util.find_spec(mod):\n"
        "        print(mod); break\n"
    )
    try:
        res = subprocess.run([py, "-c", code], capture_output=True, text=True, timeout=10)
        val = (res.stdout or "").strip()
        return val or None
    except Exception:
        return None


def build_env(root=ROOT):
    env = os.environ.copy()
    cur = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    if is_windows():
        extra = [os.path.join(root, ".venv", "Scripts"), r"C:\ffmpeg\bin"]
    else:
        extra = [os.path.join(root, ".venv", "bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
    ff = find_ffmpeg()
    if ff:
        extra.insert(0, os.path.dirname(ff))
    for p in reversed(extra):
        if p and os.path.isdir(p) and p not in cur:
            cur.insert(0, p)
    env["PATH"] = os.pathsep.join(cur)
    env["EDITORIAL_PY"] = find_python(root)
    if ff:
        env["EDITORIAL_FFMPEG"] = ff
    fp = find_ffprobe()
    if fp:
        env["EDITORIAL_FFPROBE"] = fp
    env["EDITORIAL_PROJECT_ROOT"] = root
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def open_folder(path):
    target = os.path.normpath(path)
    if is_windows():
        os.startfile(target)
    elif is_macos():
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])
