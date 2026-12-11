---
name: aionardo-studio
description: Einfacher Workflow für die lokale Swift/CoreGraphics/FFmpeg-Videopipeline über ./studio und setup.sh. Nutzen, wenn ein Nutzer das Studio einrichten, ein neues Video anlegen, Audio schneiden oder Szenen rendern möchte.
---

# AIonardo Studio Skill

Du steuerst die lokale Videoproduktion in diesem Repository über den Schnellstarter `./studio` (und `editorial/render.sh`).

## Erste Schritte (wenn noch nichts eingerichtet ist)
1. `./studio doctor` ausführen, um Swift, FFmpeg, Python und Assets zu prüfen (oder die lokale Oberfläche mit `./studio app` starten).
2. Falls etwas fehlt oder das Studio neu geklont wurde: `./studio setup` ausführen (legt `.venv`, `brand/theme.json` aus Vorlagen und lokale SFX/Musik an, ohne bestehende Marken-Dateien zu überschreiben) oder direkt über **`Studio starten.command`** Kanalname + `avatar.png` einrichten (`scripts/auto_cutout.py` stellt Posen automatisch frei).
3. Dem Nutzer alles in einfacher, laienfreundlicher Sprache erklären (auch auf `Studio starten.command` für die Browser-Oberfläche hinweisen).

## Standard-Ablauf für ein neues Video
1. **Projekt anlegen:** `./studio neu <job>` (oder `./studio neu <job> --short` für 9:16).
2. **Audio zuerst (falls der Nutzer eine Sprachaufnahme liefert):**
   - `./studio audio <datei> <job>` ausführen (schneidet Stille & Fehlstarts, glättet Pausen, mastert auf −14 LUFS).
   - Das Ergebnis `jobs/<job>/audio.m4a` vor dem Szenenbau prüfen/freigeben lassen.
3. **Szenen bauen & einzeln testen:**
   - Jede Szene als kurze Swift-Datei in `jobs/<job>/scenes/SceneXX_*.swift` anlegen (API: `editorial/API_CHEATSHEET.md`).
   - Immer nur die betroffene Szene rendern: `./studio vorschau <job> <idx>` und `jobs/<job>/cache/preview_XX.png` visuell prüfen.
4. **Video bauen:** `./studio bauen <job>` (rendert fehlende Segmente, mischt SFX/Musik und prüft per QA-Gate).

## Wichtige Regel: Technik öffentlich, Stil privat
- `brand/` (außer `README.md` und `*.template.*`), `regeln/`, `jobs/` und `.env` sind per `.gitignore` ausgeschlossen.
- Niemals private Marken-Assets, API-Keys oder fremde Prompts in `editorial/`, `scripts/`, `themes/demo/` oder `examples/` speichern.
