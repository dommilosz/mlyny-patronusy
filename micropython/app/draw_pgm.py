from hw import display as display_hw


def read_pgm_header(f):
    magic = f.readline().strip()
    if magic != b"P5":
        raise ValueError("tylko PGM P5")

    line = f.readline().strip()
    while line.startswith(b"#") or not line:
        line = f.readline().strip()
    width, height = [int(v) for v in line.split()]

    max_val_line = f.readline().strip()
    while max_val_line.startswith(b"#") or not max_val_line:
        max_val_line = f.readline().strip()
    return width, height, int(max_val_line)


def draw_pgm(path):
    disp = display_hw.get()
    with open(path, "rb") as f:
        width, height, max_val = read_pgm_header(f)

        lut = bytearray(256 * 2)
        for g in range(256):
            val = g if max_val == 255 else int(g * 255 / max_val)
            r = val >> 3
            g_bits = val >> 2
            b = val >> 3
            c = (r << 11) | (g_bits << 5) | b
            lut[g * 2] = (c >> 8) & 0xFF
            lut[g * 2 + 1] = c & 0xFF

        chunk_lines = 16
        for y in range(0, height, chunk_lines):
            lines = min(chunk_lines, height - y)
            raw = f.read(lines * width)
            if not raw:
                break

            n = len(raw)
            rgb = bytearray(n * 2)
            for i in range(n):
                g = raw[i]
                rgb[i * 2] = lut[g * 2]
                rgb[i * 2 + 1] = lut[g * 2 + 1]

            if hasattr(disp, "blit_buffer"):
                disp.blit_buffer(rgb, 0, y, width, lines)
            else:
                disp.blit(rgb, 0, y, width, lines)
