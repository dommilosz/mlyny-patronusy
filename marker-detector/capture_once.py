"""
PC: szukaj markera aż do pierwszego LOCK, zapisz wyprostowany rysunek i zakończ.

  python capture_once.py          # kamera 0
  python capture_once.py 1        # inna kamera

Zapis: captures/drawing.png (+ drawing.pgm jak na ESP).
Okno: podgląd SEEK; Q / Esc — przerwij bez zapisu.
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
from core.detector import detect_marker, warp_drawing


def to_frame_gray(frame_bgr):
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    side = min(h, w)
    y0 = (h - side) // 2
    x0 = (w - side) // 2
    gray = gray[y0 : y0 + side, x0 : x0 + side]
    return cv2.resize(gray, (FRAME_SIZE, FRAME_SIZE), interpolation=cv2.INTER_AREA)


def warped_to_u8(warped):
    if warped is None:
        return None
    if isinstance(warped, np.ndarray):
        return warped.astype(np.uint8)
    return np.asarray(warped, dtype=np.uint8)


def save_drawing(img_u8, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    png = out_dir / "drawing.png"
    pgm = out_dir / "drawing.pgm"
    cv2.imwrite(str(png), img_u8)
    header = f"P5\n{img_u8.shape[1]} {img_u8.shape[0]}\n255\n".encode()
    with open(pgm, "wb") as f:
        f.write(header)
        f.write(img_u8.tobytes())
    print("saved", png)
    print("saved", pgm)


def main():
    cam_id = int(sys.argv[1]) if len(sys.argv) > 1 else 0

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
        print("Nie można otworzyć kamery. Użycie: python capture_once.py 0")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    out_dir = ROOT / "captures"
    print("SEEK until first marker…  (Q/Esc = abort)")

    n = 0
    t0 = time.time()
    scan_step = 4

    while True:
        ok_cap, frame = cap.read()
        if not ok_cap:
            print("brak klatki")
            break

        gray = to_frame_gray(frame)
        det = detect_marker(gray, scan_step=scan_step)
        n += 1
        now = time.time()
        if now - t0 >= 1.0:
            print(f"fps~{n} SEEK {det.message}")
            n = 0
            t0 = now

        vis = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
        status = f"SEEK {det.message}"
        color = (0, 165, 255)
        if det.ok:
            warped, rotation, wmsg = warp_drawing(
                det.binary, det.content_corners, out_size=FRAME_SIZE, fix_orientation=True
            )
            img = warped_to_u8(warped)
            if img is None:
                status = f"LOCK warp fail ({wmsg})"
            else:
                pts = np.array(det.finders, dtype=np.int32)
                cv2.polylines(vis, [pts], True, (0, 255, 0), 2)
                if det.content_corners:
                    cpts = np.array(det.content_corners, dtype=np.int32)
                    cv2.polylines(vis, [cpts], True, (255, 128, 0), 2)
                cv2.imshow("capture_once", vis)
                cv2.imshow("drawing", img)
                print(f"LOCK rot={rotation} {det.message}")
                save_drawing(img, out_dir)
                print("done")
                cap.release()
                cv2.waitKey(500)
                cv2.destroyAllWindows()
                return

        cv2.putText(vis, status, (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1)
        cv2.imshow("capture_once", vis)
        key = cv2.waitKey(1) & 0xFF
        if key in (27, ord("q"), ord("Q")):
            print("abort")
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
