#!/usr/bin/env python3
"""
Erzeugt eine lokale haptische SFX-Bibliothek (48 kHz, 16-bit Mono WAV)
standardmäßig unter brand/sfx/ (git-ignoriert):
  paper.wav, marker.wav, click.wav, coin.wav, sub_bass.wav, stamp.wav, whoosh.wav
"""
import os, sys, wave
import numpy as np

SR = 48000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "brand/sfx")
os.makedirs(OUT_DIR, exist_ok=True)


def save_wav(name, samples):
    arr = np.asarray(samples, dtype=np.float64)
    peak = np.max(np.abs(arr)) + 1e-12
    arr = arr / peak * 0.84
    pcm = np.clip(arr * 32767.0, -32767, 32767).astype(np.int16)
    path = os.path.join(OUT_DIR, f"{name}.wav")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"SFX BUILT: {path} ({len(pcm)/SR:.3f}s)")


def biquad_bandpass(x, f0, q):
    n = len(x)
    freqs = np.fft.rfftfreq(n, 1.0 / SR)
    X = np.fft.rfft(x)
    bw = f0 / max(0.25, q)
    H = 1.0 / np.sqrt(1.0 + ((freqs - f0) / (bw * 0.5 + 1e-9)) ** 4)
    H[0] = 0.0
    return np.fft.irfft(X * H, n=n)


def highpass(x, fc):
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    return np.fft.irfft(np.fft.rfft(x) * ((freqs ** 2) / (freqs ** 2 + fc ** 2 + 1e-9)), n=len(x))


def lowpass(x, fc):
    freqs = np.fft.rfftfreq(len(x), 1.0 / SR)
    return np.fft.irfft(np.fft.rfft(x) * ((fc ** 2) / (freqs ** 2 + fc ** 2 + 1e-9)), n=len(x))


def make_paper():
    rng = np.random.default_rng(42)
    dur = 0.24
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    body = biquad_bandpass(rng.standard_normal(n), 2100, 1.2) * np.exp(-((t - 0.065) / 0.055) ** 2)
    crisp = biquad_bandpass(rng.standard_normal(n), 4600, 1.6) * np.exp(-((t - 0.045) / 0.030) ** 2)
    crinkle = 0.55 + 0.45 * np.sin(2 * np.pi * 42 * t + 0.6) * np.sin(2 * np.pi * 17 * t)
    thump = np.sin(2 * np.pi * 190 * t) * np.exp(-t * 48.0) * 0.28
    sig = highpass((body * 0.85 + crisp * 0.65) * crinkle + thump, 220)
    save_wav("paper", sig * np.minimum(1.0, t / 0.008) * np.minimum(1.0, (dur - t) / 0.035))


def make_marker():
    rng = np.random.default_rng(108)
    dur = 0.42
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    u = t / dur
    noise = rng.standard_normal(n)
    speed_env = np.sin(np.pi * u) ** 0.75 * (1.0 - 0.18 * u)
    grain = 0.72 + 0.28 * np.sin(2 * np.pi * 58 * t) * np.cos(2 * np.pi * 23 * t)
    fibers = biquad_bandpass(noise, 1850, 1.8) * 0.75 + biquad_bandpass(rng.standard_normal(n), 3300, 2.4) * 0.50
    phase = 2 * np.pi * np.cumsum(940.0 - 180.0 * u) / SR
    squeak = np.sin(phase) * (0.14 + 0.08 * np.sin(2 * np.pi * 19 * t)) * biquad_bandpass(noise, 1100, 3.0)
    sig = highpass(lowpass((fibers * grain + squeak * 2.2) * speed_env, 6200), 420)
    save_wav("marker", sig * np.minimum(1.0, t / 0.012) * np.minimum(1.0, (dur - t) / 0.040))


def make_click():
    rng = np.random.default_rng(7)
    dur = 0.08
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    imp = biquad_bandpass(rng.standard_normal(n), 3600, 1.4) * np.exp(-t * 420.0)
    body = (np.sin(2 * np.pi * 1450 * t) * 0.65 + np.sin(2 * np.pi * 620 * t) * 0.45) * np.exp(-t * 165.0)
    t2 = np.maximum(0.0, t - 0.016)
    rel = np.sin(2 * np.pi * 2150 * t2) * np.exp(-t2 * 240.0) * (t >= 0.016) * 0.35
    save_wav("click", (imp * 1.1 + body * 0.8 + rel) * np.minimum(1.0, (dur - t) / 0.015))


def make_coin():
    rng = np.random.default_rng(2026)
    dur = 0.48
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)

    def strike(ts, gain, pm):
        dt = np.maximum(0.0, t - ts)
        s = sum(amp * np.sin(2 * np.pi * freq * pm * dt) * np.exp(-dt * dec)
                for freq, amp, dec in [(1976, 1.0, 9.5), (2960, 0.55, 13.0), (4186, 0.32, 18.0), (5420, 0.16, 24.0)])
        clink = biquad_bandpass(rng.standard_normal(n), 4800, 2.0) * np.exp(-dt * 260.0) * 0.25
        return (s + clink) * (t >= ts) * np.minimum(1.0, dt / 0.002) * gain

    sig = lowpass(strike(0.0, 0.78, 1.0) + strike(0.068, 0.92, 1.25), 8500)
    save_wav("coin", sig * np.minimum(1.0, (dur - t) / 0.08))


def make_sub_bass():
    dur = 0.58
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    phase = 2 * np.pi * np.cumsum(46.0 + 40.0 * np.exp(-t * 11.0)) / SR
    sig = lowpass((np.sin(phase) + np.sin(2.0 * phase) * 0.24 * np.exp(-t * 9.0) + np.sin(2 * np.pi * 135 * t) * np.exp(-t * 38.0) * 0.22) * np.exp(-t * 5.2) * np.minimum(1.0, t / 0.012), 260)
    save_wav("sub_bass", sig * np.minimum(1.0, (dur - t) / 0.08))


def make_stamp():
    rng = np.random.default_rng(99)
    dur = 0.20
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    phase = 2 * np.pi * np.cumsum(155.0 * np.exp(-t * 24.0) + 52.0) / SR
    sig = np.sin(phase) * np.exp(-t * 26.0) * 0.90 + biquad_bandpass(rng.standard_normal(n), 1300, 1.2) * np.exp(-t * 95.0) * 0.55
    save_wav("stamp", sig * np.minimum(1.0, (dur - t) / 0.03))


def make_whoosh():
    rng = np.random.default_rng(777)
    dur = 0.44
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.sin(np.pi * (t / dur)) ** 1.4
    sig = (biquad_bandpass(rng.standard_normal(n), 680, 0.9) * 0.8 + biquad_bandpass(rng.standard_normal(n), 1450, 1.3) * 0.35) * env
    save_wav("whoosh", sig * np.minimum(1.0, (dur - t) / 0.04))


if __name__ == "__main__":
    make_paper()
    make_marker()
    make_click()
    make_coin()
    make_sub_bass()
    make_stamp()
    make_whoosh()
