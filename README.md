# AIonardo Studio

Erstelle eigene Erklärvideos direkt auf deinem Mac – **ohne Abo-Software**.
Aufgebaut nach dem Prinzip **„Technik teilen, Stil schützen“**:

- **Öffentlich auf GitHub (`MIT`):** Das Werkzeug (Browser-Oberfläche, Video-Baukasten, automatischer Ton-Schnitt) + ein neutrales Beispiel-Video (`themes/demo/`).
- **Immer privat auf deinem Mac (`.gitignore`):** Dein eigener Stil (Farben, Charakter-Bilder, Banner, Regeln) und deine Videos (`brand/`, `regeln/`, `jobs/`) werden **nie** auf GitHub hochgeladen ([BRAND_NOTICE.md](BRAND_NOTICE.md)).

---

## So einfach startest du (2 Wege)

### Weg A: Mit Browser-Oberfläche (am einfachsten, ohne Terminal-Stress)
1. Repository herunterladen (`git clone https://github.com/Aionardo/aionardo-studio.git` oder als ZIP).
2. Im Ordner auf **`Studio starten.command`** doppelklicken – dein Browser öffnet die Studio-Oberfläche.
3. **Beim ersten Start (ca. 1 Minute):** Kanalname eingeben, dein **`avatar.png`** reinziehen (oder direkt über [Higgsfield](https://higgsfield.ai?fpr=ainardo) erstellen) und Look wählen (Hintergrund wird automatisch freigestellt).
4. **Für jedes Video:** Sprachaufnahme reinziehen → Szenen & passende Avatar-Posen prüfen (fehlende Haltungen direkt mit Referenz-Prompt über [Higgsfield](https://higgsfield.ai?fpr=ainardo) erzeugen & reinziehen) → **„Fertiges Video erstellen“** klicken → fertig. *(Weitere Posen & Farben kannst du auch jederzeit über „Avatar & Stil“ verwalten.)*

### Weg B: Direkt im Terminal
```bash
git clone https://github.com/Aionardo/aionardo-studio.git
cd aionardo-studio
./studio setup
./studio app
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
| `Studio starten.command` | Doppelklick-Starter für die Browser-Oberfläche | Ja |
| `studio` & `setup.sh` | Einfache Terminal-Befehle & Ein-Klick-Einrichtung | Ja |
| `app/` | Lokale Studio-Oberfläche im Browser (läuft nur bei dir) | Ja |
| `editorial/` & `scripts/` | Die eigentliche Video- & Audio-Technik | Ja |
| `themes/demo/` & `examples/demo/` | Neutrales Beispiel-Design zum sofortigen Testen | Ja |
| `brand/` *(außer Vorlagen)* | **Dein Stil:** Farben, Charakter-Posen, Banner, Sounds | **Nein (privat)** |
| `jobs/` & `regeln/` | **Deine Projekte:** Aufnahmen, fertige Videos, eigene Regeln | **Nein (privat)** |

---

## Voraussetzungen & Lizenz

- **System:** macOS (benötigt `swiftc`, `ffmpeg` und Python 3; `./studio setup` prüft und richtet fehlende Python-Pakete automatisch in `.venv` ein).
- **Lizenz:** Code & Demo unter **MIT License** ([LICENSE](LICENSE)) · eigene Marke, Charakter-Bilder & Videos unter **All Rights Reserved** ([BRAND_NOTICE.md](BRAND_NOTICE.md)).
