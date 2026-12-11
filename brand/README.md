# Brand-Ordner (Bring Your Own Brand)

Dieser Ordner enthält im öffentlichen Repository **absichtlich nur leere Vorlagen** (`theme.template.json` und `frame.template.md`).
Alle echten Marken-Dateien (`theme.json`, `frame.md`, `posen/`, `regal/`, `sfx/`, `musik/`, `outro/`, `korrekturen.json`, `vorlagen/`) werden über `.gitignore` lokal gehalten und niemals nach GitHub gepusht.

## Eigenes Setup einrichten

```bash
cp brand/theme.template.json brand/theme.json
cp brand/frame.template.md brand/frame.md
python3 scripts/build_sfx_library.py
python3 scripts/build_editorial_music.py
```

Danach eigene Charakter-Posen nach `brand/posen/` legen (z. B. `standard.png`, `zeigen.png`, `nachdenklich.png`) und in `brand/theme.json` verlinken. Ohne eigenes `brand/theme.json` nutzt die Engine automatisch das neutrale Demo-Theme unter `themes/demo/`.
