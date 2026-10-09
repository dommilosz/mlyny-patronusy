"""
Live test detektora na kamerze komputera.

Strategia FPS:
  — co klatkę: tanie wykrywanie finderów (szukanie markera)
  — po locku: drogi warp rysunku (throttled)

Sterowanie:
  Q / Esc  — wyjście
  S        — zapisz klatkę + warp
  F        — scan_step 2 <-> 4
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from core.config import FRAME_SIZE
from core.detector import detect_marker, warp_drawing, threshold_otsu_like


def to_list_gray(frame_bgr):
    """Skaluj do 240x240 (jak na ESP32-S3)."""
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    side = min(h, w)
    y0 = (h - side) // 2
    x0 = (w - side) // 2
    gray = gray[y0:y0 + side, x0:x0 + side]
    return cv2.resize(gray, (FRAME_SIZE, FRAME_SIZE), interpolation=cv2.INTER_AREA)


def draw_overlay(vis, result):
    for cx, cy, s in result.centers:
        cv2.circle(vis, (int(cx), int(cy)), max(3, int(s * 0.08)), (0, 255, 255), 1)
    if result.finders:
        pts = np.array(result.finders, dtype=np.int32)
        cv2.polylines(vis, [pts], True, (0, 255, 0), 2)
        for i, (x, y) in enumerate(result.finders):
            cv2.circle(vis, (int(x), int(y)), 5, (0, 255, 0), -1)
            cv2.putText(vis, ["TL", "TR", "BR", "BL"][i], (int(x) + 6, int(y) - 6),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)
    if result.content_corners:
        pts = np.array(result.content_corners, dtype=np.int32)
        cv2.polylines(vis, [pts], True, (255, 128, 0), 2)


def main():
    cam_id = 0
    if len(sys.argv) > 1:
        cam_id = int(sys.argv[1])

    try:
        from pygrabber.dshow_graph import FilterGraph
        names = FilterGraph().get_input_devices()
        print("Kamery:", list(enumerate(names)))
        if cam_id < len(names):
            print(f"Używam [{cam_id}] {names[cam_id]}")
    except Exception:
        pass

    cap = cv2.VideoCapture(cam_id, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(cam_id)
    if not cap.isOpened():
        print("Nie można otworzyć kamery. Podaj indeks: python camera_test.py 0")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    out_dir = ROOT / "captures"
    out_dir.mkdir(exist_ok=True)

    # Szukanie: większy krok = więcej FPS. Po locku: gęstszy skan przed warpem.
    search_step = 4
    lock_step = 2
    warp_interval = 0.12  # s — rysunek odświeżany ~8 Hz, tracking finderów co klatkę

    print(
        f"Kamera OK @ {FRAME_SIZE}x{FRAME_SIZE}. "
        "Szukanie=szybkie, warp=po locku. Q=wyjście, S=zapis, F=step"
    )

    fps_t = time.time()
    fps_n = 0
    fps = 0.0
    last_warp_t = 0.0
    last_warped = None
    last_rotation = 0

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Brak klatki z kamery")
            break

        gray = to_list_gray(frame)

        # 0) klucz B/W raz na klatkę
        binary = threshold_otsu_like(gray)

        # 1) seek na binary
        result = detect_marker(gray, scan_step=search_step, binary=binary)

        # 2) warp też z binary (throttled)
        now = time.time()
        if result.ok and (now - last_warp_t) >= warp_interval:
            if search_step != lock_step:
                refined = detect_marker(gray, scan_step=lock_step, binary=binary)
                if refined.ok:
                    result = refined
            warped, rotation, msg = warp_drawing(
                binary, result.content_corners, out_size=FRAME_SIZE
            )
            if warped is not None:
                last_warped = warped
                last_rotation = rotation
                last_warp_t = now
                result = _with_warp(result, warped, rotation, msg)
            else:
                result.message = msg
        elif result.ok and last_warped is not None:
            result = _with_warp(result, last_warped, last_rotation, "lock")
        elif not result.ok:
            last_warped = None

        # podgląd: opcjonalnie pokaż klucz B/W (łatwiej debug)
        vis = cv2.cvtColor(np.asarray(binary, dtype=np.uint8), cv2.COLOR_GRAY2BGR)
        draw_overlay(vis, result)

        status = result.message
        color = (0, 200, 0) if result.ok else (0, 0, 255)
        cv2.putText(vis, status, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)
        phase = "LOCK" if result.ok else "SEEK"
        cv2.putText(
            vis,
            f"fps~{fps:.0f} {phase} {FRAME_SIZE}x{FRAME_SIZE} step={search_step}",
            (8, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 200, 200), 1,
        )

        cv2.imshow("mlyny detector", vis)

        if last_warped is not None and result.ok:
            cv2.imshow("warped content", np.asarray(last_warped, dtype=np.uint8))
        else:
            blank = np.zeros((FRAME_SIZE, FRAME_SIZE), dtype=np.uint8)
            cv2.putText(blank, "seeking...", (50, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.7, 180, 1)
            cv2.imshow("warped content", blank)

        fps_n += 1
        if time.time() - fps_t >= 1.0:
            fps = fps_n / (time.time() - fps_t)
            fps_t = time.time()
            fps_n = 0

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q"), 27):
            break
        if key in (ord("s"), ord("S")) and last_warped is not None:
            ts = int(time.time())
            cv2.imwrite(str(out_dir / f"frame_{ts}.png"), vis)
            cv2.imwrite(str(out_dir / f"warp_{ts}.png"), np.asarray(last_warped, dtype=np.uint8))
            print(f"Zapisano captures/frame_{ts}.png i warp_{ts}.png")
        if key in (ord("f"), ord("F")):
            search_step = 2 if search_step == 4 else 4
            print(f"search_step={search_step}")

    cap.release()
    cv2.destroyAllWindows()


def _with_warp(det, warped, rotation, message):
    from core.detector import DetectionResult
    return DetectionResult(
        True, det.finders, det.content_corners, warped, rotation, message,
        det.centers, det.binary,
    )


if __name__ == "__main__":
    main()
