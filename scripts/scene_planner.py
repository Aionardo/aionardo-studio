#!/usr/bin/env python3
"""
Automatische Szenen-Planung & Swift/CoreGraphics Code-Erzeugung.
Erkennt im gesprochenen Text Zahlen, Verläufe, Vergleiche, Fragen und Abläufe
und erzeugt dazu passende animierte Diagramme, Charts, Flussgrafiken und Badges.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_JSON = os.path.join(ROOT, "regeln", "regeln.json")


def load_user_prefs():
    if os.path.isfile(RULES_JSON):
        try:
            d = json.load(open(RULES_JSON, encoding="utf-8"))
            if isinstance(d, dict):
                return dict(d.get("prefs") or {})
        except Exception:
            pass
    return {}

VISUAL_LABELS = {
    "chart_line": "Kurven-Chart",
    "stat_bars": "Zahlen-Grafik",
    "duel_cards": "Gegenüberstellung (A vs. B)",
    "flow_diagram": "Ablauf-Diagramm",
    "quote_highlight": "Fakten-Karte + Marker",
    "subscribe_cta": "Animierter Abo-Button",
}

STOP_WORDS = {
    "der", "die", "das", "ein", "eine", "einen", "einem", "einer", "eines", "und", "oder",
    "doch", "aber", "wie", "man", "in", "im", "an", "am", "zu", "zum", "zur", "um", "ins",
    "aus", "durch", "ohne", "bis", "seit", "auf", "bei", "vor", "nach", "mit", "für", "fuer",
    "gegen", "vom", "von", "dem", "den", "des", "ist", "sind", "war", "waren", "wird",
    "werden", "wurde", "hat", "haben", "kann", "muss", "soll", "darf", "will", "galt", "zählt",
    "zaehlt", "alle", "alles", "aller", "fast", "ganz", "ganzes", "heute", "noch", "schon",
    "sehr", "mehr", "unter", "über", "ueber", "rund", "etwa", "dass", "weil", "wenn", "als",
    "während", "waehrend", "sich", "sie", "ihr", "wir", "uns", "euch", "hier", "dort", "gerade",
    "einfach", "genau", "stell", "dir", "mir", "dich", "mich", "ihm", "ihn", "es", "er", "mal",
    "lang", "immer", "nie", "nur", "auch", "nicht", "kein", "keine", "keinen", "damit", "dabei",
    "darauf", "dazu", "bevor", "obwohl", "bereits", "erstmals", "gleichzeitig", "tatsächlich",
    "tatsaechlich", "weltweit", "direkt", "indirekt", "plötzlich", "ploetzlich", "riesige",
    "riesigen", "mittelalterliche", "mittelalterlichen", "große", "grosse", "großen", "grossen",
    "kleine", "kleinen", "anderer", "andere", "anderen", "heftigen", "ungeschriebenes",
    "einzige", "stärkere", "staerkere", "gräbt", "graebt", "starren", "gebannt", "warten",
    "schauen", "schaut", "sieht", "vorne", "hinten", "stillen", "stürzte", "stuerzte", "ab",
    "folgen", "klären", "klaeren", "baut", "hindurch", "seine", "seinen", "seiner", "ihre",
    "gehören", "gehoeren", "gilt", "schritt", "unterstützt", "unterstuetzt", "arbeit",
    "ihren", "ihrer", "deine", "meine", "unser", "unsere", "diese", "dieser", "dieses", "diesem",
}


def swift_str(s):
    return (
        str(s)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", " ")
        .replace("\r", " ")
        .strip()
    )


def wrap_lines(text, max_chars=24, max_lines=3):
    words = (text or "").split()
    if not words:
        return []
    lines = []
    cur = []
    for w in words:
        cand = " ".join(cur + [w])
        if len(cand) <= max_chars or not cur:
            cur.append(w)
        else:
            lines.append(" ".join(cur))
            cur = [w]
            if len(lines) >= max_lines:
                cur = []
                break
    if cur and len(lines) < max_lines:
        lines.append(" ".join(cur))
    used = sum(len(l.split()) for l in lines)
    if len(words) > used and lines:
        lines[-1] = lines[-1][:max(1, max_chars - 1)].rstrip(".,;:") + "…"
    return lines


def extract_numbers(text):
    """Findet Zahlen samt Einheit ($, €, %, Mrd., Mio.) in Lesereihenfolge."""
    pat = re.compile(
        r"(\d+(?:[.,]\d+)?)\s*(%|prozent|€|euro|\$|dollar|milliarden|mrd\.?|millionen|mio\.?)?",
        re.IGNORECASE,
    )
    hits = []
    for m in pat.finditer(text or ""):
        raw_num = m.group(1)
        unit_raw = (m.group(2) or "").lower()
        # Tausenderpunkt vs Dezimalkomma sauber unterscheiden
        if "," in raw_num and "." not in raw_num:
            val = float(raw_num.replace(",", "."))
        elif re.match(r"^\d{1,3}(?:\.\d{3})+$", raw_num):
            val = float(raw_num.replace(".", ""))
        else:
            val = float(raw_num.replace(",", "."))

        prefix, suffix = "", ""
        if unit_raw in ("$", "dollar"):
            prefix = "$"
        elif unit_raw in ("€", "euro"):
            suffix = " €"
        elif unit_raw in ("%", "prozent"):
            suffix = " %"
        elif unit_raw.startswith("mrd") or unit_raw == "milliarden":
            suffix = " Mrd."
        elif unit_raw.startswith("mio") or unit_raw == "millionen":
            suffix = " Mio."

        disp = raw_num + (f" {suffix.strip()}" if suffix.strip() in ("Mrd.", "Mio.") else suffix)
        if prefix:
            disp = f"{prefix}{raw_num}"
        hits.append({
            "val": val,
            "raw": raw_num,
            "disp": disp.strip(),
            "prefix": prefix,
            "suffix": suffix,
            "decimals": 1 if ("," in raw_num and not suffix.startswith(" %")) else 0,
        })
    return hits


TAG_SKIP_WORDS = {
    "jahr", "jahre", "jahrzehnt", "monat", "monate", "woche", "wochen", "tag", "tage",
    "stunde", "stunden", "prozent", "dollar", "euro", "milliarden", "milliarde",
    "millionen", "million", "gesetz", "ungeschriebenes", "teil", "drittel", "hälfte",
    "anzahl", "zahl", "weltweit", "heute", "damals", "plötzlich", "heftigen",
}


def extract_topic_tag(text, fallback="FAKT", max_words=2):
    words = re.findall(r"[A-Za-zÄÖÜäöüß0-9-]+", text or "")
    picks = [
        w for w in words
        if len(w) > 3 and w.lower() not in STOP_WORDS and w.lower() not in TAG_SKIP_WORDS and not w.isdigit()
    ]
    # Markennamen / Eigennamen (mit Großbuchstaben, nicht am Satzanfang bevorzugt) oder eindeutige Substantive
    caps = [w for w in picks if w[0].isupper()]
    chosen = caps[:max_words] if caps else picks[:max_words]
    if chosen:
        return " · ".join(p.upper() for p in chosen)[:24]
    return fallback


def extract_concise_punchline(text, exclude_words=None, max_words=3, sep=" · "):
    """Wählt die wichtigsten Substantive/Begriffe als knappe Schlagzeile ohne Wort-Wiederholung."""
    skip = {w.lower().strip(".,;:") for w in (exclude_words or set()) if w}
    clauses = [c.strip() for c in re.split(r"[.!?;]+", text or "") if c.strip()]
    best = next((c for c in clauses if re.search(r"\d", c)), clauses[0] if clauses else (text or ""))
    raw_words = re.findall(r"[A-Za-zÄÖÜäöüß0-9€$%.-]+", best)
    candidates = []
    seen = set(skip)
    for idx_w, w in enumerate(raw_words):
        clean = w.strip(".,;:")
        wl = clean.lower()
        if (
            len(clean) < 3
            or wl in STOP_WORDS
            or wl in TAG_SKIP_WORDS
            or wl in seen
            or re.match(r"^\d+(?:[.,]\d+)?%?$", wl)
            or "%" in clean
            or "$" in clean
            or "€" in clean
            or wl in ("prozent", "dollar", "euro", "milliarden", "millionen", "mrd", "mio")
        ):
            continue
        is_noun = clean[0].isupper()
        candidates.append((0 if (is_noun and idx_w > 0) else (1 if is_noun else 2), idx_w, clean))
        seen.add(wl)

    if not candidates and raw_words:
        # Rückfall auf Satz-Substantive im gesamten Text
        for idx_w, w in enumerate(re.findall(r"[A-Za-zÄÖÜäöüß-]+", text or "")):
            wl = w.lower()
            if len(w) >= 3 and wl not in STOP_WORDS and wl not in seen:
                candidates.append((0 if w[0].isupper() else 1, idx_w, w))
                seen.add(wl)

    candidates.sort(key=lambda item: (item[0], item[1]))
    chosen = sorted(candidates[:max_words], key=lambda item: item[1])
    picked = [item[2] for item in chosen]
    if not picked:
        return ""
    # Wenn Adjektiv + Substantiv natürlich hintereinander stehen, mit Leerzeichen verbinden
    res = " ".join(picked) if (len(picked) == 2 and not picked[0][0].isupper() and picked[1][0].isupper()) else (sep.join(picked) if len(picked) > 1 else picked[0])
    return res[:1].upper() + res[1:]


def extract_nodes(text, exclude_words=None, dedupe=True):
    """Zerlegt einen Absatz in 3 kompakte, nicht-doppelte Knoten-Titel für Diagramme."""
    used = {w.lower().strip(".,;:") for w in (exclude_words or set()) if w} if dedupe else set()
    clauses = [c.strip() for c in re.split(r"[.!?;,]+", text or "") if len(c.strip()) > 3]

    # Pro Teilsatz nur aussagekräftige Substantive/Namen einsammeln
    buckets = []
    for cl in clauses:
        words = re.findall(r"[A-Za-zÄÖÜäöüß0-9$€%.-]+", cl)
        core = []
        for w in words:
            wl = w.lower().strip(".,;:")
            if len(wl) < 3 or wl in STOP_WORDS or (dedupe and wl in used):
                continue
            if w[0].isupper() or len(core) == 0:
                core.append(w)
        # Bevorzuge echte Substantive (Großbuchstaben)
        nouns = [w for w in core if w[0].isupper()]
        picked = nouns or core
        if picked:
            uniq = []
            for pw in picked:
                pwl = pw.lower()
                if pwl not in [u.lower() for u in uniq] and (not dedupe or pwl not in used):
                    uniq.append(pw)
                    if dedupe:
                        used.add(pwl)
            if uniq:
                buckets.append(uniq)

    # Wenn weniger als 3 Teilsätze Begriffe haben, große Buckets aufteilen
    while len(buckets) < 3 and any(len(b) >= 2 for b in buckets):
        for bi in range(len(buckets)):
            if len(buckets[bi]) >= 2:
                extra = buckets[bi].pop()
                buckets.insert(bi + 1, [extra])
                if len(buckets) >= 3:
                    break

    nodes = []
    for b in buckets[:3]:
        title = b[0][:18]
        sub = b[1][:20] if len(b) > 1 and b[1].lower() != b[0].lower() else ""
        nodes.append((title, sub))

    while len(nodes) < 3:
        nodes.append((f"Punkt {len(nodes) + 1}", ""))
    return nodes[:3]


def analyze_chapter_visual(text, idx=0, total=1):
    prefs = load_user_prefs()
    t = (text or "").lower()
    nums = extract_numbers(text)

    if any(w in t for w in ("abonnier", "abo ", "glocke", "unterstütz", "unterstuetz")) and "?" not in t:
        return "subscribe_cta", "Animierter Abo-Button"

    # Verlauf wenn zwei Zahlen mit gleicher/vergleichbarer Einheit vorkommen (z. B. 408$ -> 273$)
    same_unit = len(nums) >= 2 and (nums[0]["prefix"] == nums[1]["prefix"]) and (nums[0]["suffix"] == nums[1]["suffix"])
    if same_unit or (len(nums) >= 2 and any(w in t for w in ("stürzt", "stuerzt", "fiel", "stieg", "hoch", "tief", "von ", "auf "))):
        return "chart_line", f"Kurven-Chart ({nums[0]['disp']} → {nums[1]['disp']})"

    if len(nums) >= 1:
        return "stat_bars", f"Zahlen-Grafik ({nums[0]['disp']})"

    if "?" in t or any(w in t for w in (" oder ", " vs", "statt ")):
        return "duel_cards", "Gegenüberstellung (A vs. B)"

    pref_def = prefs.get("defaultVisual")
    if pref_def in VISUAL_LABELS:
        return pref_def, VISUAL_LABELS[pref_def]

    if any(w in t for w in ("während ", "doch ", "schritt", "tunnel", "mauer", "festung", "geld", "kette", "system", "vertrag", "gericht")) or idx % 2 == 0:
        return "flow_diagram", "Ablauf-Diagramm"

    return "quote_highlight", "Fakten-Karte + Marker"


def plan_scene_spec(pad, label, ch, is_short, cx, ch_h):
    """Erzeugt die plattformübergreifende Struktur-Beschreibung einer Szene (für Swift & Python-Renderer)."""
    prefs = load_user_prefs()
    no_stamps = bool(prefs.get("noStamps"))
    no_sticky = bool(prefs.get("noStickyNotes"))
    no_hl = bool(prefs.get("noHighlighter"))
    minimal_text = bool(prefs.get("minimalText"))
    dedupe = bool(prefs.get("dedupeLabels", True))
    fscale = max(0.78, min(1.35, float(prefs.get("fontScale") or 1.0)))

    text = ch.get("text") or label
    pose = ch.get("_resolved_pose") or ch.get("pose") or "standard"
    vtype = ch.get("visualType") or analyze_chapter_visual(text, ch.get("idx", 0), 1)[0]
    nums = extract_numbers(text)
    tag = extract_topic_tag(text, "FAKT", max_words=1 if minimal_text else 2)
    tag_words = {w.strip().lower() for w in tag.split("·")} if dedupe else set()

    if is_short:
        card_x, card_y, card_w, card_h = 44.0, 675.0, 632.0, 470.0
        bottom_y = 36
    else:
        card_x, card_y, card_w, card_h = 56.0, 118.0, 756.0, 486.0
        bottom_y = 44

    spec = {
        "idx": int(ch.get("idx", 0)),
        "pad": pad,
        "label": label,
        "start": float(ch.get("start", 0.0)),
        "end": float(ch.get("end", 5.0)),
        "transitionOut": "whip_left",
        "isShort": bool(is_short),
        "cx": float(cx),
        "bottomY": float(bottom_y),
        "charHeight": float(ch_h),
        "pose": pose,
        "vtype": vtype,
        "cardRect": [card_x, card_y, card_w, card_h],
        "tag": tag,
        "fscale": fscale,
        "noStamps": no_stamps,
        "noStickyNotes": no_sticky,
        "noHighlighter": no_hl,
        "minimalText": minimal_text,
        "dedupeLabels": dedupe,
    }

    if vtype == "chart_line":
        v0 = nums[0]["val"] if len(nums) >= 1 else 100.0
        v1 = nums[1]["val"] if len(nums) >= 2 else v0 * 0.72
        pref = nums[0]["prefix"] if nums else ""
        suf = nums[0]["suffix"] if nums else ""
        is_drop = v1 < v0
        pct = int(round(((v1 - v0) / v0) * 100)) if v0 else 0
        line_col = "redMarker" if is_drop else "greenOk"
        mid1 = round(v0 * 0.94 + v1 * 0.06, 1)
        mid2 = round((v0 + v1) * 0.52, 1)
        mid3 = round(v0 * 0.15 + v1 * 0.85, 1)
        stamp_txt = f"{pct} %" if abs(pct) >= 3 else ("RISIKO" if is_drop else "TREND")
        short_chart = extract_concise_punchline(text, max_words=2 if minimal_text else 3, sep=" · ")
        spec.update({
            "chartTitle": short_chart or tag,
            "points": [["Start", round(v0, 2)], ["Phase 1", mid1], ["Mitte", mid2], ["Bruch", mid3], ["Aktuell", round(v1, 2)]],
            "unitPrefix": pref,
            "unitSuffix": suf,
            "lineCol": line_col,
            "stampText": None if no_stamps else stamp_txt,
            "stampCenter": [card_x + card_w - 140.0, (card_y + card_h - 115.0) if is_drop else (card_y + 125.0)],
            "stampAngle": -0.10,
            "sourceText": None,
        })
    elif vtype == "stat_bars":
        n0 = nums[0] if nums else {"val": 100.0, "prefix": "", "suffix": "%", "decimals": 0, "disp": "100 %"}
        val = n0["val"]
        punch = extract_concise_punchline(text, exclude_words=tag_words, max_words=3 if minimal_text else 5)
        sub_lines = wrap_lines(punch, 32 if not is_short else 24, 1 if minimal_text else 2)
        bar_frac = max(0.18, min(0.96, (val / 100.0) if "%" in n0["suffix"] else 0.78))
        show_sticky = (not no_sticky) and (not minimal_text) and len(nums) > 1 and (nums[1]["disp"] != n0["disp"])
        spec.update({
            "val": val,
            "prefix": n0["prefix"],
            "suffix": n0["suffix"],
            "decimals": int(n0["decimals"]),
            "s1": sub_lines[0] if len(sub_lines) > 0 else "",
            "s2": sub_lines[1] if len(sub_lines) > 1 else "",
            "barFrac": bar_frac,
            "stickyDisp": nums[1]["disp"] if show_sticky else None,
        })
    elif vtype == "duel_cards":
        first_sent = next((s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if "?" in s or " oder " in s.lower()), text or "")
        parts = [q.strip() for q in re.split(r"\?|\boder\b|\bvs\.?\b|\baber\b", first_sent, maxsplit=1, flags=re.IGNORECASE) if len(q.strip()) > 3]
        if len(parts) < 2:
            clauses = [c.strip() for c in re.split(r"[.!?;,]+", first_sent) if len(c.strip()) > 3]
            if len(clauses) >= 2:
                parts = [clauses[0], " ".join(clauses[1:])]
            else:
                words = first_sent.split()
                mid = max(1, len(words) // 2)
                parts = [" ".join(words[:mid]), " ".join(words[mid:]) or "Folgen im Blick"]

        def _compact_side(raw, is_q=False):
            clean = re.split(r"[.!?]", raw)[0].strip()
            if not minimal_text:
                return (clean + "?") if (is_q and not clean.endswith("?")) else clean
            s = re.sub(r"\b(tatsächlich|gerade|einfach|eigentlich|noch|im Hintergrund|überhaupt|seine|eine)\b", "", clean, flags=re.IGNORECASE)
            s = re.sub(r"\s+", " ", s).strip(" ,.;:")
            words = s.split()
            if len(words) > 5:
                s = " ".join([w for w in words if w.lower().strip("?.,") not in ("der", "die", "das")][:5])
            s = s[:1].upper() + s[1:] if s else clean
            if is_q and not s.endswith("?"):
                s = s.rstrip(".!") + "?"
            return s

        left_raw = _compact_side(parts[0], is_q=("?" in first_sent and len(parts) > 0))
        right_raw = _compact_side(parts[1], is_q=False)
        spec.update({
            "leftLines": wrap_lines(left_raw, 21 if not is_short else 16, 4),
            "rightLines": wrap_lines(right_raw, 21 if not is_short else 16, 4),
        })
    elif vtype == "flow_diagram":
        nodes = extract_nodes(text, dedupe=dedupe)
        node_words = {w.lower() for nt, ns in nodes for w in (nt.split() + ns.split())}
        short_head = extract_concise_punchline(text, exclude_words=node_words if dedupe else set(), max_words=2, sep=" · ")
        fmt_nodes = []
        for ni, (ntitle, nsub) in enumerate(nodes):
            tl = wrap_lines(ntitle, 14 if not is_short else 11, 2)
            t0 = tl[0] if tl else f"Schritt {ni + 1}"
            t1 = tl[1] if len(tl) > 1 else nsub
            fmt_nodes.append([t0, t1])
        spec.update({
            "showHdr": not minimal_text,
            "headTxt": short_head or tag,
            "nodes": fmt_nodes,
            "showSticky": not (no_sticky or minimal_text or dedupe),
        })
    elif vtype == "subscribe_cta":
        sub_lines = wrap_lines(text, 34 if not is_short else 26, 2)
        spec.update({
            "s1": sub_lines[0] if sub_lines else "Danke für deine Unterstützung!",
            "s2": sub_lines[1] if len(sub_lines) > 1 else "",
        })
    else:
        src_str = tag if dedupe else label
        if minimal_text:
            q_short = extract_concise_punchline(text, exclude_words=tag_words, max_words=3, sep=" · ")
            qlines = wrap_lines(q_short or text, 28 if not is_short else 22, 2) or [tag]
        else:
            qlines = wrap_lines(text, 34 if not is_short else 26, 4) or [tag]
        spec.update({
            "vtype": "quote_highlight",
            "lines": qlines,
            "highlightIdx": min(1, len(qlines) - 1),
            "source": src_str,
        })
    return spec


def build_scene_code_and_spec(pad, label, ch, is_short, cx, ch_h):
    sp = plan_scene_spec(pad, label, ch, is_short, cx, ch_h)
    card_x, card_y, card_w, card_h = sp["cardRect"]
    bottom_y = int(sp["bottomY"])
    pose = sp["pose"]
    vtype = sp["vtype"]
    fscale = sp["fscale"]
    no_stamps = sp["noStamps"]
    no_hl = sp["noHighlighter"]
    tag = sp["tag"]

    # 1. KURVEN-CHART (z. B. 408 Dollar -> 273 Dollar / Verlauf)
    if vtype == "chart_line":
        pts_swift = ", ".join(f'("{swift_str(lbl)}", {val:.2f})' for lbl, val in sp["points"])
        stx, sty = sp["stampCenter"]
        stamp_line = "" if not sp.get("stampText") else f'    drawRubberStamp(ctx, text: "{swift_str(sp["stampText"])}", center: CGPoint(x: {stx:.1f}, y: {sty:.1f}), angle: {sp["stampAngle"]:.2f}, prog: clamp01((t - 1.35) / 0.35))\n'

        body = f"""    drawPrintBackground(ctx)
    let p = easeOut(clamp01(t / 0.35))
    ctx.saveGState(); ctx.setAlpha(CGFloat(p))
    drawLineChart(
        ctx,
        title: "{swift_str(sp["chartTitle"])}",
        points: [{pts_swift}],
        rect: CGRect(x: {card_x:.1f}, y: {card_y:.1f}, width: {card_w:.1f}, height: {card_h:.1f}),
        prog: clamp01((t - 0.15) / 1.55),
        unitPrefix: "{swift_str(sp["unitPrefix"])}",
        unitSuffix: "{swift_str(sp["unitSuffix"])}",
        lineCol: {sp["lineCol"]},
        sourceText: nil
    )
{stamp_line}    ctx.restoreGState()
    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: {bottom_y}, height: {ch_h}, globalT: globalT, beatT: t)"""

    # 2. GROSSE ZAHLEN-GRAFIK + BALKEN (z. B. 90 %, 1,2 Mrd.)
    elif vtype == "stat_bars":
        s1 = swift_str(sp["s1"])
        s2 = swift_str(sp["s2"])
        sticky_code = "" if not sp.get("stickyDisp") else f'    drawStickyNote(ctx, tag: "VERGLEICH", lines: ["{swift_str(sp["stickyDisp"])}"], rect: CGRect(x: rect.maxX - 188, y: rect.maxY - 82, width: 176, height: 74), prog: clamp01((t - 0.9) / 0.45), tilt: 0.03)\n'

        body = f"""    drawPrintBackground(ctx)
    let p = easeOut(clamp01(t / 0.35))
    let rect = CGRect(x: {card_x:.1f}, y: {card_y:.1f}, width: {card_w:.1f}, height: {card_h:.1f})
    ctx.saveGState(); ctx.setAlpha(CGFloat(p))
    drawPaperCard(ctx, rect, radius: 16, fill: paperCream, stroke: inkBlack, lw: 2.4, shadow: 12)
    fillRounded(ctx, CGRect(x: rect.minX + 26, y: rect.maxY - 56, width: 250, height: 32), radius: 8, fill: accentColor)
    _ = drawText(ctx, "{swift_str(tag)}", x: rect.minX + 151, y: rect.maxY - 46, size: 14, fontName: fontMono, color: paperCream, centered: true)

    let hlRect = CGRect(x: rect.minX + 32, y: rect.midY + 24, width: rect.width - 140, height: 84)
    {"" if no_hl else "drawHighlighter(ctx, hlRect, prog: clamp01((t - 0.25) / 0.55), color: yellowSticky, alpha: 0.56)"}
    _ = drawAnimatedCounter(ctx, from: 0.0, to: {sp["val"]:.2f}, prefix: "{swift_str(sp["prefix"])}", suffix: "{swift_str(sp["suffix"])}", decimals: {sp["decimals"]}, prog: clamp01((t - 0.15) / 1.15), x: rect.minX + 42, y: rect.midY + 38, size: {(84 if not is_short else 68) * fscale:.1f}, fontName: fontImpact, color: inkBlack)

    // Animierter Balken
    let barTrack = CGRect(x: rect.minX + 32, y: rect.midY - 36, width: rect.width - 64, height: 28)
    fillRounded(ctx, barTrack, radius: 9, fill: bgDark.copy(alpha: 0.45), stroke: paperEdge, lw: 1.2)
    let fillP = easeOut(clamp01((t - 0.35) / 1.0))
    let barW = max(18.0, (barTrack.width) * CGFloat({sp["barFrac"]:.3f}) * CGFloat(fillP))
    fillRounded(ctx, CGRect(x: barTrack.minX, y: barTrack.minY, width: barW, height: barTrack.height), radius: 9, fill: accentColor)

    _ = drawText(ctx, "{s1}", x: rect.minX + 32, y: rect.minY + 102, size: {(28 if not is_short else 22) * fscale:.1f}, fontName: fontDisplay, color: inkBlack)
    _ = drawText(ctx, "{s2}", x: rect.minX + 32, y: rect.minY + 62, size: {(21 if not is_short else 18) * fscale:.1f}, fontName: fontDisplay, color: inkMuted)
    ctx.restoreGState()
{sticky_code}    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: {bottom_y}, height: {ch_h}, globalT: globalT, beatT: t)"""

    # 3. GEGENÜBERSTELLUNG / FRAGE-DUELL (A vs B)
    elif vtype == "duel_cards":
        gap = 28.0
        half_w = (card_w - gap) * 0.5
        ly0 = card_y + 40.0
        lh = card_h - 60.0

        def lines_swift(arr, x_expr, base_y_expr):
            return "\n".join(
                f'    _ = drawText(ctx, "{swift_str(ln)}", x: {x_expr}, y: {base_y_expr} - {li * 32:.1f}, size: {22 if not is_short else 19}, fontName: fontDisplay, color: inkBlack)'
                for li, ln in enumerate(arr)
            )

        l_code = lines_swift(sp["leftLines"], f"{card_x + 22:.1f}", f"{ly0 + lh - 110:.1f}")
        r_code = lines_swift(sp["rightLines"], f"{card_x + half_w + gap + 22:.1f}", f"{ly0 + lh - 110:.1f}")

        body = f"""    drawPrintBackground(ctx)
    let pL = easeBack(clamp01((t - 0.10) / 0.45))
    let pR = easeBack(clamp01((t - 0.55) / 0.45))
    let rL = CGRect(x: {card_x:.1f}, y: {ly0:.1f}, width: {half_w:.1f}, height: {lh:.1f})
    let rR = CGRect(x: {card_x + half_w + gap:.1f}, y: {ly0:.1f}, width: {half_w:.1f}, height: {lh:.1f})

    ctx.saveGState(); ctx.setAlpha(CGFloat(clamp01(pL)))
    drawPaperCard(ctx, rL, radius: 14, fill: paperCream, stroke: redMarker, lw: 2.4, shadow: 10)
    fillRounded(ctx, CGRect(x: rL.minX + 16, y: rL.maxY - 50, width: rL.width - 32, height: 32), radius: 7, fill: redMarker)
    _ = drawText(ctx, "RISIKO / FRAGE", x: rL.midX, y: rL.maxY - 40, size: 13, fontName: fontMono, color: paperCream, centered: true)
{l_code}
    ctx.restoreGState()

    ctx.saveGState(); ctx.setAlpha(CGFloat(clamp01(pR)))
    drawPaperCard(ctx, rR, radius: 14, fill: paperCream, stroke: greenOk, lw: 2.4, shadow: 10)
    fillRounded(ctx, CGRect(x: rR.minX + 16, y: rR.maxY - 50, width: rR.width - 32, height: 32), radius: 7, fill: greenOk)
    _ = drawText(ctx, "GEGENTHESE", x: rR.midX, y: rR.maxY - 40, size: 13, fontName: fontMono, color: paperCream, centered: true)
{r_code}
    ctx.restoreGState()

    drawWordPopBadge(ctx, text: "VS ?", center: CGPoint(x: {card_x + card_w * 0.5:.1f}, y: {ly0 + lh * 0.5:.1f}), globalT: globalT, cue: 0.75, fill: yellowSticky, textColor: inkBlack, size: 18)
    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: {bottom_y}, height: {ch_h}, globalT: globalT, beatT: t)"""

    # 4. SYSTEM- / ABLAUF-DIAGRAMM (3 verbundene Boxen + Animierte Pfeile)
    elif vtype == "flow_diagram":
        box_w = (card_w - 64.0) / 3.0 if not is_short else (card_w - 40.0) / 3.0
        box_gap = 32.0 if not is_short else 20.0
        show_hdr = sp["showHdr"]
        box_h = (255.0 if not show_hdr else 220.0) if not is_short else 195.0
        top_y = card_y + card_h - 86.0
        box_y = (top_y - box_h - 48.0) if show_hdr else (card_y + (card_h - box_h) * 0.5)

        node_blocks = []
        arrow_blocks = []
        for ni, (t0_raw, t1_raw) in enumerate(sp["nodes"]):
            nx = card_x + ni * (box_w + box_gap)
            ny = box_y + (26.0 if ni == 1 else 0.0)
            t0, t1 = swift_str(t0_raw), swift_str(t1_raw)
            col_name = ["accentColor", "inkBlack", "greenOk"][ni % 3]
            delay = 0.15 + ni * 0.45
            sub_line = f'\n        _ = drawText(ctx, "{t1}", x: r{ni}.midX, y: r{ni}.midY - 26, size: {16 if not is_short else 14}, fontName: fontDisplay, color: inkMuted, centered: true)' if t1.strip() else ""
            node_blocks.append(f"""    let p{ni} = easeBack(clamp01((t - {delay:.2f}) / 0.42))
    if p{ni} > 0.01 {{
        let r{ni} = CGRect(x: {nx:.1f}, y: {ny:.1f}, width: {box_w:.1f}, height: {box_h:.1f})
        ctx.saveGState(); ctx.setAlpha(CGFloat(clamp01(p{ni})))
        drawPaperCard(ctx, r{ni}, radius: 13, fill: paperCream, stroke: inkBlack, lw: 2.2, shadow: 10)
        fillRounded(ctx, CGRect(x: r{ni}.minX + 14, y: r{ni}.maxY - 44, width: 34, height: 28), radius: 7, fill: {col_name})
        _ = drawText(ctx, "{ni + 1}", x: r{ni}.minX + 31, y: r{ni}.maxY - 36, size: 15, fontName: fontImpact, color: paperCream, centered: true)
        _ = drawText(ctx, "{t0}", x: r{ni}.midX, y: r{ni}.midY + {10 if t1.strip() else -4}, size: {22 if not is_short else 18}, fontName: fontDisplay, color: inkBlack, centered: true){sub_line}
        ctx.restoreGState()
    }}""")
            if ni < 2:
                x_from = nx + box_w + 2.0
                y_from = ny + box_h * 0.5
                nx_next = card_x + (ni + 1) * (box_w + box_gap) - 2.0
                ny_next = (box_y + (26.0 if (ni + 1) == 1 else 0.0)) + box_h * 0.5
                arrow_blocks.append(
                    f'    drawTrimArrow(ctx, from: CGPoint(x: {x_from:.1f}, y: {y_from:.1f}), to: CGPoint(x: {nx_next:.1f}, y: {ny_next:.1f}), prog: clamp01((t - {delay + 0.30:.2f}) / 0.35), color: accentColor, width: 3.2, bend: 14)'
                )

        flow_sticky = "" if not sp.get("showSticky") else f'    drawStickyNote(ctx, tag: "SYSTEM", lines: ["{swift_str(tag)}"], rect: CGRect(x: {card_x + card_w - 200:.1f}, y: {card_y:.1f}, width: 185, height: 84), prog: clamp01((t - 1.35) / 0.4), tilt: -0.025)\n'
        hdr_swift = "" if not show_hdr else f"""    let hdrR = CGRect(x: {card_x:.1f}, y: {top_y:.1f}, width: {card_w:.1f}, height: 70)
    drawPaperCard(ctx, hdrR, radius: 12, fill: paperCream, stroke: paperEdge, lw: 1.8, shadow: 8)
    _ = drawText(ctx, "{swift_str(sp["headTxt"])}", x: hdrR.midX, y: hdrR.midY - 8, size: {25 if not is_short else 20}, fontName: fontDisplay, color: inkBlack, centered: true)
