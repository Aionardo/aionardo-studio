#!/usr/bin/env python3
"""
AIonardo Studio — 1-Schritt-Einrichtung für Windows, macOS & Linux.
Prüft Werkzeuge, richtet .venv (numpy, pillow, scipy, imageio-ffmpeg) + lokale SFX/Musik ein
und testet bei Bedarf den Demo-Render. Überschreibt NIE bestehende brand/-Daten!
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
import platform_tools


def ok(msg):
    print(f"  [OK]   {msg}")


def info(msg):
    print(f"  [INFO] {msg}")


def fail(msg):
    print(f"  [FEHLT] {msg}")


def venv_python():
    if platform_tools.is_windows():
        return os.path.join(ROOT, ".venv", "Scripts", "python.exe")
    return os.path.join(ROOT, ".venv", "bin", "python3")


def has_core_packages(py):
    try:
        r = subprocess.run([py, "-c", "import numpy, PIL, scipy"], capture_output=True)
        return r.returncode == 0
    except Exception:
        return False


def main():
    args = sys.argv[1:]
    no_demo = "--no-demo" in args
    only_check = "--check" in args

    print("=== AIonardo Studio Setup ===")
    os_name = "Windows" if platform_tools.is_windows() else ("macOS" if platform_tools.is_macos() else "Linux")
    ok(f"Betriebssystem: {os_name} (Python {sys.version.split()[0]})")

    py = platform_tools.find_python(ROOT)
    if has_core_packages(py):
        ok(f"Python + Pakete ({py})")
    else:
        if only_check:
            fail("Python-Pakete (numpy, pillow, scipy) fehlen -> 'python setup.py' richtet .venv automatisch ein.")
            sys.exit(1)
        vp = venv_python()
        if not os.path.isfile(vp):
            info("Richte lokale Python-Umgebung (.venv) ein...")
            subprocess.run([sys.executable, "-m", "venv", os.path.join(ROOT, ".venv")], check=True)
        info("Installiere benötigte Pakete (numpy, pillow, scipy, imageio-ffmpeg)...")
        subprocess.run([vp, "-m", "pip", "install", "--upgrade", "pip"], stdout=subprocess.DEVNULL)
        subprocess.run([vp, "-m", "pip", "install", "numpy", "pillow", "scipy", "imageio-ffmpeg"], check=True)
        py = vp
        ok(f"Python .venv eingerichtet ({py})")

    ff = platform_tools.find_ffmpeg()
    if not ff and not only_check:
        info("Installiere FFmpeg über imageio-ffmpeg...")
        subprocess.run([py, "-m", "pip", "install", "imageio-ffmpeg"], check=True)
        ff = platform_tools.find_ffmpeg()

    if ff:
        ok(f"FFmpeg ({ff})")
    else:
        fail("FFmpeg fehlt -> 'python setup.py' installiert es über imageio-ffmpeg automatisch.")
        if only_check:
            sys.exit(1)

    swiftc = platform_tools.find_swiftc()
    if swiftc:
        ok(f"Native Swift Render-Engine aktiv ({swiftc})")
    else:
        ok("Plattformübergreifende Python-Render-Engine aktiv (Pillow + FFmpeg)")

    wb = platform_tools.find_whisper_backend(py)
    if wb:
        ok(f"Sprach-Transkription aktiv ({wb})")
    else:
        fb_pkg = "mlx-whisper" if platform_tools.is_macos() else "faster-whisper"
        info(f"Optional ohne lokales Whisper ({fb_pkg}) — Audio-Kapitel laufen trotzdem über den Schnitt-Fallback.")

    if only_check:
        if os.path.isfile(os.path.join(ROOT, "brand", "theme.json")):
            ok("Eigenes Theme aktiv: brand/theme.json")
        else:
            info("Noch kein eigenes brand/theme.json -> Demo-Theme aktiv (themes/demo/theme.json)")
        return

    for d in (
        "brand/posen", "brand/regal/requisit", "brand/logos",
        "brand/sfx", "brand/musik", "regeln", "jobs",
    ):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)

    theme_p = os.path.join(ROOT, "brand", "theme.json")
    tpl_p = os.path.join(ROOT, "brand", "theme.template.json")
    if not os.path.isfile(theme_p) and os.path.isfile(tpl_p):
        d = json.load(open(tpl_p, encoding="utf-8"))
        d.setdefault("character", {})["posesDir"] = "themes/demo/posen"
        d.setdefault("paths", {})["regalDir"] = "themes/demo/props"
        json.dump(d, open(theme_p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        ok("brand/theme.json aus Vorlage erstellt (lokal & per .gitignore geschützt)")
    else:
        ok("Bestehendes brand/theme.json beibehalten")

    frame_p = os.path.join(ROOT, "brand", "frame.md")
    ftpl_p = os.path.join(ROOT, "brand", "frame.template.md")
    if not os.path.isfile(frame_p) and os.path.isfile(ftpl_p):
        open(frame_p, "w", encoding="utf-8").write(open(ftpl_p, encoding="utf-8").read())
        ok("brand/frame.md aus Vorlage erstellt")
    else:
        ok("Bestehendes brand/frame.md beibehalten")

    if not os.path.isfile(os.path.join(ROOT, "brand", "sfx", "paper.wav")):
        info("Erzeuge lokale Haptik-SFX (brand/sfx/)...")
        subprocess.run([py, os.path.join(ROOT, "scripts", "build_sfx_library.py")], cwd=ROOT, check=True)
    ok("SFX-Bibliothek bereit (brand/sfx/)")

    if not os.path.isfile(os.path.join(ROOT, "brand", "musik", "tension.wav")) and not os.path.isfile(os.path.join(ROOT, "brand", "musik", "bed.wav")):
        info("Erzeuge lokale Musikbetten (brand/musik/)...")
        subprocess.run([py, os.path.join(ROOT, "scripts", "build_editorial_music.py")], cwd=ROOT, check=True)
    ok("Musikbetten bereit (brand/musik/)")

    if not no_demo:
        print("\n=== Demo-Testlauf ===")
        env = platform_tools.build_env(ROOT)
        env["EDITORIAL_THEME"] = os.path.join(ROOT, "themes", "demo", "theme.json")
        subprocess.run(
            [py, os.path.join(ROOT, "editorial", "engine", "pipeline.py"), "demo", "assemble", "--force", "--skip-qa"],
            cwd=ROOT,
            env=env,
            check=True,
        )
        out_mp4 = os.path.join(ROOT, "examples", "demo", "outputs", "final.mp4")
        print(f"\nFERTIG! Alles läuft.\n  Demo-Video: {out_mp4}")


if __name__ == "__main__":
    main()
