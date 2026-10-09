"""
Stress test: losowe perspektywy + symulacja zdjęcia kartki
(nierówne oświetlenie, kolor papieru, szum, lekki blur).
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from generate_marker import build_modules, modules_to_image
from core.config import FRAME_SIZE
from core.detector import detect_and_warp, detect_marker, threshold_otsu_like


def make_marker_gray(module_px: int = 5) -> np.ndarray:
    modules = build_modules(with_demo_content=True)
    img = modules_to_image(modules, module_px=module_px, paper_a4=False)
    return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)


def random_perspective(gray: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    h, w = gray.shape
    src = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    # losowy trapez — narożniki wpadają do środka o 3–22%
    j = rng.uniform(0.03, 0.22, size=(4, 2))
    dst = np.float32([
        [w * j[0, 0], h * j[0, 1]],
        [w * (1 - j[1, 0]), h * j[1, 1]],
        [w * (1 - j[2, 0]), h * (1 - j[2, 1])],
        [w * j[3, 0], h * (1 - j[3, 1])],
    ])
    # lekka rotacja całej kartki w kadrze
    if rng.random() < 0.5:
        ang = float(rng.uniform(-18, 18))
        R = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        pts = dst.reshape(-1, 1, 2)
        dst = cv2.transform(pts, R).reshape(4, 2).astype(np.float32)

    M = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(gray, M, (w, h), borderValue=255)


def simulate_photo(gray: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Kartka + kamera: kolor papieru, gradient światła, cień, szum, blur."""
    h, w = gray.shape
    img = gray.astype(np.float32)

    # papier nie jest czysto biały — baza + lekki odcień
    paper = float(rng.uniform(210, 245))
    ink = float(rng.uniform(15, 55))
    # zbinaryzowany marker → „wydruk” na papierze
    mask_ink = img < 128
    img = np.full((h, w), paper, dtype=np.float32)
    img[mask_ink] = ink

    # nierówny papier (wolne plamy)
    blob = rng.normal(0, 1, (h // 8 + 1, w // 8 + 1)).astype(np.float32)
    blob = cv2.resize(blob, (w, h), interpolation=cv2.INTER_CUBIC)
    img += blob * float(rng.uniform(4, 14))

    # gradient oświetlenia (lampa z boku / góry)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    gx = float(rng.uniform(-0.35, 0.35))
    gy = float(rng.uniform(-0.35, 0.35))
    grad = 1.0 + gx * (xx / w - 0.5) * 2 + gy * (yy / h - 0.5) * 2
    img *= grad

    # miękki cień (elipsa)
    if rng.random() < 0.7:
        cx, cy = float(rng.uniform(0.2, 0.8) * w), float(rng.uniform(0.2, 0.8) * h)
        sx, sy = float(rng.uniform(0.25, 0.6) * w), float(rng.uniform(0.25, 0.6) * h)
        shadow = np.exp(-(((xx - cx) / sx) ** 2 + ((yy - cy) / sy) ** 2))
        img *= 1.0 - shadow * float(rng.uniform(0.12, 0.35))

    # winieta
    if rng.random() < 0.5:
        rx = (xx / w - 0.5) ** 2 + (yy / h - 0.5) ** 2
        img *= 1.0 - rx * float(rng.uniform(0.15, 0.45))

    # rozmycie optyki / kompresja OBS
    k = int(rng.choice([0, 0, 0, 3, 3]))
    if k:
        img = cv2.GaussianBlur(img, (k, k), 0)

    # szum kamery
    img += rng.normal(0, float(rng.uniform(2, 9)), (h, w)).astype(np.float32)

    # ekspozycja
    img *= float(rng.uniform(0.75, 1.25))
    img += float(rng.uniform(-15, 15))

    return np.clip(img, 0, 255).astype(np.uint8)


def to_camera_frame(gray: np.ndarray) -> np.ndarray:
    """Jak camera_test: crop do kwadratu + 240x240."""
    h, w = gray.shape
    side = min(h, w)
    y0 = (h - side) // 2
    x0 = (w - side) // 2
    crop = gray[y0:y0 + side, x0:x0 + side]
    # lekki margines tła wokół (kartka nie wypełnia całego kadru)
    canvas = np.full((side, side), int(np.median(crop)), dtype=np.uint8)
    scale = 0.88
    new = int(side * scale)
    small = cv2.resize(crop, (new, new), interpolation=cv2.INTER_AREA)
    off = (side - new) // 2
    canvas[off:off + new, off:off + new] = small
    return cv2.resize(canvas, (FRAME_SIZE, FRAME_SIZE), interpolation=cv2.INTER_AREA)


def run_battery(n: int = 40, seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    base = make_marker_gray(5)
    out = ROOT / "captures" / "stress"
    out.mkdir(parents=True, exist_ok=True)

    ok_n = 0
    fail_examples = []

    for i in range(n):
        view = random_perspective(base, rng)
        photo = simulate_photo(view, rng)
        frame = to_camera_frame(photo)

        # SEEK jak na żywo (step=4), potem pełny warp
        seek = detect_marker(frame, scan_step=4)
        full = detect_and_warp(frame, out_size=FRAME_SIZE, scan_step=2)
        ok = full.ok
        ok_n += int(ok)

        if (not ok) and len(fail_examples) < 8:
            fail_examples.append((i, frame, seek, full))
        if ok and i < 4:
            vis = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
            if full.finders:
                cv2.polylines(vis, [np.array(full.finders, np.int32)], True, (0, 255, 0), 1)
            if full.content_corners:
                cv2.polylines(vis, [np.array(full.content_corners, np.int32)], True, (0, 128, 255), 1)
            cv2.imwrite(str(out / f"ok_{i:02d}_in.png"), vis)
            cv2.imwrite(str(out / f"ok_{i:02d}_warp.png"), np.asarray(full.warped, np.uint8))

    rate = 100.0 * ok_n / n
    print(f"stress: {ok_n}/{n} OK ({rate:.0f}%)  seed={seed} frame={FRAME_SIZE}")

    for i, frame, seek, full in fail_examples:
        vis = cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
        for cx, cy, s in seek.centers:
            cv2.circle(vis, (int(cx), int(cy)), 3, (0, 255, 255), 1)
        cv2.putText(vis, full.message[:40], (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
        cv2.imwrite(str(out / f"fail_{i:02d}.png"), vis)

        binary = full.binary if full.binary is not None else seek.binary
        if binary is None:
            binary = threshold_otsu_like(frame)
        bw = np.asarray(binary, dtype=np.uint8)
        bw_vis = cv2.cvtColor(bw, cv2.COLOR_GRAY2BGR)
        for cx, cy, s in seek.centers:
            cv2.circle(bw_vis, (int(cx), int(cy)), 3, (0, 255, 255), 1)
        cv2.putText(bw_vis, "keyed B/W", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 200, 0), 1)
        cv2.imwrite(str(out / f"fail_{i:02d}_bw.png"), bw_vis)
        print(f"  fail #{i}: seek={len(seek.centers)} {seek.message} | full={full.message}")

    if fail_examples:
        print(f"zapisano przyklady -> {out}")
    assert rate >= 70.0, f"za niski sukces: {rate:.0f}% (oczekiwane >= 70%)"
    print("OK")


if __name__ == "__main__":
    n = 40
    if len(sys.argv) > 1:
        n = int(sys.argv[1])
    run_battery(n=n)
