# Editorial Studio — Technische Agenten-Regeln

> **Öffentliches Workflow-Dokument.** Persönliche Marken-Werte, Charakter-Assets, Stil-Prompts und Kanal-Playbooks gehören ausschließlich in die git-ignorierten Ordner `brand/` und `regeln/` (siehe `BRAND_NOTICE.md`).

## 1. Einfacher Start über `./studio`

```bash
./studio doctor                      # System & Python prüfen
./studio setup                       # Einrichten & Demo testen (überschreibt nichts unter brand/)
./studio neu <job>                   # Neues 16:9-Projekt (oder --short für 9:16)
./studio audio <aufnahme.wav> <job>  # Audio säubern, schneiden & mastern
./studio vorschau <job> 0            # Einzelne Szene rendern + preview_00.png
./studio bauen <job>                 # Komplettes Video bauen + QA-Gate
```

*(Alle Detail-Befehle stehen weiterhin direkt in `editorial/render.sh`.)*

## 2. Token-Sparen & Arbeitsweise
1. **1 Datei pro Szene:** Jedes Kapitel liegt in `jobs/<job>/scenes/SceneXX_*.swift`.
2. **Minimal lesen:** Bei Änderungen nur `jobs/<job>/timeline.swift`, `editorial/API_CHEATSHEET.md` und die betroffene `SceneXX_*.swift` öffnen (`Core.swift` nur anfassen, wenn ein neues Shared-Primitive entsteht).
3. **Minimal rendern:** Einzelne Szenen via `./studio vorschau <job> <idx>` rendern und `cache/preview_XX.png` prüfen. Erst am Schluss `./studio bauen <job>`.
4. **Sichere Technik vs. privater Stil:** Niemals private Assets, API-Keys oder persönliche Prompts in `editorial/`, `scripts/`, `themes/demo/` oder `examples/` ablegen. Alles Markenspezifische gehört nach `brand/` oder `regeln/` (beide per `.gitignore` ausgeschlossen).

## 3. Animations- & Grafikregeln (technisch)
- **Expliziter Farbraum:** Immer `sRGB`, `ffmpeg -nostdin -c:v libx264 -pix_fmt yuv420p`, niemals `AVAssetWriter` in Sandboxes.
- **Konstante Charaktergröße in der Szene:** Kein `scaleBy` auf den Charakter, kein Schweben (`bottomY` fix), Übergänge mit Charakter idealerweise `whip_left`.
- **Freie Fläche & Haptik:** Mindestens 40 % ruhige Fläche, statt voller Textwände lieber Diagramme (`drawLineChart`, `drawQuadrantBoard`), Karten, Props (`drawRegalProp`) und präzise Wort-Akzente (`wordBeat`, `drawHighlighter`, `drawAnimatedCounter`).
