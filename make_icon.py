"""Generate the app icon from simple vector shapes."""
from PIL import Image, ImageDraw

size = 512
im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
d = ImageDraw.Draw(im)
d.rounded_rectangle((14, 14, 498, 498), radius=105, fill="#182331")
d.rounded_rectangle((30, 30, 482, 482), radius=90, outline="#395166", width=5)
d.ellipse((111, 218, 241, 348), fill="#64dfc5")
d.ellipse((175, 145, 343, 332), fill="#64dfc5")
d.ellipse((293, 210, 405, 335), fill="#64dfc5")
d.rounded_rectangle((134, 263, 390, 345), radius=38, fill="#64dfc5")
d.arc((115, 164, 232, 280), 201, 269, fill="#b4f7e9", width=12)
d.rounded_rectangle((100, 368, 241, 383), radius=7, fill="#a2b9cb")
d.rounded_rectangle((273, 368, 361, 383), radius=7, fill="#a2b9cb")
im.save("icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
