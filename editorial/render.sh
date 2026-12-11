#!/usr/bin/env bash
set -euo pipefail

# =========================================================================
# Editorial Core Engine — Theme-Driven Per-Scene Render & Cache CLI
# Usage:
#   bash editorial/render.sh new <job_name>                    # Scaffold 16:9 job (1280x720)
#   bash editorial/render.sh new-short <job_name>              # Scaffold 9:16 Short/Reel job (720x1280)
#   bash editorial/render.sh <job> prep <audio> [--master] [--transcribe [de|en|tr]]
#   bash editorial/render.sh <job> map                         # Scaffold Pano-Haritasi (Szenen-Karte)
#   bash editorial/render.sh <job> scene <idx>                 # Render ONLY 1 scene + 2x2 preview PNG
#   bash editorial/render.sh <job> frame <sec>                 # Render 1 single PNG frame
#   bash editorial/render.sh <job> props                       # Check prop PNGs
#   bash editorial/render.sh <job> words <subtitles.vtt|json>  # Extract word timestamps
#   bash editorial/render.sh <job> qa [--strict]               # Run code & media QA gates
#   bash editorial/render.sh <job> assemble [--force] [--skip-qa] [--no-outro] [--no-music]
#   bash editorial/render.sh <job> info                        # Print scene list & cache status
#   bash editorial/render.sh color-lock --hex #RRGGBB [dir]    # Optional pose accent color lock
# =========================================================================

ROOT="$(cd "$(dirname "$0")" && pwd)"
PROJECT_ROOT="$(dirname "$ROOT")"
FFMPEG="${EDITORIAL_FFMPEG:-$(command -v ffmpeg || echo /opt/homebrew/bin/ffmpeg)}"
FFPROBE="${EDITORIAL_FFPROBE:-$(command -v ffprobe || echo /opt/homebrew/bin/ffprobe)}"
PY="${EDITORIAL_PY:-}"
if [[ -z "$PY" ]]; then
  for cand in "$PROJECT_ROOT/.venv/bin/python3" "$(command -v python3 || true)" "/opt/homebrew/bin/python3" "/usr/local/bin/python3" "/usr/bin/python3"; do
    if [[ -n "$cand" && -x "$cand" ]] && "$cand" -c "import numpy, PIL" >/dev/null 2>&1; then
      PY="$cand"
      break
    fi
  done
fi
[[ -n "${PY:-}" && -x "$PY" ]] || PY="/opt/homebrew/bin/python3"
[[ -x "$PY" ]] || PY="python3"
export EDITORIAL_PY="$PY"

SWIFTC="$(command -v swiftc || true)"
[[ -x "${SWIFTC:-}" ]] || SWIFTC="/Library/Developer/CommandLineTools/usr/bin/swiftc"
SWIFT="$(command -v swift || true)"
[[ -x "${SWIFT:-}" ]] || SWIFT="/Library/Developer/CommandLineTools/usr/bin/swift"

export EDITORIAL_PROJECT_ROOT="$PROJECT_ROOT"
if [[ -z "${EDITORIAL_THEME:-}" ]]; then
  if [[ -f "$PROJECT_ROOT/brand/theme.json" ]]; then
    export EDITORIAL_THEME="$PROJECT_ROOT/brand/theme.json"
  else
    export EDITORIAL_THEME="$PROJECT_ROOT/themes/demo/theme.json"
  fi
fi

# Read relative paths from theme.json cleanly so private brand/ overrides open-source themes/demo/
read_theme_field() {
  "$PY" - "$EDITORIAL_THEME" "$1" "$2" "$3" <<'PY'
import json, os, sys
path, sec, key, fallback = sys.argv[1:5]
try:
    data = json.load(open(path, encoding="utf-8"))
    val = data.get(sec, {}).get(key, "") or fallback
except Exception:
    val = fallback
if not os.path.isabs(val):
    val = os.path.join(os.environ.get("EDITORIAL_PROJECT_ROOT", "."), val)
print(val)
PY
}

