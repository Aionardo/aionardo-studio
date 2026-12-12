#!/usr/bin/env python3
"""Stimme leicht bearbeiten (Avenox-Kette, 2026-11-17). Je weniger, desto natürlicher — nur so viel wie nötig.
Nutzung: ton.py IN.wav OUT.wav [--ohne-entrauschen] [--eq "equalizer=f=200:t=q:w=1:g=-2"]
Kette:  1 Entrauschen (DPDFNet, falls installiert; sonst ffmpeg afftdn) — höchstens 30 dB Absenkung
        2 Hochpass 80 Hz
        3 EQ je nach Mikrofon (optional, --eq; Standard: keiner)
        4 De-Esser
        5 Kompressor 3:1
        6 Sprache −14 LUFS, Spitze −1 dBFS (zweistufiges loudnorm, gemessen)
Prüft am Ende: Ausgabe exakt so lang wie Eingabe (±10 ms), sonst Abbruch — sie muss 1:1 aufs Video passen.
Bereits gemasterte Aufnahmen (≈ −14 LUFS) NICHT nochmal durchjagen."""
import sys, json, subprocess, argparse, tempfile, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
import platform_tools

FFMPEG = platform_tools.find_ffmpeg() or "ffmpeg"
FFPROBE = platform_tools.find_ffprobe()
ap = argparse.ArgumentParser(); ap.add_argument('inp'); ap.add_argument('out')
ap.add_argument('--ohne-entrauschen', action='store_true'); ap.add_argument('--eq', default='')
a = ap.parse_args()
dauer = lambda f: platform_tools.probe_duration(f, FFPROBE, FFMPEG)
src = a.inp; tmp = tempfile.mkdtemp()
# 1 Entrauschen
if not a.ohne_entrauschen:
    try:
        import dpdfnet  # noqa: F401  (optional; pip install dpdfnet)
        dn = os.path.join(tmp, 'dn.wav')
        subprocess.run([sys.executable, '-m', 'dpdfnet', src, dn, '--atten-lim', '30'], check=True); src = dn
        stufe1 = ''
    except Exception:
        stufe1 = 'afftdn=nr=12:nf=-50:tn=1,'   # sanft; nr ist die Absenkung in dB, bewusst weit unter 30
else:
    stufe1 = ''
kette = f"{stufe1}highpass=f=80,{a.eq + ',' if a.eq else ''}deesser=i=0.4,acompressor=threshold=-18dB:ratio=3:attack=10:release=150"
# 6 zweistufiges loudnorm: erst messen, dann linear auf −14 LUFS / −1 dBTP
m = subprocess.run([FFMPEG, '-hide_banner', '-i', src, '-af', kette + ',loudnorm=I=-14:TP=-1:LRA=11:print_format=json', '-f', 'null', '-'],
                   capture_output=True, text=True).stderr
j = json.loads(m[m.rindex('{'):m.rindex('}') + 1])
ln = (f"loudnorm=I=-14:TP=-1:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}"
      f":measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
subprocess.run([FFMPEG, '-v', 'error', '-y', '-i', src, '-af', kette + ',' + ln, '-ar', '48000', a.out], check=True)
d_in, d_out = dauer(a.inp), dauer(a.out)
if abs(d_in - d_out) > 0.01:
    sys.exit(f'FAIL Länge: Eingabe {d_in:.3f}s, Ausgabe {d_out:.3f}s — passt nicht mehr aufs Video')
r = subprocess.run([FFMPEG, '-nostats', '-i', a.out, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
lufs = [l for l in r.splitlines() if l.strip().startswith('I:')][-1].split()[1]
peak = [l for l in r.splitlines() if l.strip().startswith('Peak:')][-1].split()[1]
print(f'-> {a.out} · {lufs} LUFS · Spitze {peak} dBFS · Länge {d_out:.3f}s (= Eingabe)')
