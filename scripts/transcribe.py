#!/usr/bin/env python3
"""Lokales Transkript mit Wort-Timing (mlx-whisper auf Apple Silicon oder faster-whisper / whisper auf Windows & CPU).
Nutzung: transcribe.py IN.(mov|mp4|wav) OUT_PREFIX [--lang de]"""
import json
import os
import sys

src, out = sys.argv[1], sys.argv[2]
lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "de"
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

korr_path = os.path.join(root, "brand/korrekturen.json")
fix = json.load(open(korr_path, encoding="utf-8")) if os.path.exists(korr_path) else {}


def k(t):
    for a, b in fix.items():
        t = t.replace(a, b)
    return t


def transcribe_segments(audio_path, language):
    try:
        import mlx_whisper
        r = mlx_whisper.transcribe(
            audio_path,
            path_or_hf_repo="mlx-community/whisper-large-v3-turbo",
            language=language,
            word_timestamps=True,
        )
        segs = []
        for s in r.get("segments", []):
            segs.append({
                "start": float(s["start"]),
                "end": float(s["end"]),
                "text": str(s["text"]),
                "words": [
                    {"word": w["word"], "start": float(w["start"]), "end": float(w["end"])}
                    for w in s.get("words", [])
                ],
            })
        return segs, str(r.get("text", ""))
    except ImportError:
        pass

    try:
        from faster_whisper import WhisperModel
        model_name = os.environ.get("AIONARDO_WHISPER_MODEL", "small")
        model = WhisperModel(model_name, device="auto", compute_type="int8")
        seg_iter, _ = model.transcribe(audio_path, language=language, word_timestamps=True)
        segs = []
        full_texts = []
        for s in seg_iter:
            txt = s.text.strip()
            full_texts.append(txt)
            segs.append({
                "start": float(s.start),
                "end": float(s.end),
                "text": txt,
                "words": [
                    {"word": w.word, "start": float(w.start), "end": float(w.end)}
                    for w in (s.words or [])
                ],
            })
        return segs, " ".join(full_texts)
    except ImportError:
        pass

    try:
        import whisper
        model_name = os.environ.get("AIONARDO_WHISPER_MODEL", "small")
        model = whisper.load_model(model_name)
        r = model.transcribe(audio_path, language=language, word_timestamps=True)
        segs = []
        for s in r.get("segments", []):
            segs.append({
                "start": float(s["start"]),
                "end": float(s["end"]),
                "text": str(s["text"]),
                "words": [
                    {"word": w["word"], "start": float(w["start"]), "end": float(w["end"])}
                    for w in s.get("words", [])
                ],
            })
        return segs, str(r.get("text", ""))
    except ImportError:
        return [], ""


segments, full_text = transcribe_segments(src, lang)
if not segments:
    print("WARN: Kein Whisper-Backend installiert (mlx-whisper / faster-whisper); überspringe Transkript.")
    sys.exit(0)

words = [
    {"w": k(w["word"]).strip(), "s": round(w["start"], 3), "e": round(w["end"], 3)}
    for seg in segments
    for w in seg.get("words", [])
]
os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
json.dump(words, open(out + "_words.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)


def ts(x):
    h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
    return f"{h:02}:{m:02}:{s:06.3f}".replace(".", ",")


with open(out + ".srt", "w", encoding="utf-8") as f:
    for i, seg in enumerate(segments, 1):
        f.write(f"{i}\n{ts(seg['start'])} --> {ts(seg['end'])}\n{k(seg['text'].strip())}\n\n")
open(out + ".txt", "w", encoding="utf-8").write(k(full_text.strip()))
print(f"{len(words)} Wörter -> {out}_words.json / .srt / .txt")
