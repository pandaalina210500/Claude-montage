"""Composite transparent Cycles renders onto the cream backdrop and build sheets."""
import sys
from PIL import Image, ImageDraw, ImageFont

CREAM = (246, 236, 222, 255)
FONT = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"


def on_cream(path, shadow=0.55):
    im = Image.open(path).convert("RGBA")
    r, g, b, a = im.split()
    # soften the shadow-catcher contribution (semi-transparent pixels only)
    a = a.point(lambda v: v if v > 250 else int(v * shadow))
    im = Image.merge("RGBA", (r, g, b, a))
    bg = Image.new("RGBA", im.size, CREAM)
    bg.alpha_composite(im)
    return bg.convert("RGB")


def grid(paths, labels, cols, out, title=None, label_h=70, pad=24):
    tiles = [on_cream(p) for p in paths]
    w, h = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    top = 110 if title else pad
    sheet = Image.new("RGB", (cols * w + (cols + 1) * pad, top + rows * (h + label_h + pad)), (251, 245, 236))
    d = ImageDraw.Draw(sheet)
    f = ImageFont.truetype(FONT, 38)
    if title:
        d.text((pad + 6, 30), title, font=ImageFont.truetype(FONT, 50), fill=(46, 33, 26))
    for i, (t, lab) in enumerate(zip(tiles, labels)):
        r, c = divmod(i, cols)
        x = pad + c * (w + pad)
        y = top + r * (h + label_h + pad)
        sheet.paste(t, (x, y))
        tw = d.textlength(lab, font=f)
        d.text((x + (w - tw) / 2, y + h + 14), lab, font=f, fill=(46, 33, 26))
    sheet.save(out, quality=92)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    on_cream(src).save(dst, quality=92)
