"""Проверка «Стен по картинке» на своих картах: рисует найденные стены (красные) и двери (жёлтые) поверх карт.

Карты и касания лежат вне git: data/wall-samples/*.webp|png и data/wall-samples/taps.json —
{"1.webp": {"cell": 60.5, "taps": [[1180, 425]]}, ...} (клетка и касания — в пикселях картинки).
Запуск: .venv\\Scripts\\python tools/autowalls_samples.py [папка-вывода] [имена карт…]
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np                     # noqa: E402
import cv2                             # noqa: E402
from PIL import Image                  # noqa: E402
from turntables import vtt_autowalls as AW   # noqa: E402

SAMPLES = os.path.join(ROOT, "data", "wall-samples")


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(SAMPLES, "out")
    only = set(sys.argv[2:])
    os.makedirs(out, exist_ok=True)
    cfg = json.load(open(os.path.join(SAMPLES, "taps.json"), encoding="utf-8"))
    for name, c in cfg.items():
        if only and name.split(".")[0] not in only:
            continue
        path = os.path.join(SAMPLES, name)
        with Image.open(path) as im:
            w, h = im.size
        t0 = time.time()
        r = AW.detect(path, (w, h, c["cell"]), [tuple(t) for t in c["taps"]])
        dt = time.time() - t0
        img = np.asarray(Image.open(path).convert("RGB"))[:, :, ::-1].copy()
        vis = (img.astype(np.float32) * .5).astype(np.uint8)
        th = max(2, round(c["cell"] / 16))
        for s in r["walls"]:
            cv2.line(vis, (round(s[0]), round(s[1])), (round(s[2]), round(s[3])), (60, 60, 255), th, cv2.LINE_AA)
        for s in r["doors"]:
            cv2.line(vis, (round(s[0]), round(s[1])), (round(s[2]), round(s[3])), (0, 220, 255), th + 1, cv2.LINE_AA)
        for x, y in c["taps"]:
            cv2.drawMarker(vis, (round(x), round(y)), (0, 255, 0), cv2.MARKER_CROSS, round(c["cell"] * .5), th)
        cv2.imwrite(os.path.join(out, name.split(".")[0] + ".png"), vis)
        print(f"{name}: {dt:.1f} с, образцов {r['samples']}/{len(c['taps'])}, стен {len(r['walls'])}, дверей {len(r['doors'])}")


if __name__ == "__main__":
    main()
