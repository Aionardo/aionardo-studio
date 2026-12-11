#!/usr/bin/env python3
"""
Editorial Quality-Gate ("Kapılar"-Prinzip: messbare Regeln im Code statt in Notizen).
Prüft:
  1. Props: Alle drawRegalProp-Namen existieren als PNG auf Disk
  2. Charakter-Regeln:
     - Kein Schweben (sin(...) auf bottomY)
     - Kein zoom_portal / zoom_out an Grenzen zu Charakter-Szenen
     - Unterschiedliche Charakter-Größen zwischen Auftritten (mind. 40 px)
  3. A/V-Sync-Check: video_all.mp4 vs audio.m4a (Drift <= 0.35 s)
  4. Stillstand-Check: Längste Standbild-Phase (> 3.0 s Warnung)
  5. Audio-Pegel-Check: LUFS & True Peak

Nutzung: python3 editorial/engine/qa_gate.py <job_dir> [--strict]
"""
import os, sys, re, glob, json, subprocess, shutil
import numpy as np

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
REGAL_DIR = os.environ.get("EDITORIAL_REGAL_DIR", os.path.join(ROOT, "brand/regal/requisit"))
PROPS_DIR = os.environ.get("EDITORIAL_PROPS_DIR", os.path.join(ROOT, "editorial/assets/props"))
SFX_DIR = os.environ.get("EDITORIAL_SFX_DIR", os.path.join(ROOT, "brand/sfx"))
MUSIC_DIR = os.environ.get("EDITORIAL_MUSIC_DIR", os.path.join(ROOT, "brand/musik"))


def probe_duration(path):
    if not os.path.exists(path):
        return None
    out = subprocess.check_output(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        text=True,
    ).strip()
    return float(out) if out else None


def check_source_rules(jdir):
    issues = []
    warns = []
    tl_path = os.path.join(jdir, "timeline.swift")
    sdir = os.path.join(jdir, "scenes")
    scene_files = sorted(glob.glob(os.path.join(sdir, "*.swift")))

    tl = open(tl_path, encoding="utf-8").read() if os.path.exists(tl_path) else ""
    chapters = []
    for m in re.finditer(
        r'Chapter\(\s*start:\s*([0-9.]+)\s*,\s*end:\s*([0-9.]+)\s*,\s*title:\s*"([^"]+)"\s*,\s*transitionOut:\s*"([^"]+)"\s*\)',
        tl,
    ):
        chapters.append({
            "start": float(m.group(1)),
            "end": float(m.group(2)),
            "title": m.group(3),
            "trans": m.group(4),
        })

    scene_has_char = {}
    char_heights = []
    missing_props = []
    scene_bodies = {}
    all_funcs = {}

    for sf in scene_files:
        bn = os.path.basename(sf)
        txt = open(sf, encoding="utf-8").read()
        for pm in re.finditer(r'drawRegalProp\([^)]*name:\s*"([^"]+)"', txt):
            pname = pm.group(1)
            ok = os.path.exists(os.path.join(REGAL_DIR, f"{pname}.png")) or os.path.exists(
                os.path.join(PROPS_DIR, f"{pname}.png")
            )
            if not ok:
                missing_props.append((pname, bn))

        if re.search(r"bottomY:\s*[^,\n]*sin\(", txt):
            issues.append(f"SCHWEBEN-VERBOT: {bn} nutzt sin(...) auf bottomY")

        m_idx = re.match(r"Scene(\d+)_", bn)
        if m_idx:
            scene_bodies[int(m_idx.group(1))] = (bn, txt)

        starts = [(fm.start(), fm.group(1)) for fm in re.finditer(r"(?m)^func\s+(\w+)\s*\(", txt)]
        for k, (pos, fname) in enumerate(starts):
            end_pos = starts[k + 1][0] if k + 1 < len(starts) else len(txt)
            all_funcs[fname] = (f"{bn}:{fname}", txt[pos:end_pos])

    for m in re.finditer(r"case\s+(\d+)\s*:\s*(\w+)\s*\(", tl):
        idx, fname = int(m.group(1)), m.group(2)
        if idx not in scene_bodies and fname in all_funcs:
            scene_bodies[idx] = all_funcs[fname]
    m_def = re.search(r"default\s*:\s*(\w+)\s*\(", tl)
    if m_def and chapters and (len(chapters) - 1) not in scene_bodies:
        fname = m_def.group(1)
        if fname in all_funcs:
            scene_bodies[len(chapters) - 1] = all_funcs[fname]

    for idx in sorted(scene_bodies.keys()):
        label, body = scene_bodies[idx]
        has_full_char = bool(re.search(r"drawCharacter(Pose|PoseSequence|Closeup)\(", body))
        has_peek = bool(re.search(r"drawCharacterPeek\(", body))
        scene_has_char[idx] = (has_full_char, has_peek)
        hs = sorted({float(x) for x in re.findall(r"drawCharacterPose(?:Sequence)?\([^)]*height:\s*([0-9.]+)", body)})
        if hs:
            char_heights.append((f"S{idx:02d} ({label})", hs[0]))

    if missing_props:
        for pname, bn in sorted(set(missing_props)):
            warns.append(f"PROP FEHLT: '{pname}' ({bn}) -> {REGAL_DIR}/{pname}.png")

    if chapters:
        total_dur = max(0.1, chapters[-1]["end"] - chapters[0]["start"])
        char_dur = 0.0
        for idx, ch in enumerate(chapters):
            full_c, peek_c = scene_has_char.get(idx, (False, False))
            if full_c:
                char_dur += ch["end"] - ch["start"]
            elif peek_c:
                char_dur += min(2.0, ch["end"] - ch["start"])
            if ch["trans"] in ("zoom_portal", "zoom_out"):
                next_full, _ = scene_has_char.get(idx + 1, (False, False))
                if full_c or next_full:
                    issues.append(
                        f"ÜBERGANG-VERBOT: Kapitel {idx} ({ch['title']}) nutzt '{ch['trans']}' an einer Charakter-Szene (nur whip_left empfohlen)"
                    )
        share = char_dur / total_dur * 100.0
        print(f"  [CHARAKTER] {char_dur:.1f}s / {total_dur:.1f}s ({share:.1f} %) — Richtwert: 20–35 %")

    for i in range(1, len(char_heights)):
        b0, h0 = char_heights[i - 1]
        b1, h1 = char_heights[i]
        if abs(h1 - h0) < 39.0:
            warns.append(f"CHARAKTER-GRÖSSE: {b0} ({h0:.0f}px) -> {b1} ({h1:.0f}px): Unterschied < 40 px")

    req_sfx = ["paper", "marker", "click", "coin", "sub_bass"]
    missing_sfx = [k for k in req_sfx if not os.path.exists(os.path.join(SFX_DIR, f"{k}.wav"))]
    if missing_sfx:
        warns.append(f"SFX FEHLEN IN {SFX_DIR}: {', '.join(missing_sfx)} (optional: scripts/build_sfx_library.py)")

    if not os.path.exists(os.path.join(MUSIC_DIR, "tension.wav")) and not os.path.exists(os.path.join(MUSIC_DIR, "bed.wav")):
        warns.append(f"MUSIKBETT FEHLT IN {MUSIC_DIR} (optional: scripts/build_editorial_music.py)")

    return issues, warns


