# Editorial Studio — Technische Agenten-Regeln

> **Öffentliches Workflow-Dokument.** Persönliche Marken-Werte, Charakter-Assets, Stil-Prompts und Kanal-Playbooks gehören ausschließlich in die git-ignorierten Ordner `brand/` und `regeln/` (siehe `BRAND_NOTICE.md`).

## 1. Kern-Workflow (`editorial/render.sh`)

```bash
# 1. Demo-Szene testen (nutzt themes/demo/, falls kein brand/theme.json existiert)
bash editorial/render.sh demo scene 0
bash editorial/render.sh demo assemble

# 2. Eigenen Video-Job anlegen & Audio vorbereiten
bash editorial/render.sh new <job>
python3 scripts/audio_schnitt.py <raw_audio> --job <job>   # säubert + prep (-14 LUFS)

# 3. Einzelne Szene rendern & prüfen (~1,5 s -> cache/scene_XX.mp4 + cache/preview_XX.png)
bash editorial/render.sh <job> scene <idx>

# 4. Verlustfrei zusammenbauen + QA-Gate
bash editorial/render.sh <job> assemble
```

## 2. Token-Sparen & Arbeitsweise
1. **1 Datei pro Szene:** Jedes Kapitel liegt in `jobs/<job>/scenes/SceneXX_*.swift`.
2. **Minimal lesen:** Bei Änderungen nur `jobs/<job>/timeline.swift`, `editorial/API_CHEATSHEET.md` und die betroffene `SceneXX_*.swift` öffnen (`Core.swift` nur anfassen, wenn ein neues Shared-Primitive entsteht).
3. **Minimal rendern:** Einzelne Szenen via `bash editorial/render.sh <job> scene <idx>` rendern und `cache/preview_XX.png` prüfen. Erst am Schluss `assemble`.
4. **Sichere Technik vs. privater Stil:** Niemals private Assets, API-Keys oder persönliche Prompts in `editorial/`, `scripts/`, `themes/demo/` oder `examples/` ablegen. Alles Markenspezifische gehört nach `brand/` oder `regeln/` (beide per `.gitignore` ausgeschlossen).

## 3. Animations- & Grafikregeln (technisch)
- **Expliziter Farbraum:** Immer `sRGB`, `ffmpeg -nostdin -c:v libx264 -pix_fmt yuv420p`, niemals `AVAssetWriter` in sandboxes.
- **Konstante Charaktergröße in der Szene:** Kein `scaleBy` auf den Charakter, kein Schweben (`bottomY` fix), Übergänge mit Charakter idealerweise `whip_left`.
- **Freie Fläche & Haptik:** Mindestens 40 % ruhige Fläche, statt voller Textwände lieber Diagramme (`drawLineChart`, `drawQuadrantBoard`), Karten, Props (`drawRegalProp`) und präzise Wort-Akzente (`wordBeat`, `drawHighlighter`, `drawAnimatedCounter`).
