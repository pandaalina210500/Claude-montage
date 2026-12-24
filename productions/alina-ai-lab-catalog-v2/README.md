# ALINA AI LAB studio catalogue v2 (13 slides, 1080×1350)

Film directions first (black + champagne), all other services as "Қосымша қызметтер" (cream). Prices unchanged from the approved list.
Setup and commands are the same as in `../alina-ai-lab-price-list/README.md`; output is `catalog.html`.

- Sculptures: `../alina-ai-lab-price-list/art.py`, objects `g_cover g_camera g_bunny g_series g_clapper g_love g_figure g_bottle` (1150 px, 56 samples) plus v1 `lens glyph network bag combo`.
- AI series has no approved price: the slide says it is quoted individually. Add a row to `SERIES` in `catalog.py` and use `rows(SERIES)` once the owner sets one.
- `node verify.js <catalog.html> <ALINA_AI_SALES_KB.md>` must report nothing missing or extra.
