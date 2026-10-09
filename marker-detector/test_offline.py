"""Test offline: wykryj findery na wygenerowanym znaczniku (+ symulacja perspektywy)."""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from generate_marker import build_modules, modules_to_image
from core.config import FRAME_SIZE
from core.detector import detect_and_warp


def main():
    modules = build_modules(with_demo_content=True)
    img = modules_to_image(modules, module_px=6, paper_a4=False)
    gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)

    # Prosty test bez perspektywy
    r = detect_and_warp(gray, out_size=FRAME_SIZE, scan_step=1)
    print("flat:", r.ok, r.message, "finders", len(r.finders), f"warp={FRAME_SIZE}x{FRAME_SIZE}")
    assert r.ok, "detekcja na płaskim znaczniku nieudana"

    # Symulacja trapezu (perspektywa)
    h, w = gray.shape
    src = np.float32([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]])
    dst = np.float32([
        [w * 0.12, h * 0.18],
        [w * 0.92, h * 0.05],
        [w * 0.88, h * 0.95],
        [w * 0.08, h * 0.85],
    ])
    M = cv2.getPerspectiveTransform(src, dst)
    warped_view = cv2.warpPerspective(gray, M, (w, h), borderValue=255)

    r2 = detect_and_warp(warped_view, out_size=FRAME_SIZE, scan_step=1)
    print("perspective:", r2.ok, r2.message, "finders", len(r2.finders))
    assert r2.ok, "detekcja przy perspektywie nieudana"
    assert len(r2.warped) == FRAME_SIZE and len(r2.warped[0]) == FRAME_SIZE

    out = ROOT / "captures"
    out.mkdir(exist_ok=True)
    vis = cv2.cvtColor(warped_view, cv2.COLOR_GRAY2BGR)
    if r2.finders:
        pts = np.array(r2.finders, dtype=np.int32)
        cv2.polylines(vis, [pts], True, (0, 255, 0), 2)
    if r2.content_corners:
        pts = np.array(r2.content_corners, dtype=np.int32)
        cv2.polylines(vis, [pts], True, (0, 128, 255), 2)
    cv2.imwrite(str(out / "test_perspective_in.png"), vis)
    cv2.imwrite(str(out / "test_warp_out.png"), np.asarray(r2.warped, dtype=np.uint8))
    print("OK — captures/test_*.png")


if __name__ == "__main__":
    main()