if [[ "${1:-}" == "color-lock" ]]; then
  shift
  POSES_DIR="$(read_theme_field character posesDir brand/posen)"
  mkdir -p /tmp/swift_modcache
  "$SWIFT" -module-cache-path /tmp/swift_modcache "$ROOT/engine/color_lock_poses.swift" "$POSES_DIR" "$@"
  exit 0
fi

if [[ "${1:-}" == "new" || "${1:-}" == "new-short" ]]; then
  MODE="$1"
  JOB_NAME="${2:?Usage: render.sh $MODE <job_name>}"
  JDIR="$PROJECT_ROOT/jobs/$JOB_NAME"
  mkdir -p "$JDIR/scenes" "$JDIR/cache" "$JDIR/outputs"
  if [[ "$MODE" == "new-short" ]]; then
    cat > "$JDIR/format.env" <<'EOF'
export EDITORIAL_W=720
export EDITORIAL_H=1280
EOF
  fi
  cat > "$JDIR/timeline.swift" <<'EOF'
import Foundation
import CoreGraphics

func jobChapters() -> [Chapter] {
    return [
        Chapter(start: 0.0, end: 8.0, title: "Intro", transitionOut: "whip_left")
    ]
}
func jobWhooshEvents() -> [StampEvent] { [] }
func jobStampEvents() -> [StampEvent] { [] }
func renderJobChapter(_ ctx: CGContext, idx: Int, localT: Double, chDur: Double, globalT: Double, amp: Double) {
    switch idx {
    default: renderScene00_Intro(ctx, t: localT, dur: chDur, globalT: globalT, amp: amp)
    }
}
EOF
  if [[ "$MODE" == "new-short" ]]; then
    cat > "$JDIR/scenes/Scene00_Intro.swift" <<'EOF'
import Foundation
import CoreGraphics

