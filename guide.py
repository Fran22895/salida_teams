"""Illustrated gesture card for the preview only."""
from PIL import Image, ImageDraw, ImageFont

from gestures import CHAINS


def gesture_card(mode="Dos dedos", sketch=None):
    factor = 2
    card = Image.new("RGBA", (180 * factor, 168 * factor))
    d = ImageDraw.Draw(card)

    def rect(box):
        return tuple(round(v * factor) for v in box)

    def line(points, fill, width=2):
        d.line([(round(x * factor), round(y * factor)) for x, y in points], fill=fill,
               width=width * factor, joint="curve")

    def font(size):
        try:
            return ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", size * factor)
        except OSError:
            return ImageFont.load_default(size=size * factor)

    d.rounded_rectangle(rect((1, 1, 179, 167)), radius=14 * factor,
                        fill=(17, 26, 38, 235), outline=(91, 116, 135, 255), width=2)
    d.text(rect((12, 8)), "GESTO", font=font(10), fill="#64dfc5")
    if mode == "Personalizado" and sketch is not None:
        for hand in sketch:
            pts = [(90 - float(x) * 112, 82 + float(y) * 112) for x, y in hand]
            for chain in CHAINS:
                line([pts[i] for i in chain], "#64dfc5", 2)
                for i in chain:
                    x, y = pts[i]
                    d.ellipse(rect((x - 2, y - 2, x + 2, y + 2)), fill="#c4f8e9")
        caption = "Tu gesto"
    else:
        skin, edge, crease = "#efc097", "#704d3f", "#b67b60"
        # Two raised fingers, folded ring and little fingers, and thumb across the palm.
        for box in ((66, 27, 80, 90), (83, 22, 97, 90)):
            d.rounded_rectangle(rect(box), radius=7 * factor, fill=skin, outline=edge, width=3)
        d.rounded_rectangle(rect((61, 69, 119, 126)), radius=15 * factor,
                            fill=skin, outline=edge, width=3)
        for box in ((98, 65, 110, 93), (110, 73, 121, 97)):
            d.rounded_rectangle(rect(box), radius=6 * factor, fill=skin, outline=edge, width=3)
        d.rounded_rectangle(rect((55, 119, 101, 135)), radius=7 * factor,
                            fill=skin, outline=edge, width=3)
        line([(62, 91), (70, 99), (87, 105), (94, 103)], edge, 10)
        line([(62, 91), (70, 99), (87, 105), (94, 103)], skin, 7)
        for x, y in ((73, 56), (90, 51), (103, 82), (115, 86)):
            line([(x - 3, y), (x + 3, y)], crease, 1)
        caption = "Índice + medio"
    d.text(rect((90, 151)), caption, font=font(12), fill="#edf3fa", anchor="mm")
    return card
