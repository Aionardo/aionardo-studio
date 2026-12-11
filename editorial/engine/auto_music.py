#!/usr/bin/env python3
"""
Subtiles Doku-Spannungsbett (48 kHz WAV) für Editorial Jobs.
Sucht im angegebenen Musik-Ordner (Default: brand/musik/) nach tension.wav oder bed.wav.

Nutzung: python3 editorial/engine/auto_music.py <job_dir> <out_music.wav> <duration_sec> [music_dir]
"""
import os, sys, re, wave
import numpy as np

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_wav_mono(path):
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        n = wf.getnframes()
        raw = wf.readframes(n)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    return arr


def tile_to_len(loop, n_samples):
    reps = int(np.ceil(n_samples / max(1, len(loop))))
    return np.tile(loop, reps)[:n_samples]


def detect_tension_profile(tl_path, total_dur):
    if not os.path.exists(tl_path):
        return [(0.0, total_dur, 0.74)]
    txt = open(tl_path, encoding="utf-8").read()
    segs = []
    for m in re.finditer(
        r'Chapter\(\s*start:\s*([0-9.]+)\s*,\s*end:\s*([0-9.]+)\s*,\s*title:\s*"([^"]+)"',
        txt,
    ):
        st, en, title = float(m.group(1)), float(m.group(2)), m.group(3).lower()
        if any(k in title for k in ["risiko", "fehler", "problem", "haken", "warn", "falle"]):
            gain = 0.90
        elif any(k in title for k in ["fazit", "ergebnis", "lösung", "loesung", "architektur"]):
            gain = 0.66
        else:
            gain = 0.76
        segs.append((st, min(en, total_dur), gain))
    return segs if segs else [(0.0, total_dur, 0.76)]


def main():
    if len(sys.argv) < 4:
        sys.exit("Usage: auto_music.py <job_dir> <out_music.wav> <duration_sec> [music_dir]")
    jdir = os.path.abspath(sys.argv[1])
    out_path = sys.argv[2]
    total_dur = float(sys.argv[3])
    music_dir = sys.argv[4] if len(sys.argv) >= 5 else os.environ.get("EDITORIAL_MUSIC_DIR", os.path.join(ROOT, "brand/musik"))
    n_samples = max(1, int(round(total_dur * SR)))

    src = None
    for cand in ["tension.wav", "bed.wav"]:
        p = os.path.join(music_dir, cand)
        if os.path.exists(p):
            src = p
            break
    if not src:
        sys.exit(f"Missing tension.wav or bed.wav in {music_dir} (run scripts/build_editorial_music.py)")

    base = tile_to_len(load_wav_mono(src), n_samples)
    segs = detect_tension_profile(os.path.join(jdir, "timeline.swift"), total_dur)

    env = np.full(n_samples, 0.76, dtype=np.float64)
    for st, en, gain in segs:
        i0 = max(0, min(n_samples, int(st * SR)))
        i1 = max(i0, min(n_samples, int(en * SR)))
        env[i0:i1] = gain
        if st > 10.0:
            d0 = max(0, i0 - int(0.45 * SR))
            env[d0:i0] *= 0.65

    win = int(2.0 * SR)
    half = win // 2
    padded = np.pad(env, (half, win - half), mode="edge")
    cs = np.empty(len(padded) + 1, dtype=np.float64)
    cs[0] = 0.0
    np.cumsum(padded, out=cs[1:])
    sm = (cs[win : win + n_samples] - cs[:n_samples]) / float(win)

    out = (base * sm).astype(np.float32)
    fi = min(n_samples, int(1.2 * SR))
    fo = min(n_samples, int(1.8 * SR))
    out[:fi] *= np.linspace(0.0, 1.0, fi)
    out[-fo:] *= np.linspace(1.0, 0.0, fo)

    pcm = np.clip(out * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())

    print(f"MUSIC OK: {out_path} ({total_dur:.1f}s · {os.path.basename(src)})")


if __name__ == "__main__":
    main()
