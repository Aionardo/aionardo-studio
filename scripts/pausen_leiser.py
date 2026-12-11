#!/opt/homebrew/bin/python3
"""Atemzüge und Geräusche in Pausen leiser machen (Nutzer 2026-12-03, Audio-Bewertung „setze um“).
Gemessen bei Oracle: Pausenmitte meist −66 dB (sauber), aber ~10 % der Pausen tragen Atmer um −49 dB.
In jeder Pause (Pegel < −40 dB, ≥ 0,12 s) wird alles über −60 dB um 8 dB abgesenkt, mit 15-ms-Rampen und
30 ms Abstand zu den Wörtern (Wortenden/-anfänge bleiben unberührt). Länge und Timing bleiben exakt gleich.
  python3 scripts/pausen_leiser.py --job oracle      (ändert voice.wav, erneuert audio.m4a + amp_24fps.bin)
"""
import argparse, os, subprocess
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SR = 48000


def leiser(x, absenkung_db=8.0, pause_db=-40.0, atmer_db=-60.0):
    """x: (n, 2) float32. Gibt (neues x, Anzahl bearbeiteter Pausen) zurück."""
    m = x.mean(1); h = 480; n = len(m) // h
    db = 20 * np.log10(np.sqrt((m[:n * h].reshape(n, h) ** 2).mean(1)) + 1e-9)
    gain = np.ones(len(m), np.float32); faktor = 10 ** (-absenkung_db / 20)
    rampe = int(0.015 * SR); rand = 3                       # 3 Rahmen = 30 ms Abstand zu den Wörtern
    i, anzahl = 0, 0
    while i < n:
        if db[i] < pause_db:
            j = i
            while j < n and db[j] < pause_db: j += 1
            a, b = i + rand, j - rand
            if j - i >= 12 and b > a and db[a:b].max() > atmer_db:
                s, e = a * h, b * h
                gain[s:e] = faktor
                r = np.linspace(1, faktor, min(rampe, (e - s) // 2), dtype=np.float32)
                gain[s:s + len(r)] = r; gain[e - len(r):e] = r[::-1]
                anzahl += 1
            i = j
        else:
            i += 1
    return x * gain[:, None], anzahl


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--job', required=True); a = ap.parse_args()
    JD = os.path.join(ROOT, 'editorial', 'jobs', a.job); v = os.path.join(JD, 'voice.wav')
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', v, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, 2)
    y, k = leiser(x)
    subprocess.run(['ffmpeg', '-nostdin', '-y', '-v', 'error', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-i', '-', '-c:a', 'pcm_s24le', v],
                   input=y.astype(np.float32).tobytes(), check=True)
    subprocess.run(['bash', os.path.join(ROOT, 'editorial', 'render.sh'), a.job, 'prep', v], check=True, capture_output=True)
    print(f'{k} Pausen mit Atmer/Geräusch um 8 dB abgesenkt -> {v}, audio.m4a + amp neu')


if __name__ == '__main__':
    main()
