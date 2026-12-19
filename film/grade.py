"""Unified premium grade: warm cream highlights, champagne-gold mids, deep navy
shadows, consistent vivid red thread. Per-clip trims keep the seasons apart.

Filter order matters: `eq` works only on YUV and `colorbalance`/`curves`/
`huesaturation` on RGB. Every YUV<->RGB step is done explicitly with the bt709
matrix; letting ffmpeg insert them silently uses bt601 and shifts colours.
"""

TO_RGB = "scale=in_color_matrix=bt709:in_range=tv:flags=accurate_rnd+full_chroma_int,format=gbrp"
TO_YUV = "scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p"

# common look
BASE_YUV = "eq=contrast=1.035:saturation=0.97"
BASE_RGB = ",".join([
    # navy shadows, cream / champagne highlights, soft highlight roll-off
    "curves=r='0/0.006 0.25/0.245 0.5/0.505 0.75/0.765 1/0.985'"
    ":g='0/0.012 0.25/0.245 0.5/0.5 0.75/0.755 1/0.975'"
    ":b='0/0.045 0.25/0.255 0.5/0.49 0.75/0.725 1/0.94'",
    # reds: richer and cleaner (the thread, burgundy knits, roses)
    "huesaturation=colors=r:saturation=0.16:intensity=0.02:strength=2",
])

# per-clip trims: (yuv part, rgb part)
TRIM = {
    "6fd33430": ("eq=saturation=0.95:gamma=1.03", ""),               # night nursery: lift a little, calm the orange
    "e14a431b": ("eq=saturation=1.07:contrast=1.04", "colorbalance=rm=0.025:bm=-0.02"),  # snowy day: warmer, less flat
    "3fe1775d": ("eq=gamma=1.01", ""),
    "cca69934": ("eq=gamma=1.01", ""),
    "325c77f8": ("eq=saturation=0.95:gamma=1.02", ""),
    "43e92876": ("eq=saturation=1.02", ""),                          # spring: keep the pinks
    "bf39d202": ("eq=saturation=0.9", "colorbalance=gm=-0.01:bm=0.03:rh=-0.015"),  # summer: keep gold, less yellow
    "855427a1": ("eq=saturation=0.95:gamma=1.04", ""),               # night garden: open the shadows
    "63e4a6e2": ("eq=saturation=0.98", ""),
    "2f7775ef": ("eq=gamma=1.02", ""),
    "b6d8034f": ("", ""),
}


def chain(cid):
    y, r = TRIM.get(cid, ("", ""))
    parts = [p for p in (y, BASE_YUV, TO_RGB, r, BASE_RGB, TO_YUV) if p]
    return ",".join(parts)
