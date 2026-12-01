"""Zeichnet die Knopfbilder von Leeroylink (Media/*.tga): Wachposten (Helm einer Stadtwache auf blauem Rund) und
Questreihe (Fragezeichen mit Pfeilen nach links und rechts). Groß gezeichnet und verkleinert – so werden die Kanten
weich. Aufruf: python tools/make_icons.py  (braucht Pillow)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "Leeroylink" / "Media"
S = 256                                     # Zeichengröße, gespeichert als 64 x 64
GOLD = (232, 190, 92, 255)
GOLD_DARK = (128, 90, 30, 255)
GOLD_LIGHT = (255, 230, 150, 255)
INK = (20, 14, 8, 255)


def gold_ring(d: ImageDraw.ImageDraw, box, width: int, rounded: int | None = None) -> None:
    """Goldener Rand mit Licht oben und Schatten unten, wie die Rahmen im Spiel."""
    x0, y0, x1, y1 = box
    for i, col in enumerate((GOLD_DARK, GOLD, GOLD_LIGHT, GOLD, GOLD_DARK)):
        inset = i * width // 5
        b = (x0 + inset, y0 + inset, x1 - inset, y1 - inset)
        w = max(1, width // 5 + 1)
        if rounded is None:
            d.ellipse(b, outline=col, width=w)
        else:
            d.rounded_rectangle(b, radius=max(2, rounded - inset), outline=col, width=w)


def radial(size: int, inner, outer) -> Image.Image:
    img = Image.new("RGBA", (size, size))
    px = img.load()
    c = (size - 1) / 2
    for y in range(size):
        for x in range(size):
            t = min(1.0, ((x - c) ** 2 + (y - c * 0.8) ** 2) ** 0.5 / (size * 0.62))
            px[x, y] = tuple(int(inner[i] + (outer[i] - inner[i]) * t) for i in range(3)) + (255,)
    return img


def guard() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).ellipse((6, 6, S - 7, S - 7), fill=255)
    img.paste(radial(S, (52, 92, 170), (14, 28, 70)), (0, 0), mask)
    d = ImageDraw.Draw(img)
    # Helm: Kuppel, Kamm, Wangenklappen, Visier mit T-Schlitz
    steel, steel_dark, steel_light = (196, 204, 214, 255), (96, 104, 118, 255), (238, 242, 248, 255)
    d.pieslice((66, 50, 190, 176), 180, 360, fill=steel, outline=steel_dark, width=4)
    d.rectangle((66, 112, 190, 150), fill=steel)
    d.polygon([(66, 112), (58, 196), (100, 206), (100, 150), (66, 150)], fill=steel, outline=steel_dark)
    d.polygon([(190, 112), (198, 196), (156, 206), (156, 150), (190, 150)], fill=steel, outline=steel_dark)
    d.line([(66, 112), (66, 150)], fill=steel_dark, width=4)
    d.line([(190, 112), (190, 150)], fill=steel_dark, width=4)
    d.arc((82, 62, 128, 120), 200, 260, fill=steel_light, width=6)                 # Glanz
    d.rectangle((120, 46, 136, 150), fill=GOLD, outline=GOLD_DARK, width=2)        # Kamm
    d.rectangle((84, 128, 172, 142), fill=INK)                                     # Sehschlitz
    d.rectangle((121, 136, 135, 196), fill=INK)                                    # Nasenschlitz
    d.line([(66, 150), (190, 150)], fill=GOLD, width=6)                            # Goldrand
    gold_ring(d, (6, 6, S - 7, S - 7), 26)
    return img


def quest_chain() -> Image.Image:
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((8, 8, S - 9, S - 9), radius=40, fill=255)
    img.paste(radial(S, (70, 50, 26), (18, 12, 6)), (0, 0), mask)
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 150)
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).text((S // 2, 98), "?", font=font, anchor="mm", fill=(255, 200, 60, 150))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(10)))
    d.text((S // 2, 98), "?", font=font, anchor="mm", fill=(255, 209, 0, 255), stroke_width=7, stroke_fill=INK)
    # Pfeile nach links und rechts
    y = 194
    for sign in (-1, 1):
        tip, base = S // 2 + sign * 96, S // 2 + sign * 10
        shaft_end = S // 2 + sign * 52
        d.rectangle((min(base, shaft_end), y - 12, max(base, shaft_end), y + 12), fill=(255, 209, 0, 255),
                    outline=INK, width=4)
        d.polygon([(tip, y), (shaft_end, y - 32), (shaft_end, y + 32)], fill=(255, 209, 0, 255), outline=INK,
                  width=4)
    gold_ring(d, (8, 8, S - 9, S - 9), 22, rounded=40)
    return img


def save(img: Image.Image, name: str) -> Path:
    out = MEDIA / f"{name}.tga"
    img.resize((64, 64), Image.LANCZOS).save(out)
    return out


if __name__ == "__main__":
    for fn, name in ((guard, "Guard"), (quest_chain, "QuestChain")):
        print(save(fn(), name))
