# AIonardo Studio

Erstelle eigene Erklärvideos direkt auf deinem Computer (**Windows & macOS**) – **ohne Abo-Software**.
Aufgebaut nach dem Prinzip **„Technik teilen, Stil schützen“**:

- **Öffentlich auf GitHub (`MIT`):** Browser-Oberfläche, Python-/Swift-Render-Engine, automatischer Ton-Schnitt & neutrales Demo-Video (`themes/demo/`).
- **Immer privat auf deinem Computer (`.gitignore`):** Dein eigener Stil, dein Charakter (`brand/posen/`), deine API-Keys (`brand/ai_keys.json`), deine Regeln (`regeln/`) und deine Videos (`jobs/`) verlassen nie deinen Rechner ([BRAND_NOTICE.md](BRAND_NOTICE.md)).

---

## Installation auf Windows (Schritt für Schritt)

![AIonardo Studio auf Windows installieren](docs/anleitung_windows.png)

1. **Python 3 installieren (einmalig):**
   - Lade Python von [python.org/downloads](https://www.python.org/downloads/) herunter.
   - **Ganz wichtig:** Setze beim Start des Installers ganz unten den Haken bei **`Add python.exe to PATH`** und klicke auf **Install Now**.
2. **AIonardo herunterladen:**
   - Klicke hier auf GitHub oben rechts auf **`<> Code`** → **`Download ZIP`**.
   - Klicke mit der rechten Maustaste auf die heruntergeladene ZIP-Datei und wähle **„Alle extrahieren…“** *(alternativ: `git clone https://github.com/Aionardo/aionardo-studio.git`)*.
3. **Doppelklick auf `Studio starten.bat`:**
   - Öffne den entpackten Ordner und starte **`Studio starten.bat`**.
   - Falls Windows SmartScreen warnt: **„Weitere Informationen“ → „Trotzdem ausführen“**.
   - Beim allerersten Start richtet Studio automatisch `.venv`, alle Python-Pakete (`numpy`, `pillow`, `scipy`) und **FFmpeg** (`imageio-ffmpeg`) ein (~30 Sekunden) und öffnet dann direkt deinen Browser unter `http://127.0.0.1:4755/`.

---

## Installation auf macOS (Schritt für Schritt)

![AIonardo Studio auf macOS installieren](docs/anleitung_macos.png)

1. **Werkzeuge einmalig installieren:**
   - Öffne **Terminal** (`Cmd + Leertaste` → `Terminal`).
   - Falls [Homebrew](https://brew.sh) noch fehlt, einmal installieren – danach Python & FFmpeg laden:
     ```bash
     brew install python ffmpeg
     ```
   - *(Optional für die besonders schnelle native macOS-Engine)*:
     ```bash
     xcode-select --install
     ```
2. **AIonardo herunterladen:**
   - Klicke auf **`<> Code` → `Download ZIP`** und entpacke die ZIP im Finder per Doppelklick *(alternativ: `git clone https://github.com/Aionardo/aionardo-studio.git`)*.
3. **Doppelklick auf `Studio starten.command`:**
   - Starte im Ordner **`Studio starten.command`** *(falls macOS beim ersten Start nachfragt: Rechtsklick → **Öffnen** → **Öffnen**)*.
   - Beim ersten Start werden fehlende Python-Pakete automatisch in `.venv` eingerichtet und die Studio-Oberfläche öffnet sich im Browser (`http://127.0.0.1:4755/`).

<details>
<summary>Alternativ: Start über Terminal (Windows &amp; macOS)</summary>

```bash
git clone https://github.com/Aionardo/aionardo-studio.git
cd aionardo-studio
python3 setup.py      # auf Windows: python setup.py
python3 studio.py app # startet http://127.0.0.1:4755/
```

</details>

---

## So entsteht dein erstes Video (Windows & macOS)

![So entsteht dein Video im Studio](docs/anleitung_studio.png)

1. **Einmalig im Browser einrichten:** Kanalnamen eintippen, dein **`avatar.png`** reinziehen und Look wählen (Hintergrund wird automatisch freigestellt).
2. **Sprachaufnahme reinziehen:** `.m4a` / `.wav` / `.mp3` hochladen – Stille und Versprecher werden gekürzt und für jeden Abschnitt sofort die passende Avatar-Pose samt animiertem Chart oder Ablauf-Diagramm als Vorschau gezeigt. *(Fehlende Posen kannst du direkt in der 4-Schritte-Anleitung über [Higgsfield](https://higgsfield.ai?fpr=ainardo) erstellen & reinziehen.)*
3. **Fertig bauen & verfeinern:** Auf **„Fertiges Video erstellen“** klicken → fertig als `.mp4` (`16:9` oder `9:16`). Änderungswünsche kannst du jederzeit unten im Chat eingeben – Studio merkt sie sich automatisch als dauerhafte Regel in `regeln/video_regeln.md`.

---

## Ordner-Übersicht

| Datei / Ordner | Wofür es da ist | Auf GitHub? |
|---|---|---|
| `Studio starten.bat` | Doppelklick-Starter für Windows | Ja |
| `Studio starten.command` | Doppelklick-Starter für macOS | Ja |
| `studio.py` & `setup.py` | Plattformübergreifende Einrichtung & CLI | Ja |
| `docs/` | Bebilderte Installations- & Studio-Anleitungen | Ja |
| `app/` | Lokale Browser-Oberfläche (`127.0.0.1:4755`) | Ja |
| `editorial/` & `scripts/` | Python- & Swift-Render-Engine + Audio-Schnitt | Ja |
| `themes/demo/` & `examples/demo/` | Neutrales Beispiel-Design zum sofortigen Testen | Ja |
| `brand/` *(außer Vorlagen)* | **Dein Stil:** Farben, Posen, API-Keys, Sounds | **Nein (privat)** |
| `jobs/` & `regeln/` | **Deine Projekte:** Aufnahmen, Videos, Chat-Regeln | **Nein (privat)** |

---

## Voraussetzungen & Lizenz

- **System:** **Windows 10/11** (Python 3.10+ mit `Add python.exe to PATH`; FFmpeg & Python-Pakete werden automatisch installiert) oder **macOS** (`python`, `ffmpeg`, optional `xcode-select --install`).
- **Lizenz:** Code & Demo unter **MIT License** ([LICENSE](LICENSE)) · eigene Marke, Charakter-Bilder & Videos unter **All Rights Reserved** ([BRAND_NOTICE.md](BRAND_NOTICE.md)).
