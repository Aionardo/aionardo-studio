#!/usr/bin/env python3
"""Abgleich Aufnahme ↔ Sprechtext: Neustarts mitten im Satz entfernen (letzte Fassung gewinnt).

Anlass 2026-12-01 (Adobe, Teleprompter-Aufnahme): Whisper fasst wiederholte Satzteile zu einem
zusammen („Ein Dollarbetrag … Ein Dollarbetrag steht“ wird als ein „Ein Dollarbetrag steht“
erkannt). audio_schnitt.py sieht diese Doppler daher nicht. Dieses Werkzeug zerlegt die Aufnahme an
jeder kleinen Pause in Phrasen, erkennt jede Phrase einzeln (ohne Kontext), ordnet sie dem
Sprechtext zu und streicht jeden Teil, den eine spätere Phrase noch einmal spricht.

  python3 scripts/skript_abgleich.py <aufnahme.wav> <sprechtext.txt> <ziel_dir>
    -> <ziel_dir>/bereinigt.wav   (Rohaufnahme ohne Neustarts, danach audio_schnitt.py darauf)
    -> <ziel_dir>/abgleich.txt    (Bericht: gestrichene Teile + Phrasen ohne Skript-Treffer)
    -> <ziel_dir>/abgleich.json

Phrasen ohne Treffer im Skript (Notizen wie „Umsatz entfernt, das war ein Fehler“) werden
gestrichen und im Bericht gelistet: Bericht immer lesen (gewollte freie Sätze
von Hand mit --behalten zurückholen).
"""
import sys, os, re, json, subprocess, difflib
import numpy as np
import mlx_whisper

SR = 48000
MODEL = "mlx-community/whisper-large-v3-turbo"

ZAHL = {"null": "0", "eins": "1", "ein": "1", "eine": "1", "zwei": "2", "drei": "3", "vier": "4", "fünf": "5",
        "sechs": "6", "sieben": "7", "acht": "8", "neun": "9", "zehn": "10", "elf": "11", "zwölf": "12",
        "erstens": "1", "zweitens": "2", "drittens": "3", "viertens": "4", "prozent": "prozent", "%": "prozent"}


def norm(w):
    w = w.lower().replace("%", " prozent").replace("-", " ").replace("–", " ")
    w = re.sub(r"[^\wäöüß ]", "", w)
    out = []
    for t in w.split():
        out.append(ZAHL.get(t, t))
    return out


def tokens_script(path):
    txt = open(path, encoding="utf-8").read().split("————")[0]
    lines = [l for l in txt.splitlines()[1:] if l.strip() and not l.startswith("#") and not (l.isupper() and len(l) < 80)]
    toks = []
    for l in lines:
        for w in l.split():
            toks += norm(w)
    return toks


def sim(a, b):
    if a == b: return 1.0
    if a.isdigit() or b.isdigit():
        return 1.0 if (a.isdigit() and b.isdigit() and (a.endswith(b) or b.endswith(a))) else 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def align(ph, S, lo, hi, cursor):
    """Lokale Ausrichtung (Smith-Waterman) der Phrasen-Tokens auf S[lo:hi]. Rückgabe (score, map{i->pos})."""
    n, m = len(ph), hi - lo
    if n == 0 or m <= 0: return 0, {}
    H = np.zeros((n + 1, m + 1)); B = np.zeros((n + 1, m + 1), np.int8)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = sim(ph[i - 1], S[lo + j - 1])
            d = H[i - 1, j - 1] + (2.0 if s >= 0.72 else -1.0)
            u = H[i - 1, j] - 1.0; l = H[i, j - 1] - 1.0
            best = max(0, d, u, l); H[i, j] = best
            B[i, j] = 0 if best == 0 else (1 if best == d else (2 if best == u else 3))
    # Bias: nahe am Cursor bevorzugen (rückwärts nur bei klarem Treffer)
    bias = np.array([-0.04 * abs((lo + j) - cursor) for j in range(m + 1)])
    end = np.unravel_index(np.argmax(H + bias[None, :]), H.shape)
    i, j = end; score = H[i, j]; mp = {}
    while i > 0 and j > 0 and H[i, j] > 0:
        if B[i, j] == 1:
            if sim(ph[i - 1], S[lo + j - 1]) >= 0.72: mp[i - 1] = lo + j - 1
            i, j = i - 1, j - 1
        elif B[i, j] == 2: i -= 1
        else: j -= 1
    return score, mp


