#!/usr/bin/env python3
"""
Automatischer Haptik-SFX-Planer für Editorial Jobs.
Scannt timeline.swift + scenes/*.swift und erzeugt/aktualisiert sounds.json:
  - paper  : Karten-Einblendungen (drawPaperCard / easeBack)
  - marker : Filzstift-Markierungen (drawRedUnderline / drawHighlighter)
  - click  : Cursor-/Button-Klicks
  - coin   : Zähler-/Metrik-Akzente (drawAnimatedCounter / drawPunchlineStat)
Manuelle Einträge in sounds.json mit "manual": true bleiben immer erhalten.

Nutzung: python3 editorial/engine/auto_sfx.py <job_dir>
"""
import os, sys, re, glob, json


def parse_chapters(tl_path):
    txt = open(tl_path, encoding="utf-8").read()
    chs = []
    for m in re.finditer(
        r'Chapter\(\s*start:\s*([0-9.]+)\s*,\s*end:\s*([0-9.]+)\s*,\s*title:\s*"([^"]+)"',
        txt,
    ):
        chs.append((float(m.group(1)), float(m.group(2)), m.group(3)))
    return chs


def load_scene_bodies(tl_path, jdir, n_chapters):
    scene_files = sorted(glob.glob(os.path.join(jdir, "scenes", "*.swift")))
    bodies = {}
    all_funcs = {}
    for sf in scene_files:
        txt = open(sf, encoding="utf-8").read()
        bn = os.path.basename(sf)
        m = re.match(r"Scene(\d+)_", bn)
        if m:
            bodies[int(m.group(1))] = txt
        starts = [(fm.start(), fm.group(1)) for fm in re.finditer(r"(?m)^func\s+(\w+)\s*\(", txt)]
        for k, (pos, fname) in enumerate(starts):
            end_pos = starts[k + 1][0] if k + 1 < len(starts) else len(txt)
            all_funcs[fname] = txt[pos:end_pos]

    tl_txt = open(tl_path, encoding="utf-8").read()
    for m in re.finditer(r"case\s+(\d+)\s*:\s*(\w+)\s*\(", tl_txt):
        idx, fname = int(m.group(1)), m.group(2)
        if idx not in bodies and fname in all_funcs:
            bodies[idx] = all_funcs[fname]
    m_def = re.search(r"default\s*:\s*(\w+)\s*\(", tl_txt)
    if m_def and n_chapters > 0 and (n_chapters - 1) not in bodies:
        fname = m_def.group(1)
        if fname in all_funcs:
            bodies[n_chapters - 1] = all_funcs[fname]
    return bodies


def extract_scene_sfx(txt, ch_start, ch_end):
    ch_dur = ch_end - ch_start
    events = []

    def add(local_t, kind, vol, note):
        if local_t < 0.0 or local_t > ch_dur - 0.15:
            return
        events.append({
            "t": round(ch_start + local_t, 2),
            "kind": kind,
            "vol": round(vol, 2),
            "auto": True,
            "note": note,
        })

    for m in re.finditer(r"draw(?:RedUnderline|Highlighter)\([^\n]+", txt):
        line = m.group(0)
        tm = re.search(r"t\s*-\s*([0-9.]+)", line)
        wm = re.search(r"wordBeat\([^,]+,\s*at:\s*([0-9.]+)", line)
        if wm:
            lt = float(wm.group(1)) - ch_start
        elif tm:
            lt = float(tm.group(1))
        else:
            lt = 0.45
        add(lt, "marker", 0.34, "marker-stroke")

    for m in re.finditer(r"(?:clicked|bellActive|clickAnim)\s*=\s*(?:\(?\s*)?t\s*>=\s*([0-9.]+)", txt):
        add(float(m.group(1)), "click", 0.44, "button-click")

    metric_hits = []
    for m in re.finditer(r"draw(?:AnimatedCounter|PunchlineStat)\([^\n]+", txt):
        line = m.group(0)
        wm = re.search(r"wordBeat\([^,]+,\s*at:\s*([0-9.]+)", line)
        metric_hits.append(float(wm.group(1)) - ch_start if wm else 0.35)
    last_coin, coin_count = -99.0, 0
    for lt in sorted(set(round(x, 2) for x in metric_hits)):
        if lt - last_coin >= 2.2 and coin_count < 2:
            add(lt, "coin", 0.24, "metric-accent")
            last_coin = lt
            coin_count += 1

    paper_hits = []
    for m in re.finditer(r"easeBack\(clamp01\(\(t\s*-\s*([0-9.]+)\)", txt):
        paper_hits.append(float(m.group(1)))
    if re.search(r"draw(?:PaperCard|QuoteHighlightCard|ThreeBucketBoard|BlindRevealTable|VerdictDossier|QuadrantBoard)\(", txt) and not any(x < 0.8 for x in paper_hits):
        paper_hits.append(0.18)

    last_paper, paper_count = -99.0, 0
    for lt in sorted(set(round(x, 2) for x in paper_hits)):
        if lt - last_paper >= 1.1 and paper_count < 4:
            add(lt, "paper", 0.30, "paper-card")
            last_paper = lt
            paper_count += 1

    return events


def main():
    if len(sys.argv) < 2:
        sys.exit("Usage: auto_sfx.py <job_dir>")
    jdir = os.path.abspath(sys.argv[1])
    tl_path = os.path.join(jdir, "timeline.swift")
    if not os.path.exists(tl_path):
        sys.exit(f"Missing {tl_path}")

    chapters = parse_chapters(tl_path)
    scene_map = load_scene_bodies(tl_path, jdir, len(chapters))

    out_path = os.path.join(jdir, "sounds.json")
    kept = []
    if os.path.exists(out_path):
        try:
            old = json.load(open(out_path, encoding="utf-8"))
            kept = [e for e in old if e.get("manual") or not e.get("auto")]
        except Exception:
            kept = []

    auto_events = []
    for idx, (st, en, _) in enumerate(chapters):
        body = scene_map.get(idx, "")
        if body:
            auto_events.extend(extract_scene_sfx(body, st, en))

    merged = sorted(kept + auto_events, key=lambda x: x.get("t", 0.0))
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(merged, f, indent=2, ensure_ascii=False)
    print(f"AUTO-SFX OK: {len(auto_events)} auto + {len(kept)} manual -> {out_path}")


if __name__ == "__main__":
    main()
