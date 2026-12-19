"""Card layout for the public (Instagram) version: no date/time, venue or address."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
import build_assets as B
from lib import *

DROP = {"date", "venue1", "venue2"}
els = [e for e in B.build_card_elements() if e["key"] not in DROP]
y_start, y_end = B.S(274), B.CH - B.S(118)
total_ink = sum(e["ink"][3] for e in els)
total_gap = sum(e["gap"] for e in els[1:])
avail = y_end - y_start
scale = min((avail - total_ink) / total_gap, 1.25)
used = total_ink + total_gap * scale
y = y_start + (avail - used) / 2 * 0.85      # keep the block slightly high (optical centre)
print(f"public layout: gap scale {scale:.2f}, slack {avail - used:.0f}")
layout = []
card = load_rgba(B.OUT + "/card_base.png")
for i, e in enumerate(els):
    if i > 0:
        y += e["gap"] * scale
    ix, iy, iw, ih = e["ink"]
    x = (B.CW - iw) // 2 - ix
    layout.append(dict(key=e["key"], x=int(x), y=int(round(y - iy)), cy=float(y + ih / 2), group=e["group"], shimmer=e["shimmer"]))
    paste_over(card, e["rgba"], int(x), int(round(y - iy)))
    y += ih
d = json.load(open(B.OUT + "/card_layout.json"))
d["elements"] = layout
json.dump(d, open(B.OUT + "/card_layout_public.json", "w"), indent=1)
save_rgba(B.OUT + "/card_public_preview.png", card)
