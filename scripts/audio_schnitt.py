#!/usr/bin/env python3
"""Sprecher-Audio vor jedem Video säubern.

Nutzung:
  python3 scripts/audio_schnitt.py <eingang.m4a|wav> --job <job> [--tempo 1.05] [--pause 0.25] [--mitte 0.07] [--gap 0.40] [--lang de]

Macht in dieser Reihenfolge:
  1. Mastern mit scripts/ton.py: saubere Quelle (Rauschboden < -60 dBFS) OHNE Entrauschen, dazu Klar-EQ
     (320 Hz -3 dB, 4 kHz +2,5 dB, ab 10 kHz +2 dB), -14 LUFS / -1 dBFS.
  2. Sprechblöcke finden: Energie > -32 dBFS UND ein transkribiertes Wort darin (Atmer/Geräusche fliegen raus).
  3. Jeden Block einzeln transkribieren und Fehlstarts entfernen (Block, dessen Text der Anfang des nächsten ist,
     z. B. "Verliert Google tatsächlich sein…" vor dem ganzen Satz). Whisper verschluckt solche Doppler im Ganzen.
     Zusätzlich wiederholte Satzhälften (Nutzer 2026-11-27): beginnt der nächste Block mit 4 Wörtern, die mitten
     im aktuellen Block stehen ("…oder baut der Konzern … tiefere Festung?" → "Oder baut der Konzern … stärkere
     Festung?"), wird der aktuelle Block in der Stille vor diesem Wort abgeschnitten; die spätere Fassung bleibt.
  4. Alle Pausen gleich setzen (--gap) und mit echtem Raumklang füllen.
  4b. Tempo (--tempo, Standard 1,05×, Tonhöhe bleibt) + Limiter, danach jede Pause über --pause (Standard 0,25 s)
     auf diese Länge kürzen (Standard seit 2026-11-28, Nutzer: 1,05× + flüssiger bei Wörtern mitten im Satz).
     Zwischenstand vor Tempo: cache/voice_tempo_1_0.wav.
  5. render.sh <job> prep + Transkription, danach erfundene Wörter im Raumklang am Ende löschen.
  5b. Flüssig-Glättung (--mitte, Standard 0,07 s): Wartepausen mitten im Satz (ohne Satzende .?! davor, z. B. vor
     Namen/Fachwörtern) weich per 12-ms-Crossfade auf --mitte (Komma/Doppelpunkt max. 0,11 s) kürzen, Zeitstempel
     exakt mitverschieben und audio.m4a + amp_24fps.bin aktualisieren (--mitte 0 zum Abschalten).
  Von Hand: --kappen (Blockende), --kopf (Blockanfang), --loch (Mitte), --raus (ganzer Block), --naht (enge Naht
  nach Doppler-Schnitten mitten im Satz, sonst klingt die Satzpause wie Stocken).
  Gesprochene Sätze werden NIE automatisch wegen Abweichung vom Skript gestrichen.
Ergebnis: jobs/<job>/voice_orig.wav, voice.wav, audio.m4a, cache/amp_24fps.bin, transcript*, schnitt.json.
"""
import argparse, json, os, re, shutil, subprocess, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.join(ROOT, "scripts") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
import platform_tools

FFMPEG = platform_tools.find_ffmpeg() or "ffmpeg"
PIPELINE_PY = os.path.join(ROOT, "editorial", "engine", "pipeline.py")
ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("--job", required=True)
ap.add_argument("--gap", type=float, default=0.40); ap.add_argument("--lang", default="de")
ap.add_argument("--tempo", type=float, default=1.05); ap.add_argument("--pause", type=float, default=0.25)
ap.add_argument("--mitte", type=float, default=0.07,
                help="Wartepausen mitten im Satz (ohne .?!) weich auf diese Länge in s kürzen (0 = aus, Standard 0.07)")
