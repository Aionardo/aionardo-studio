#!/usr/bin/env python3
"""
Lokale, abhängigkeitsfreie Web-Oberfläche für das Studio (nur 127.0.0.1).
Starten über: ./studio app   oder Doppelklick auf 'Studio starten.command'
"""
import http.server
import json
import mimetypes
import os
import re
import shutil
import socketserver
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("STUDIO_PORT", "4755"))

SAFE_NAME_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")

TASK_LOCK = threading.Lock()
CURRENT_TASK = {
    "running": False,
    "label": "",
    "job": "",
    "status": "idle",  # idle | running | ok | error
    "log": "",
    "started_at": 0.0,
    "finished_at": 0.0,
}


def find_python():
    for cand in [
        os.path.join(ROOT, ".venv/bin/python3"),
        sys.executable,
        shutil.which("python3") or "",
        "/opt/homebrew/bin/python3",
        "/usr/local/bin/python3",
    ]:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return sys.executable


def find_swiftc():
    c = shutil.which("swiftc")
    if c:
        return c
    p = "/Library/Developer/CommandLineTools/usr/bin/swiftc"
    return p if os.path.isfile(p) and os.access(p, os.X_OK) else None


def find_ffmpeg():
    for c in [shutil.which("ffmpeg") or "", "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"]:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


def active_theme_path():
    p = os.path.join(ROOT, "brand/theme.json")
    if os.path.isfile(p):
        return p
    return os.path.join(ROOT, "themes/demo/theme.json")


def load_theme():
    p = active_theme_path()
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data["_themeFile"] = os.path.relpath(p, ROOT)
    data["_isPrivateBrand"] = os.path.isfile(os.path.join(ROOT, "brand/theme.json"))
    return data


def resolve_rel(p):
    if not p:
        return ROOT
    return p if os.path.isabs(p) else os.path.join(ROOT, p)


def get_system_status():
    py = find_python()
    has_pkgs = False
    has_whisper = False
    if py:
        r = subprocess.run([py, "-c", "import numpy, PIL, scipy"], capture_output=True)
        has_pkgs = r.returncode == 0
        rw = subprocess.run([py, "-c", "import mlx_whisper"], capture_output=True)
        has_whisper = rw.returncode == 0
    swiftc = find_swiftc()
    ffmpeg = find_ffmpeg()
    sfx_ok = os.path.isfile(os.path.join(ROOT, "brand/sfx/paper.wav"))
    music_ok = os.path.isfile(os.path.join(ROOT, "brand/musik/tension.wav")) or os.path.isfile(
        os.path.join(ROOT, "brand/musik/bed.wav")
    )
    theme = load_theme()
    poses_dir = resolve_rel(theme.get("character", {}).get("posesDir", "themes/demo/posen"))
    poses = sorted(
        f for f in os.listdir(poses_dir) if f.endswith(".png") and not f.endswith("_raster.png")
    ) if os.path.isdir(poses_dir) else []
    return {
        "ready": bool(swiftc and ffmpeg and has_pkgs),
        "swiftc": bool(swiftc),
        "ffmpeg": bool(ffmpeg),
        "pythonPackages": has_pkgs,
        "whisper": has_whisper,
        "sfxReady": sfx_ok,
        "musicReady": music_ok,
        "theme": theme,
        "posesDirRel": os.path.relpath(poses_dir, ROOT),
        "poses": poses,
    }


def parse_chapters(jdir):
    tl = os.path.join(jdir, "timeline.swift")
    if not os.path.isfile(tl):
        return []
    txt = open(tl, encoding="utf-8").read()
    out = []
    for idx, m in enumerate(
        re.finditer(
            r'Chapter\(\s*start:\s*([0-9.]+)\s*,\s*end:\s*([0-9.]+)\s*,\s*title:\s*"([^"]+)"',
            txt,
        )
    ):
        pad = f"{idx:02d}"
        prev = os.path.join(jdir, f"cache/preview_{pad}.png")
        seg = os.path.join(jdir, f"cache/scene_{pad}.mp4")
        out.append({
            "idx": idx,
            "start": float(m.group(1)),
            "end": float(m.group(2)),
            "title": m.group(3),
            "hasPreview": os.path.isfile(prev),
            "hasVideo": os.path.isfile(seg),
        })
    return out


def job_dir_for(name, is_demo=False):
    if is_demo or name == "demo":
        d = os.path.join(ROOT, "examples/demo")
        if os.path.isdir(d):
            return d
    if not SAFE_NAME_RE.match(name):
        return None
    return os.path.join(ROOT, "jobs", name)


def list_jobs():
    items = []
    demo_dir = os.path.join(ROOT, "examples/demo")
    if os.path.isdir(demo_dir):
        items.append(describe_job("demo", demo_dir, is_demo=True))
    jobs_root = os.path.join(ROOT, "jobs")
    if os.path.isdir(jobs_root):
        for name in sorted(os.listdir(jobs_root)):
            p = os.path.join(jobs_root, name)
            if os.path.isdir(p) and SAFE_NAME_RE.match(name):
                items.append(describe_job(name, p, is_demo=False))
    return items


