#!/usr/bin/env python3
"""Lokales Transkript mit Wort-Timing (mlx-whisper, Apple Silicon).
Nutzung: transcribe.py IN.(mov|mp4|wav) OUT_PREFIX [--lang de]"""
import json, sys, os

src, out = sys.argv[1], sys.argv[2]
lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "de"
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

import mlx_whisper

r = mlx_whisper.transcribe(
    src,
    path_or_hf_repo="mlx-community/whisper-large-v3-turbo",
    language=lang,
    word_timestamps=True,
)
korr_path = os.path.join(root, "brand/korrekturen.json")
fix = json.load(open(korr_path, encoding="utf-8")) if os.path.exists(korr_path) else {}


def k(t):
    for a, b in fix.items():
        t = t.replace(a, b)
    return t


words = [
    {"w": k(w["word"]).strip(), "s": round(w["start"], 3), "e": round(w["end"], 3)}
    for seg in r["segments"]
    for w in seg.get("words", [])
]
os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
json.dump(words, open(out + "_words.json", "w", encoding="utf-8"), ensure_ascii=False, indent=0)


def ts(x):
    h, m, s = int(x // 3600), int(x % 3600 // 60), x % 60
    return f"{h:02}:{m:02}:{s:06.3f}".replace(".", ",")


with open(out + ".srt", "w", encoding="utf-8") as f:
    for i, seg in enumerate(r["segments"], 1):
        f.write(f"{i}\n{ts(seg['start'])} --> {ts(seg['end'])}\n{k(seg['text'].strip())}\n\n")
open(out + ".txt", "w", encoding="utf-8").write(k(r["text"].strip()))
print(f"{len(words)} Wörter -> {out}_words.json / .srt / .txt")
