#!/usr/bin/env python3
"""
Lokale Regel-Speicherung (regeln/video_regeln.md & regeln/regeln.json)
sowie Video-Anpassungs-Chat über Google Gemini 4 Neon & Anthropic Claude Opus 5.5.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES_DIR = os.path.join(ROOT, "regeln")
RULES_MD = os.path.join(RULES_DIR, "video_regeln.md")
RULES_JSON = os.path.join(RULES_DIR, "regeln.json")
KEYS_FILE = os.path.join(ROOT, "brand", "ai_keys.json")

AI_MODELS = [
    {"id": "gemini-4-neon", "label": "Gemini Neon", "provider": "gemini"},
    {"id": "claude-opus-5-5", "label": "Claude Opus 5.5", "provider": "anthropic"},
]


def load_rules():
    default = {"rules": [], "prefs": {}}
    if os.path.isfile(RULES_JSON):
        try:
            data = json.load(open(RULES_JSON, encoding="utf-8"))
            if isinstance(data, dict):
                default["rules"] = [str(r).strip() for r in (data.get("rules") or []) if str(r).strip()]
                default["prefs"] = dict(data.get("prefs") or {})
        except Exception:
            pass
    return default


def save_rules(data):
    os.makedirs(RULES_DIR, exist_ok=True)
    clean_rules = []
    seen = set()
    for r in data.get("rules") or []:
        t = str(r).strip().lstrip("-• ").strip()
        k = t.lower()
        if t and k not in seen:
            seen.add(k)
            clean_rules.append(t)
    out = {"rules": clean_rules, "prefs": dict(data.get("prefs") or {})}
    with open(RULES_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    md_lines = [
        "# Automatische Video-Regeln (bleiben privat)",
        "",
        "Alle Rückmeldungen aus dem Studio-Chat werden hier gespeichert und automatisch auf jedes neue Video angewendet.",
        "",
    ]
    if clean_rules:
        for r in clean_rules:
            md_lines.append(f"- {r}")
    else:
        md_lines.append("- *(Noch keine eigenen Regeln gespeichert.)*")
    prefs = out["prefs"]
    if prefs:
        md_lines.extend(["", "## Aktive Grundeinstellungen", ""])
        for k, v in prefs.items():
            md_lines.append(f"- `{k}`: `{v}`")
    with open(RULES_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")
    return out


def add_rules(new_rules, pref_updates=None):
    cur = load_rules()
    cur["rules"].extend(new_rules or [])
    if pref_updates and isinstance(pref_updates, dict):
        for k, v in pref_updates.items():
            if v is None:
                cur["prefs"].pop(k, None)
            else:
                cur["prefs"][k] = v
    return save_rules(cur)


def delete_rule_at(idx):
    cur = load_rules()
    if 0 <= idx < len(cur["rules"]):
        removed = cur["rules"].pop(idx).lower()
        # Passende Pref wieder zurücksetzen, falls keine verbleibende Regel sie trägt
        if "stempel" in removed:
            cur["prefs"].pop("noStamps", None)
        if "notiz" in removed or "sticky" in removed:
            cur["prefs"].pop("noStickyNotes", None)
        if "marker" in removed or "textmarker" in removed:
            cur["prefs"].pop("noHighlighter", None)
        if "schrift" in removed:
            cur["prefs"].pop("fontScale", None)
        if "chart" in removed or "diagramm" in removed or "fakten" in removed:
            cur["prefs"].pop("defaultVisual", None)
        if "weniger text" in removed or "schlagworte" in removed:
            cur["prefs"].pop("minimalText", None)
        if "wiederholung" in removed:
            cur["prefs"].pop("dedupeLabels", None)
        return save_rules(cur)
    return cur


def _read_dotenv():
    vals = {}
    for fn in (".env", ".env.local"):
        p = os.path.join(ROOT, fn)
        if not os.path.isfile(p):
            continue
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def load_api_keys():
    keys = {"gemini": "", "anthropic": ""}
    if os.path.isfile(KEYS_FILE):
        try:
            d = json.load(open(KEYS_FILE, encoding="utf-8"))
            keys["gemini"] = (d.get("gemini") or "").strip()
            keys["anthropic"] = (d.get("anthropic") or "").strip()
        except Exception:
            pass
    env_file = _read_dotenv()
    keys["gemini"] = keys["gemini"] or os.environ.get("GEMINI_API_KEY", "").strip() or env_file.get("GEMINI_API_KEY", "").strip()
    keys["anthropic"] = keys["anthropic"] or os.environ.get("ANTHROPIC_API_KEY", "").strip() or env_file.get("ANTHROPIC_API_KEY", "").strip()
    return keys


def save_api_keys(gemini_key=None, anthropic_key=None):
    cur = load_api_keys()
    if gemini_key is not None:
        cur["gemini"] = gemini_key.strip()
    if anthropic_key is not None:
        cur["anthropic"] = anthropic_key.strip()
    os.makedirs(os.path.dirname(KEYS_FILE), exist_ok=True)
    with open(KEYS_FILE, "w", encoding="utf-8") as f:
        json.dump(cur, f, indent=2)
    try:
        os.chmod(KEYS_FILE, 0o600)
    except OSError:
        pass
    return {"geminiConfigured": bool(cur["gemini"]), "anthropicConfigured": bool(cur["anthropic"])}


def key_status():
    k = load_api_keys()
    return {
        "geminiConfigured": bool(k["gemini"]),
        "anthropicConfigured": bool(k["anthropic"]),
        "models": AI_MODELS,
    }


def _extract_json_block(txt):
    txt = (txt or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, re.S)
    if m:
        txt = m.group(1)
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end > start:
        return json.loads(txt[start:end + 1])
    return {"reply": txt}


def call_gemini_neon(api_key, system_prompt, user_prompt):
    payload = {
        "model": "gemini-4-neon",
        "system_instruction": system_prompt,
        "input": user_prompt,
        "response_mime_type": "application/json",
    }
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    texts = []
    for step in raw.get("steps") or []:
        if step.get("type") == "model_output":
            for c in step.get("content") or []:
                if c.get("type") == "text" and c.get("text"):
                    texts.append(c["text"])
    if not texts:
        for out in raw.get("outputs") or []:
            if isinstance(out, dict) and out.get("text"):
                texts.append(out["text"])
    return _extract_json_block("\n".join(texts))


def call_claude_opus_55(api_key, system_prompt, user_prompt):
    payload = {
        "model": "claude-opus-5-5",
        "max_tokens": 4096,
        "system": system_prompt,
        "messages": [{"role": "user", "content": user_prompt}],
    }
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    texts = [c.get("text", "") for c in (raw.get("content") or []) if c.get("type") == "text"]
    return _extract_json_block("\n".join(texts))


def _generalize_rule(msg):
    """Entfernt Kapitelnummern und konkrete 'z. B.'-Beispiele, damit Regeln immer fürs ganze Video gelten."""
    cleaned = re.sub(r"\b(?:in\s+|bei\s+)?(?:kapitel|szene)\s*\d+\b[:,]?\s*", "", msg.strip(), flags=re.I)
    cleaned = re.sub(r"\b(?:z\.?\s*b\.?|zum beispiel)\b.*$", "", cleaned, flags=re.I).strip(" ,.;:-")
    cleaned = re.sub(r"^(?:sehe ich|sieht man|gibt es|ist da)\s+", "", cleaned, flags=re.I).strip()
    if len(cleaned) < 8:
        return ""
    return cleaned[0].upper() + cleaned[1:] + ("." if not cleaned.endswith((".", "!", "?")) else "")


def detect_local_feedback_and_edits(message, chapters):
    """Erkennt Kritik/Regeln allgemein für alle Videos sowie direkte Kapitel-Befehle."""
    t = (message or "").strip()
    tl = t.lower()
    new_rules = []
    pref_updates = {}
    chapter_updates = []

    is_feedback = any(
        w in tl for w in (
            "gefällt", "gefaellt", "nicht", "kein", "keine", "nie", "immer",
            "stört", "stoert", "weg", "ohne", "zu klein", "zu groß", "zu gross",
            "lieber", "regel", "künftig", "kuenftig", "merk", "nächsten", "naechsten",
            "viel text", "weniger text", "mal vor", "doppelt", "wiederhol", "kürzer", "kuerzer",
        )
    )

    if any(w in tl for w in ("viel text", "zu viel", "weniger text", "kürzer", "kuerzer", "gar nicht angezeigt", "garnicht angezeigt", "nicht angezeigt")):
        pref_updates["minimalText"] = True
        new_rules.append("Weniger Text auf Grafiken & Karten (nur kurze Schlagworte statt ganzer Sätze).")

    if any(w in tl for w in ("mal vor", "doppelt", "wiederhol", "zweimal", "dreimal", "mehrfach", "3 mal", "2 mal")):
        pref_updates["dedupeLabels"] = True
        new_rules.append("Keine Wort-Wiederholungen innerhalb einer Szene (Überschrift, Badge und Notiz müssen sich unterscheiden).")

    neg = any(n in tl for n in ("kein", "ohne", "weg", "nie", "entfern", "stört", "stoert", "nicht"))
    if "stempel" in tl and neg:
        pref_updates["noStamps"] = True
        new_rules.append("Keine Stempel mehr auf Diagrammen oder Karten einblenden.")
    elif "mit stempel" in tl or "stempel wieder" in tl:
        pref_updates["noStamps"] = False

    if any(w in tl for w in ("notiz", "sticky", "zettel")) and neg:
        pref_updates["noStickyNotes"] = True
        new_rules.append("Keine gelben Sticky-Notizen einblenden.")

    if any(w in tl for w in ("marker", "textmarker", "markierung")) and neg:
        pref_updates["noHighlighter"] = True
        new_rules.append("Keine gelben Textmarker-Streifen verwenden.")

    if "schrift" in tl and any(w in tl for w in ("größ", "groess", "zu klein", "lesbar")):
        pref_updates["fontScale"] = 1.18
        new_rules.append("Texte auf Grafiken und Karten größer darstellen.")
    elif "schrift" in tl and any(w in tl for w in ("klein", "kompakt", "zu groß", "zu gross")):
        pref_updates["fontScale"] = 0.88
        new_rules.append("Texte auf Grafiken etwas kompakter und kleiner darstellen.")

    if any(w in tl for w in ("immer diagramm", "nur diagramm", "mehr diagramm", "ablaufdiagramm")):
        if not any(f"kapitel {k}" in tl for k in range(1, 20)):
            pref_updates["defaultVisual"] = "flow_diagram"
            new_rules.append("Bevorzugt Ablauf-Diagramme für erklärende Szenen nutzen.")
    elif any(w in tl for w in ("immer chart", "mehr chart", "immer kurve")):
        if not any(f"kapitel {k}" in tl for k in range(1, 20)):
            pref_updates["defaultVisual"] = "chart_line"
            new_rules.append("Bevorzugt Kurven-Charts einsetzen, sobald Zahlen vorkommen.")

    # Gezieltes Kapitel-Update nur, wenn Nutzer explizit eine Grafik/Pose für dieses Kapitel nennt
    m_ch = re.search(r"(?:kapitel|szene)\s*(\d+)", tl)
    if m_ch and chapters:
        idx = int(m_ch.group(1)) - 1
        if 0 <= idx < len(chapters):
            upd = {"idx": idx}
            if any(w in tl for w in ("kurve", "chart", "verlauf")):
                upd["visualType"] = "chart_line"
            elif any(w in tl for w in ("diagramm", "ablauf", "prozess", "pfeil")):
                upd["visualType"] = "flow_diagram"
            elif any(w in tl for w in ("zahl", "balken", "prozent")):
                upd["visualType"] = "stat_bars"
            elif any(w in tl for w in ("duell", "vergleich", "gegenüber", "gegenueber")):
                upd["visualType"] = "duel_cards"
            elif any(w in tl for w in ("fakten", "zitat", "karte")):
                upd["visualType"] = "quote_highlight"
            elif any(w in tl for w in ("abo", "abonnier")):
                upd["visualType"] = "subscribe_cta"

            for pid in ("nachdenklich", "zeigen", "schulterzucken", "daumen_hoch", "standard"):
                if pid in tl or pid.replace("_", " ") in tl:
                    upd["pose"] = pid
            if len(upd) > 1:
                chapter_updates.append(upd)

    if is_feedback and not new_rules and len(t) >= 8:
        gen = _generalize_rule(t)
        if gen:
            new_rules.append(gen)

    return {
        "new_rules": new_rules,
        "pref_updates": pref_updates,
        "chapter_updates": chapter_updates,
    }


def _compile_check_job(jdir):
    """Testet, ob Swift-Code sauber kompiliert (nur unter macOS mit Xcode Tools)."""
    import platform_tools
    swiftc = platform_tools.find_swiftc()
    if not swiftc:
        return False, "Direkte Swift-Code-Szenen werden nur unter macOS unterstützt (auf Windows nutzt AIonardo die Python-Render-Engine)."
    core = os.path.join(ROOT, "editorial/engine/Core.swift")
    main = os.path.join(ROOT, "editorial/engine/main.swift")
    tl = os.path.join(jdir, "timeline.swift")
    scenes = sorted(
        os.path.join(jdir, "scenes", f)
        for f in os.listdir(os.path.join(jdir, "scenes"))
        if f.endswith(".swift")
    )
    res = subprocess.run(
        [swiftc, "-parse", core, tl, *scenes, main],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    return res.returncode == 0, (res.stderr or res.stdout or "")[-600:]


def run_studio_chat(model_id, message, job_name, fmt, chapters):
    rules_state = load_rules()
    keys = load_api_keys()
    provider = "anthropic" if "claude" in (model_id or "").lower() else "gemini"
    api_key = keys.get(provider, "")

    api_cheatsheet = ""
    cs_path = os.path.join(ROOT, "editorial/API_CHEATSHEET.md")
    if os.path.isfile(cs_path):
        api_cheatsheet = open(cs_path, encoding="utf-8").read()

    if not api_key:
        local = detect_local_feedback_and_edits(message, chapters)
        saved_state = add_rules(local["new_rules"], local["pref_updates"]) if (local["new_rules"] or local["pref_updates"]) else rules_state
        parts = []
        if local["new_rules"]:
            parts.append("Als dauerhafte Regel in `regeln/video_regeln.md` gespeichert: „" + "; ".join(local["new_rules"]) + "“")
        if local["chapter_updates"]:
            parts.append(f"{len(local['chapter_updates'])} Kapitel direkt angepasst.")
        if not parts:
            parts.append("Für freie KI-Anpassungen (z. B. eigene Swift-Grafiken & Detailänderungen) trage oben rechts beim Chat deinen Gemini- oder Anthropic-API-Schlüssel ein. Feedback/Regeln wie „Keine Stempel mehr“ speichere ich auch jetzt schon direkt!")
        return {
            "ok": True,
            "mode": "local",
            "reply": " ".join(parts),
            "savedRules": local["new_rules"],
            "prefUpdates": local["pref_updates"],
            "chapterUpdates": local["chapter_updates"],
            "customSwiftScenes": [],
            "rules": saved_state["rules"],
            "prefs": saved_state["prefs"],
        }

    # Aktuelle Swift-Szenen einlesen, damit das KI-Modell sie exakt verbessern/umcoden kann
    scene_sources = {}
    if job_name:
        sdir = os.path.join(ROOT, "jobs", job_name, "scenes")
        if os.path.isdir(sdir):
            for fn in sorted(os.listdir(sdir)):
                if fn.endswith(".swift"):
                    scene_sources[fn] = open(os.path.join(sdir, fn), encoding="utf-8").read()

    system_prompt = (
        "Du bist der Video-Regie-Assistent für ein lokales Swift/CoreGraphics Erklärvideo-Studio.\n"
        "Du antwortest IMMER als reines JSON-Objekt mit diesen optionalen Feldern:\n"
        "{\n"
        '  "reply": "Kurze, freundliche deutsche Antwort an den Nutzer",\n'
        '  "new_rules": ["Klare allgemeine Regel auf Deutsch, falls dem Nutzer etwas nicht gefällt oder er sich ein Muster für künftige Videos wünscht — sonst []"],\n'
        '  "pref_updates": {"minimalText": true/false, "dedupeLabels": true/false, "noStamps": true/false, "noStickyNotes": true/false, "noHighlighter": true/false, "fontScale": 1.0, "defaultVisual": "chart_line|flow_diagram|stat_bars|duel_cards|quote_highlight|subscribe_cta"},\n'
        '  "chapter_updates": [{"idx": 0, "visualType": "...", "pose": "...", "text": "..."}],\n'
        '  "custom_swift_scenes": [{"idx": 0, "code": "import Foundation\\nimport CoreGraphics\\n\\nfunc renderScene00(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) { ... }"}]\n'
        "}\n\n"
        "WICHTIGE REGELN:\n"
        "1. Wenn dem Nutzer IRGENDETWAS nicht gefällt oder er eine Vorgabe nennt (z. B. ‚das gefällt mir nicht‘, ‚zu viel Text‘, ‚ohne Stempel‘, ‚größere Charts‘), MUSST du daraus sofort eine präzise Regel in `new_rules` formulieren (damit sie dauerhaft in `regeln/video_regeln.md` für alle nächsten Videos landet) UND passende `pref_updates` setzen.\n"
        "2. ABSTRAKT VERALLGEMEINERN: Nenne in `new_rules` NIEMALS konkrete Beispielwörter (z. B. ‚Jahrzehnt‘) oder einzelne Kapitelnummern (‚Kapitel 1‘) aus der Beschwerde des Nutzers — formuliere immer eine allgemeine Regel, die fürs ganze Video und alle nächsten Videos gilt.\n"
        "3. Wenn eine Szene individuell neu gecodet werden soll, nutze in `custom_swift_scenes` exakt den Funktionsnamen `renderScene{XX:02d}` und ausschließlich Funktionen aus der API-Referenz.\n"
        "4. `pref_updates` nur setzen, wenn sich ein globales Präferenz-Flag ändern soll.\n\n"
        f"BISHERIGE REGELN DES NUTZERS:\n{json.dumps(rules_state, ensure_ascii=False)}\n\n"
        f"COREGRAPHICS API-REFERENZ:\n{api_cheatsheet}"
    )

    user_prompt = json.dumps({
        "nachricht": message,
        "format": fmt,
        "aktuelle_kapitel": chapters,
        "aktuelle_swift_szenen": scene_sources,
    }, ensure_ascii=False)

    try:
        if provider == "anthropic":
            ai_res = call_claude_opus_55(api_key, system_prompt, user_prompt)
        else:
            ai_res = call_gemini_neon(api_key, system_prompt, user_prompt)
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8")[:240]
        except Exception:
            pass
        return {"ok": False, "message": f"KI-Anfrage fehlgeschlagen (HTTP {e.code}): {err_body}"}
    except Exception as e:
        return {"ok": False, "message": f"KI-Anfrage fehlgeschlagen: {e}"}

    new_rules = [str(r).strip() for r in (ai_res.get("new_rules") or []) if str(r).strip()]
    pref_updates = ai_res.get("pref_updates") or {}
    saved_state = add_rules(new_rules, pref_updates) if (new_rules or pref_updates) else rules_state

    return {
        "ok": True,
        "mode": model_id,
        "reply": ai_res.get("reply") or "Alles klar, ich habe deine Anpassung übernommen.",
        "savedRules": new_rules,
        "prefUpdates": pref_updates,
        "chapterUpdates": ai_res.get("chapter_updates") or [],
        "customSwiftScenes": ai_res.get("custom_swift_scenes") or [],
        "rules": saved_state["rules"],
        "prefs": saved_state["prefs"],
    }


def apply_rules_to_new_chapters(chapters, fmt):
    """Wendet gespeicherte Regeln aus regeln/video_regeln.md automatisch auf neue Videos an."""
    rules_state = load_rules()
    if not rules_state["rules"] or not chapters:
        return chapters
    keys = load_api_keys()
    provider = "gemini" if keys["gemini"] else ("anthropic" if keys["anthropic"] else "")
    if not provider:
        return chapters

    sys_p = (
        "Du passt geplante Video-Kapitel vorab automatisch an die festen Video-Regeln des Nutzers an.\n"
        'Antworte ausschließlich als JSON: {"chapter_updates": [{"idx": 0, "visualType": "...", "pose": "...", "text": "..."}]}.\n'
        "Ändere nur Felder, die durch die Regeln nötig sind. Erlaubte visualType: chart_line, stat_bars, duel_cards, flow_diagram, quote_highlight, subscribe_cta.\n"
        f"REGELN:\n" + "\n".join(f"- {r}" for r in rules_state["rules"])
    )
    usr_p = json.dumps({"format": fmt, "kapitel": chapters}, ensure_ascii=False)
    try:
        res = call_gemini_neon(keys["gemini"], sys_p, usr_p) if provider == "gemini" else call_claude_opus_55(keys["anthropic"], sys_p, usr_p)
        for upd in res.get("chapter_updates") or []:
            cidx = int(upd.get("idx", -1))
            if 0 <= cidx < len(chapters):
                for k in ("visualType", "pose", "text"):
                    if upd.get(k):
                        chapters[cidx][k] = str(upd[k])
    except Exception:
        pass
    return chapters


def apply_custom_swift_safely(jdir, custom_scenes):
    """Schreibt benutzerdefinierte KI-Swift-Szenen und prüft via swiftc -parse; rollt bei Fehler zurück."""
    if not custom_scenes:
        return True, [], ""
    sdir = os.path.join(jdir, "scenes")
    backups = {}
    changed_idxs = []
    for item in custom_scenes:
        idx = int(item.get("idx", -1))
        code = (item.get("code") or "").strip()
        if idx < 0 or f"func renderScene{idx:02d}" not in code:
            continue
        path = os.path.join(sdir, f"Scene{idx:02d}_Auto.swift")
        if os.path.isfile(path):
            backups[path] = open(path, encoding="utf-8").read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(code + "\n")
        changed_idxs.append(idx)

    if not changed_idxs:
        return True, [], ""
    ok, err = _compile_check_job(jdir)
    if not ok:
        for p, old_code in backups.items():
            with open(p, "w", encoding="utf-8") as f:
                f.write(old_code)
        for p_item in custom_scenes:
            path = os.path.join(sdir, f"Scene{int(p_item.get('idx', -1)):02d}_Auto.swift")
            if path not in backups and os.path.isfile(path):
                os.remove(path)
        return False, [], err
    return True, changed_idxs, ""
