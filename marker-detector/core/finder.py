"""
Wykrywanie finderów w stylu QR (stosunek 1:1:3:1:1).
Działa na obrazie binarnym: 0 = czarny, 255 = biały.
Algorytm liniowy — szybki na ESP32.
"""

from .geometry import dist2


# Tolerancja stosunku długości segmentów (luźniej przy aliasingu z kamery/OBS)
RATIO_TOL = 0.65


def _check_ratio(widths):
    """widths: 5 długości B-W-B-W-B. Środkowy powinien być ~3x jednostka."""
    if len(widths) != 5 or min(widths) < 1:
        return False
    unit = (widths[0] + widths[1] + widths[3] + widths[4]) / 4.0
    if unit < 1.0:
        return False
    target = (1, 1, 3, 1, 1)
    for w, t in zip(widths, target):
        if abs(w / unit - t) > RATIO_TOL:
            return False
    return True


def _run_widths_at(row, x, is_black_center=True):
    """Od pozycji x na środku czarnego bloku zbierz 5 szerokości na zewnątrz."""
    w = len(row)
    if x < 0 or x >= w or row[x] != 0:
        return None

    r = x
    while r + 1 < w and row[r + 1] == 0:
        r += 1
    l = x
    while l - 1 >= 0 and row[l - 1] == 0:
        l -= 1
    mid = r - l + 1

    def collect(start, direction, expect_white_first):
        segs = []
        pos = start
        expect = 255 if expect_white_first else 0
        for _ in range(2):
            if pos < 0 or pos >= w or row[pos] != expect:
                return None
            length = 0
            while 0 <= pos < w and row[pos] == expect:
                length += 1
                pos += direction
            segs.append(length)
            expect = 0 if expect == 255 else 255
        return segs

    left = collect(l - 1, -1, True)
    right = collect(r + 1, 1, True)
    if left is None or right is None:
        return None
    widths = [left[1], left[0], mid, right[0], right[1]]
    if not _check_ratio(widths):
        return None
    center_x = (l + r) / 2.0
    size = sum(widths)
    return center_x, size


def find_finder_centers(binary, step=2, min_size=8, max_size=220, y_phase=0):
    """
    binary: 2D [H][W], 0 czarny, 255 biały.
    y_phase: przesunięcie wierszy (0 .. step-1) — tanie dogęszczenie bez step=1.
    """
    h = len(binary)
    w = len(binary[0]) if h else 0
    raw = []
    phase = int(y_phase) % max(1, step)

    for y in range(phase, h, step):
        row = binary[y]
        x = 0
        while x < w:
            while x < w and row[x] != 0:
                x += 1
            if x >= w:
                break
            start = x
            while x < w and row[x] == 0:
                x += 1
            run = x - start
            if run < 2:
                continue
            mid_x = (start + x - 1) // 2
            hit = _run_widths_at(row, mid_x)
            if hit is None:
                continue
            cx, size = hit
            if min_size <= size <= max_size:
                if _verify_vertical(binary, int(cx), y, size):
                    raw.append((cx, float(y), size))

    return _cluster_centers(raw, merge_dist=max(10, step * 5))


def _verify_vertical(binary, cx, cy, approx_size):
    h = len(binary)
    if cx < 0 or cx >= len(binary[0]) or cy < 0 or cy >= h:
        return False
    y0 = max(0, cy - int(approx_size))
    y1 = min(h - 1, cy + int(approx_size))
    column = [binary[y][cx] for y in range(y0, y1 + 1)]
    local = cy - y0
    if local < 0 or local >= len(column) or column[local] != 0:
        found = None
        for d in range(0, int(approx_size)):
            for s in (-1, 1):
                j = local + s * d
                if 0 <= j < len(column) and column[j] == 0:
                    found = j
                    break
            if found is not None:
                break
        if found is None:
            return False
        local = found

    hit = _run_widths_at(column, local)
    if hit is None:
        return False
    _, size = hit
    if abs(size - approx_size) > approx_size * 0.75:
        return False
    return True


def _cluster_centers(points, merge_dist=12):
    """Scal bliskie detekcje (średnia)."""
    if not points:
        return []
    md2 = merge_dist * merge_dist
    clusters = []
    for x, y, s in points:
        placed = False
        for c in clusters:
            cx = c[0] / c[3]
            cy = c[1] / c[3]
            if dist2((x, y), (cx, cy)) <= md2:
                c[0] += x
                c[1] += y
                c[2] += s
                c[3] += 1
                placed = True
                break
        if not placed:
            clusters.append([x, y, s, 1])
    out = []
    for sx, sy, ss, n in clusters:
        out.append((sx / n, sy / n, ss / n))
    return out


def pick_four_finders(centers, expected_aspect=1.0):
    """
    Z listy finderów wybierz 4 tworzące czworokąt (największy sensowny).
    centers: (cx, cy, size)
    """
    if len(centers) < 4:
        return None
    ranked = sorted(centers, key=lambda c: -c[2])[:8]
    best = None
    best_area = 0
    n = len(ranked)
    from .geometry import order_corners

    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                for m in range(k + 1, n):
                    pts = [ranked[i][:2], ranked[j][:2], ranked[k][:2], ranked[m][:2]]
                    ordered = order_corners(pts)
                    area = _quad_area(ordered)
                    if area > best_area:
                        best_area = area
                        best = ordered
    return best


def _quad_area(pts):
    a = 0.0
    for i in range(4):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % 4]
        a += x1 * y2 - x2 * y1
    return abs(a) * 0.5
