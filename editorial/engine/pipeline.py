#!/usr/bin/env python3
"""
Plattformübergreifende Editorial Pipeline (Windows, macOS, Linux).
Ersetzt bash-spezifische Aufrufe von editorial/render.sh vollständig in Python:
  python editorial/engine/pipeline.py new <job>
  python editorial/engine/pipeline.py new-short <job>
  python editorial/engine/pipeline.py <job> prep <audio> [--master] [--transcribe [de]]
  python editorial/engine/pipeline.py <job> frame <sec> [out.png]
  python editorial/engine/pipeline.py <job> scene <idx>
  python editorial/engine/pipeline.py <job> info
  python editorial/engine/pipeline.py <job> assemble [--force] [--skip-qa] [--no-outro] [--no-music]
  python editorial/engine/pipeline.py <job> qa [--strict]
"""
import glob
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys

ENGINE_DIR = os.path.dirname(os.path.abspath(__file__))
EDITORIAL_DIR = os.path.dirname(ENGINE_DIR)
PROJECT_ROOT = os.path.dirname(EDITORIAL_DIR)
if os.path.join(PROJECT_ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(PROJECT_ROOT, "scripts"))
import platform_tools


def read_theme_path(theme_path, section, key, fallback):
    val = fallback
    try:
        if theme_path and os.path.isfile(theme_path):
            data = json.load(open(theme_path, encoding="utf-8"))
            val = (data.get(section) or {}).get(key) or fallback
    except Exception:
        val = fallback
    if not os.path.isabs(val):
        val = os.path.join(PROJECT_ROOT, val)
    return os.path.normpath(val)


def resolve_job_dir(job):
    for cand in (
        os.path.join(PROJECT_ROOT, "jobs", job),
        os.path.join(EDITORIAL_DIR, "jobs", job),
        os.path.join(PROJECT_ROOT, "examples", job),
    ):
        if os.path.isdir(cand):
            return cand
    return os.path.join(PROJECT_ROOT, "jobs", job)


def load_job_env(jdir):
    env = platform_tools.build_env(PROJECT_ROOT)
    theme = env.get("EDITORIAL_THEME", "").strip()
    if not theme:
        priv = os.path.join(PROJECT_ROOT, "brand", "theme.json")
        theme = priv if os.path.isfile(priv) else os.path.join(PROJECT_ROOT, "themes", "demo", "theme.json")
        env["EDITORIAL_THEME"] = theme

    env.setdefault("EDITORIAL_POSES_DIR", read_theme_path(theme, "character", "posesDir", "themes/demo/posen"))
    env.setdefault("EDITORIAL_REGAL_DIR", read_theme_path(theme, "paths", "regalDir", "themes/demo/props"))
    env.setdefault("EDITORIAL_PROPS_DIR", read_theme_path(theme, "paths", "propsDir", "editorial/assets/props"))
    env.setdefault("EDITORIAL_LOGOS_DIR", read_theme_path(theme, "paths", "logosDir", "themes/demo/logos"))
    env.setdefault("EDITORIAL_SFX_DIR", read_theme_path(theme, "paths", "sfxDir", "brand/sfx"))
    env.setdefault("EDITORIAL_MUSIC_DIR", read_theme_path(theme, "paths", "musicDir", "brand/musik"))
    env.setdefault("EDITORIAL_OUTRO_FILE", read_theme_path(theme, "paths", "outroFile", "brand/outro/end.mp4"))
    env["EDITORIAL_JOB_DIR"] = jdir

    fmt_env = os.path.join(jdir, "format.env")
    if os.path.isfile(fmt_env):
        txt = open(fmt_env, encoding="utf-8").read()
        for m in re.finditer(r"(\w+)\s*=\s*([0-9]+)", txt):
            env[m.group(1)] = m.group(2)
    env.setdefault("EDITORIAL_W", "1280")
    env.setdefault("EDITORIAL_H", "720")
    return env