ap.add_argument("--kappen", action="append", default=[], metavar='"K:ab Wörter"',
                help='Doppler von Hand: Block K ab diesen Wörtern bis zum Blockende raus (Schnitt nach Pegel), z. B. "3:doch als ich"; oder "K@sek" = fester Schnitt (Quellzeit). Danach die Schnittstelle immer im Pegel prüfen (2026-11-27)')
ap.add_argument("--behalten", action="append", default=[], metavar="A-B",
                help="Abschnitt (Quellzeit in s) von Hand als Sprechblock behalten, wenn Whisper ihn als Geräusch verwirft (2026-11-27: Korrektur „auf 48 Milliarden“ fiel raus, falsche 84 blieb)")
ap.add_argument("--kopf", action="append", default=[], metavar="K@sek", help="Block K erst ab Quellzeit sek behalten (Doppler am Blockanfang)")
ap.add_argument("--raus", action="append", type=int, default=[], metavar="K",
                help="Fehlstart von Hand: ganzen Block K entfernen (Blocknummer aus der Liste), 2026-11-27")
ap.add_argument("--loch", action="append", default=[], metavar="K@A-B",
                help="Stück A-B (Quellzeit) aus der Mitte von Block K entfernen, Naht eng (2026-11-27: „in Washington | Washington darüber“ → „in | Washington darüber“)")
ap.add_argument("--schnell", action="store_true", help="Blöcke nicht einzeln transkribieren (Eingang schon per skript_abgleich.py bereinigt, 2026-12-01)")
ap.add_argument("--naht", action="append", type=int, default=[], metavar="K",
                help="Naht nach Block K eng (~0,03 s Raumklang statt --gap), für Doppler-Schnitte mitten im Satz (Nutzer 2026-11-27: „ab 1:18 wieder Pausen“)")
a = ap.parse_args()
JD = os.path.join(ROOT, "jobs", a.job)
if not os.path.isdir(JD) and os.path.isdir(os.path.join(ROOT, "editorial/jobs", a.job)):
    JD = os.path.join(ROOT, "editorial/jobs", a.job)
os.makedirs(os.path.join(JD, "cache"), exist_ok=True)
SR = 48000
EQ = "equalizer=f=320:t=q:w=1.2:g=-3,equalizer=f=4000:t=q:w=1.0:g=2.5,highshelf=f=10000:g=2"
MODEL = "mlx-community/whisper-large-v3-turbo"