def describe_job(name, jdir, is_demo=False):
    fmt = "16:9"
    fenv = os.path.join(jdir, "format.env")
    if os.path.isfile(fenv) and "1280" in open(fenv, encoding="utf-8").read():
        if "EDITORIAL_W=720" in open(fenv, encoding="utf-8").read():
            fmt = "9:16"
    raw_dir = os.path.join(jdir, "raw")
    raw_files = sorted(os.listdir(raw_dir)) if os.path.isdir(raw_dir) else []
    has_audio = os.path.isfile(os.path.join(jdir, "audio.m4a"))
    final_mp4 = os.path.join(jdir, "outputs/final.mp4")
    has_final = os.path.isfile(final_mp4)
    chapters = parse_chapters(jdir)
    return {
        "name": name,
        "isDemo": is_demo,
        "format": fmt,
        "rawFiles": raw_files,
        "hasAudio": has_audio,
        "hasFinal": has_final,
        "chapters": chapters,
        "mtime": os.path.getmtime(jdir),
    }


def start_bg_task(label, job, cmd, extra_env=None):
    with TASK_LOCK:
        if CURRENT_TASK["running"]:
            return False, "Es läuft bereits eine Aufgabe. Bitte kurz warten."
        CURRENT_TASK.update({
            "running": True,
            "label": label,
            "job": job,
            "status": "running",
            "log": f"$ {' '.join(cmd)}\n",
            "started_at": time.time(),
            "finished_at": 0.0,
        })

    def worker():
        env = os.environ.copy()
        py = find_python()
        if py:
            env["EDITORIAL_PY"] = py
        if extra_env:
            env.update(extra_env)
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=ROOT,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            for line in proc.stdout:
                with TASK_LOCK:
                    CURRENT_TASK["log"] += line
            rc = proc.wait()
            with TASK_LOCK:
                CURRENT_TASK["running"] = False
                CURRENT_TASK["status"] = "ok" if rc == 0 else "error"
                CURRENT_TASK["finished_at"] = time.time()
        except Exception as e:
            with TASK_LOCK:
                CURRENT_TASK["running"] = False
                CURRENT_TASK["status"] = "error"
                CURRENT_TASK["log"] += f"\nFehler: {e}\n"
                CURRENT_TASK["finished_at"] = time.time()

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

        # Support Range header so <video> & <audio> scrubbing works smoothly in Safari/Chrome
        rng = self.headers.get("Range")
        if rng and rng.startswith("bytes="):
            part = rng.split("=", 1)[1].split(",")[0].strip()
            s_str, e_str = part.split("-", 1)
            start = int(s_str) if s_str else 0
            end = int(e_str) if e_str else size - 1
            end = min(end, size - 1)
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

    def read_json_body(self):
        ln = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(ln) if ln > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if p == "/" or p == "/index.html":
            return self.send_file(os.path.join(APP_DIR, "index.html"))
        if p == "/api/state":
            with TASK_LOCK:
                task = dict(CURRENT_TASK)
            return self.send_json({
                "status": get_system_status(),
                "jobs": list_jobs(),
                "task": task,
            })
        if p == "/api/task":
            with TASK_LOCK:
                return self.send_json(dict(CURRENT_TASK))
        if p == "/media/pose":
            fname = os.path.basename(qs.get("file", [""])[0])
            theme = load_theme()
            poses_dir = resolve_rel(theme.get("character", {}).get("posesDir", "themes/demo/posen"))
            return self.send_file(os.path.join(poses_dir, fname))
        if p == "/media/job":
            job = qs.get("job", [""])[0]
            kind = qs.get("kind", [""])[0]
            jdir = job_dir_for(job)
            if not jdir:
                return self.send_error(400)
            if kind == "audio":
                return self.send_file(os.path.join(jdir, "audio.m4a"))
            if kind == "final":
                return self.send_file(os.path.join(jdir, "outputs/final.mp4"))
            if kind == "preview":
                idx = int(qs.get("idx", ["0"])[0])
                return self.send_file(os.path.join(jdir, f"cache/preview_{idx:02d}.png"))
            if kind == "scene":
                idx = int(qs.get("idx", ["0"])[0])
                play = os.path.join(jdir, f"cache/scene_{idx:02d}_play.mp4")
                raw = os.path.join(jdir, f"cache/scene_{idx:02d}.mp4")
                return self.send_file(play if os.path.isfile(play) else raw)
        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if p == "/api/setup":
            ok, msg = start_bg_task("Einrichtung & Demo-Test", "demo", ["bash", os.path.join(ROOT, "setup.sh")])
            return self.send_json({"ok": ok, "message": msg}, 200 if ok else 409)

        if p == "/api/init-brand":
            th = os.path.join(ROOT, "brand/theme.json")
            fr = os.path.join(ROOT, "brand/frame.md")
            os.makedirs(os.path.join(ROOT, "brand/posen"), exist_ok=True)
            if not os.path.isfile(th) and os.path.isfile(os.path.join(ROOT, "brand/theme.template.json")):
                shutil.copy2(os.path.join(ROOT, "brand/theme.template.json"), th)
            if not os.path.isfile(fr) and os.path.isfile(os.path.join(ROOT, "brand/frame.template.md")):
                shutil.copy2(os.path.join(ROOT, "brand/frame.template.md"), fr)
            return self.send_json({"ok": True})

        if p == "/api/new-job":
            data = self.read_json_body()
            name = (data.get("name") or "").strip()
            fmt = data.get("format", "16:9")
            if not SAFE_NAME_RE.match(name) or name == "demo":
                return self.send_json({"ok": False, "message": "Bitte nur Buchstaben, Zahlen, - oder _ verwenden."}, 400)
            cmd_mode = "new-short" if fmt == "9:16" else "new"
            res = subprocess.run(["bash", os.path.join(ROOT, "editorial/render.sh"), cmd_mode, name], cwd=ROOT, capture_output=True, text=True)
            return self.send_json({"ok": res.returncode == 0, "message": res.stdout + res.stderr}, 200 if res.returncode == 0 else 500)

        if p == "/api/upload-audio":
            job = qs.get("job", [""])[0]
            fname = os.path.basename(qs.get("filename", ["aufnahme.wav"])[0])
            fname = re.sub(r"[^a-zA-Z0-9._-]", "_", fname) or "aufnahme.wav"
            jdir = job_dir_for(job)
            if not jdir or job == "demo":
                return self.send_json({"ok": False, "message": "Ungültiges Projekt"}, 400)
            ln = int(self.headers.get("Content-Length", "0"))
            if ln <= 0 or ln > 600 * 1024 * 1024:
                return self.send_json({"ok": False, "message": "Datei leer oder zu groß"}, 400)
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
            return self.send_json({"ok": True, "path": dst, "filename": fname})

        if p == "/api/clean-audio":
            data = self.read_json_body()
            job = data.get("job", "")
            fname = os.path.basename(data.get("filename", ""))
            jdir = job_dir_for(job)
            if not jdir or job == "demo":
                return self.send_json({"ok": False, "message": "Ungültiges Projekt"}, 400)
            src = os.path.join(jdir, "raw", fname)
            if not os.path.isfile(src):
                return self.send_json({"ok": False, "message": "Audio-Datei nicht gefunden"}, 404)
            py = find_python()
            ok, msg = start_bg_task(f"Audio säubern ({job})", job, [py, os.path.join(ROOT, "scripts/audio_schnitt.py"), src, "--job", job])
            return self.send_json({"ok": ok, "message": msg}, 200 if ok else 409)

        if p == "/api/render-scene":
            data = self.read_json_body()
            job = data.get("job", "")
            idx = int(data.get("idx", 0))
            jdir = job_dir_for(job)
            if not jdir:
                return self.send_json({"ok": False, "message": "Projekt nicht gefunden"}, 404)
            extra = {"EDITORIAL_THEME": os.path.join(ROOT, "themes/demo/theme.json")} if job == "demo" else None
            ok, msg = start_bg_task(
                f"Szene {idx} rendern ({job})",
                job,
                ["bash", os.path.join(ROOT, "editorial/render.sh"), job, "scene", str(idx)],
                extra_env=extra,
            )
            return self.send_json({"ok": ok, "message": msg}, 200 if ok else 409)

        if p == "/api/assemble":
            data = self.read_json_body()
            job = data.get("job", "")
            jdir = job_dir_for(job)
            if not jdir:
                return self.send_json({"ok": False, "message": "Projekt nicht gefunden"}, 404)
            extra = {"EDITORIAL_THEME": os.path.join(ROOT, "themes/demo/theme.json")} if job == "demo" else None
            ok, msg = start_bg_task(
                f"Video bauen ({job})",
                job,
                ["bash", os.path.join(ROOT, "editorial/render.sh"), job, "assemble", "--force"],
                extra_env=extra,
            )
            return self.send_json({"ok": ok, "message": msg}, 200 if ok else 409)

        if p == "/api/open-finder":
            data = self.read_json_body()
            job = data.get("job", "")
            target = data.get("target", "job")
            if target == "brand":
                d = os.path.join(ROOT, "brand")
            else:
                jdir = job_dir_for(job)
                if not jdir:
                    return self.send_json({"ok": False}, 400)
                out_dir = os.path.join(jdir, "outputs")
                d = out_dir if os.path.isdir(out_dir) else jdir
            subprocess.Popen(["open", d])
            return self.send_json({"ok": True})

        self.send_error(404)


class ReusableTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main():
    no_open = "--no-open" in sys.argv
    with ReusableTCPServer(("127.0.0.1", PORT), StudioHandler) as httpd:
        url = f"http://127.0.0.1:{PORT}/"
        print(f"Studio-Oberfläche läuft unter: {url}  (Beenden mit Strg+C)")
        if not no_open:
            threading.Timer(0.6, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStudio-Oberfläche beendet.")


if __name__ == "__main__":
    main()