def scaffold_job(mode, job_name):
    jdir = os.path.join(PROJECT_ROOT, "jobs", job_name)
    sdir = os.path.join(jdir, "scenes")
    os.makedirs(sdir, exist_ok=True)
    os.makedirs(os.path.join(jdir, "cache"), exist_ok=True)
    os.makedirs(os.path.join(jdir, "outputs"), exist_ok=True)
    is_short = (mode == "new-short")
    fmt_env = os.path.join(jdir, "format.env")
    if is_short:
        open(fmt_env, "w", encoding="utf-8").write("export EDITORIAL_W=720\nexport EDITORIAL_H=1280\n")
    elif os.path.isfile(fmt_env):
        os.remove(fmt_env)

    tl_path = os.path.join(jdir, "timeline.swift")
    if not os.path.isfile(tl_path):
        open(tl_path, "w", encoding="utf-8").write(
            'import Foundation\nimport CoreGraphics\n\n'
            'func jobChapters() -> [Chapter] {\n'
            '    return [\n'
            '        Chapter(start: 0.0, end: 8.0, title: "Intro", transitionOut: "whip_left")\n'
            '    ]\n}\n'
            'func jobWhooshEvents() -> [StampEvent] { [] }\n'
            'func jobStampEvents() -> [StampEvent] { [] }\n'
            'func renderJobChapter(_ ctx: CGContext, idx: Int, localT: Double, chDur: Double, globalT: Double, amp: Double) {\n'
            '    switch idx {\n'
            '    default: renderScene00_Intro(ctx, t: localT, dur: chDur, globalT: globalT, amp: amp)\n'
            '    }\n}\n'
        )
    sc0 = os.path.join(sdir, "Scene00_Intro.swift")
    if not os.path.isfile(sc0) and not glob.glob(os.path.join(sdir, "*.swift")):
        if is_short:
            open(sc0, "w", encoding="utf-8").write(
                'import Foundation\nimport CoreGraphics\n\n'
                'func renderScene00_Intro(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {\n'
                '    ctx.draw(bgHalo, in: CGRect(x: 0, y: 0, width: W, height: H))\n'
                '    drawPaperCard(ctx, CGRect(x: 56, y: 860, width: 608, height: 240), radius: 12)\n'
                '    let w = drawText(ctx, "Kurzer Hook", x: 112, y: 966, size: 54, fontName: fontDisplay, color: inkBlack)\n'
                '    drawRedUnderline(ctx, x0: 112, x1: 112 + w, y: 948, prog: (t - 0.4) / 0.5)\n'
                '    drawCharacterPose(ctx, pose: "standard", cx: 360, bottomY: 60, height: 620, globalT: globalT, beatT: t)\n'
                '}\n'
            )
        else:
            open(sc0, "w", encoding="utf-8").write(
                'import Foundation\nimport CoreGraphics\n\n'
                'func renderScene00_Intro(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {\n'
                '    ctx.draw(bgHalo, in: CGRect(x: 0, y: 0, width: W, height: H))\n'
                '    drawPaperCard(ctx, CGRect(x: 92, y: 196, width: 780, height: 328), radius: 8)\n'
                '    drawAccentBurst(ctx, x: 180, y: 360, scale: CGFloat(easeBack(t / 0.5)), globalT: globalT)\n'
                '    let w = drawText(ctx, "Neues Thema", x: 234, y: 344, size: 58, fontName: fontDisplay, color: inkBlack)\n'
                '    drawRedUnderline(ctx, x0: 234, x1: 234 + w, y: 326, prog: (t - 0.6) / 0.6)\n'
                '    drawCharacterPose(ctx, pose: "standard", cx: 1050, bottomY: 44, height: 540, globalT: globalT, beatT: t)\n'
                '}\n'
            )
    print(f"OK: New modular job ({mode}) scaffolded at {jdir}")


def should_use_swift(jdir, env):
    if env.get("EDITORIAL_ENGINE", "").strip().lower() == "python":
        return False
    swiftc = platform_tools.find_swiftc()
    if not swiftc:
        return False
    scenes = glob.glob(os.path.join(jdir, "scenes", "*.swift"))
    tl = os.path.join(jdir, "timeline.swift")
    return bool(scenes and os.path.isfile(tl))


