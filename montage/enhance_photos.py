"""Enhance + beauty-retouch every source photo into work/enh/ (originals untouched).

Also writes before/after sheets to work/enh_qc/ for visual inspection:
  <name>_full.jpg   whole photo, before | after
  <name>_faces.jpg  every detected face, before (top) / after (bottom)
"""
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beauty  # noqa: E402

WORK = os.environ.get("WORK", "/tmp/claude-0/s/739895551839/scratchpad/work")
SRC = os.path.join(WORK, "src")
ENH = os.path.join(WORK, "enh")
QC = os.path.join(WORK, "enh_qc")


def load(path):
    return np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB"))


def sheets(name, before, after, faces):
    h, w = after.shape[:2]
    b = cv2.resize(before, (w, h), interpolation=cv2.INTER_AREA if before.shape[1] > w else cv2.INTER_CUBIC)
    f = 900 / max(h, w)
    sm = lambda x: cv2.resize(x, (round(w * f), round(h * f)), interpolation=cv2.INTER_AREA)
    full = np.hstack([sm(b), np.full((round(h * f), 12, 3), 255, np.uint8), sm(after)])
    Image.fromarray(full).save(os.path.join(QC, f"{name}_full.jpg"), quality=90)
    tiles = []
    for p in faces:
        ov = p[beauty.FACE_OVAL]
        s = beauty.face_size(p)
        c = ov.mean(0)
        r = int(0.85 * s)
        x0, y0 = int(max(0, c[0] - r)), int(max(0, c[1] - r))
        x1, y1 = int(min(w, c[0] + r)), int(min(h, c[1] + r))
        if x1 - x0 < 10 or y1 - y0 < 10:
            continue
        T = 300
        cb = cv2.resize(b[y0:y1, x0:x1], (T, T), interpolation=cv2.INTER_CUBIC)
        ca = cv2.resize(after[y0:y1, x0:x1], (T, T), interpolation=cv2.INTER_CUBIC)
        tiles.append(np.vstack([cb, np.full((6, T, 3), 255, np.uint8), ca]))
    if tiles:
        rows = [np.hstack(tiles[i:i + 6] + [np.zeros_like(tiles[0])] * (6 - len(tiles[i:i + 6])))
                for i in range(0, len(tiles), 6)]
        Image.fromarray(np.vstack(rows)).save(os.path.join(QC, f"{name}_faces.jpg"), quality=90)


def one(fn):
    t = time.time()
    name = fn[:-4]
    before = load(os.path.join(SRC, fn))
    lm = beauty.landmarker(video=False, num_faces=10)
    log = {}
    after, faces = beauty.enhance_photo(before, lm, log=log)
    lm.close()
    Image.fromarray(after).save(os.path.join(ENH, fn), quality=95, subsampling=0)
    sheets(name, before, after, faces)
    log.update(file=fn, src_size=list(before.shape[1::-1]), sec=round(time.time() - t, 1))
    return log


def main():
    os.makedirs(ENH, exist_ok=True)
    os.makedirs(QC, exist_ok=True)
    files = sorted(f for f in os.listdir(SRC) if f.startswith("p_") and f.endswith(".jpg"))
    if len(sys.argv) > 1:
        files = [f for f in files if any(a in f for a in sys.argv[1:])]
    with ProcessPoolExecutor(4) as ex:
        logs = list(ex.map(one, files))
    for l in logs:
        print(json.dumps(l))
    with open(os.path.join(ENH, "enhance_log.json"), "w") as fh:
        json.dump(logs, fh, indent=1)


if __name__ == "__main__":
    main()
