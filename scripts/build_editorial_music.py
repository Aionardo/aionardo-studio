#!/usr/bin/env python3
"""
Erzeugt nahtlos loopbare Hintergrund-Musikbetten (48 kHz, 16-bit Mono WAV)
standardmäßig unter brand/musik/ (git-ignoriert):
  - bed.wav     : Ruhiger analoger Grundpuls
  - tension.wav : Dezentes Doku-Spannungsbett
  - resolve.wav : Aufhellender Auflösungs-Groove
Sprachfrequenzen (480–2600 Hz) werden leicht abgesenkt, damit die Stimme vorne bleibt.
"""
import os, sys, wave
import numpy as np

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "brand/musik")
os.makedirs(OUT_DIR, exist_ok=True)


def fft_band_carve(sig):
    n = len(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    X = np.fft.rfft(sig)
    hp = (freqs ** 2) / (freqs ** 2 + 38.0 ** 2 + 1e-9)
    lp = (4600.0 ** 2) / (freqs ** 2 + 4600.0 ** 2 + 1e-9)
    vocal_dip = 1.0 - 0.45 * np.exp(-0.5 * ((freqs - 1250.0) / 720.0) ** 2)
    return np.fft.irfft(X * hp * lp * vocal_dip, n=n)


def save_loop(name, sig):
    sig = fft_band_carve(sig)
    cf = int(0.025 * SR)
    fade = np.linspace(0.0, 1.0, cf)
    sig[:cf] = sig[:cf] * fade + sig[-cf:] * (1.0 - fade)
    sig[-cf:] = sig[-cf:] * (1.0 - fade) + sig[:cf] * fade
    sig = sig / (np.max(np.abs(sig)) + 1e-12) * 0.72
    pcm = np.clip(sig * 32767.0, -32767, 32767).astype(np.int16)
    path = os.path.join(OUT_DIR, f"{name}.wav")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"MUSIC BUILT: {path} ({len(pcm)/SR:.2f}s)")


def rhodes_note(freq, dur, warm=0.35):
    t = np.arange(int(dur * SR)) / SR
    return (np.sin(2 * np.pi * freq * t) + warm * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 2.6)) * np.minimum(1.0, t / 0.018) * np.exp(-t * 1.35)


def bass_note(freq, dur, decay=2.0):
    t = np.arange(int(dur * SR)) / SR
    return (np.sin(2 * np.pi * freq * t) + 0.28 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 3.5)) * np.minimum(1.0, t / 0.016) * np.exp(-t * decay)


def add_at(buf, note, sec, gain=1.0):
    i0 = int(sec * SR)
    n = len(buf)
    for k in range(len(note)):
        buf[(i0 + k) % n] += note[k] * gain


def build_bed():
    dur, beat = 19.2, 0.6
    buf = np.zeros(int(dur * SR), dtype=np.float64)
    chords = [
        (65.41, [130.81, 164.81, 196.00, 246.94]),
        (73.42, [146.83, 174.61, 220.00, 261.63]),
        (55.00, [110.00, 164.81, 196.00, 246.94]),
        (98.00, [146.83, 196.00, 246.94, 293.66]),
    ]
    for bar, (bf, notes) in enumerate(chords):
        bar_t = bar * 8 * beat
        for boff, g in [(0.0, 0.45), (3.0, 0.28), (4.5, 0.36)]:
            add_at(buf, bass_note(bf, 1.5, decay=1.8), bar_t + boff * beat, g)
        for j, nf in enumerate(notes):
            add_at(buf, rhodes_note(nf, 4.5, warm=0.25), bar_t + j * 0.05, 0.13)
    save_loop("bed", buf)


def build_tension():
    dur, beat = 19.2, 0.6
    buf = np.zeros(int(dur * SR), dtype=np.float64)
    chords = [
        (73.42, [146.83, 174.61, 220.00, 261.63, 329.63]),
        (58.27, [116.54, 174.61, 220.00, 293.66]),
        (98.00, [146.83, 174.61, 233.08, 293.66]),
        (55.00, [110.00, 146.83, 196.00, 220.00]),
    ]
    rng = np.random.default_rng(13)
    for bar, (bf, notes) in enumerate(chords):
        bar_t = bar * 8 * beat
        for boff, g in [(0.0, 0.55), (3.0, 0.35), (4.5, 0.42), (6.0, 0.30)]:
            add_at(buf, bass_note(bf, 1.3, decay=2.4), bar_t + boff * beat, g)
        for j, nf in enumerate(notes):
            add_at(buf, rhodes_note(nf, 4.2, warm=0.22), bar_t + j * 0.04, 0.14)
        for step in range(8):
            tt = np.arange(int(0.035 * SR)) / SR
            tick = rng.standard_normal(len(tt)) * np.exp(-tt * 140.0) * (0.040 if step % 2 == 0 else 0.022)
            add_at(buf, tick, bar_t + step * beat, 1.0)
    save_loop("tension", buf)


def build_resolve():
    dur, beat = 19.2, 0.6
    buf = np.zeros(int(dur * SR), dtype=np.float64)
    chords = [
        (87.31, [174.61, 220.00, 261.63, 329.63]),
        (98.00, [196.00, 246.94, 293.66, 329.63]),
        (82.41, [164.81, 196.00, 246.94, 293.66]),
        (110.0, [220.00, 261.63, 329.63, 392.00]),
    ]
    for bar, (bf, notes) in enumerate(chords):
        bar_t = bar * 8 * beat
        for boff, g in [(0.0, 0.48), (2.5, 0.30), (4.0, 0.42), (6.5, 0.28)]:
            add_at(buf, bass_note(bf, 1.4, decay=1.9), bar_t + boff * beat, g)
        for j, nf in enumerate(notes):
            add_at(buf, rhodes_note(nf, 4.4, warm=0.38), bar_t + j * 0.055, 0.16)
    save_loop("resolve", buf)


if __name__ == "__main__":
    build_bed()
    build_tension()
    build_resolve()
