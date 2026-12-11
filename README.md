# AIonardo Editorial Engine

Eine lokale, code-gesteuerte Video- & Audio-Pipeline für Erklärvideos auf macOS (Swift + CoreGraphics + Python + FFmpeg) – entworfen nach dem Prinzip **„Technik teilen, Stil schützen“**:

- **Öffentliche Technik (`MIT`):** Render-Engine (`editorial/`), Audio-Schnitt & Mastering (`scripts/`), Quality-Gates und das neutrale Demo-Theme (`themes/demo/`, `examples/demo/`).
- **Dein eigener Stil (`All Rights Reserved`, lokal per `.gitignore` geschützt):** Charakter-Posen, Farbpalette, Schriften, Prompts, SFX/Musik-Signatur, Kanal-Regeln und deine Video-Jobs liegen unter `brand/`, `regeln/` und `jobs/` und werden **nicht** nach GitHub gepusht. Mehr dazu in [BRAND_NOTICE.md](BRAND_NOTICE.md).

---

## Voraussetzungen (macOS)

- macOS Command Line Tools (`swiftc`, `git`)
- `ffmpeg` & `ffprobe` (`brew install ffmpeg`)
- Python 3 mit `numpy`, `pillow`, `scipy` (für Transkription optional `mlx-whisper`)

---

## Schnellstart mit der öffentlichen Demo

Klone das Repo und rendere die neutrale Demo-Szene (ohne fremde Marken-Assets):

```bash
bash editorial/render.sh demo scene 0
bash editorial/render.sh demo assemble
```

Das Ergebnis liegt unter `examples/demo/outputs/final.mp4`, das 2×2-Vorschaubild unter `examples/demo/cache/preview_00.png`.

---

## Eigenes Brand-Setup anlegen („Bring Your Own Style“)

1. Templates kopieren (beide Zieldateien sind über `.gitignore` automatisch lokal geschützt):
   ```bash
   cp brand/theme.template.json brand/theme.json
   cp brand/frame.template.md brand/frame.md
   ```
2. Lokale SFX & Musikbetten generieren (optional, landet ebenfalls im ignorierten `brand/`-Ordner):
   ```bash
   python3 scripts/build_sfx_library.py
   python3 scripts/build_editorial_music.py
   ```
3. Eigene Charakter-Posen nach `brand/posen/` legen (`standard.png`, `zeigen.png`, `nachdenklich.png`, …) und Farben/Fonts in `brand/theme.json` eintragen. Sobald `brand/theme.json` existiert, lädt `editorial/render.sh` automatisch dein Theme statt `themes/demo/`.
4. Neuen Video-Job starten:
   ```bash
   bash editorial/render.sh new mein-erstes-video
   python3 scripts/audio_schnitt.py rohaufnahme.wav --job mein-erstes-video
   bash editorial/render.sh mein-erstes-video scene 0
   bash editorial/render.sh mein-erstes-video assemble
   ```

---

## Architektur & Dateien

| Pfad | Inhalt | Im Git? |
|---|---|---|
| `editorial/render.sh` | Per-Scene Render-, Cache- & Assemble-CLI | Ja (MIT) |
| `editorial/engine/Core.swift` | Theme-gesteuerte CoreGraphics-Engine | Ja (MIT) |
| `editorial/engine/main.swift` | Frame-Renderer, Übergänge, SFX-Mixer | Ja (MIT) |
| `editorial/engine/qa_gate.py` | Code- & Media-Gates (Sync, Stillstand, LUFS) | Ja (MIT) |
| `scripts/` | Audio-Schnitt, Mastering, De-Plosiv, Whisper, SFX/Musik-Generatoren | Ja (MIT) |
| `themes/demo/` & `examples/demo/` | Neutrales Open-Source-Demo-Theme & Beispielprojekt | Ja (MIT) |
| `brand/` *(außer `*.template.*` & `README.md`)* | Dein Theme, Charakter, Posen, Prompts, SFX, Musik, Outro | **Nein (`.gitignore`)** |
| `regeln/`, `redaktion/`, `jobs/`, `.env` | Persönliche Regeln, Redaktion, Aufnahmen, Videos, Keys | **Nein (`.gitignore`)** |

---

## Lizenz

- Code, Engine, Skripte und Demo-Templates: **MIT License** ([LICENSE](LICENSE))
- Marke **AIonardo**, Charakter-Assets, eigener visueller Stil & Videos: **All Rights Reserved** ([BRAND_NOTICE.md](BRAND_NOTICE.md))
