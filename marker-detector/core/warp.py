"""Warp perspektywy — nearest-neighbor, bez OpenCV (OK na ESP32)."""

from .geometry import apply_homography, invert_homography, solve_homography


def warp_perspective(gray, src_corners, out_w, out_h):
    """
    gray: 2D [H][W] wartości 0..255
    src_corners: TL, TR, BR, BL w obrazie źródłowym
    Zwraca nowy obraz out_h x out_w (listy) lub None.
    """
    dst = [(0, 0), (out_w - 1, 0), (out_w - 1, out_h - 1), (0, out_h - 1)]
    h_fwd = solve_homography(src_corners, dst)
    if h_fwd is None:
        return None
    h_inv = invert_homography(h_fwd)
    if h_inv is None:
        return None

    src_h = len(gray)
    src_w = len(gray[0]) if src_h else 0
    out = [[0] * out_w for _ in range(out_h)]

    for y in range(out_h):
        row = out[y]
        for x in range(out_w):
            p = apply_homography(h_inv, x, y)
            if p is None:
                continue
            sx, sy = p
            ix = int(sx + 0.5)
            iy = int(sy + 0.5)
            if 0 <= ix < src_w and 0 <= iy < src_h:
                row[x] = int(gray[iy][ix])
    return out


# Layout z generate_marker.py (moduły):
# FINDER=7, GAP=2, BORDER=1, QUIET=2, CONTENT=25, TOTAL=49
_FINDER_C = 3.5          # środek findera od jego rogu
_QUIET = 2
_TOTAL = 49
_INNER = 2 + 7 + 2 + 1   # = 12 — początek białego pola
_INNER_END = _INNER + 25  # = 37 — początek przeciwległej ramy (poza białym)

_FINDER_MOD = (
    (_QUIET + _FINDER_C, _QUIET + _FINDER_C),
    (_TOTAL - _QUIET - _FINDER_C, _QUIET + _FINDER_C),
    (_TOTAL - _QUIET - _FINDER_C, _TOTAL - _QUIET - _FINDER_C),
    (_QUIET + _FINDER_C, _TOTAL - _QUIET - _FINDER_C),
)

# Lekki inset, żeby nearest-neighbor nie łapał czarnej ramy na krawędziach warpa
_PAD = 0.35
_CONTENT_MOD = (
    (_INNER + _PAD, _INNER + _PAD),
    (_INNER_END - _PAD, _INNER + _PAD),
    (_INNER_END - _PAD, _INNER_END - _PAD),
    (_INNER + _PAD, _INNER_END - _PAD),
)

# Legacy (affine inset) — tylko do podglądu/starych testów
CONTENT_FRAC = (_INNER - (_QUIET + _FINDER_C)) / (_TOTAL - 2 * _QUIET - 7)


def content_corners_from_finders(finder_corners, finder_size_avg=None, frac=None):
    """
    Mapuj 4 środki finderów (TL,TR,BR,BL) → narożniki wewnętrznego contentu.

    Homografia moduły→obraz (działa też przy perspektywie).
    Stary ułamkowy inset w px mylił trapez.
    """
    if len(finder_corners) != 4:
        return []

    # finder (image) <- module : H takie, że apply(H, mod) ≈ image
    h = solve_homography(list(_FINDER_MOD), list(finder_corners))
    if h is None:
        # fallback affine inset
        return _content_corners_affine(finder_corners, CONTENT_FRAC if frac is None else frac)

    out = []
    for mx, my in _CONTENT_MOD:
        p = apply_homography(h, mx, my)
        if p is None:
            return _content_corners_affine(finder_corners, CONTENT_FRAC if frac is None else frac)
        out.append(p)
    return out


def _content_corners_affine(finder_corners, frac):
    tl, tr, br, bl = finder_corners

    def inset_corner(p, toward_h, toward_v):
        return (
            p[0] + (toward_h[0] - p[0]) * frac + (toward_v[0] - p[0]) * frac,
            p[1] + (toward_h[1] - p[1]) * frac + (toward_v[1] - p[1]) * frac,
        )

    return [
        inset_corner(tl, tr, bl),
        inset_corner(tr, tl, br),
        inset_corner(br, bl, tr),
        inset_corner(bl, br, tl),
    ]
