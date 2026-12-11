#!/usr/bin/env python3
"""Plosiv-Pops (P/B/K-Luftstöße ins Mikro) gezielt entfernen, ohne den Rest der Stimme anzufassen.

Erkennt kurze Tiefbass-Stöße (20–75 Hz, ≥ 24 dB über dem Sprach-Median dieses Bands = typischer Plosiv-„Plopp“;
 die Grundtöne der Stimme liegen darüber und bleiben unberührt),
und blendet dort weich (±25 ms) auf eine phasengleich hochpassgefilterte Fassung (110 Hz) um.
Länge und Timing bleiben exakt gleich (Lippensync, Wortzeiten, Szenen unverändert).

  python3 scripts/deplosiv.py --job <job>        # voice.wav → voice.wav + audio.m4a (Sicherung *_vor_deplosiv)
  python3 scripts/deplosiv.py --job <job> --nur-zeigen
"""
import argparse, os, shutil, subprocess, sys
import numpy as np
from scipy.signal import butter, sosfiltfilt

ap = argparse.ArgumentParser()
ap.add_argument("--job", required=True)
ap.add_argument("--nur-zeigen", action="store_true", help="nur Fundstellen auflisten")
ap.add_argument("--ueber", type=float, default=24.0, help="Tiefbass (20–75 Hz) dB über dem Sprach-Median des Bands")
args = ap.parse_args()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JD = os.path.join(ROOT, "editorial", "jobs", args.job)
SR = 48000
src = os.path.join(JD, "voice.wav")
x = np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", src, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                                 capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).astype(np.float64)
m = x.mean(axis=1)
lf = sosfiltfilt(butter(4, [20, 75], "bandpass", fs=SR, output="sos"), m)

hop, win = int(0.005 * SR), int(0.02 * SR)
n = (len(m) - win) // hop
e_lf = np.array([np.sqrt(np.mean(lf[k * hop:k * hop + win] ** 2)) for k in range(n)])
e_all = np.array([np.sqrt(np.mean(m[k * hop:k * hop + win] ** 2)) for k in range(n)])
db_lf = 20 * np.log10(e_lf + 1e-9)
ratio = 20 * np.log10((e_lf + 1e-9) / (e_all + 1e-9))
speech = e_all > 0.02
med = np.median(db_lf[speech])
hit = db_lf > med + args.ueber

# Fundstellen zusammenfassen
spots, k = [], 0
while k < n:
    if hit[k]:
        j = k
        while j + 1 < n and hit[j + 1]: j += 1
        spots.append((k * hop / SR, (j * hop + win) / SR, float(db_lf[k:j + 1].max())))
        k = j + 1
    else:
        k += 1
print(f"Sprach-Median Tiefbass {med:.1f} dB · {len(spots)} Plosiv-Stellen")
for a, b, r in spots:
    print(f"  {a:7.2f}–{b:6.2f} s  Tiefbass {r:+.1f} dB")
if args.nur_zeigen or not spots:
    sys.exit(0)

# weiche Maske (±25 ms, 10-ms-Rampen)
mask = np.zeros(len(m))
pad, ramp = int(0.025 * SR), int(0.010 * SR)
for a, b, _ in spots:
    i0, i1 = max(0, int(a * SR) - pad), min(len(m), int(b * SR) + pad)
    mask[i0:i1] = 1
kern = np.hanning(2 * ramp + 1); kern /= kern.sum()
mask = np.clip(np.convolve(mask, kern, mode="same"), 0, 1)[:, None]
hp = sosfiltfilt(butter(4, 110, "highpass", fs=SR, output="sos"), x, axis=0)   # phasengleich → nahtlos
y = x * (1 - mask) + hp * mask

for f in ("voice.wav", "audio.m4a"):
    p, b = os.path.join(JD, f), os.path.join(JD, f.replace(".", "_vor_deplosiv."))
    if not os.path.exists(b): shutil.copy2(p, b)
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", "-c:a", "pcm_s24le", src],
               input=y.astype(np.float32).tobytes(), check=True)
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", src, "-c:a", "aac", "-b:a", "192k", os.path.join(JD, "audio.m4a")], check=True)
print("OK voice.wav + audio.m4a neu (Sicherung: voice_vor_deplosiv.wav, audio_vor_deplosiv.m4a)")
