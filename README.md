# AIonardo Studio

Erstelle eigene Erklärvideos direkt auf deinem Computer (Windows & macOS) – **ohne Abo-Software**.
Aufgebaut nach dem Prinzip **„Technik teilen, Stil schützen“**:

- **Öffentlich auf GitHub (`MIT`):** Das Werkzeug (Browser-Oberfläche, Video-Baukasten, automatischer Ton-Schnitt) + ein neutrales Beispiel-Video (`themes/demo/`).
- **Immer privat auf deinem Computer (`.gitignore`):** Dein eigener Stil (Farben, Charakter-Bilder, Banner, Regeln) und deine Videos (`brand/`, `regeln/`, `jobs/`) werden **nie** auf GitHub hochgeladen ([BRAND_NOTICE.md](BRAND_NOTICE.md)).

---

## So einfach startest du (2 Wege)

### Weg A: Mit Browser-Oberfläche (am einfachsten, ohne Terminal-Stress)
1. Repository herunterladen (`git clone https://github.com/Aionardo/aionardo-studio.git` oder als ZIP).
2. Doppelklick auf den Starter im Ordner:
   - **Windows:** **`Studio starten.bat`**
   - **macOS:** **`Studio starten.command`**
   Dein Browser öffnet automatisch die Studio-Oberfläche (beim ersten Start auf Windows richtet sich alles von selbst ein).
3. **Beim ersten Start (ca. 1 Minute):** Kanalname eingeben, dein **`avatar.png`** reinziehen (oder direkt über [Higgsfield](https://higgsfield.ai?fpr=ainardo) erstellen) und Look wählen (Hintergrund wird automatisch freigestellt).
4. **Für jedes Video:** Sprachaufnahme reinziehen → Szenen & passende Avatar-Posen prüfen (fehlende Haltungen direkt mit Referenz-Prompt über [Higgsfield](https://higgsfield.ai?fpr=ainardo) erzeugen & reinziehen) → **„Fertiges Video erstellen“** klicken → fertig. *(Weitere Posen & Farben kannst du auch jederzeit über „Avatar & Stil“ verwalten.)*

### Weg B: Direkt im Terminal
```bash
git clone https://github.com/Aionardo/aionardo-studio.git
cd aionardo-studio
python setup.py
python studio.py app
```

---

## So entsteht ein Video (3 Schritte)

1. **Einmalig einrichten:** Kanalname + dein `avatar.png` reinziehen (`scripts/auto_cutout.py` entfernt Hintergründe automatisch).
2. **Stimme reinziehen:** Sprachaufnahme hochladen — Stille, Pausen und Versprecher werden automatisch herausgeschnitten und auf YouTube-Lautstärke gebracht.
3. **Fertig:** Das Video (Querformat `16:9` oder Short `9:16`) wird mit Szenen, animierten Karten und Sound als `.mp4` gebaut und lässt sich direkt ansehen.

---

## Wo liegt was? (Ordner-Übersicht)

| Was du siehst | Wofür es da ist | Auf GitHub? |
|---|---|---|
| `Studio starten.bat` | Doppelklick-Starter für Windows | Ja |
| `Studio starten.command` | Doppelklick-Starter für macOS | Ja |
| `studio.py` & `setup.py` | Plattformübergreifende Einrichtung & CLI (Windows + macOS) | Ja |
| `app/` | Lokale Studio-Oberfläche im Browser (läuft nur bei dir) | Ja |
| `editorial/` & `scripts/` | Die eigentliche Video- & Audio-Technik | Ja |
| `themes/demo/` & `examples/demo/` | Neutrales Beispiel-Design zum sofortigen Testen | Ja |
| `brand/` *(außer Vorlagen)* | **Dein Stil:** Farben, Charakter-Posen, Banner, Sounds | **Nein (privat)** |
| `jobs/` & `regeln/` | **Deine Projekte:** Aufnahmen, fertige Videos, eigene Regeln | **Nein (privat)** |

---

## Voraussetzungen & Lizenz

- **System:** Windows 10/11 oder macOS (benötigt nur **Python 3.10+** — `setup.py` / `Studio starten.bat` richtet alle Pakete samt FFmpeg automatisch in `.venv` ein; auf macOS wird zusätzlich automatisch die native Swift-Engine genutzt, falls Xcode Tools installiert sind).
- **Lizenz:** Code & Demo unter **MIT License** ([LICENSE](LICENSE)) · eigene Marke, Charakter-Bilder & Videos unter **All Rights Reserved** ([BRAND_NOTICE.md](BRAND_NOTICE.md)).
