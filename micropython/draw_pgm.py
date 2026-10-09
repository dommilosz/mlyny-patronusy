import struct
import init_display

display = init_display.display


def read_pgm_header(f):
    magic = f.readline().strip()
    if magic != b"P5":
        raise ValueError("Obsługiwany jest tylko format binarny PGM (P5).")

    # Pomijanie komentarzy zaczynających się od '#'
    line = f.readline().strip()
    while line.startswith(b"#") or not line:
        line = f.readline().strip()

    width, height = [int(v) for v in line.split()]

    max_val_line = f.readline().strip()
    while max_val_line.startswith(b"#") or not max_val_line:
        max_val_line = f.readline().strip()

    max_val = int(max_val_line)
    return width, height, max_val


def draw_pgm(file_path):
    with open(file_path, "rb") as f:
        width, height, max_val = read_pgm_header(f)

        # Tablica przeglądowa (LUT) do szybkiej konwersji 8-bit gray -> 16-bit RGB565
        lut = bytearray(256 * 2)
        for g in range(256):
            val = g if max_val == 255 else int(g * 255 / max_val)
            r = val >> 3
            g_bits = val >> 2
            b = val >> 3
            c = (r << 11) | (g_bits << 5) | b
            lut[g * 2] = (c >> 8) & 0xFF
            lut[g * 2 + 1] = c & 0xFF

        # Buforowanie po 16 linii dla oszczędności RAM i wysokiej prędkości SPI
        chunk_lines = 16
        line_bytes = width

        for y in range(0, height, chunk_lines):
            lines_to_read = min(chunk_lines, height - y)
            raw_pixels = f.read(lines_to_read * line_bytes)
            if not raw_pixels:
                break

            total_pixels = len(raw_pixels)
            rgb_buf = bytearray(total_pixels * 2)

            for i in range(total_pixels):
                g = raw_pixels[i]
                rgb_buf[i * 2] = lut[g * 2]
                rgb_buf[i * 2 + 1] = lut[g * 2 + 1]

            # Wysłanie prostokąta pikseli do wyświetlacza
            # W zależności od wariantu st7789 może to być blit_buffer lub blit
            if hasattr(display, "blit_buffer"):
                display.blit_buffer(rgb_buf, 0, y, width, lines_to_read)
            else:
                display.blit(rgb_buf, 0, y, width, lines_to_read)

