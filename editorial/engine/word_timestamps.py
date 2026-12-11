#!/usr/bin/env python3
"""
Extrahiert wortgenaue Zeitstempel (Word-Level-Timestamps) aus VTT, SRT oder Whisper-JSON
und speichert sie nach <job>/words.json.

Nutzung:
  python3 editorial/engine/word_timestamps.py <input.vtt|.json> <out_words.json> [--speed 1.05] [--max-sec 179.0]
"""
import os, sys, re, json


def parse_ts(ts):
    parts = ts.replace(",", ".").split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    return int(parts[0]) * 60 + float(parts[1])


def parse_vtt_words(path, speed=1.0, max_sec=None):
    txt = open(path, encoding="utf-8").read()
    blocks = re.split(r"\n\n+", txt)
    words = []
    last_key = None

    for b in blocks:
        m = re.search(r"(\d\d:\d\d:\d\d\.\d\d\d)\s+-->\s+(\d\d:\d\d:\d\d\.\d\d\d)", b)
        if not m:
            continue
        t_start = parse_ts(m.group(1)) / speed
        t_end = parse_ts(m.group(2)) / speed
        if max_sec is not None and t_start > max_sec + 1.0:
            break
        lines = [
            l.strip()
            for l in b.splitlines()
            if l.strip() and "-->" not in l and not l.startswith("WEBVTT") and not l.startswith("Kind:") and not l.startswith("Language:")
        ]
        tagged = [l for l in lines if "<c>" in l or re.search(r"<\d\d:\d\d:\d\d\.\d\d\d>", l)]
        if tagged:
            line = tagged[-1]
            tokens = re.split(r"(<(?:\d\d:\d\d:\d\d\.\d\d\d)>)", line)
            cur_t = t_start
            for tok in tokens:
                tm = re.match(r"<(\d\d:\d\d:\d\d\.\d\d\d)>", tok)
                if tm:
                    cur_t = parse_ts(tm.group(1)) / speed
                else:
                    clean = re.sub(r"<[^>]+>", "", tok).replace("&amp;", "&").strip()
                    if not clean:
                        continue
                    for w in clean.split():
                        if max_sec is not None and cur_t > max_sec:
                            continue
                        key = (round(cur_t, 2), w.lower())
                        if key != last_key:
                            words.append({"w": w, "t0": round(cur_t, 3), "t1": round(min(t_end, cur_t + 0.35), 3)})
                            last_key = key
        elif lines:
            clean = re.sub(r"<[^>]+>", "", lines[-1]).replace("&amp;", "&").strip()
            ws = clean.split()
            if ws and (max_sec is None or t_start <= max_sec):
                step = max(0.08, (t_end - t_start) / max(1, len(ws)))
                for i, w in enumerate(ws):
                    wt = t_start + i * step
                    if max_sec is not None and wt > max_sec:
                        continue
                    key = (round(wt, 2), w.lower())
                    if key != last_key:
                        words.append({"w": w, "t0": round(wt, 3), "t1": round(wt + step, 3)})
                        last_key = key

    for i in range(len(words) - 1):
        words[i]["t1"] = round(min(words[i]["t0"] + 0.65, max(words[i]["t0"] + 0.08, words[i + 1]["t0"])), 3)
    return words


def main():
    if len(sys.argv) < 3:
        sys.exit("Usage: word_timestamps.py <input.vtt|.json> <out_words.json> [--speed 1.05] [--max-sec 179.0]")
    src, out_path = sys.argv[1], sys.argv[2]
    speed = 1.0
    max_sec = None
    i = 3
    while i < len(sys.argv):
        if sys.argv[i] == "--speed" and i + 1 < len(sys.argv):
            speed = float(sys.argv[i + 1]); i += 2
        elif sys.argv[i] == "--max-sec" and i + 1 < len(sys.argv):
            max_sec = float(sys.argv[i + 1]); i += 2
        else:
            i += 1

    if src.endswith(".json"):
        data = json.load(open(src, encoding="utf-8"))
        words = data if isinstance(data, list) else data.get("words", [])
    else:
        words = parse_vtt_words(src, speed=speed, max_sec=max_sec)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(words, f, indent=2, ensure_ascii=False)
    print(f"WORDS OK: {len(words)} Wort-Timestamps -> {out_path}")


if __name__ == "__main__":
    main()
