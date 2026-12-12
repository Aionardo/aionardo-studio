#!/usr/bin/env python3
"""
AIonardo Studio — Plattformübergreifender Schnellstarter (Windows, macOS, Linux).
Nutzung:
  python studio.py app          Browser-Oberfläche starten
  python studio.py setup        Alles einmalig einrichten & testen
  python studio.py doctor       System-Check
  python studio.py demo         Demo-Video rendern
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
import platform_tools


def main():
    py = platform_tools.find_python(ROOT)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "app"
    rest = sys.argv[2:]
    pipe = os.path.join(ROOT, "editorial", "engine", "pipeline.py")

    if cmd in ("app", "ui"):
        server = os.path.join(ROOT, "app", "server.py")
        os.execv(py, [py, server, *rest]) if not platform_tools.is_windows() else sys.exit(
            subprocess.run([py, server, *rest], cwd=ROOT).returncode
        )
    elif cmd == "setup":
        sys.exit(subprocess.run([sys.executable, os.path.join(ROOT, "setup.py"), *rest], cwd=ROOT).returncode)
    elif cmd in ("doctor", "check"):
        sys.exit(subprocess.run([sys.executable, os.path.join(ROOT, "setup.py"), "--check"], cwd=ROOT).returncode)
    elif cmd == "demo":
        env = platform_tools.build_env(ROOT)
        env["EDITORIAL_THEME"] = os.path.join(ROOT, "themes", "demo", "theme.json")
        rc = subprocess.run([py, pipe, "demo", "assemble", "--force", "--skip-qa"], cwd=ROOT, env=env).returncode
        if rc == 0 and "--open" in rest:
            platform_tools.open_folder(os.path.join(ROOT, "examples", "demo", "outputs"))
        sys.exit(rc)
    elif cmd in ("neu", "new"):
        name = rest[0]
        mode = "new-short" if "--short" in rest else "new"
        sys.exit(subprocess.run([py, pipe, mode, name], cwd=ROOT).returncode)
    elif cmd == "audio":
        sys.exit(subprocess.run([py, os.path.join(ROOT, "scripts", "audio_schnitt.py"), rest[0], "--job", rest[1]], cwd=ROOT).returncode)
    elif cmd in ("vorschau", "preview", "scene"):
        idx = rest[1] if len(rest) > 1 else "0"
        sys.exit(subprocess.run([py, pipe, rest[0], "scene", idx], cwd=ROOT).returncode)
    elif cmd in ("bauen", "build", "assemble"):
        sys.exit(subprocess.run([py, pipe, rest[0], "assemble", *rest[1:]], cwd=ROOT).returncode)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