def main():
    src, script, outd = sys.argv[1], sys.argv[2], sys.argv[3]
    os.makedirs(outd, exist_ok=True)
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", src, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).copy()
    if len(sys.argv) > 4: x = x[:int(float(sys.argv[4]) * SR)]
    h = 480
    nfr = len(x) // h
    e = 20 * np.log10(np.sqrt((x[:nfr * h].reshape(nfr, h) ** 2).mean(1)) + 1e-9)
    floor = np.percentile(e, 8)
    thr = max(floor + 18, -50)
    voiced = e > thr
    # Phrasen: stimmhafte Läufe, getrennt durch Stille >= 0.16 s
    phr, i = [], 0
    while i < nfr:
        if voiced[i]:
            j = i; last = i
            while j < nfr:
                if voiced[j]: last = j
                elif j - last > 16: break
                j += 1
            if last - i >= 12: phr.append([i * 0.01, (last + 1) * 0.01])
            i = j
        else: i += 1
    # Polster: leise Wortanfänge/-enden (t, n, s) liegen unter der Schwelle (Nutzer-Fund 2026-12-01:
    # „Prozent“, „früher an“, „Pichai“ abgeschnitten) -> vorne 0,08 s, hinten 0,14 s, nie über die Mitte zum Nachbarn
    for k in range(len(phr)):
        lo_lim = 0.0 if k == 0 else (phr[k - 1][1] + phr[k][0]) / 2
        hi_lim = nfr / 100 if k == len(phr) - 1 else (phr[k][1] + phr[k + 1][0]) / 2
        phr[k] = [max(lo_lim, phr[k][0] - 0.08), min(hi_lim, phr[k][1] + 0.14)]
    print(f"Phrasen: {len(phr)} (Schwelle {thr:.0f} dB)", flush=True)
    x16 = x[::3].copy()
    S = tokens_script(script)
    print(f"Skript: {len(S)} Tokens", flush=True)
    items = []
    cpath = os.path.join(outd, "phrasen_cache.json")
    cache = {}
    for fn in sorted(os.listdir(outd)):
        if fn.startswith("phrasen_cache") and fn.endswith(".json"): cache.update(json.load(open(os.path.join(outd, fn))))
    teil = os.environ.get("ABGLEICH_TEIL")   # "i/n": nur jede n-te Phrase erkennen (parallele Helfer), dann Ende
    if teil:
        ti, tn = map(int, teil.split("/")); cpath = os.path.join(outd, f"phrasen_cache_{ti}.json")
    for k, (a, b) in enumerate(phr):
        if teil and k % tn != ti: continue
        key = f"{a:.2f}-{b:.2f}"
        if key in cache:
            r = cache[key]
        else:
            seg = None
        seg = np.concatenate([np.zeros(4800, np.float32), x16[int(max(0, a - 0.05) * 16000):int((b + 0.05) * 16000)], np.zeros(4800, np.float32)])
        if key not in cache:
            rr = mlx_whisper.transcribe(seg, path_or_hf_repo=MODEL, language="de", condition_on_previous_text=False, word_timestamps=True)
            r = cache[key] = {"text": rr["text"], "segments": [{"words": [{"word": w["word"], "start": w["start"], "end": w["end"]} for w in sg.get("words", [])]} for sg in rr["segments"]]}
        words = []
        for sgm in r["segments"]:
            for w in sgm.get("words", []):
                t0 = max(a, a - 0.05 + w["start"] - 0.3); t1 = min(b, a - 0.05 + w["end"] - 0.3)
                for tk in norm(w["word"]):
                    words.append({"w": w["word"].strip(), "t": tk, "s": t0, "e": t1})
        items.append({"k": k, "a": a, "b": b, "text": r["text"].strip(), "words": words})
        if k % 100 == 0: print(f"  {k}/{len(phr)} {a:.0f}s", flush=True)
    json.dump(cache, open(cpath, "w"), ensure_ascii=False)
    if teil:
        print(f"TEIL {teil} fertig", flush=True); return
    # Zuordnung
    cursor = 0
    for it in items:
        ph = [w["t"] for w in it["words"]]
        lo, hi = max(0, cursor - 60), min(len(S), cursor + 90)
        sc, mp = align(ph, S, lo, hi, cursor)
        it["score"] = float(sc); it["map"] = {int(i): int(p) for i, p in mp.items()}
        good = len(mp) >= max(1, 0.5 * len(ph)) and len(ph) > 0
        it["ok"] = bool(good)
        if good:
            it["ps"], it["pe"] = int(min(mp.values())), int(max(mp.values()))
            # Rückwärtssprung nur bei klarem Treffer (>=3 Wörter), sonst als Fortsetzung werten
            if it["ps"] < cursor - 1 and len(mp) < 3 and it["pe"] < cursor - 1:
                it["ok"] = False; it["grund"] = "kurzer Rücksprung, unklar"
            else:
                cursor = max(cursor, it["pe"] + 1) if it["ps"] >= cursor - 1 else it["pe"] + 1
    def hoer(a0, b0):
        seg = np.concatenate([np.zeros(4800, np.float32), x16[int(a0 * 16000):int(b0 * 16000)], np.zeros(4800, np.float32)])
        return norm(mlx_whisper.transcribe(seg, path_or_hf_repo=MODEL, language="de", condition_on_previous_text=False)["text"])

    def kapp_schnitt(Q, first, prev_end, nxt):
        """Schnitt zwischen letztem behaltenen und erstem gestrichenen Wort.
        Nutzer-Fund 2026-12-03 (Oracle „mehr Geld reinkommt | als“ → „rein-“): Das *tiefste* Tal liegt oft IM Wort
        (Verschlusspause vor k/t/p), und Whisper meldet das angeschnittene Wort trotzdem als vollständig. Darum:
        Kandidaten = alle Pegeltäler (auch flache Lücken von nur ~6 dB, z. B. „kommt|als“), und gewählt wird das
        SPÄTESTE Tal, an dem das gestrichene Wort noch nicht zu hören ist und das behaltene Wort schon."""
        keep_w, drop_w = Q["words"][first - 1]["t"], Q["words"][first]["t"]
        lo_i = int(max(Q["a"] + 0.1, min(prev_end, nxt) - 0.45) * 100); hi_i = int(min(Q["b"] - 0.05, max(prev_end, nxt) + 0.3) * 100)
        cands = []
        for f in range(lo_i, hi_i + 1):
            if f < 8 or f + 9 >= len(e): continue
            if e[f] > e[f - 3:f + 4].min() + 1e-6: continue                    # lokales Minimum
            tief = min(e[f - 8:f].max(), e[f + 1:f + 9].max()) - e[f]
            if e[f] < max(thr, -40) or tief >= 6:
                cands.append((f + 0.5) / 100)
        cands.append((lo_i + int(np.argmin(e[lo_i:hi_i + 1]))) / 100)
        pe_i = int(prev_end * 100)                                            # leisester Punkt am Wortende laut Whisper
        cands.append((pe_i - 5 + int(np.argmin(e[pe_i - 5:pe_i + 6]))) / 100 + 0.005)
        ok_keep, ok_beide = [], []
        for c in sorted(set(cands)):
            t = hoer(Q["a"], c)
            if not t: continue
            # lange Wörter schreibt Whisper mal getrennt („Kunden-Vorauszahlungen“) -> auch zusammengesetzte Enden vergleichen
            enden = t[-2:] + ["".join(t[-k:]) for k in (2, 3) if len(t) >= k]
            hat_keep = any(sim(z, keep_w) >= 0.72 for z in enden)
            hat_drop = sim(t[-1], drop_w) >= 0.72 and not sim(t[-1], keep_w) >= 0.72
            if os.environ.get("ABGLEICH_DEBUG"): print(f"   kapp {Q['a']:.2f} c={c:.2f} keep={hat_keep} drop={hat_drop} prev_end={prev_end:.2f} nxt={nxt:.2f} | {' '.join(t[-3:])}", flush=True)
            if hat_keep: ok_keep.append(c)
            if hat_keep and not hat_drop: ok_beide.append(c)
        # Liegt das späteste saubere Tal deutlich VOR dem Wortende laut Whisper, ist es meist ein Tal im Wort
        # („Kundenvoraus|zahlungen“, Nutzer-Fund 2026-12-03). Dann lieber das Tal am Wortende nehmen, auch wenn
        # Whisper dort schon den Ansatz des gestrichenen Worts zu hören meint.
        if ok_beide and max(ok_beide) >= prev_end - 0.12: return max(ok_beide)
        am_ende = [c for c in ok_keep if prev_end - 0.12 <= c <= nxt + 0.05]
        if am_ende: return min(am_ende, key=lambda c: abs(c - prev_end))
        if ok_beide: return max(ok_beide)
        pool = ok_keep or cands
        return max(pool)

    # Letzte Fassung gewinnt. Phrasen, die ganz in einem ABGLEICH_WEG-Bereich liegen (gestrichene Fehlstarts wie „Wer?“),
    # dürfen nichts davor kappen (Nutzer-Fund 2026-12-03: „knapp 106 | wert.“ fiel weg, weil „Wer?“ als spätere Fassung galt).
    weg = [tuple(map(float, rg.split("-"))) for rg in filter(None, os.environ.get("ABGLEICH_WEG", "").split(","))]
    items = [it for it in items if not any(wa - 0.15 <= it["a"] and it["b"] <= wb + 0.15 for wa, wb in weg)]
    keep = []  # Liste [a, b, item]
    report = []
    for it in items:
        if not it["ok"]:
            # Ohne Treffer: behalten (Whisper verhört sich), außer es liegt in einer Neustart-Zone (s. u.)
            report.append(f"OHNE TREFFER {it['a']:8.2f}-{it['b']:8.2f} | {it['text']}" + (f"  ({it.get('grund')})" if it.get("grund") else ""))
            keep.append([it["a"], it["b"], it]); continue
        ps = it["ps"]
        earliest = None
        for q in reversed(keep[-14:]):
            Q = q[2]
            if not Q["ok"] or q[1] - q[0] <= 0.05 or Q["pe"] < ps: continue
            earliest = q[0] if earliest is None else min(earliest, q[0])
            idx = [i for i, p in Q["map"].items() if p >= ps]
            first = min(idx)
            if Q["ps"] >= ps or first == 0:
                report.append(f"RAUS        {q[0]:8.2f}-{q[1]:8.2f} | {Q['text']}   → später: {it['text']}")
                q[1] = q[0]
            else:
                prev_end = Q["words"][first - 1]["e"]; nxt = Q["words"][first]["s"]
                cut = kapp_schnitt(Q, first, prev_end, nxt)
                rest = " ".join(w["w"] for w in Q["words"][first:])
                report.append(f"KAPPEN      {cut:8.2f}-{q[1]:8.2f} | …{rest}   → später: {it['text']}")
                q[1] = min(q[1], cut)
                Q["pe"] = ps - 1
        if earliest is not None:
            for q in keep:
                if not q[2]["ok"] and q[0] >= earliest and q[1] - q[0] > 0.05:
                    report.append(f"RAUS (Zone) {q[0]:8.2f}-{q[1]:8.2f} | {q[2]['text']}   → später: {it['text']}")
                    q[1] = q[0]
        keep.append([it["a"], it["b"], it])
    # Lücke vor jedem Stück: Original, wenn davor nichts gestrichen/gekappt wurde, sonst Raumklang
    # (0,08 s in der Satzmitte, 0,35 s nach Satzende).
    dropped_t = [q[0] for q in keep if q[1] - q[0] <= 0.05]
    spans = []
    for a, b, it in keep:
        if b - a <= 0.05: continue
        last = it["words"][-1]["w"] if it["words"] else "."
        spans.append({"a": a, "b": b, "kapp": b < it["b"] - 0.01, "ende": last[-1:] in ".?!"})
    # Von Hand gestrichene Quellbereiche (z. B. gesprochene Notizen), ABGLEICH_WEG="a-b,a-b"
    for rg in filter(None, os.environ.get("ABGLEICH_WEG", "").split(",")):
        wa, wb = map(float, rg.split("-")); neu = []
        for sp in spans:
            if sp["b"] <= wa or sp["a"] >= wb: neu.append(sp); continue
            if sp["a"] < wa: neu.append({**sp, "b": wa, "kapp": True})
            if sp["b"] > wb: neu.append({**sp, "a": wb})
        spans = neu; dropped_t.append(wa)
        report.append(f"VON HAND    {wa:8.2f}-{wb:8.2f} | gestrichen")
    # Raumklang aus einer typischen Pause (5. Perzentil), nicht aus den allerleisesten Rahmen: die waren fast digitale
    # Stille und machten jede Naht zum „Loch“ (Nutzer 2026-12-03: Übergänge an Kappstellen zu eng)
    p5 = np.percentile(e, 5); kand = np.nonzero(np.abs(e - p5) < 1.5)[0]
    lauf = [i for i in kand if i + 40 < len(e) and e[i:i + 40].max() < p5 + 4]
    qi = int((lauf[len(lauf) // 2] if lauf else int(np.median(np.argsort(e)[:200]))) * h)
    room = x[qi:qi + int(0.4 * SR)]
    X = int(0.012 * SR); fade = np.linspace(0, 1, X, dtype=np.float32)
    pieces = [x[:int(spans[0]["a"] * SR)] if spans[0]["a"] < 2 else room[:int(0.3 * SR)]]
    for k, sp in enumerate(spans):
        if k:
            pv = spans[k - 1]
            gone = pv["kapp"] or any(pv["b"] <= t < sp["a"] for t in dropped_t)
            ueberblend = gone and pv["kapp"] and not pv["ende"]
            if not gone:
                pieces.append(x[int(pv["b"] * SR):int(sp["a"] * SR)])
            elif not ueberblend:
                pieces.append(room[:int((0.35 if pv["ende"] else 0.08) * SR)])
        else:
            ueberblend = False
        seg = x[int(sp["a"] * SR):int(sp["b"] * SR)].copy()
        if len(seg) > 2 * X:
            if k and (spans[k - 1]["kapp"] or any(spans[k - 1]["b"] <= t < sp["a"] for t in dropped_t)) and not ueberblend: seg[:X] *= fade
            if sp["kapp"]:
                Y = min(len(seg) // 2, int(0.04 * SR)); seg[-Y:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, Y))).astype(np.float32)   # weich ausklingen (2026-12-03)
        if ueberblend and len(seg) > int(0.1 * SR) and len(pieces[-1]) > int(0.1 * SR):
            # Kappung mitten im Satz: kein Loch aus Raumklang, sondern 40 ms Überblendung in den Vorlauf der neuen
            # Fassung (deren eigener Raumklang) – klingt wie fließend gesprochen (Nutzer 2026-12-03)
            Y = int(0.04 * SR); ein = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, Y))).astype(np.float32)
            seg[:Y] *= ein; prev = pieces.pop()
            seg = np.concatenate([prev[:-Y], prev[-Y:] + seg[:Y], seg[Y:]])
        pieces.append(seg)
    out = np.concatenate(pieces)
    subprocess.run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "f32le", "-ac", "1", "-ar", str(SR), "-i", "-", "-c:a", "pcm_s24le",
                    os.path.join(outd, "bereinigt.wav")], input=out.astype(np.float32).tobytes(), check=True)
    open(os.path.join(outd, "abgleich.txt"), "w").write("\n".join(report) + "\n")
    json.dump({"spans": [[q["a"], q["b"]] for q in spans], "items": [{k: v for k, v in it.items() if k != "words"} for it in items]},
              open(os.path.join(outd, "abgleich.json"), "w"), ensure_ascii=False, indent=0)
    report_raus = sum(1 for r in report if r.startswith("RAUS"))
    print(f"FERTIG: {len(spans)} Stücke, {len(x)/SR:.1f}s -> {len(out)/SR:.1f}s · "
          f"{sum(1 for r in report if r.startswith('RAUS'))} raus, {sum(1 for r in report if r.startswith('KAPPEN'))} gekappt, "
          f"{sum(1 for r in report if r.startswith('OHNE'))} ohne Treffer", flush=True)


if __name__ == "__main__":
    main()
