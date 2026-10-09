"""
ESP32-S3 Sense + OV2640 + mlyny.

Szuka markera aż do pierwszego LOCK, zapisuje wyprostowany rysunek i kończy.
Plik: /drawing.pgm (grayscale 240x240, otwierasz na PC).
"""

from time import ticks_ms, ticks_diff
import time
from camera_init import get_cam
import ram_init
import mlyny

FRAME = 240
OUT_PATH = "/sd/drawing.pgm"

def capture_gray240(cam):
    buf = cam.capture()
    if callable(buf):
        buf = buf()
    if hasattr(buf, "bytearray"):
        buf = buf.bytearray()
    mv = memoryview(buf)
    if len(mv) != FRAME * FRAME:
        raise ValueError("expected %d bytes, got %d" % (FRAME * FRAME, len(mv)))
    return bytearray(mv)


def save_pgm(path, buf, w, h):
    header = "P5\n%d %d\n255\n" % (w, h)
    with open(path, "wb") as f:
        f.write(header)
        f.write(buf)
    print("saved", path, len(buf), "bytes")


def main():
    cam = get_cam()
    print("SEEK until first marker…")

    n = 0
    t0 = ticks_ms()

    while True:
        time.sleep(.3)
        buf = capture_gray240(cam)
        ok, finders, content, binary, msg = mlyny.detect_marker(buf, FRAME, FRAME, 4)
        n += 1
        if ticks_diff(ticks_ms(), t0) >= 1000:
            print("fps~%d" % n, "SEEK", msg)
            n = 0
            t0 = ticks_ms()

        if not ok:
            continue

        src = binary if binary is not None else buf
        drawing = mlyny.warp(src, FRAME, FRAME, content, FRAME, FRAME)
        if drawing is None:
            print("LOCK but warp failed, keep seeking")
            continue

        print("LOCK", msg)
        save_pgm(OUT_PATH, drawing, FRAME, FRAME)
        print("done")
        return

from draw_pgm import draw_pgm
def marker_loop():
    main()
    draw_pgm("/sd/drawing.pgm")
    
marker_loop()