"""
        body = f"""    drawPrintBackground(ctx)
{hdr_swift}{chr(10).join(node_blocks)}
{chr(10).join(arrow_blocks)}
{flow_sticky}    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: {bottom_y}, height: {ch_h}, globalT: globalT, beatT: t)"""

    # 5. ANIMIERTER ABONNIEREN-BUTTON MIT CURSOR-KLICK
    elif vtype == "subscribe_cta":
        s1 = swift_str(sp["s1"])
        s2 = swift_str(sp["s2"])
        body = f"""    drawPrintBackground(ctx)
    let rect = CGRect(x: {card_x:.1f}, y: {card_y:.1f}, width: {card_w:.1f}, height: {card_h:.1f})
    let p = easeOut(clamp01(t / 0.35))
    ctx.saveGState(); ctx.setAlpha(CGFloat(p))
    drawPaperCard(ctx, rect, radius: 16, fill: paperCream, stroke: inkBlack, lw: 2.4, shadow: 12)
    _ = drawText(ctx, "{s1}", x: rect.midX, y: rect.maxY - 96, size: {28 if not is_short else 22}, fontName: fontDisplay, color: inkBlack, centered: true)
    _ = drawText(ctx, "{s2}", x: rect.midX, y: rect.maxY - 140, size: {22 if not is_short else 18}, fontName: fontDisplay, color: inkMuted, centered: true)

    let clicked = t >= 1.15
    let btnCol = clicked ? greenOk : redMarker
    let btnTxt = clicked ? "✓ ABONNIERT" : "ABONNIEREN"
    let btnR = CGRect(x: rect.midX - 155, y: rect.midY - 60, width: 310, height: 74)
    let bounce = clicked ? CGFloat(1.0 + 0.08 * sin(clamp01((t - 1.15) / 0.25) * .pi)) : 1.0
    ctx.saveGState()
    ctx.translateBy(x: btnR.midX, y: btnR.midY); ctx.scaleBy(x: bounce, y: bounce)
    fillRounded(ctx, CGRect(x: -155, y: -37, width: 310, height: 74), radius: 16, fill: btnCol, stroke: inkBlack, lw: 2.2)
    _ = drawText(ctx, btnTxt, x: 0, y: -12, size: 28, fontName: fontImpact, color: paperCream, centered: true)
    ctx.restoreGState()

    if clicked {{
        drawAccentBurst(ctx, x: btnR.maxX + 26, y: btnR.maxY - 10, scale: CGFloat(easeBack((t - 1.15) / 0.35)), globalT: globalT)
    }}
    let curP = easeInOut(clamp01((t - 0.35) / 0.70))
    let curPos = CGPoint(x: lerp(rect.minX + 80, btnR.midX + 40, curP), y: lerp(rect.minY + 40, btnR.midY - 10, curP))
    drawCursor(ctx, pos: curPos, clickProg: clicked ? clamp01((t - 1.15) / 0.25) : 0.0)
    ctx.restoreGState()
    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: {bottom_y}, height: {ch_h}, globalT: globalT, beatT: t)"""

    # 6. FAKTEN-KARTE MIT TEXTMARKER + STEMPEL (Standard-Visual)
    else:
        q_arr = ", ".join(f'"{swift_str(l)}"' for l in sp["lines"])
        q_stamp = "" if no_stamps else f'    drawRubberStamp(ctx, text: "FAKT", center: CGPoint(x: {card_x + card_w - 115:.1f}, y: {card_y + 76:.1f}), angle: 0.08, prog: clamp01((t - 1.10) / 0.35))\n'
        body = f"""    drawPrintBackground(ctx)
    drawQuoteHighlightCard(
        ctx,
        lines: [{q_arr}],
        highlightIdx: {sp["highlightIdx"]},
        source: "{swift_str(sp["source"])}",
        rect: CGRect(x: {card_x:.1f}, y: {card_y:.1f}, width: {card_w:.1f}, height: {card_h:.1f}),
        prog: clamp01(t / 0.40),
        hlProg: {"0.0" if no_hl else "clamp01((t - 0.55) / 0.75)"}
    )
{q_stamp}    drawCharacterPose(ctx, pose: "{pose}", cx: {cx}, bottomY: {bottom_y}, height: {ch_h}, globalT: globalT, beatT: t)"""

    swift_code = f"""import Foundation
import CoreGraphics

func renderScene{pad}(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {{
{body}
}}
"""
    return swift_code, sp


def generate_swift_scene(pad, label, ch, is_short, cx, ch_h):
    return build_scene_code_and_spec(pad, label, ch, is_short, cx, ch_h)[0]
