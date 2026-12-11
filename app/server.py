#!/usr/bin/env python3
"""
Schlichte 1-Seiten-Web-Oberfläche (nur lokal auf 127.0.0.1).
Aufnahme reinziehen -> 1 Knopf 'Fertiges Video erstellen' -> fertig.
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
    "step": "",
    "progress": 0,
    "job": "",
    "status": "idle",  # idle | running | ok | error
    "error": "",
    "log": "",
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


def find_ffprobe():
    for c in [shutil.which("ffprobe") or "", "/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe"]:
        if c and os.path.isfile(c) and os.access(c, os.X_OK):
            return c
    return None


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


def get_system_status():
    py = find_python()
    has_pkgs = subprocess.run([py, "-c", "import numpy, PIL, scipy"], capture_output=True).returncode == 0
    has_whisper = subprocess.run([py, "-c", "import mlx_whisper"], capture_output=True).returncode == 0
    return {
        "ready": bool(find_swiftc() and find_ffmpeg() and has_pkgs),
        "whisper": has_whisper,
        "theme": load_theme(),
    }


def list_finished_jobs():
    items = []
    jobs_root = os.path.join(ROOT, "jobs")
    if os.path.isdir(jobs_root):
        for name in sorted(os.listdir(jobs_root), key=lambda n: os.path.getmtime(os.path.join(jobs_root, n)), reverse=True):
            p = os.path.join(jobs_root, name)
            if not os.path.isdir(p) or not SAFE_NAME_RE.match(name):
                continue
            final_p = os.path.join(p, "outputs/final.mp4")
            if os.path.isfile(final_p):
                items.append({
                    "name": name,
                    "hasAudio": os.path.isfile(os.path.join(p, "audio.m4a")),
                    "hasFinal": True,
                })
    return items[:12]


def swift_str(s):
    return (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", " ")
        .replace("\r", " ")
        .strip()
    )


def probe_duration(path):
    ffprobe = find_ffprobe()
    if not ffprobe or not os.path.isfile(path):
        return 8.0
    out = subprocess.check_output(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        text=True,
    ).strip()
    return max(2.0, float(out)) if out else 8.0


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


def generate_auto_scenes(jdir, job_name, fmt):
    audio_m4a = os.path.join(jdir, "audio.m4a")
    dur = probe_duration(audio_m4a)
    srt_chapters = parse_srt_segments(os.path.join(jdir, "transcript.srt"), dur)

    pretty_name = job_name.replace("-", " ").replace("_", " ").strip().title()
    if not srt_chapters:
        # Split smoothly into ~10s visual chapters
        step = 10.0 if dur > 14.0 else dur
        srt_chapters = []
        t = 0.0
        while t < dur - 0.1:
            end_t = dur if (dur - t) <= step * 1.35 else round(t + step, 2)
            srt_chapters.append((round(t, 2), round(end_t, 2), pretty_name))
            t = end_t

    scenes_dir = os.path.join(jdir, "scenes")
    os.makedirs(scenes_dir, exist_ok=True)
    for old in os.listdir(scenes_dir):
        if old.endswith(".swift"):
            os.remove(os.path.join(scenes_dir, old))

    ch_defs = []
    cases = []
    is_short = fmt == "9:16"
    poses = ["standard", "standard_ohne_objekte"]
    heights = [540, 490] if not is_short else [580, 520]

    for i, (st, en, raw_txt) in enumerate(srt_chapters):
        pad = f"{i:02d}"
        line1, line2 = wrap_two_lines(raw_txt, max_chars=24 if not is_short else 18)
        if not line1:
            line1 = pretty_name
        label = f"KAPITEL {i + 1}/{len(srt_chapters)}" if len(srt_chapters) > 1 else pretty_name
        ch_defs.append(
            f'        Chapter(start: {st:.2f}, end: {en:.2f}, title: "{swift_str(label)}", transitionOut: "whip_left")'
        )
        cases.append(
            f"    case {i}: renderScene{pad}(ctx, t: localT, dur: chDur, globalT: globalT, amp: amp)"
        )
        pose = poses[i % len(poses)]
        ch_h = heights[i % len(heights)]
        cx = 360 if is_short else 1030

        if is_short:
            scene_code = f"""import Foundation