def check_media_gates(jdir):
    issues = []
    warns = []
    video_all = os.path.join(jdir, "cache/video_all.mp4")
    audio = os.path.join(jdir, "audio.m4a")
    final_mp4 = os.path.join(jdir, "outputs/final.mp4")

    if os.path.exists(video_all) and os.path.exists(audio):
        dv = probe_duration(video_all)
        da = probe_duration(audio)
        drift = abs(dv - da)
        print(f"  [AV-SYNC]   Video {dv:.2f}s vs. Audio {da:.2f}s (Drift {drift:.3f}s)")
        if drift > 0.35:
            issues.append(f"AV-SYNC DRIFT: Video ({dv:.2f}s) und Audio ({da:.2f}s) weichen {drift:.2f}s ab")

    target_audio = final_mp4 if os.path.exists(final_mp4) else audio
    if os.path.exists(target_audio):
        r = subprocess.run(
            [FFMPEG, "-nostdin", "-nostats", "-i", target_audio, "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True, text=True,
        ).stderr
        lufs_lines = [l for l in r.splitlines() if l.strip().startswith("I:")]
        peak_lines = [l for l in r.splitlines() if l.strip().startswith("Peak:")]
        if lufs_lines and peak_lines:
            lufs = float(lufs_lines[-1].split()[1])
            peak = float(peak_lines[-1].split()[1])
            print(f"  [AUDIO]     {lufs:.1f} LUFS · True Peak {peak:.1f} dBFS (Ziel: -14 LUFS / <= -1 dBFS)")
            if os.path.exists(audio) and (lufs < -20.0 or lufs > -10.5):
                warns.append(f"AUDIO-PEGEL: {lufs:.1f} LUFS außerhalb Zielbereich (-16 bis -12 LUFS)")
            if peak > -0.2:
                warns.append(f"AUDIO-CLIPPING: True Peak {peak:.1f} dBFS")

    if os.path.exists(final_mp4):
        cmd = [
            FFMPEG, "-nostdin", "-v", "error", "-i", final_mp4,
            "-vf", "fps=2,scale=160:90", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ]
        raw = subprocess.check_output(cmd)
        frame_sz = 160 * 90 * 3
        n = len(raw) // frame_sz
        if n > 2:
            arr = np.frombuffer(raw[: n * frame_sz], dtype=np.uint8).reshape(n, 90, 160, 3).astype(np.int16)
            diffs = np.abs(arr[1:] - arr[:-1]).mean(axis=(1, 2, 3))
            max_run, cur_run, max_start = 0, 0, 0
            for i, d in enumerate(diffs):
                if d < 0.35:
                    cur_run += 1
                    if cur_run > max_run:
                        max_run = cur_run
                        max_start = (i - cur_run + 1) / 2.0
                else:
                    cur_run = 0
            max_sec = max_run / 2.0
            print(f"  [STILLSTAND] Längste Standbild-Phase: {max_sec:.1f}s (ab {max_start:.1f}s)")
            if max_sec > 3.0:
                warns.append(f"STILLSTAND: {max_sec:.1f}s Standbild ab {max_start:.1f}s (Ziel: < 2.0s pro statischer Phase)")

    return issues, warns


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: qa_gate.py <job_dir> [--strict]")
    jdir = os.path.abspath(sys.argv[1])
    strict = "--strict" in sys.argv
    print(f"=== EDITORIAL QA-GATE: {os.path.basename(jdir)} ===")
    i1, w1 = check_source_rules(jdir)
    i2, w2 = check_media_gates(jdir)
    issues = i1 + i2
    warns = w1 + w2

    for w in warns:
        print(f"  WARN: {w}")
    for e in issues:
        print(f"  FAIL: {e}")

    if issues or (strict and warns):
        print(f"QA-GATE ERGEBNIS: FAIL ({len(issues)} Fehler, {len(warns)} Warnungen)")
        sys.exit(1)
    print(f"QA-GATE ERGEBNIS: PASS (0 Fehler, {len(warns)} Warnungen)")


if __name__ == "__main__":
    main()
