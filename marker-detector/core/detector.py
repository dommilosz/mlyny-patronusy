"""Główny pipeline detekcji znacznika Młyny.

Strategia:
0) kluczowanie → czarny/biały (1× na klatkę)
1) detect_marker na binary — findery + narożniki
2) warp_drawing z binary — czysty rysunek długopisu 240x240
"""

from dataclasses import dataclass, field

from .finder import find_finder_centers, pick_four_finders
from .orientation import detect_orientation, rotate_warped
from .warp import content_corners_from_finders, warp_perspective


@dataclass
class DetectionResult:
    ok: bool
    finders: list
    content_corners: list
    warped: list | None
    rotation: int = 0
    message: str = ""
    centers: list = field(default_factory=list)
    binary: object | None = None  # klucz B/W tej klatki (do warpu / UI)


def threshold_otsu_like(gray):
    """
    Kluczowanie na 2 kolory (lokalna średnia).
    Działa przy nierównym oświetleniu kartki.
    """
    try:
        import numpy as np
        if isinstance(gray, np.ndarray):
            g = gray.astype(np.float32)
            block = 25 if min(g.shape) >= 80 else max(9, (min(g.shape) // 8) | 1)
            if block % 2 == 0:
                block += 1
            local = cv2_blur(g, block)
            # Wieksze C = tylko wyraznie czarny atrament (dlugopis), mniej szumu papieru
            c = 16.0
            return np.where(g < local - c, np.uint8(0), np.uint8(255))
    except Exception:
        pass

    return _threshold_blocks(gray, block=24, c=16)


def cv2_blur(g, block):
    import cv2
    return cv2.blur(g, (block, block))


def _threshold_blocks(gray, block=24, c=16):
    h = len(gray)
    w = len(gray[0]) if h else 0
    if h == 0 or w == 0:
        return []
    binary = [[255] * w for _ in range(h)]
    by = max(8, block)
    bx = max(8, block)
    for y0 in range(0, h, by):
        y1 = min(h, y0 + by)
        for x0 in range(0, w, bx):
            x1 = min(w, x0 + bx)
            total = 0
            count = 0
            for y in range(y0, y1, 2):
                row = gray[y]
                for x in range(x0, x1, 2):
                    total += int(row[x])
                    count += 1
            thr = total // max(count, 1) - c
            for y in range(y0, y1):
                row = gray[y]
                brow = binary[y]
                for x in range(x0, x1):
                    brow[x] = 0 if int(row[x]) < thr else 255
    return binary


def detect_marker(gray, scan_step=2, binary=None):
    """
    Szybka faza na obrazie B/W. Jeśli binary=None — kluczuje gray raz.
    """
    if binary is None:
        binary = threshold_otsu_like(gray)
    if binary is None:
        empty = True
    elif hasattr(binary, "size"):
        empty = int(binary.size) == 0
    else:
        empty = len(binary) == 0
    if empty:
        return DetectionResult(False, [], [], None, 0, "empty frame", [], None)

    step = max(1, int(scan_step))
    centers = find_finder_centers(binary, step=step, y_phase=0)
    if len(centers) < 4 and step > 1:
        extra = find_finder_centers(binary, step=step, y_phase=step // 2)
        if extra:
            centers = _merge_centers(centers, extra, merge_dist=max(10, step * 5))

    if len(centers) < 4:
        return DetectionResult(
            False, [], [], None, 0,
            f"finders: {len(centers)}/4",
            centers,
            binary,
        )

    quad = pick_four_finders(centers)
    if quad is None:
        return DetectionResult(False, [], [], None, 0, "no quad", centers, binary)

    sizes = []
    for q in quad:
        best_s = 20.0
        best_d = 1e18
        for cx, cy, s in centers:
            d = (cx - q[0]) ** 2 + (cy - q[1]) ** 2
            if d < best_d:
                best_d = d
                best_s = s
        sizes.append(best_s)
    content = content_corners_from_finders(quad, sum(sizes) / 4.0)

    return DetectionResult(True, quad, content, None, 0, "lock", centers, binary)


def _merge_centers(a, b, merge_dist=12):
    from .finder import _cluster_centers
    return _cluster_centers(list(a) + list(b), merge_dist=merge_dist)


def warp_drawing(binary, content_corners, out_size=240, fix_orientation=True):
    """
    Warp z obrazu już zbinaryzowanego (czarny/biały) — czystszy długopis,
    bez ponownego progowania.
    """
    warped = warp_perspective(binary, content_corners, out_size, out_size)
    if warped is None:
        return None, 0, "homografia nieudana"

    rotation = 0
    if fix_orientation:
        rotation = detect_orientation(binary, content_corners)
        if rotation:
            warped = rotate_warped(warped, rotation)
    return warped, rotation, "ok"


def detect_and_warp(gray, out_size=240, scan_step=2, fix_orientation=True):
    """Klucz B/W raz → detect → warp z binary."""
    binary = threshold_otsu_like(gray)
    det = detect_marker(gray, scan_step=scan_step, binary=binary)
    if not det.ok:
        return det

    warped, rotation, msg = warp_drawing(
        binary, det.content_corners, out_size=out_size, fix_orientation=fix_orientation
    )
    if warped is None:
        return DetectionResult(
            False, det.finders, det.content_corners, None, 0, msg, det.centers, binary
        )

    return DetectionResult(
        True, det.finders, det.content_corners, warped, rotation, msg, det.centers, binary
    )
