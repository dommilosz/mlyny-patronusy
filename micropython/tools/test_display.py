"""Paski kolorów na ST7789 — uruchom ręcznie: import tools.test_display"""

from hw import display as display_hw

display = display_hw.get()


def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)


colors = [
    ("Red", rgb565(255, 0, 0)),
    ("Green", rgb565(0, 255, 0)),
    ("Blue", rgb565(0, 0, 255)),
    ("Yellow", rgb565(255, 255, 0)),
    ("Cyan", rgb565(0, 255, 255)),
    ("Magenta", rgb565(255, 0, 255)),
    ("White", rgb565(255, 255, 255)),
    ("Black", rgb565(0, 0, 0)),
]

import config

width, height = config.DISPLAY_W, config.DISPLAY_H
band = height // len(colors)

for i, (name, color) in enumerate(colors):
    y = i * band
    h = (height - y) if i == len(colors) - 1 else band
    display.fill_rect(0, y, width, h, color)
    print(name)
