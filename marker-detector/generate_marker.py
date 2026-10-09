"""
Generator szablonu znacznika Młyny.

Cel: ktoś rysuje długopisem w białym polu środkowym;
kamera (240x240) wykrywa znacznik, prostuje trapez i oddaje rysunek 240x240.

Oznakowanie (łatwe na ESP32):
- 4 findery jak w QR (7x7, stosunek 1:1:3:1:1) w rogach
- cienka czarna rama wokół białego pola rysunku
- znacznik orientacji: 3 kreski w lukę NAD ramą (poza polem rysunku)

Wydrukuj blank (marker_a4_blank.png) i rysuj w białym kwadracie.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


# Wymiary w „modułach” (jak QR)
FINDER = 7
GAP = 2          # odstęp finder → rama contentu (tu siedzi orientacja)
BORDER = 1       # grubość ramy contentu
CONTENT = 25     # białe pole na rysunek długopisem (bez ramy)
QUIET = 2        # biały margines na zewnątrz

TOTAL = QUIET * 2 + FINDER * 2 + GAP * 2 + BORDER * 2 + CONTENT


def _draw_finder(pixels, ox, oy):
    """Klasyczny finder QR 7x7 od modułu (ox, oy)."""
    for y in range(7):
        for x in range(7):
            on_outer = x == 0 or x == 6 or y == 0 or y == 6
            in_center = 2 <= x <= 4 and 2 <= y <= 4
            black = on_outer or in_center
            pixels[oy + y][ox + x] = 0 if black else 255


def build_modules(with_demo_content=True):
    """Zwraca siatkę TOTAL x TOTAL (0=czarny, 255=biały)."""
    g = [[255] * TOTAL for _ in range(TOTAL)]

    # Findery: TL, TR, BL, BR
    positions = [
        (QUIET, QUIET),
        (TOTAL - QUIET - FINDER, QUIET),
        (QUIET, TOTAL - QUIET - FINDER),
        (TOTAL - QUIET - FINDER, TOTAL - QUIET - FINDER),
    ]
    for ox, oy in positions:
        _draw_finder(g, ox, oy)

    # Rama contentu
    c0 = QUIET + FINDER + GAP
    c1 = c0 + BORDER + CONTENT + BORDER  # exclusive outer of border
    for i in range(c0, c1):
        g[c0][i] = 0
        g[c1 - 1][i] = 0
        g[i][c0] = 0
        g[i][c1 - 1] = 0

    # Orientacja: 3 kreski w GAP (oba rzędy), z dala od ramy — poza polem rysunku
    inner = c0 + BORDER
    for orient_y in range(QUIET + FINDER, c0):
        for xoff in (2, 8, 14):
            x = inner + xoff
            for t in range(3):
                g[orient_y][x + t] = 0

    if with_demo_content:
        # Symulacja grubego kreski długopisu (test detekcji)
        cy = inner + CONTENT // 2
        for i in range(3, CONTENT - 3):
            x = inner + i
            y = cy + int((i - CONTENT / 2) * 0.15)
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    yy, xx = y + dy, x + dx
                    if inner <= yy < inner + CONTENT and inner <= xx < inner + CONTENT:
                        g[yy][xx] = 0

    return g


def modules_to_image(modules, module_px=16, paper_a4=True, dpi=150):
    """Render do PIL Image. Opcjonalnie na białej kartce A4."""
    n = len(modules)
    size = n * module_px
    img = Image.new("L", (size, size), 255)
    px = img.load()
    for y in range(n):
        for x in range(n):
            if modules[y][x] == 0:
                for dy in range(module_px):
                    for dx in range(module_px):
                        px[x * module_px + dx, y * module_px + dy] = 0

    if not paper_a4:
        return img.convert("RGB")

    a4_w = int(8.27 * dpi)
    a4_h = int(11.69 * dpi)
    page = Image.new("RGB", (a4_w, a4_h), (255, 255, 255))
    max_w = int(a4_w * 0.72)
    if size > max_w:
        img = img.resize((max_w, max_w), Image.NEAREST)
    rgb = img.convert("RGB")
    ox = (a4_w - rgb.width) // 2
    oy = int(a4_h * 0.12)
    page.paste(rgb, (ox, oy))

    draw = ImageDraw.Draw(page)
    title = "Mlyny — rysuj dlugopisem w bialym polu (odczyt 240x240)"
    try:
        font = ImageFont.truetype("arial.ttf", 20)
        small = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        font = ImageFont.load_default()
        small = font
    draw.text((ox, oy - 36), title, fill=(0, 0, 0), font=font)
    hint = (
        f"Findery w rogach | biale pole {CONTENT}x{CONTENT} mod. | "
        "druk 100%, nie skaluj"
    )
    draw.text((ox, oy + rgb.height + 12), hint, fill=(40, 40, 40), font=small)
    return page


def main():
    out_dir = Path(__file__).resolve().parent / "assets"
    out_dir.mkdir(exist_ok=True)

    # Blank = właściwy szablon do rysowania
    blank = build_modules(with_demo_content=False)
    blank_img = modules_to_image(blank, module_px=14, paper_a4=True)
    blank_path = out_dir / "marker_a4_blank.png"
    blank_img.save(blank_path, dpi=(150, 150))

    # Wersja z przykładową kreską (test)
    modules = build_modules(with_demo_content=True)
    page = modules_to_image(modules, module_px=14, paper_a4=True)
    page_path = out_dir / "marker_a4.png"
    page.save(page_path, dpi=(150, 150))

    preview = modules_to_image(blank, module_px=8, paper_a4=False)
    preview_path = out_dir / "marker_preview.png"
    preview.save(preview_path)

    print(f"TOTAL modules: {TOTAL}x{TOTAL}")
    print(f"Zapisano (do rysowania): {blank_path}")
    print(f"Zapisano (demo): {page_path}")
    print(f"Zapisano: {preview_path}")


if __name__ == "__main__":
    main()
