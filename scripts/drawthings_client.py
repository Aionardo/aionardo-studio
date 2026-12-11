#!/usr/bin/env python3
"""Generischer lokaler Client für Draw Things (HTTP API auf 127.0.0.1:7860).
Nutzt auf Wunsch eine lokale private Prompt-Vorlage aus brand/stil/props_prompt.txt (falls vorhanden),
oder direkt den übergebenen Prompt. Keine harten LoRAs oder fremden Stil-Prompts im Code.

Nutzung:
  python3 scripts/drawthings_client.py <out.png> "<objekt-beschreibung>" [--w 768 --h 768 --steps 8 --seed 21]
"""
import sys, os, json, base64, urllib.request, argparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("prompt_input")
ap.add_argument("--w", type=int, default=768)
ap.add_argument("--h", type=int, default=768)
ap.add_argument("--steps", type=int, default=8)
ap.add_argument("--seed", type=int, default=21)
ap.add_argument("--model", default=None)
ap.add_argument("--negative", default="text, letters, logo, watermark, background scenery, photo, 3d render")
ap.add_argument("--url", default="http://127.0.0.1:7860/sdapi/v1/txt2img")
a = ap.parse_args()

tpl_path = os.path.join(ROOT, "brand/stil/props_prompt.txt")
if os.path.exists(tpl_path):
    tpl = open(tpl_path, encoding="utf-8").read().strip()
    prompt = tpl.replace("<OBJECT>", a.prompt_input) if "<OBJECT>" in tpl else f"{a.prompt_input}, {tpl}"
else:
    prompt = (
        f"{a.prompt_input}, isolated single object centered on a flat solid light grey background, "
        "no shadow, clean editorial illustration, crisp outline, matte colors"
    )

body = {
    "prompt": prompt,
    "negative_prompt": a.negative,
    "width": a.w,
    "height": a.h,
    "steps": a.steps,
    "seed": a.seed,
    "controls": [],
}
if a.model:
    body["model"] = a.model

req = urllib.request.Request(a.url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
data = json.load(urllib.request.urlopen(req, timeout=900))
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
open(a.out, "wb").write(base64.b64decode(data["images"][0]))
print(f"OK drawthings -> {a.out}")
