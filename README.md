# AIonardo Studio

Eine lokale Video- & Audio-Pipeline für Erklärvideos auf macOS (`Swift` + `CoreGraphics` + `Python` + `FFmpeg`) nach dem Prinzip **„Technik teilen, Stil schützen“**:

- **Öffentliche Technik (`MIT`):** Render-Engine (`editorial/`), Audio-Schnitt & Mastering (`scripts/`), QA-Gate, Ein-Klick-Setup und neutrales Demo-Theme (`themes/demo/`, `examples/demo/`).
- **Dein Stil bleibt privat (`.gitignore`):** Eigene Charakter-Posen, Farben, Schriften, Banner, Prompts, Regeln und Video-Jobs unter `brand/`, `regeln/` und `jobs/` werden **nie** nach GitHub hochgeladen ([BRAND_NOTICE.md](BRAND_NOTICE.md)).

---

## Start in 3 Befehlen (macOS)

```bash
git clone https://github.com/Aionardo/aionardo-studio.git
cd aionardo-studio
./studio setup
```

`./studio setup` prüft automatisch `swiftc` und `ffmpeg`, richtet bei Bedarf `.venv` (`numpy`, `pillow`, `scipy`) ein, legt deine lokalen Vorlagen in `brand/` an, erzeugt lokale Sound-Effekte/Musikbetten und rendert sofort das Demo-Video.

---

## Die wichtigsten Befehle (`./studio`)

| Befehl | Was passiert |
|---|---|
| `./studio` | Öffnet ein einfaches Auswahlmenü |
| `./studio setup` | Einmaliges Einrichten + Demo-Test (überschreibt keine bestehenden `brand/`-Daten) |
| `./studio doctor` | Prüft System, Python, Theme, SFX und Musik |
| `./studio demo --open` | Rendert die Demo-Szene und öffnet `examples/demo/outputs/final.mp4` |
| `./studio neu mein-video` | Legt ein neues 16:9-Video-Projekt an (`--short` für 9:16) |
| `./studio audio aufnahme.wav mein-video` | Entfernt Stille/Fehlstarts, glättet Pausen und mastert auf −14 LUFS |
| `./studio vorschau mein-video 0` | Rendert genau Szene 0 + erzeugt das 2×2-Vorschaubild `preview_00.png` |
| `./studio bauen mein-video` | Baut das fertige Video zusammen inkl. SFX, Musikbett & Qualitäts-Check |

---

## Eigenes Brand-Setup („Bring Your Own Style“)

Nach `./studio setup` liegen deine lokalen Konfigurationsdateien (automatisch per `.gitignore` geschützt) unter `brand/`:
1. Farben, Fonts und Posen-Ordner in `brand/theme.json` anpassen.
2. Eigene Charakter-PNGs nach `brand/posen/` legen (`standard.png`, `zeigen.png`, `nachdenklich.png`, …).
3. Sobald `brand/theme.json` existiert, nutzt `./studio` automatisch dein Theme statt `themes/demo/`.

---

## Architektur & Lizenz

| Pfad | Inhalt | Im Git? |
|---|---|---|
| `studio` & `setup.sh` | Schnellstarter & 1-Befehl-Einrichtung | Ja (MIT) |
| `.agents/skills/aionardo-studio/` | Agenten-Skill für Claude Code, Codex & Antigravity | Ja (MIT) |
| `editorial/` | Theme-gesteuerte Swift/CoreGraphics-Engine & QA-Gate | Ja (MIT) |
| `scripts/` | Audio-Schnitt, Mastering, Whisper-Transkript, SFX/Musik-Generatoren | Ja (MIT) |
| `themes/demo/` & `examples/demo/` | Neutrales Open-Source-Demo-Theme & Beispielprojekt | Ja (MIT) |
| `brand/` *(außer `*.template.*` & `README.md`)* | Dein Theme, Charakter, Posen, Banner, SFX, Musik, Outro | **Nein (`.gitignore`)** |
| `regeln/`, `redaktion/`, `jobs/`, `.env` | Persönliche Regeln, Redaktion, Aufnahmen, Videos, Keys | **Nein (`.gitignore`)** |

- Code, Engine, Skripte & Demo: **MIT License** ([LICENSE](LICENSE))
- Eigene Marke, Charakter-Assets, visueller Stil & Videos: **All Rights Reserved** ([BRAND_NOTICE.md](BRAND_NOTICE.md))
