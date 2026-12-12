"""Local 'liquify' warp: push the lower-cheek/jaw contour outward to make the
face rounder, without regenerating the image (keeps identity, lighting, hair).

python tools/liquify_face.py in.jpg out.jpg [--scale 1.0]
"""
import argparse
import math

import cv2
import numpy as np

# (x, y, outward_dx, outward_dy, strength_px, radius_px) in full-res coords of
# characters/alina/01_hero_3d.jpg (1817x2272). Face centre ~ (970, 920).
PUSHES = [
    # image-left cheek / jaw (her right side)
    (650, 845, -1.0, 0.05, 16, 95),
    (652, 925, -1.0, 0.15, 24, 100),
    (668, 1000, -0.95, 0.35, 26, 100),
    (712, 1062, -0.75, 0.65, 22, 95),
    (782, 1110, -0.45, 0.9, 14, 90),
    # image-right cheek (her left side), above the hand
    (1266, 880, 1.0, 0.05, 12, 90),
    (1262, 955, 1.0, 0.15, 18, 95),
    (1245, 1020, 0.95, 0.35, 18, 90),
    (1210, 1066, 0.75, 0.6, 11, 80),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args()
    img = cv2.imread(a.src, cv2.IMREAD_COLOR)
    h, w = img.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)
    dx = np.zeros_like(xs)
    dy = np.zeros_like(ys)
    for (cx, cy, ux, uy, s, r) in PUSHES:
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        g = np.exp(-((xs - cx) ** 2 + (ys - cy) ** 2) / (2 * r * r)) * s * a.scale
        dx += ux * g
        dy += uy * g
    # backward map: output pixel samples from p - D(p)
    out = cv2.remap(img, xs - dx, ys - dy, interpolation=cv2.INTER_CUBIC,
                    borderMode=cv2.BORDER_REFLECT)
    cv2.imwrite(a.dst, out, [cv2.IMWRITE_JPEG_QUALITY, 95])


if __name__ == "__main__":
    main()
