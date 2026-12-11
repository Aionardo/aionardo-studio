#!/usr/bin/env bash
set -euo pipefail

# =========================================================================
# AIonardo Studio — 1-Schritt-Einrichtung für macOS
# Prüft Werkzeuge, richtet bei Bedarf .venv + lokale SFX/Musik ein
# und startet einen ersten Demo-Test. Überschreibt NIE bestehende brand/-Daten!
# =========================================================================

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

NO_DEMO=0
ONLY_CHECK=0
for arg in "$@"; do
  case "$arg" in
    --no-demo) NO_DEMO=1 ;;
    --check)   ONLY_CHECK=1 ;;
  esac
done

ok()   { printf "  [OK]   %s\n" "$1"; }
warn() { printf "  [INFO] %s\n" "$1"; }
fail() { printf "  [FEHLT] %s\n" "$1"; }

echo "=== AIonardo Studio Setup ==="

# 1. OS & Basistools prüfen
if [[ "$(uname -s)" != "Darwin" ]]; then
  fail "Diese Render-Engine nutzt Swift + CoreGraphics und benötigt macOS."
  exit 1
fi

SWIFTC="$(command -v swiftc || true)"
[[ -x "${SWIFTC:-}" ]] || SWIFTC="/Library/Developer/CommandLineTools/usr/bin/swiftc"
if [[ -x "$SWIFTC" ]]; then
  ok "Swift Compiler ($SWIFTC)"
else
  fail "Swift nicht gefunden -> Bitte im Terminal ausführen: xcode-select --install"
  exit 1
fi

FFMPEG="$(command -v ffmpeg || true)"
[[ -x "${FFMPEG:-}" ]] || FFMPEG="/opt/homebrew/bin/ffmpeg"
if [[ -x "$FFMPEG" ]]; then
  ok "FFmpeg ($FFMPEG)"
else
  fail "FFmpeg fehlt -> Bitte installieren mit: brew install ffmpeg"
  exit 1
fi

# 2. Passendes Python mit numpy, pillow, scipy finden (sonst automatisch .venv anlegen)
find_py() {
  for cand in "$ROOT/.venv/bin/python3" "$(command -v python3 || true)" "/opt/homebrew/bin/python3" "/usr/local/bin/python3" "/usr/bin/python3"; do
    if [[ -n "$cand" && -x "$cand" ]] && "$cand" -c "import numpy, PIL, scipy" >/dev/null 2>&1; then
      echo "$cand"
      return 0
    fi
  done
  return 1
}

PY="$(find_py || true)"
if [[ -n "$PY" ]]; then
  ok "Python + Pakete ($PY)"
else
  if [[ "$ONLY_CHECK" -eq 1 ]]; then
    fail "Python-Pakete (numpy, pillow, scipy) fehlen -> './studio setup' richtet automatisch .venv ein."
    exit 1
  fi
  BASE_PY="$(command -v python3 || echo /opt/homebrew/bin/python3)"
  [[ -x "$BASE_PY" ]] || BASE_PY="/usr/bin/python3"
  warn "Richte lokale Python-Umgebung (.venv) mit numpy, pillow & scipy ein..."
  "$BASE_PY" -m venv "$ROOT/.venv"
  "$ROOT/.venv/bin/python3" -m pip install --upgrade pip >/dev/null
  "$ROOT/.venv/bin/python3" -m pip install numpy pillow scipy
  PY="$ROOT/.venv/bin/python3"
  ok "Python .venv eingerichtet ($PY)"
fi

if "$PY" -c "import mlx_whisper" >/dev/null 2>&1; then
  ok "mlx-whisper (Transkription lokal aktiv)"
else
  warn "mlx-whisper optional nicht installiert (nur für lokale Transkription: pip install mlx-whisper)"
fi

if [[ "$ONLY_CHECK" -eq 1 ]]; then
  if [[ -f "$ROOT/brand/theme.json" ]]; then
    ok "Eigenes Theme aktiv: brand/theme.json"
  else
    warn "Noch kein eigenes brand/theme.json -> Demo-Theme aktiv (themes/demo/theme.json)"
  fi
  exit 0
fi

# 3. Private Vorlagen nur anlegen, wenn noch nichts existiert (niemals überschreiben!)
mkdir -p "$ROOT/brand/posen" "$ROOT/brand/regal/requisit" "$ROOT/brand/logos" "$ROOT/brand/sfx" "$ROOT/brand/musik" "$ROOT/jobs"

if [[ ! -f "$ROOT/brand/theme.json" && -f "$ROOT/brand/theme.template.json" ]]; then
  cp "$ROOT/brand/theme.template.json" "$ROOT/brand/theme.json"
  # Für einen sofort funktionierenden Start zeigen Demo-Posen weiter auf themes/demo/posen bis eigene PNGs da sind
  "$PY" - "$ROOT/brand/theme.json" <<'PY'
import json, sys
p = sys.argv[1]
d = json.load(open(p, encoding="utf-8"))
d.setdefault("character", {})["posesDir"] = "themes/demo/posen"
d.setdefault("paths", {})["regalDir"] = "themes/demo/props"
json.dump(d, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
PY
  ok "brand/theme.json aus Vorlage erstellt (lokal & per .gitignore geschützt)"
else
  ok "Bestehendes brand/theme.json beibehalten"
fi

if [[ ! -f "$ROOT/brand/frame.md" && -f "$ROOT/brand/frame.template.md" ]]; then
  cp "$ROOT/brand/frame.template.md" "$ROOT/brand/frame.md"
  ok "brand/frame.md aus Vorlage erstellt"
else
  ok "Bestehendes brand/frame.md beibehalten"
fi

# 4. Lokale SFX & Musik generieren, falls noch nicht vorhanden
if [[ ! -f "$ROOT/brand/sfx/paper.wav" ]]; then
  warn "Erzeuge lokale Haptik-SFX (brand/sfx/)..."
  "$PY" "$ROOT/scripts/build_sfx_library.py"
fi
ok "SFX-Bibliothek bereit (brand/sfx/)"

if [[ ! -f "$ROOT/brand/musik/tension.wav" && ! -f "$ROOT/brand/musik/bed.wav" ]]; then
  warn "Erzeuge lokale Musikbetten (brand/musik/)..."
  "$PY" "$ROOT/scripts/build_editorial_music.py"
fi
ok "Musikbetten bereit (brand/musik/)"

# 5. Demo-Render testen
if [[ "$NO_DEMO" -eq 0 ]]; then
  echo ""
  echo "=== Demo-Testlauf ==="
  EDITORIAL_PY="$PY" EDITORIAL_THEME="$ROOT/themes/demo/theme.json" bash "$ROOT/editorial/render.sh" demo assemble --force
  echo ""
  echo "FERTIG! Alles läuft."
  echo "  Demo-Video: $ROOT/examples/demo/outputs/final.mp4"
  echo "  Nächster Schritt: './studio neu mein-video' oder './studio' für das Menü."
fi
