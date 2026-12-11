#!/opt/homebrew/bin/python3
"""Harte Wortkanten im geschnittenen Audio finden (Nutzer 2026-12-03: „es gibt einige Stellen, wo die Wörter
abgeschnitten werden“). Ein natürliches Wortende klingt über 30–80 ms aus; ein Schnitt ins Wort fällt in ≤ 20 ms
von Sprachpegel (> −32 dB) unter den Raumklang (< −55 dB). Genau diese Stellen listet das Skript mit Zeit (mm:ss
im fertigen Audio) und Wörtern davor.
  python3 scripts/kanten_pruefen.py --job oracle          (Ausgabe + cache/kanten.txt; Rückgabe 1, wenn Kanten da sind)
"""
import argparse, json, os, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def kanten(datei, sprache=-32.0, stille=-55.0):
    x = np.frombuffer(subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', datei, '-ac', '1', '-ar', '48000', '-f', 'f32le', '-'],
                                     capture_output=True, check=True).stdout, np.float32)
    h = 240; n = len(x) // h                                     # 5-ms-Raster
    db = 20 * np.log10(np.sqrt((x[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9)
    out = []
    for i in range(4, n):
        if db[i] < stille <= db[i - 1] and db[i - 4:i].max() > sprache:
            out.append(round(i * 0.005, 3))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', required=True)
    ap.add_argument('--datei', help='Standard: voice.wav des Jobs')
    a = ap.parse_args()
    JD = os.path.join(ROOT, 'editorial', 'jobs', a.job)
    W = json.load(open(os.path.join(JD, 'transcript_words.json')))
    k = kanten(a.datei or os.path.join(JD, 'voice.wav'))
    z = [f'{len(k)} harte Kante(n) in {a.job}']
    for t in k:
        vor = ' '.join(w['w'] for w in W if t - 1.2 < w['e'] <= t + 0.15)
        nach = ' '.join(w['w'] for w in W if t + 0.15 < w['s'] < t + 0.9)
        z.append(f'{int(t // 60):02d}:{t % 60:05.2f}  …{vor} | {nach}')
    open(os.path.join(JD, 'cache', 'kanten.txt'), 'w').write('\n'.join(z) + '\n')
    print('\n'.join(z))
    sys.exit(1 if k else 0)


if __name__ == '__main__':
    main()