func renderScene00_Intro(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {
    ctx.draw(bgHalo, in: CGRect(x: 0, y: 0, width: W, height: H))
    drawPaperCard(ctx, CGRect(x: 56, y: 860, width: 608, height: 240), radius: 12)
    let w = drawText(ctx, "Kurzer Hook", x: 112, y: 966, size: 54, fontName: fontDisplay, color: inkBlack)
    drawRedUnderline(ctx, x0: 112, x1: 112 + w, y: 948, prog: (t - 0.4) / 0.5)
    drawCharacterPose(ctx, pose: "standard", cx: 360, bottomY: 60, height: 620, globalT: globalT, beatT: t)
}
EOF
  else
    cat > "$JDIR/scenes/Scene00_Intro.swift" <<'EOF'
import Foundation
import CoreGraphics

func renderScene00_Intro(_ ctx: CGContext, t: Double, dur: Double, globalT: Double, amp: Double) {
    ctx.draw(bgHalo, in: CGRect(x: 0, y: 0, width: W, height: H))
    drawPaperCard(ctx, CGRect(x: 92, y: 196, width: 780, height: 328), radius: 8)
    drawAccentBurst(ctx, x: 180, y: 360, scale: CGFloat(easeBack(t / 0.5)), globalT: globalT)
    let w = drawText(ctx, "Neues Thema", x: 234, y: 344, size: 58, fontName: fontDisplay, color: inkBlack)
    drawRedUnderline(ctx, x0: 234, x1: 234 + w, y: 326, prog: (t - 0.6) / 0.6)
    drawCharacterPose(ctx, pose: "standard", cx: 1050, bottomY: 44, height: 540, globalT: globalT, beatT: t)
}
EOF
  fi
  echo "OK: New modular job ($MODE) scaffolded at $JDIR"
  exit 0
fi

JOB="${1:?Usage: render.sh <job> <prep|map|scene|frame|props|words|qa|assemble|info> ...}"
CMD="${2:?Missing command: prep | map | scene | frame | props | words | qa | assemble | info}"

if [[ -d "$PROJECT_ROOT/jobs/$JOB" ]]; then
  JDIR="$PROJECT_ROOT/jobs/$JOB"
elif [[ -d "$ROOT/jobs/$JOB" ]]; then
  JDIR="$ROOT/jobs/$JOB"
elif [[ -d "$PROJECT_ROOT/examples/$JOB" ]]; then
  JDIR="$PROJECT_ROOT/examples/$JOB"
else
  JDIR="$PROJECT_ROOT/jobs/$JOB"
fi

CACHE="$JDIR/cache"
OUT="$JDIR/outputs"
BIN="$CACHE/EditorialBin"
mkdir -p "$CACHE" "$OUT"

[[ -f "$JDIR/format.env" ]] && source "$JDIR/format.env"

export EDITORIAL_POSES_DIR="${EDITORIAL_POSES_DIR:-$(read_theme_field character posesDir themes/demo/posen)}"
export EDITORIAL_REGAL_DIR="${EDITORIAL_REGAL_DIR:-$(read_theme_field paths regalDir themes/demo/props)}"
export EDITORIAL_PROPS_DIR="${EDITORIAL_PROPS_DIR:-$(read_theme_field paths propsDir editorial/assets/props)}"
export EDITORIAL_LOGOS_DIR="${EDITORIAL_LOGOS_DIR:-$(read_theme_field paths logosDir themes/demo/logos)}"
export EDITORIAL_SFX_DIR="${EDITORIAL_SFX_DIR:-$(read_theme_field paths sfxDir brand/sfx)}"
export EDITORIAL_MUSIC_DIR="${EDITORIAL_MUSIC_DIR:-$(read_theme_field paths musicDir brand/musik)}"
export EDITORIAL_OUTRO_FILE="${EDITORIAL_OUTRO_FILE:-$(read_theme_field paths outroFile brand/outro/end.mp4)}"
export EDITORIAL_FFMPEG="$FFMPEG"
export EDITORIAL_JOB_DIR="$JDIR"

build_bin() {
  local need_build=0
  if [[ ! -x "$BIN" ]]; then need_build=1; fi
  if [[ "$need_build" -eq 0 ]]; then
    for f in "$ROOT/engine/Core.swift" "$ROOT/engine/main.swift" "$JDIR/timeline.swift" "$JDIR"/scenes/*.swift; do
      if [[ "$f" -nt "$BIN" ]]; then need_build=1; break; fi
    done
  fi
  if [[ -x "$BIN" ]]; then
    for f in "$ROOT/engine/Core.swift" "$ROOT/engine/main.swift" "$JDIR/timeline.swift"; do
      if [[ "$f" -nt "$BIN" ]]; then
        rm -f "$CACHE"/scene_*.mp4 "$CACHE"/scene_*_play.mp4
        echo "ENGINE/TIMELINE geändert -> alle Szenen-Caches verworfen"
        break
      fi
    done
  fi
  if [[ "$need_build" -eq 1 ]]; then
    mkdir -p /tmp/swift_modcache
    "$SWIFTC" -O -module-cache-path /tmp/swift_modcache "$ROOT/engine/Core.swift" "$ROOT/engine/main.swift" "$JDIR/timeline.swift" "$JDIR"/scenes/*.swift -o "$BIN"
  fi
}

case "$CMD" in
  prep)
    AUDIO_SRC="${3:?Usage: render.sh <job> prep <audio_file> [--master] [--transcribe [de|en|tr]]}"
    shift 3
    DO_MASTER=0
    DO_TRANSCRIBE=0
    TRANS_LANG="de"
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --master) DO_MASTER=1; shift ;;
        --transcribe)
          DO_TRANSCRIBE=1
          if [[ -n "${2:-}" && "${2:-}" != --* ]]; then TRANS_LANG="$2"; shift 2; else shift; fi
          ;;
        *) shift ;;
      esac
    done
    WORK_AUDIO="$AUDIO_SRC"
    if [[ "$DO_MASTER" -eq 1 ]]; then
      "$PY" "$PROJECT_ROOT/scripts/ton.py" "$AUDIO_SRC" "$CACHE/audio_mastered.wav"
      WORK_AUDIO="$CACHE/audio_mastered.wav"
    fi
    "$FFMPEG" -nostdin -y -i "$WORK_AUDIO" -c:a aac -b:a 192k "$JDIR/audio.m4a" >/dev/null 2>&1
    "$FFMPEG" -nostdin -y -i "$WORK_AUDIO" -ac 1 -ar 4800 -f s16le "$CACHE/raw_4800.pcm" >/dev/null 2>&1
    "$PY" - "$CACHE/raw_4800.pcm" "$CACHE/amp_24fps.bin" <<'PY'
import sys, struct, math
pcm = open(sys.argv[1], "rb").read()
n = len(pcm) // 2
samples = struct.unpack(f"<{n}h", pcm)
step = 200
out = bytearray()
for i in range(0, n, step):
    chunk = samples[i:i+step]
    if not chunk: break
    rms = math.sqrt(sum(s*s for s in chunk) / len(chunk))
    val = min(255, int(rms / 6500.0 * 255.0))
    out.append(val)
open(sys.argv[2], "wb").write(out)
print(f"PREP OK: {len(out)} frames ({len(out)/24.0:.2f}s) -> {sys.argv[2]}")
PY
    rm -f "$CACHE/raw_4800.pcm"
    if [[ "$DO_TRANSCRIBE" -eq 1 ]]; then
      "$PY" "$PROJECT_ROOT/scripts/transcribe.py" "$WORK_AUDIO" "$JDIR/transcript" --lang "$TRANS_LANG"
    fi
    ;;

  map)
    MAP_FILE="$JDIR/pano_haritasi.md"
    "$PY" - "$JDIR" "$MAP_FILE" <<'PY'
import sys, os, re
jdir, out = sys.argv[1], sys.argv[2]
srt = os.path.join(jdir, "transcript.srt")
lines = [
    f"# Szenen-Karte (Pano-Haritasi) — {os.path.basename(jdir)}\n\n",
    "**Goldene Frage:** *Versteht der Zuschauer diesen Satz auch nur durch Zuhören?*\n",
    "- **Ja** -> kein redundanter Text im Bild (Metapher, Requisit, Reaktion).\n",
    "- **Nein** -> konkrete Zahl, Diagramm oder Quellenkarte zeigen.\n\n",
    "| Zeit | Gesprochener Text | Nur durch Zuhören klar? | Visuelle Idee / Prop | Charakter? (Höhe) | Übergang |\n",
    "|---|---|---|---|---|---|\n",
]
if os.path.exists(srt):
    blocks = re.split(r"\n\s*\n", open(srt, encoding="utf-8").read().strip())
    for b in blocks:
        ls = [x.strip() for x in b.splitlines() if x.strip()]
        if len(ls) >= 3:
            t_range = ls[1].replace(",", ".").replace(" --> ", "–")
            txt = " ".join(ls[2:]).replace("|", "/")
            lines.append(f"| {t_range} | {txt} | Ja / Nein | | nein | whip_left |\n")
else:
    lines.append("| 00:00–00:06 | *(Intro / Hook)* | Nein | | ja (540 px) | whip_left |\n")
open(out, "w", encoding="utf-8").write("".join(lines))
print(f"MAP OK -> {out}")
PY
    ;;

  qa)
    shift 2
    "$PY" "$ROOT/engine/qa_gate.py" "$JDIR" "$@"
    ;;

  info)
    build_bin
    "$BIN" --info | while IFS='|' read -r id st en f0 f1 title; do
      if [[ "$id" == COUNT=* ]]; then echo "$id"; continue; fi
      local_mp4="$CACHE/scene_${id}.mp4"
      status="MISS"
      [[ -f "$local_mp4" ]] && status="CACHED"
      printf "Scene %s | %6.1fs–%6.1fs | %-6s | %s\n" "$id" "$st" "$en" "$status" "$title"
    done
    ;;

  words)
    SRC_SUB="${3:-}"
    if [[ -z "$SRC_SUB" || ! -f "$SRC_SUB" ]]; then
      echo "Usage: render.sh <job> words <subtitles.vtt|words.json> [--speed 1.05] [--max-sec 179.0]"
      exit 1
    fi
    shift 3
    "$PY" "$ROOT/engine/word_timestamps.py" "$SRC_SUB" "$JDIR/words.json" "$@"
    ;;

  props)
    "$PY" - "$JDIR/scenes" "$EDITORIAL_REGAL_DIR" "$EDITORIAL_PROPS_DIR" <<'PY'
import sys, os, glob, re
sdir, regal, props = sys.argv[1], sys.argv[2], sys.argv[3]
found = {}
for p in sorted(glob.glob(os.path.join(sdir, "*.swift"))):
    txt = open(p, encoding="utf-8").read()
    for m in re.finditer(r'drawRegalProp\([^)]*name:\s*"([^"]+)"', txt):
        found.setdefault(m.group(1), []).append(os.path.basename(p))
if not found:
    print("No drawRegalProp(...) calls found in scenes/*.swift.")
else:
    miss = 0
    for name, files in sorted(found.items()):
        ok = os.path.exists(os.path.join(regal, f"{name}.png")) or os.path.exists(os.path.join(props, f"{name}.png"))
        if not ok: miss += 1
        st = "OK" if ok else "FEHLT"
        print(f"  {name:32s} | {st:8s} | {', '.join(sorted(set(files)))}")
    print(f"Total props: {len(found)} | Ready: {len(found)-miss} | Missing: {miss}")
PY
    ;;

  frame)
    SEC="${3:?Usage: render.sh <job> frame <seconds>}"
    OUT_PNG="${4:-$CACHE/frame_${SEC}.png}"
    build_bin
    "$BIN" --frame "$SEC" "$OUT_PNG"
    ;;

  scene)
    IDX="${3:?Usage: render.sh <job> scene <index>}"
    PAD=$(printf "%02d" "$IDX")
    build_bin
    "$BIN" --scene "$IDX" "$CACHE/scene_${PAD}.mp4" "$CACHE/preview_${PAD}.png"
    if [[ -f "$JDIR/audio.m4a" ]]; then
      LINE=$("$BIN" --info | grep "^${PAD}|")
      ST=$(echo "$LINE" | cut -d'|' -f2)
      EN=$(echo "$LINE" | cut -d'|' -f3)
      "$FFMPEG" -nostdin -y -i "$CACHE/scene_${PAD}.mp4" -ss "$ST" -to "$EN" -i "$JDIR/audio.m4a" \
        -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart \
        "$CACHE/scene_${PAD}_play.mp4" >/dev/null 2>&1
      echo "PLAYABLE: $CACHE/scene_${PAD}_play.mp4 | PREVIEW: $CACHE/preview_${PAD}.png"
    else
      echo "PREVIEW: $CACHE/preview_${PAD}.png"
    fi
    ;;

  assemble)
    shift 2
    FORCE=""
    SKIP_QA=0
    NO_OUTRO=0
    NO_MUSIC=0
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --force) FORCE="--force"; shift ;;
        --skip-qa) SKIP_QA=1; shift ;;
        --no-outro) NO_OUTRO=1; shift ;;
        --no-music) NO_MUSIC=1; shift ;;
        *) shift ;;
      esac
    done
    build_bin
    COUNT=$("$BIN" --info | head -n1 | cut -d'=' -f2)
    CONCAT="$CACHE/concat.txt"
    : > "$CONCAT"
    for ((i=0; i<COUNT; i++)); do
      PAD=$(printf "%02d" "$i")
      SEG="$CACHE/scene_${PAD}.mp4"
      if [[ "$FORCE" == "--force" || ! -f "$SEG" ]]; then
        "$BIN" --scene "$i" "$SEG" "$CACHE/preview_${PAD}.png"
      fi
      echo "file '$SEG'" >> "$CONCAT"
    done
    "$FFMPEG" -nostdin -y -f concat -safe 0 -i "$CONCAT" -c copy "$CACHE/video_all.mp4" >/dev/null 2>&1
    "$PY" "$ROOT/engine/auto_sfx.py" "$JDIR"
    "$BIN" --sfx "$CACHE/sfx.wav" >/dev/null
    MAIN_MP4="$CACHE/main_with_audio.mp4"

    HAS_MUSIC=0
    if [[ "$NO_MUSIC" -eq 0 && ( -f "$EDITORIAL_MUSIC_DIR/tension.wav" || -f "$EDITORIAL_MUSIC_DIR/bed.wav" ) ]]; then
      HAS_MUSIC=1
    fi

    if [[ -f "$JDIR/audio.m4a" ]]; then
      AUD_DUR=$("$FFPROBE" -v error -show_entries format=duration -of csv=p=0 "$JDIR/audio.m4a")
      MUSIC_WAV="$CACHE/music_bed.wav"
      if [[ "$HAS_MUSIC" -eq 1 ]]; then
        "$PY" "$ROOT/engine/auto_music.py" "$JDIR" "$MUSIC_WAV" "$AUD_DUR" "$EDITORIAL_MUSIC_DIR"
        "$FFMPEG" -nostdin -y -i "$CACHE/video_all.mp4" -i "$JDIR/audio.m4a" -i "$CACHE/sfx.wav" -i "$MUSIC_WAV" \
          -filter_complex "[1:a]asplit=2[v_main][v_sc];[3:a]volume=0.14[m_base];[m_base][v_sc]sidechaincompress=threshold=0.025:ratio=5:attack=35:release=320:makeup=1[m_duck];[2:a]volume=0.34[sa];[v_main][sa][m_duck]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.82:level=false[aout]" \
          -map 0:v:0 -map "[aout]" -c:v copy -ar 48000 -ac 2 -c:a aac -b:a 192k -shortest -movflags +faststart \
          "$MAIN_MP4" >/dev/null 2>&1
      else
        "$FFMPEG" -nostdin -y -i "$CACHE/video_all.mp4" -i "$JDIR/audio.m4a" -i "$CACHE/sfx.wav" \
          -filter_complex "[1:a]volume=1.0[va];[2:a]volume=0.34[sa];[va][sa]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.82:level=false[aout]" \
          -map 0:v:0 -map "[aout]" -c:v copy -ar 48000 -ac 2 -c:a aac -b:a 192k -shortest -movflags +faststart \
          "$MAIN_MP4" >/dev/null 2>&1
      fi
    else
      "$FFMPEG" -nostdin -y -i "$CACHE/video_all.mp4" -i "$CACHE/sfx.wav" \
        -map 0:v:0 -map 1:a:0 -c:v copy -ar 48000 -ac 2 -c:a aac -b:a 192k -shortest -movflags +faststart \
        "$MAIN_MP4" >/dev/null 2>&1
    fi

    CW="${EDITORIAL_W:-1280}"
    CH="${EDITORIAL_H:-720}"
    if [[ "$NO_OUTRO" -eq 0 && -f "$EDITORIAL_OUTRO_FILE" && "$CW" -ge "$CH" ]]; then
      OUTRO_NORM="$CACHE/outro_${CW}x${CH}_24fps.mp4"
      if [[ ! -f "$OUTRO_NORM" || "$EDITORIAL_OUTRO_FILE" -nt "$OUTRO_NORM" ]]; then
        "$FFMPEG" -nostdin -y -i "$EDITORIAL_OUTRO_FILE" \
          -vf "scale=${CW}:${CH}:flags=lanczos,fps=24" \
          -c:v libx264 -profile:v high -level:v 3.1 -pix_fmt yuv420p -crf 17 -video_track_timescale 12288 \
          -af "afade=t=in:st=0:d=0.25,loudnorm=I=-14.5:TP=-1.0:LRA=11" \
          -ar 48000 -ac 2 -c:a aac -b:a 192k -movflags +faststart \
          "$OUTRO_NORM" >/dev/null 2>&1
      fi
      OUTRO_CONCAT="$CACHE/concat_outro.txt"
      printf "file '%s'\nfile '%s'\n" "$MAIN_MP4" "$OUTRO_NORM" > "$OUTRO_CONCAT"
      "$FFMPEG" -nostdin -y -f concat -safe 0 -i "$OUTRO_CONCAT" -c copy -movflags +faststart "$OUT/final.mp4" >/dev/null 2>&1
    else
      cp -f "$MAIN_MP4" "$OUT/final.mp4"
    fi
    echo "ASSEMBLE OK -> $OUT/final.mp4"
    if [[ "$SKIP_QA" -eq 0 ]]; then
      "$PY" "$ROOT/engine/qa_gate.py" "$JDIR"
    fi
    ;;

  *)
    echo "Unknown command: $CMD (expected: prep | map | scene | frame | props | words | qa | assemble | info | new | new-short | color-lock)"
    exit 1
    ;;
esac
