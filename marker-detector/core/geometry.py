"""Prosta geometria bez zależności — portowalna na MicroPython."""


def cross2(ax, ay, bx, by):
    return ax * by - ay * bx


def solve_homography(src, dst):
    """
    Homografia 3x3 z 4 punktów src -> dst.
    src/dst: lista 4 krotek (x, y).
    Zwraca 9 współczynników h0..h8 (h8=1) lub None.
    """
    # Układ 8x8 (h8 = 1): dla każdego punktu dwie równania
    # x' = (h0 x + h1 y + h2) / (h6 x + h7 y + 1)
    # y' = (h3 x + h4 y + h5) / (h6 x + h7 y + 1)
    A = []
    b = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -x * u, -y * u])
        b.append(u)
        A.append([0, 0, 0, x, y, 1, -x * v, -y * v])
        b.append(v)

    h = _solve_linear(A, b)
    if h is None:
        return None
    return h + [1.0]


def _solve_linear(A, b):
    """Eliminacja Gaussa-Jordana dla n x n (listy list)."""
    n = len(b)
    M = [A[i][:] + [b[i]] for i in range(n)]

    for col in range(n):
        pivot = col
        best = abs(M[col][col])
        for r in range(col + 1, n):
            v = abs(M[r][col])
            if v > best:
                best = v
                pivot = r
        if best < 1e-12:
            return None
        if pivot != col:
            M[col], M[pivot] = M[pivot], M[col]

        div = M[col][col]
        for c in range(col, n + 1):
            M[col][c] /= div

        for r in range(n):
            if r == col:
                continue
            factor = M[r][col]
            if factor == 0:
                continue
            for c in range(col, n + 1):
                M[r][c] -= factor * M[col][c]

    return [M[i][n] for i in range(n)]


def apply_homography(h, x, y):
    """Punkt przez homografię h (9 elementów)."""
    w = h[6] * x + h[7] * y + h[8]
    if abs(w) < 1e-12:
        return None
    return (h[0] * x + h[1] * y + h[2]) / w, (h[3] * x + h[4] * y + h[5]) / w


def invert_homography(h):
    """Odwróć macierz 3x3 zapisaną jako 9 elementów row-major."""
    m = [
        [h[0], h[1], h[2]],
        [h[3], h[4], h[5]],
        [h[6], h[7], h[8]],
    ]
    inv = _invert3(m)
    if inv is None:
        return None
    return [inv[0][0], inv[0][1], inv[0][2],
            inv[1][0], inv[1][1], inv[1][2],
            inv[2][0], inv[2][1], inv[2][2]]


def _invert3(m):
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-12:
        return None
    inv_det = 1.0 / det
    return [
        [(e * i - f * h) * inv_det, (c * h - b * i) * inv_det, (b * f - c * e) * inv_det],
        [(f * g - d * i) * inv_det, (a * i - c * g) * inv_det, (c * d - a * f) * inv_det],
        [(d * h - e * g) * inv_det, (b * g - a * h) * inv_det, (a * e - b * d) * inv_det],
    ]


def order_corners(points):
    """
    Uporządkuj 4 punkty: TL, TR, BR, BL.
    Najpierw po sumie/różnicy, potem ewentualna korekta orientacji osobno.
    """
    pts = list(points)
    pts.sort(key=lambda p: p[0] + p[1])
    tl = pts[0]
    br = pts[3]
    rest = pts[1:3]
    rest.sort(key=lambda p: p[0] - p[1])
    # mniejsza x-y = bardziej lewy-dół? x-y: TR ma duże x małe y -> duże x-y
    bl = rest[0]
    tr = rest[1]
    # Sprawdź orientację (cross product) — TL->TR x TL->BL powinno być > 0 w obrazie (y w dół)
    # W obrazie y rośnie w dół, więc odwrotnie niż matematyka ekranowa...
    # TL->TR = (tr-tl), TL->BL = (bl-tl)
    # cross > 0 przy y w dół oznacza BL na „prawo” od TR wektora... 
    cx = cross2(tr[0] - tl[0], tr[1] - tl[1], bl[0] - tl[0], bl[1] - tl[1])
    if cx < 0:
        bl, tr = tr, bl
    return [tl, tr, br, bl]


def dist2(a, b):
    dx = a[0] - b[0]
    dy = a[1] - b[1]
    return dx * dx + dy * dy