import CoreGraphics

func renderScene{pad}(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {{
    drawPrintBackground(ctx)
    let p = easeOut(clamp01(t / 0.4))
    ctx.saveGState(); ctx.setAlpha(CGFloat(p))
    drawPaperCard(ctx, CGRect(x: 52, y: 760, width: 616, height: 340), radius: 14, fill: paperCream, stroke: inkBlack, lw: 2.2, shadow: 10)
    drawAccentBurst(ctx, x: 110, y: 1044, scale: CGFloat(easeBack(t / 0.45)), globalT: globalT)
    _ = drawText(ctx, "{swift_str(label)}", x: 152, y: 1035, size: 17, fontName: fontMono, color: accentColor)
    let w = drawText(ctx, "{swift_str(line1)}", x: 96, y: 940, size: 42, fontName: fontDisplay, color: inkBlack)
    drawRedUnderline(ctx, x0: 96, x1: 96 + min(w, 520), y: 924, prog: (t - 0.5) / 0.6)
    _ = drawText(ctx, "{swift_str(line2)}", x: 96, y: 842, size: 32, fontName: fontDisplay, color: inkMuted)
    ctx.restoreGState()
    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: 42, height: {ch_h}, globalT: globalT, beatT: t)
}}
"""
        else:
            scene_code = f"""import Foundation
import CoreGraphics