def get_renderer_cmd(jdir, env):
    py = env.get("EDITORIAL_PY") or platform_tools.find_python(PROJECT_ROOT)
    if should_use_swift(jdir, env):
        cache_dir = os.path.join(jdir, "cache")
        os.makedirs(cache_dir, exist_ok=True)
        bin_path = os.path.join(cache_dir, "EditorialBin")
        core = os.path.join(ENGINE_DIR, "Core.swift")
        main_sw = os.path.join(ENGINE_DIR, "main.swift")
        tl = os.path.join(jdir, "timeline.swift")
        scenes = sorted(glob.glob(os.path.join(jdir, "scenes", "*.swift")))
        srcs = [core, main_sw, tl, *scenes]
        need_build = not (os.path.isfile(bin_path) and os.access(bin_path, os.X_OK))
        if not need_build:
            bin_mt = os.path.getmtime(bin_path)
            if any(os.path.getmtime(f) > bin_mt for f in srcs):
                need_build = True
        if os.path.isfile(bin_path):
            bin_mt = os.path.getmtime(bin_path)
            if any(os.path.getmtime(f) > bin_mt for f in (core, main_sw, tl)):
                for p in glob.glob(os.path.join(cache_dir, "scene_*.mp4")):
                    os.remove(p)
        if need_build:
            modcache = os.path.join(cache_dir, "swift_modcache")
            os.makedirs(modcache, exist_ok=True)
            swiftc = platform_tools.find_swiftc()
            subprocess.run(
                [swiftc, "-O", "-module-cache-path", modcache, core, main_sw, tl, *scenes, "-o", bin_path],
                env=env,
                check=True,
            )
        return [bin_path]
    return [py, os.path.join(ENGINE_DIR, "py_renderer.py")]


def ff_concat_line(path):
    clean = os.path.abspath(path).replace("\\", "/").replace("'", r"'\''")
    return f"file '{clean}'\n"


