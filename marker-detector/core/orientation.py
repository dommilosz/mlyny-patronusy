"""
Orientacja znacznika: 3 kreski w luce NAD górną ramą pola rysunku.

Warp 240x240 to tylko białe pole rysunku — kreski wykrywamy
w obrazie kamery, w luce tuż na zewnątrz content_corners.
"""


def detect_orientation(gray, content_corners):
    """
    gray: 2D [H][W]
    content_corners: TL, TR, BR, BL pola rysunku
    Zwraca obrót CCW 0/90/180/270, żeby kreski były u góry.
    """
    if not content_corners or len(content_corners) != 4:
        return 0

    scores = [(edge_i * 90, _orientation_edge_score(gray, content_corners, edge_i))
              for edge_i in range(4)]
    scores.sort(key=lambda t: -t[1])
    # Remis / słaby sygnał → bez obrotu
    if scores[0][1] < 20:
        return 0
    return scores[0][0]


def _pix(gray, x, y):
    h = len(gray)
    w = len(gray[0]) if h else 0
    ix, iy = int(x + 0.5), int(y + 0.5)
    if 0 <= ix < w and 0 <= iy < h:
        return int(gray[iy][ix])
    return 255


def _orientation_edge_score(gray, corners, edge_i):
    """
    Szukaj 3 ciemnych skupisk w luce GAP (za ramą).
    Solidna rama = 1 długi run → niski score.
    """
    a = corners[edge_i]
    b = corners[(edge_i + 1) % 4]
    cx = sum(p[0] for p in corners) * 0.25
    cy = sum(p[1] for p in corners) * 0.25
    mx = (a[0] + b[0]) * 0.5
    my = (a[1] + b[1]) * 0.5
    ox, oy = mx - cx, my - cy
    span = ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    if span < 1:
        return 0
    nrm = (ox * ox + oy * oy) ** 0.5
    if nrm < 1e-6:
        return 0
    ux, uy = ox / nrm, oy / nrm

    best = 0
    samples = 64
    # 1–3 moduły od wewnętrznej krawędzi (CONTENT=25 → ~0.04–0.14 span)
    for dist_frac in (0.05, 0.08, 0.11, 0.14):
        d = span * dist_frac
        dx, dy = ux * d, uy * d
        profile = []
        for i in range(samples):
            t = (i + 0.5) / samples
            if t < 0.12 or t > 0.88:
                profile.append(0)
                continue
            x = a[0] + (b[0] - a[0]) * t + dx
            y = a[1] + (b[1] - a[1]) * t + dy
            profile.append(1 if _pix(gray, x, y) < 140 else 0)

        clusters = _count_clusters(profile)
        dark = sum(profile)
        if clusters == 3:
            score = dark + 50
        elif clusters == 2:
            score = dark + 20
        elif clusters >= 4:
            score = dark // 2
        else:
            # 0–1 skupisko: rama albo pusto
            score = max(0, dark - 25)
        if score > best:
            best = score
    return best


def _count_clusters(profile):
    clusters = 0
    in_run = False
    for v in profile:
        if v and not in_run:
            clusters += 1
            in_run = True
        elif not v:
            in_run = False
    return clusters


def rotate_warped(warped, degrees):
    """Obróć 2D listę o 0/90/180/270 stopni CCW."""
    img = warped
    for _ in range((degrees // 90) % 4):
        h = len(img)
        img = [[img[y][x] for y in range(h - 1, -1, -1)] for x in range(len(img[0]))]
    return img
