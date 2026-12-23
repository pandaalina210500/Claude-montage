# ALINA AI LAB price list (Instagram carousel, 8 slides, 1080×1350)

Prices live only in `catalog.py`; layout in `build.py` + `style.css`; 3D sculptures in `art.py` (Blender, free).
Renders are not stored in git.

1. Outside the repo: `pip install bpy scikit-image scipy pillow fonttools brotli`;
   `npm i @fontsource/unbounded @fontsource/prata @fontsource/onest @fontsource/geologica`.
2. `glyph.ttf` for the chrome Ә = Geologica 700 cyrillic-ext converted from woff2 (`TTFont.flavor=None`); pass it as `ART_FONT`.
3. `python art.py <object> <art_dir>/<object>.png <px> 72` for heart 1300, lens 1000, film 1500, glyph 900, bottle 1050, network 1000, bag 900, combo 1500 (`T`=threads).
4. `python build.py <art_dir> <node_modules/@fontsource> <out_dir>` → self-contained `price-list.html`.
5. `node render.js <html> <out_dir>` → 8 PNG; also reports overflow, overlaps and art under text.
6. `node verify.js <html> <ALINA_AI_SALES_KB.md>` → every approved name, count and price must match.

Services that are not launched yet stay in `BUSINESS_SOON` until the owner approves them.
