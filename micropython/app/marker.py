"""Szuka markera aż do pierwszego LOCK, zapisuje PGM i rysuje na ekranie."""

from time import ticks_diff, ticks_ms
import time

import config
import mlyny
from app.draw_pgm import draw_pgm
from hw import camera
from hw import sd


def _save_pgm(path, buf, w, h):
    header = "P5\n%d %d\n255\n" % (w, h)
    with open(path, "wb") as f:
        f.write(header)
        f.write(buf)
    print("saved", path, len(buf), "bytes")


def seek_once():
    """Szuka markera, zapisuje drawing.pgm. Zwraca True przy sukcesie."""
    sd.init()
    cam = camera.get("gray")
    print("SEEK until first marker…")

    n = 0
    t0 = ticks_ms()

    while True:
        time.sleep(0.3)
        buf = camera.capture_gray240(cam)
        ok, finders, content, binary, msg = mlyny.detect_marker(
            buf, config.FRAME, config.FRAME, 4
        )
        n += 1
        if ticks_diff(ticks_ms(), t0) >= 1000:
            if config.VERBOSE:
                print("fps~%d" % n, "SEEK", msg)
            n = 0
            t0 = ticks_ms()

        if not ok:
            continue

        src = binary if binary is not None else buf
        drawing = mlyny.warp(src, config.FRAME, config.FRAME, content, config.FRAME, config.FRAME)
        if drawing is None:
            print("LOCK but warp failed, keep seeking")
            continue

        print("LOCK", msg)
        _save_pgm(config.DRAWING_PGM, drawing, config.FRAME, config.FRAME)
        return True


def loop():
    seek_once()
    draw_pgm(config.DRAWING_PGM)