func renderScene{pad}(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {{
    drawPrintBackground(ctx)
    let p = easeOut(clamp01(t / 0.4))
    ctx.saveGState(); ctx.setAlpha(CGFloat(p))
    drawPaperCard(ctx, CGRect(x: 84, y: 184, width: 710, height: 340), radius: 14, fill: paperCream, stroke: inkBlack, lw: 2.2, shadow: 10)
    drawAccentBurst(ctx, x: 152, y: 462, scale: CGFloat(easeBack(t / 0.45)), globalT: globalT)
    _ = drawText(ctx, "{swift_str(label)}", x: 196, y: 453, size: 17, fontName: fontMono, color: accentColor)
    let w = drawText(ctx, "{swift_str(line1)}", x: 128, y: 356, size: 44, fontName: fontDisplay, color: inkBlack)
    drawRedUnderline(ctx, x0: 128, x1: 128 + min(w, 600), y: 338, prog: (t - 0.5) / 0.6)
    _ = drawText(ctx, "{swift_str(line2)}", x: 128, y: 268, size: 32, fontName: fontDisplay, color: inkMuted)
    ctx.restoreGState()
    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: 44, height: {ch_h}, globalT: globalT, beatT: t)
}}
"""
        open(os.path.join(scenes_dir, f"Scene{pad}_Auto.swift"), "w", encoding="utf-8").write(scene_code)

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
    open(os.path.join(jdir, "timeline.swift"), "w", encoding="utf-8").write(tl_code)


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


def start_one_click(job_name, fmt, raw_audio_path):
    with TASK_LOCK:
        if CURRENT_TASK["running"]:
            return False, "Es wird gerade noch ein Video erstellt. Bitte kurz warten."
        CURRENT_TASK.update({
            "running": True,
            "step": "Projekt wird vorbereitet…",
            "progress": 10,
            "job": job_name,
            "status": "running",
            "error": "",
            "log": "",
        })

    def worker():
        env = os.environ.copy()
        py = find_python()
        env["EDITORIAL_PY"] = py
        try:
            jdir = os.path.join(ROOT, "jobs", job_name)
            mode = "new-short" if fmt == "9:16" else "new"
            if not os.path.isdir(jdir):
                rc, _ = run_cmd(["bash", os.path.join(ROOT, "editorial/render.sh"), mode, job_name], env)
                if rc != 0:
                    raise RuntimeError("Projekt konnte nicht angelegt werden.")
            elif fmt == "9:16":
                open(os.path.join(jdir, "format.env"), "w").write("export EDITORIAL_W=720\nexport EDITORIAL_H=1280\n")
            elif os.path.isfile(os.path.join(jdir, "format.env")):
                os.remove(os.path.join(jdir, "format.env"))

            # Step 1: Audio säubern & vorbereiten
            set_task("1/3 · Stimme wird gesäubert & Pausen gekürzt…", 30)
            has_whisper = subprocess.run([py, "-c", "import mlx_whisper"], capture_output=True).returncode == 0
            if has_whisper:
                rc, _ = run_cmd([py, os.path.join(ROOT, "scripts/audio_schnitt.py"), raw_audio_path, "--job", job_name], env)
                if rc != 0:
                    # Fallback to mastering + prep if e.g. audio had zero words
                    rc2, _ = run_cmd(["bash", os.path.join(ROOT, "editorial/render.sh"), job_name, "prep", raw_audio_path, "--master"], env)
                    if rc2 != 0:
                        raise RuntimeError("Audio konnte nicht verarbeitet werden.")
            else:
                rc, _ = run_cmd(["bash", os.path.join(ROOT, "editorial/render.sh"), job_name, "prep", raw_audio_path, "--master"], env)
                if rc != 0:
                    raise RuntimeError("Audio konnte nicht verarbeitet werden.")

            # Step 2: Szenen automatisch an Audio-Länge & Text anpassen
            set_task("2/3 · Szenen & Figuren werden vorbereitet…", 60)
            generate_auto_scenes(jdir, job_name, fmt)

            # Step 3: Komplettes Video rendern & mischen
            set_task("3/3 · Video, Stimme & Musik werden zusammengebaut…", 80)
            rc, _ = run_cmd(["bash", os.path.join(ROOT, "editorial/render.sh"), job_name, "assemble", "--force", "--skip-qa"], env)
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
        rc, _ = run_cmd(["bash", os.path.join(ROOT, "setup.sh"), "--no-demo"], os.environ.copy())
        with TASK_LOCK:
            CURRENT_TASK.update({
                "running": False,
                "step": "Einrichtung abgeschlossen!" if rc == 0 else "Einrichtung fehlgeschlagen",
                "progress": 100 if rc == 0 else 0,
                "status": "ok" if rc == 0 else "error",
                "error": "" if rc == 0 else "Bitte prüfen, ob Xcode Tools & FFmpeg installiert sind.",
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
            return self.send_json({
                "status": get_system_status(),
                "jobs": list_finished_jobs(),
                "task": task,
            })
        if p == "/api/task":
            with TASK_LOCK:
                return self.send_json(dict(CURRENT_TASK))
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
        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        p = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if p == "/api/setup":
            ok, msg = start_setup_task()
            return self.send_json({"ok": ok, "message": msg}, 200 if ok else 409)

        if p == "/api/one-click":
            raw_job = qs.get("job", ["mein-video"])[0].strip()
            job = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw_job).strip("-")[:48] or "mein-video"
            if job == "demo":
                job = "mein-video"
            fmt = qs.get("format", ["16:9"])[0]
            fname = os.path.basename(qs.get("filename", ["aufnahme.wav"])[0])
            fname = re.sub(r"[^a-zA-Z0-9._-]", "_", fname) or "aufnahme.wav"

            ln = int(self.headers.get("Content-Length", "0"))
            if ln <= 0 or ln > 600 * 1024 * 1024:
                return self.send_json({"ok": False, "message": "Bitte zuerst eine gültige Audio-Datei auswählen."}, 400)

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
                subprocess.Popen(["open", out_dir])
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
