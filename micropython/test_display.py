from init_display import display

def rgb565(r, g, b):
    return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3)

# Core 8 test colors: [Red, Green, Blue, Yellow, Cyan, Magenta, White, Black]
colors = [
    ("Red",     rgb565(255,   0,   0)),
    ("Green",   rgb565(  0, 255,   0)),
    ("Blue",    rgb565(  0,   0, 255)),
    ("Yellow",  rgb565(255, 255,   0)),
    ("Cyan",    rgb565(  0, 255, 255)),
    ("Magenta", rgb565(255,   0, 255)),
    ("White",   rgb565(255, 255, 255)),
    ("Black",   rgb565(  0,   0,   0)),
]

width = 240
height = 320
band_height = height // len(colors)

# Draw horizontal color bars
for index, (name, color) in enumerate(colors):
    y = index * band_height
    # Handle remainder pixels on the last band to cover all 320 rows
    h = (height - y) if index == len(colors) - 1 else band_height
    display.fill_rect(0, y, width, h, color)