def load(p, ch=2, sr=SR):
    raw = subprocess.run([FFMPEG, "-nostdin", "-i", p, "-f", "f32le", "-ac", str(ch), "-ar", str(sr), "-"], capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    return x.reshape(-1, ch) if ch > 1 else x

def db_frames(mono, hop):
    return 20 * np.log10(np.sqrt(np.convolve(mono ** 2, np.ones(hop) / hop, "same")[::hop]) + 1e-9)

# 1. Mastern
orig = os.path.join(JD, "voice_orig.wav")
subprocess.run([FFMPEG, "-nostdin", "-y", "-i", a.inp, "-ar", str(SR), orig], capture_output=True, check=True)
floor = np.percentile(db_frames(load(orig, 1), 2048), 5)
mast = os.path.join(JD, "cache/voice_mastered.wav")
cmd = [sys.executable, os.path.join(ROOT, "scripts/ton.py"), orig, mast, "--eq", EQ]
if floor < -60: cmd.append("--ohne-entrauschen")
subprocess.run(cmd, check=True)
print(f"1 MASTER: Rauschboden {floor:.1f} dBFS -> {'ohne' if floor < -60 else 'mit'} Entrauschen + Klar-EQ")

def _load_transcriber():
    try:
        import mlx_whisper
        def _tr_mlx(x16, **kw):
            pad = np.zeros(8000, np.float32)
            return mlx_whisper.transcribe(
                np.concatenate([pad, x16, pad]),
                path_or_hf_repo=MODEL,
                language=a.lang,
                condition_on_previous_text=False,
                temperature=0,
                **kw,
            )
        return _tr_mlx
    except ImportError:
        pass
    try:
        from faster_whisper import WhisperModel
        _fw_model = WhisperModel(os.environ.get("AIONARDO_WHISPER_MODEL", "small"), device="auto", compute_type="int8")
        def _tr_fw(x16, word_timestamps=False, **_):
            pad = np.zeros(8000, np.float32)
            audio_in = np.concatenate([pad, x16, pad])
            seg_iter, _ = _fw_model.transcribe(audio_in, language=a.lang, condition_on_previous_text=False, temperature=0.0, word_timestamps=word_timestamps)
            segs, texts = [], []
            for s in seg_iter:
                texts.append(s.text.strip())
                segs.append({
                    "start": float(s.start),
                    "end": float(s.end),
                    "text": s.text.strip(),
                    "words": [{"word": w.word, "start": float(w.start), "end": float(w.end)} for w in (s.words or [])],
                })
            return {"text": " ".join(texts), "segments": segs}
        return _tr_fw
    except ImportError:
        return None


tr = _load_transcriber()

# 2. Sprechblöcke
st = load(mast); x16 = load(mast, 1, 16000)
words = [(w["start"] - 0.5, w["end"] - 0.5) for s in tr(x16, word_timestamps=True)["segments"] for w in s["words"]] if tr else None
on = db_frames(st.mean(1), 480) > -32
segs, i = [], 0
while i < len(on):
    if on[i]:
        j = i
        while j < len(on) and on[j]: j += 1
        if segs and i * 0.01 - segs[-1][1] < 0.18: segs[-1][1] = j * 0.01
        else: segs.append([i * 0.01, j * 0.01])
        i = j
    else: i += 1
if words is not None:
    keep = [s for s in segs if s[1] - s[0] >= 0.12 and any(ws < s[1] - 0.05 and we > s[0] + 0.05 for ws, we in words)]
else:
    keep = [s for s in segs if s[1] - s[0] >= 0.18]
blocks = []
for s, e in keep:
    s, e = max(0, s - 0.12), min(len(st) / SR, e + 0.12)
    if blocks and s - blocks[-1][1] < 0.35: blocks[-1][1] = e
    else: blocks.append([s, e])
for spec in a.behalten:
    b0, b1 = map(float, spec.split("-")); blocks.append([max(0, b0), min(len(st) / SR, b1)])
blocks.sort()
print(f"2 BLÖCKE: {len(blocks)} Sprechblöcke, {len(segs) - len(keep)} Atmer/Geräusche ohne Wort entfernt")

# 3. Fehlstarts
norm = lambda t: re.sub(r"[^\wäöüß ]", "", t.lower()).split()
texts = ["" for _ in blocks] if (a.schnell or tr is None) else [tr(x16[int(s * 16000):int(e * 16000)])["text"].strip() for s, e in blocks]
drop = []
for k in range(len(blocks) - 1):
    w0, w1 = norm(texts[k]), norm(texts[k + 1])
    n = min(len(w0), 3)
    if n >= 2 and w1[:n] == w0[:n] and (len(w0) < len(w1) or texts[k].endswith("…") or texts[k].endswith("...")):
        drop.append(k)
drop = sorted(set(drop) | set(a.raus))
tails = {}
mono48 = st.mean(1)
def tail_cut(k, bw, q):
    s, e = blocks[k]
    ws = s + bw[q]["start"] - 0.5  # 0,5 s Polster in tr()
    lo, hi = int(max(s, ws - 0.7) * 100), int(min(e, ws + 0.1) * 100)
    fd = [20 * np.log10(np.sqrt((mono48[i * 480:(i + 1) * 480] ** 2).mean()) + 1e-9) for i in range(lo, hi)]
    if not fd: return (ws, " ".join(x["word"].strip() for x in bw[q:]))
    quiet = [i for i, v in enumerate(fd) if v < min(fd) + 6]
    cut = (lo + (quiet[0] + quiet[-1]) / 2 if quiet else lo + int(np.argmin(fd))) / 100 + 0.05
    return (cut, " ".join(x["word"].strip() for x in bw[q:]))
for k in range(len(blocks) - 1):
    if k in drop: continue
    w0, w1 = norm(texts[k]), norm(texts[k + 1])
    p = next((p for p in range(1, len(w0) - 3) if w0[p:p + 4] == w1[:4]), None)
    if p is None: continue
    s, e = blocks[k]
    bw = [w for sg in tr(x16[int(s * 16000):int(e * 16000)], word_timestamps=True)["segments"] for w in sg["words"]]
    bn = [(norm(w["word"]) or [""])[0] for w in bw]
    q = next((q for q in range(1, len(bn) - 3) if bn[q:q + 4] == w1[:4]), None)
    if q is None: continue
    tails[k] = tail_cut(k, bw, q)
manuell = []
for spec in a.kappen:
    if "@" in spec:   # "K@sek": fester Schnittpunkt (Quellzeit), wenn die Pegel-Suche ins Wort fällt (2026-11-27: „AdSense“ abgeschnitten)
        k, t = spec.split("@"); k = int(k); tails[k] = (float(t), "(ab %.2f s)" % float(t)); manuell.append([k, float(t), "fest"]); continue
    k, ph = spec.split(":", 1); k = int(k); ph = norm(ph)
    s, e = blocks[k]
    bw = [w for sg in tr(x16[int(s * 16000):int(e * 16000)], word_timestamps=True)["segments"] for w in sg["words"]]
    bn = [(norm(w["word"]) or [""])[0] for w in bw]
    q = next((q for q in range(len(bn) - len(ph) + 1) if bn[q:q + len(ph)] == ph), None)
    if q is None: sys.exit(f"FAIL --kappen {spec}: Wörter nicht in Block {k} gefunden: {bn}")
    tails[k] = tail_cut(k, bw, q); manuell.append([k, round(tails[k][0], 2), tails[k][1]])
for k, (b, t) in enumerate(zip(blocks, texts)):
    tag = "RAUS" if k in drop else ("HALB" if k in tails else "    ")
    print(f"   {tag} {k:2} {b[0]:7.2f}-{b[1]:7.2f} | {t}" + (f"\n          ab {tails[k][0]:.2f} raus (Doppler): {tails[k][1]}" if k in tails else ""))
for k, (cut, _) in tails.items(): blocks[k] = [blocks[k][0], cut]
for spec in a.kopf:   # "K@sek": Block K erst ab hier (Quellzeit), wenn ein Doppler am Blockanfang steht (2026-11-27: „Chancenboard in“ nach „Risiko-Chancen-Board“)
    k, t = spec.split("@"); k = int(k); blocks[k] = [float(t), blocks[k][1]]; manuell.append([k, float(t), "kopf"]); print(f"   KOPF {k:2} erst ab {float(t):.2f} s")
NAHT = 0.03
loch = {}
for spec in a.loch:
    k, ab = spec.split("@"); x0, x1 = map(float, ab.split("-")); loch[int(k)] = (x0, x1); manuell.append([int(k), x0, x1, "loch"])
final, tight = [], []   # tight[i]: enge Naht nach final[i]
for k, b in enumerate(blocks):
    if k in drop: continue
    if k in loch:
        x0, x1 = loch[k]; final += [[b[0], x0], [x1, b[1]]]; tight += [True, k in a.naht]
        print(f"   LOCH {k:2} {x0:.2f}-{x1:.2f} raus (enge Naht)")
    else:
        final.append(b); tight.append(k in a.naht)
if a.naht: print(f"   NAHT eng nach Block(en) {sorted(a.naht)}")

# 4. Gleiche Pausen + echter Raumklang OHNE Sprache (falls keine >=0.3s-Stille: sauberes -68 dBFS Komfortrauschen)
fr = db_frames(st.mean(1), 4800)
room_limit = min(-38.0, floor + 10.0)
room = None
for w in (20, 10, 5, 3):
    if len(fr) <= w:
        continue
    cands = [i for i in range(len(fr) - w) if -100.0 < fr[i:i + w].max() <= room_limit]
    if cands:
        qi = min(cands, key=lambda i: fr[i:i + w].mean())
        room = st[qi * 4800:(qi + w) * 4800].copy()
        break
if room is None:
    room = np.random.default_rng(0).normal(0.0, 10.0 ** (-68.0 / 20.0), (int(0.5 * SR), 2)).astype(np.float32)
def tone(sec):
    n = int(sec * SR); return np.tile(room, (n // len(room) + 1, 1))[:n].copy()
f = int(0.012 * SR); r = np.linspace(0, 1, f)[:, None]
parts = [tone(0.30)]
for k, (s, e) in enumerate(final):
    seg = st[int(s * SR):int(e * SR)].copy(); seg[:f] *= r; seg[-f:] *= r[::-1]
    parts += [seg, tone((NAHT if tight[k] else a.gap) if k < len(final) - 1 else 1.0)]
out = np.concatenate(parts)
voice = os.path.join(JD, "voice.wav")
def save(x, p):
    subprocess.run([FFMPEG, "-nostdin", "-y", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-", "-c:a", "pcm_s24le", p], input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
base = os.path.join(JD, "cache/voice_tempo_1_0.wav"); save(out, base)
room_db = 20 * np.log10(np.sqrt((room ** 2).mean()) + 1e-9)
print(f"4 SCHNITT: {len(st) / SR:.1f}s -> {len(out) / SR:.1f}s, {len(drop)} Fehlstart(s) + {len(tails)} halbe(r) Doppler entfernt, Raumklang {room_db:.1f} dBFS")

# 4b. Tempo + Limiter (AAC überschießt ~0,5 dB → Grenze 0,80 ≈ -1,9 dBFS), dann lange Pausen kürzen
af = (f"atempo={a.tempo}," if abs(a.tempo - 1) > 1e-3 else "") + "alimiter=limit=0.80:level=disabled"
out = np.frombuffer(subprocess.run([FFMPEG, "-nostdin", "-i", base, "-af", af, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                    capture_output=True, check=True).stdout, np.float32).reshape(-1, 2).copy()
pause_thresh = min(-34.0, max(-48.0, room_db + 4.0))
n_cut = 0
if a.pause > 0:
    hop = 480; m = out.mean(1)
    e = np.array([20 * np.log10(np.sqrt((m[i:i + hop] ** 2).mean()) + 1e-9) for i in range(0, len(m) - hop + 1, hop)])
    runs, i = [], 0
    while i < len(e):
        if e[i] < pause_thresh:
            j = i
            while j < len(e) and e[j] < pause_thresh: j += 1
            runs.append((i * hop, j * hop)); i = j
        else: i += 1
    half, X = int(a.pause / 2 * SR), int(0.012 * SR); pieces, pos = [], 0
    xf = np.linspace(1, 0, X)[:, None]
    for s, t in runs:
        if s == 0 or t >= len(m) - hop or (t - s) / SR <= a.pause: continue
        pieces.append(out[pos:s + half - X // 2 + X].copy()); pos = t - half + X // 2
        pieces[-1][-X:] = pieces[-1][-X:] * xf + out[pos:pos + X] * (1 - xf); pos += X; n_cut += 1
    pieces.append(out[pos:]); out = np.concatenate(pieces)
save(out, voice)
print(f"4b TEMPO {a.tempo}× · {n_cut} Pausen (<{pause_thresh:.0f} dB) auf {a.pause:.2f} s gekürzt -> {len(out) / SR:.1f}s")
json.dump({"source": a.inp, "gap": a.gap, "tempo": a.tempo, "pause": a.pause, "floor_db": round(float(floor), 1), "spans": final,
           "removed": [[*blocks[k], texts[k]] for k in drop], "removed_tails": [[k, c, t] for k, (c, t) in tails.items()], "manuell_entfernt": manuell,
           "blocks": texts}, open(os.path.join(JD, "schnitt.json"), "w"), indent=1, ensure_ascii=False)

# 5. prep + Transkript säubern
subprocess.run([sys.executable, PIPELINE_PY, a.job, "prep", voice, "--transcribe", a.lang], check=True)
_m = out.mean(1); _e = 20 * np.log10(np.sqrt(np.convolve(_m ** 2, np.ones(480) / 480, "same")[::480]) + 1e-9)
speech_end = (np.nonzero(_e > -32)[0][-1] + 1) * 0.01 + 0.05  # letztes echtes Sprechsignal
wj = os.path.join(JD, "transcript_words.json")
W = json.load(open(wj)) if os.path.isfile(wj) else []
W2 = [x for x in W if x["s"] < speech_end and re.search(r"\w", x["w"])]
_real_texts = [t for k, t in enumerate(texts) if k not in drop and t.strip()]
_last = (norm(_real_texts[-1]) or [""])[-1] if _real_texts else ""  # letztes echtes Wort
_hit = [i for i, x in enumerate(W2) if _last and norm(x["w"])[-1:] == [_last]]
if _hit: W2 = W2[:_hit[-1] + 1]
speech_end = min(speech_end, W2[-1]["e"] + 0.01) if W2 else speech_end

# 5b. Flüssig-Glättung: Wartepausen mitten im Satz (ohne .?!) weich kürzen (Regel 2026-11-28)
if a.mitte > 0 and W2:
    hop = 480; m = out.mean(1)
    e = np.array([20 * np.log10(np.sqrt((m[i:i + hop] ** 2).mean()) + 1e-9) for i in range(0, len(m) - hop + 1, hop)])
    runs, i = [], 0
    while i < len(e):
        if e[i] < pause_thresh:
            j = i
            while j < len(e) and e[j] < pause_thresh: j += 1
            if i > 10 and j < len(e) - 50 and (j - i) * 0.01 >= 0.14:
                runs.append((i * hop, j * hop))
            i = j
        else: i += 1
    X = int(0.012 * SR); xf = np.linspace(1, 0, X)[:, None]
    pieces, pos, cuts = [], 0, []   # cuts: (start_sec, removed_sec)
    for s, t in runs:
        mid = (s + t) / (2 * SR); dur = (t - s) / SR
        prev = [w for w in W2 if w["s"] < mid - 0.02]
        if not prev: continue
        last_ch = prev[-1]["w"][-1]
        if last_ch in ".?!": continue                       # Satzende bleibt ruhig (max. --pause)
        target = 0.11 if last_ch in ",;:" else a.mitte      # Komma/Doppelpunkt sanft, Satzmitte flüssig
        if dur <= target + 0.03: continue
        half = int(target / 2 * SR)
        cut_end = s + half - X // 2 + X; resume = t - half + X // 2
        if cut_end <= pos or resume <= cut_end or resume + X >= len(out): continue
        chunk = out[pos:cut_end].copy()
        chunk[-X:] = chunk[-X:] * xf + out[resume:resume + X] * (1 - xf)
        pieces.append(chunk); cuts.append((cut_end / SR, (resume + X - cut_end) / SR)); pos = resume + X
    if cuts:
        pieces.append(out[pos:]); out = np.concatenate(pieces)
        save(out, voice)
        def _sh(sec):
            d = 0.0
            for cs, rem in cuts:
                if sec > cs: d += min(rem, sec - cs)
            return max(0.0, sec - d)
        for w in W2: w["s"] = round(_sh(w["s"]), 3); w["e"] = round(_sh(w["e"]), 3)
        speech_end = _sh(speech_end)
        # SRT-Zeiten synchron mitverschieben
        def _fmt_srt(x):
            h, mi, se = int(x // 3600), int(x % 3600 // 60), x % 60
            return f"{h:02}:{mi:02}:{se:06.3f}".replace(".", ",")
        def _parse_srt(ts):
            h, mi, se = ts.replace(",", ".").split(":"); return int(h) * 3600 + int(mi) * 60 + float(se)
        _srt_p = os.path.join(JD, "transcript.srt")
        _new_srt = []
        for _b in re.split(r"\n\s*\n", open(_srt_p).read().strip()):
            _l = _b.splitlines()
            if len(_l) >= 3 and " --> " in _l[1]:
                _t0, _t1 = _l[1].split(" --> ")
                _l[1] = f"{_fmt_srt(_sh(_parse_srt(_t0)))} --> {_fmt_srt(_sh(_parse_srt(_t1)))}"
                _new_srt.append("\n".join(_l))
        open(_srt_p, "w").write("\n\n".join(_new_srt) + "\n")
        subprocess.run([sys.executable, PIPELINE_PY, a.job, "prep", voice], check=True)
        print(f"5b FLÜSSIG: {len(cuts)} Satzmitte-Wartepausen auf {a.mitte:.2f}–0.11 s geglättet (-{sum(r for _, r in cuts):.1f}s) -> {len(out) / SR:.1f}s")

if W2:
    json.dump(W2, open(wj, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    open(os.path.join(JD, "transcript.txt"), "w", encoding="utf-8").write(" ".join(x["w"] for x in W2) + "\n")
_srt_main = os.path.join(JD, "transcript.srt")
if os.path.isfile(_srt_main):
    blocks_srt = re.split(r"\n\s*\n", open(_srt_main, encoding="utf-8").read().strip()); ok = []
    for b in blocks_srt:
        l = b.splitlines()
        if len(l) >= 3 and l[2].strip():
            h, m, s = l[1].split(" --> ")[0].replace(",", ".").split(":")
            if int(h) * 3600 + int(m) * 60 + float(s) < (W2[-1]["s"] + 0.01 if W2 else speech_end): ok.append(l)
    open(_srt_main, "w", encoding="utf-8").write("\n\n".join("\n".join([str(n + 1)] + l[1:]) for n, l in enumerate(ok)) + "\n")
gaps = subprocess.run([FFMPEG, "-nostdin", "-i", voice, "-af", "silencedetect=noise=-50dB:d=0.15", "-f", "null", "-"], capture_output=True, text=True).stderr
g = [float(d) for st_, d in zip(re.findall(r"silence_start: ([0-9.]+)", gaps), re.findall(r"silence_duration: ([0-9.]+)", gaps)) if 0.5 < float(st_) < speech_end - 0.3]
pk = re.findall(r"Peak:\s+(-?[0-9.]+)", subprocess.run([FFMPEG, "-nostdin", "-i", os.path.join(JD, "audio.m4a"), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr)
lu = re.findall(r"I:\s+(-?[0-9.]+) LUFS", subprocess.run([FFMPEG, "-nostdin", "-i", os.path.join(JD, "audio.m4a"), "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr)
print(f"5 FERTIG: {len(W2)} Wörter ({len(W) - len(W2)} erfundene am Ende gelöscht) · Pausen {min(g):.2f}–{max(g):.2f} s" if g else "5 FERTIG")
print(f"   audio.m4a: {len(out) / SR:.1f} s · {lu[-1] if lu else '?'} LUFS · Spitze {pk[-1] if pk else '?'} dBFS" + ("  !! über -1 dBFS" if pk and float(pk[-1]) > -1 else ""))
print("   Jetzt Pflicht: audio.m4a dem Nutzer zum Anhören geben, erst nach seinem OK Szenen bauen.")