def cmd_prep(jdir, env, args):
    if not args:
        sys.exit("Usage: pipeline.py <job> prep <audio_file> [--master] [--transcribe [de|en|tr]]")
    audio_src = args[0]
    rest = args[1:]
    do_master = False
    do_transcribe = False
    trans_lang = "de"
    i = 0
    while i < len(rest):
        if rest[i] == "--master":
            do_master = True
            i += 1
        elif rest[i] == "--transcribe":
            do_transcribe = True
            if i + 1 < len(rest) and not rest[i + 1].startswith("--"):
                trans_lang = rest[i + 1]
                i += 2
            else:
                i += 1
        else:
            i += 1

    py = env["EDITORIAL_PY"]
    ffmpeg = env.get("EDITORIAL_FFMPEG") or "ffmpeg"
    cache = os.path.join(jdir, "cache")
    os.makedirs(cache, exist_ok=True)
    work_audio = audio_src

    if do_master:
        mastered = os.path.join(cache, "audio_mastered.wav")
        subprocess.run([py, os.path.join(PROJECT_ROOT, "scripts", "ton.py"), audio_src, mastered], env=env, check=True)
        work_audio = mastered

    audio_m4a = os.path.join(jdir, "audio.m4a")
    subprocess.run([ffmpeg, "-nostdin", "-y", "-i", work_audio, "-c:a", "aac", "-b:a", "192k", audio_m4a],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    raw_pcm = os.path.join(cache, "raw_4800.pcm")
    subprocess.run([ffmpeg, "-nostdin", "-y", "-i", work_audio, "-ac", "1", "-ar", "4800", "-f", "s16le", raw_pcm],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    pcm = open(raw_pcm, "rb").read()
    n = len(pcm) // 2
    samples = struct.unpack(f"<{n}h", pcm[: n * 2])
    step = 200
    out = bytearray()
    for off in range(0, n, step):
        chunk = samples[off : off + step]
        if not chunk:
            break
        rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
        out.append(min(255, int(rms / 6500.0 * 255.0)))
    amp_bin = os.path.join(cache, "amp_24fps.bin")
    open(amp_bin, "wb").write(out)
    if os.path.isfile(raw_pcm):
        os.remove(raw_pcm)
    print(f"PREP OK: {len(out)} frames ({len(out) / 24.0:.2f}s) -> {amp_bin}")

    if do_transcribe:
        subprocess.run(
            [py, os.path.join(PROJECT_ROOT, "scripts", "transcribe.py"), work_audio, os.path.join(jdir, "transcript"), "--lang", trans_lang],
            env=env,
            check=True,
        )


def cmd_assemble(jdir, env, args):
    force = "--force" in args
    skip_qa = "--skip-qa" in args
    no_outro = "--no-outro" in args
    no_music = "--no-music" in args

    py = env["EDITORIAL_PY"]
    ffmpeg = env.get("EDITORIAL_FFMPEG") or "ffmpeg"
    ffprobe = env.get("EDITORIAL_FFPROBE")
    cache = os.path.join(jdir, "cache")
    out_dir = os.path.join(jdir, "outputs")
    os.makedirs(cache, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)

    rcmd = get_renderer_cmd(jdir, env)
    info_out = subprocess.check_output(rcmd + ["--info"], env=env, text=True)
    m_cnt = re.search(r"COUNT=(\d+)", info_out)
    count = int(m_cnt.group(1)) if m_cnt else 1

    concat_txt = os.path.join(cache, "concat.txt")
    with open(concat_txt, "w", encoding="utf-8") as cf:
        for i in range(count):
            seg = os.path.join(cache, f"scene_{i:02d}.mp4")
            prv = os.path.join(cache, f"preview_{i:02d}.png")
            if force or not os.path.isfile(seg):
                subprocess.run(rcmd + ["--scene", str(i), seg, prv], env=env, check=True)
            cf.write(ff_concat_line(seg))

    video_all = os.path.join(cache, "video_all.mp4")
    subprocess.run([ffmpeg, "-nostdin", "-y", "-f", "concat", "-safe", "0", "-i", concat_txt, "-c", "copy", video_all],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    if os.path.isfile(os.path.join(jdir, "timeline.swift")):
        subprocess.run([py, os.path.join(ENGINE_DIR, "auto_sfx.py"), jdir], env=env, check=True)
    sfx_wav = os.path.join(cache, "sfx.wav")
    subprocess.run(rcmd + ["--sfx", sfx_wav], env=env, stdout=subprocess.DEVNULL, check=True)

    main_mp4 = os.path.join(cache, "main_with_audio.mp4")
    music_dir = env["EDITORIAL_MUSIC_DIR"]
    has_music = (not no_music) and (
        os.path.isfile(os.path.join(music_dir, "tension.wav"))
        or os.path.isfile(os.path.join(music_dir, "bed.wav"))
    )

    audio_m4a = os.path.join(jdir, "audio.m4a")
    if os.path.isfile(audio_m4a):
        aud_dur = platform_tools.probe_duration(audio_m4a, ffprobe, ffmpeg) or 10.0
        if has_music:
            music_wav = os.path.join(cache, "music_bed.wav")
            subprocess.run([py, os.path.join(ENGINE_DIR, "auto_music.py"), jdir, music_wav, f"{aud_dur:.3f}", music_dir], env=env, check=True)
            subprocess.run([
                ffmpeg, "-nostdin", "-y", "-i", video_all, "-i", audio_m4a, "-i", sfx_wav, "-i", music_wav,
                "-filter_complex", "[1:a]asplit=2[v_main][v_sc];[3:a]volume=0.14[m_base];[m_base][v_sc]sidechaincompress=threshold=0.025:ratio=5:attack=35:release=320:makeup=1[m_duck];[2:a]volume=0.34[sa];[v_main][sa][m_duck]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.82:level=false[aout]",
                "-map", "0:v:0", "-map", "[aout]", "-c:v", "copy", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", main_mp4,
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        else:
            subprocess.run([
                ffmpeg, "-nostdin", "-y", "-i", video_all, "-i", audio_m4a, "-i", sfx_wav,
                "-filter_complex", "[1:a]volume=1.0[va];[2:a]volume=0.34[sa];[va][sa]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.82:level=false[aout]",
                "-map", "0:v:0", "-map", "[aout]", "-c:v", "copy", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", main_mp4,
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    else:
        subprocess.run([
            ffmpeg, "-nostdin", "-y", "-i", video_all, "-i", sfx_wav,
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "-movflags", "+faststart", main_mp4,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)

    cw = int(env.get("EDITORIAL_W", "1280"))
    ch = int(env.get("EDITORIAL_H", "720"))
    outro_src = env["EDITORIAL_OUTRO_FILE"]
    final_mp4 = os.path.join(out_dir, "final.mp4")

    if (not no_outro) and os.path.isfile(outro_src) and cw >= ch:
        outro_norm = os.path.join(cache, f"outro_{cw}x{ch}_24fps.mp4")
        if (not os.path.isfile(outro_norm)) or (os.path.getmtime(outro_src) > os.path.getmtime(outro_norm)):
            subprocess.run([
                ffmpeg, "-nostdin", "-y", "-i", outro_src,
                "-vf", f"scale={cw}:{ch}:flags=lanczos,fps=24",
                "-c:v", "libx264", "-profile:v", "high", "-level:v", "3.1", "-pix_fmt", "yuv420p", "-crf", "17", "-video_track_timescale", "12288",
                "-af", "afade=t=in:st=0:d=0.25,loudnorm=I=-14.5:TP=-1.0:LRA=11",
                "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                outro_norm,
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        outro_concat = os.path.join(cache, "concat_outro.txt")
        open(outro_concat, "w", encoding="utf-8").write(ff_concat_line(main_mp4) + ff_concat_line(outro_norm))
        subprocess.run([ffmpeg, "-nostdin", "-y", "-f", "concat", "-safe", "0", "-i", outro_concat, "-c", "copy", "-movflags", "+faststart", final_mp4],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    else:
        shutil.copy2(main_mp4, final_mp4)

    print(f"ASSEMBLE OK -> {final_mp4}")
    if not skip_qa:
        subprocess.run([py, os.path.join(ENGINE_DIR, "qa_gate.py"), jdir], env=env, check=True)


def main():
    if len(sys.argv) < 3:
        sys.exit("Usage: pipeline.py <new|new-short|job> <cmd|job_name> ...")
    a1, a2 = sys.argv[1], sys.argv[2]
    if a1 in ("new", "new-short"):
        scaffold_job(a1, a2)
        return

    job, cmd = a1, a2
    rest = sys.argv[3:]
    jdir = resolve_job_dir(job)
    os.makedirs(os.path.join(jdir, "cache"), exist_ok=True)
    os.makedirs(os.path.join(jdir, "outputs"), exist_ok=True)
    env = load_job_env(jdir)

    if cmd == "prep":
        cmd_prep(jdir, env, rest)
    elif cmd == "qa":
        subprocess.run([env["EDITORIAL_PY"], os.path.join(ENGINE_DIR, "qa_gate.py"), jdir, *rest], env=env, check=True)
    elif cmd == "info":
        rcmd = get_renderer_cmd(jdir, env)
        out = subprocess.check_output(rcmd + ["--info"], env=env, text=True)
        for line in out.splitlines():
            if line.startswith("COUNT="):
                print(line)
                continue
            parts = line.split("|")
            if len(parts) >= 6:
                sid, st, en, _, _, title = parts[:6]
                cached = "CACHED" if os.path.isfile(os.path.join(jdir, "cache", f"scene_{sid}.mp4")) else "MISS"
                print(f"Scene {sid} | {float(st):6.1f}s–{float(en):6.1f}s | {cached:<6s} | {title}")
    elif cmd == "frame":
        sec = rest[0]
        out_png = rest[1] if len(rest) >= 2 else os.path.join(jdir, "cache", f"frame_{sec}.png")
        rcmd = get_renderer_cmd(jdir, env)
        subprocess.run(rcmd + ["--frame", sec, out_png], env=env, check=True)
    elif cmd == "scene":
        idx = int(rest[0])
        pad = f"{idx:02d}"
        rcmd = get_renderer_cmd(jdir, env)
        seg = os.path.join(jdir, "cache", f"scene_{pad}.mp4")
        prv = os.path.join(jdir, "cache", f"preview_{pad}.png")
        subprocess.run(rcmd + ["--scene", str(idx), seg, prv], env=env, check=True)
    elif cmd == "assemble":
        cmd_assemble(jdir, env, rest)
    else:
        sys.exit(f"Unknown pipeline command: {cmd}")


if __name__ == "__main__":
    main()
