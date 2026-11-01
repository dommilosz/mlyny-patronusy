"""Szuka markera aż do pierwszego LOCK, zapisuje PGM i przełącza player.

Podczas SEEK: podgląd kamery na wyświetlaczu z finderam / content quad.
"""

from time import ticks_diff, ticks_ms
import time

import config
import mlyny
from app.drawing import io_lock
from hw import camera
from hw import sd

_seek_req = False
_seek_cancel = False
_seeking = False


def request_seek():
    """Przycisk / API: uruchom szukanie markera."""
    global _seek_req, _seek_cancel
    _seek_cancel = False
    _seek_req = True


def cancel_seek():
    """Wyłącz SEEK — wróć do GIFa (idempotentne)."""
    global _seek_cancel, _seek_req
    _seek_req = False
    if _seek_cancel and not _seeking:
        return
    if not _seek_cancel:
        print("SEEK cancel")
    _seek_cancel = True


def toggle_seek():
    """Long D1: start SEEK albo wyłącz jeśli już trwa / w kolejce."""
    if _seeking or _seek_req:
        cancel_seek()
        return False
    request_seek()
    return True


def busy():
    # _seek_req też — GIF staje zanim kamera wstanie
    return _seeking or _seek_req


def _save_pgm(path, buf, w, h):
    header = "P5\n%d %d\n255\n" % (w, h)
    with open(path, "wb") as f:
        f.write(header)
        f.write(buf)
    print("saved", path, len(buf), "bytes")


def _feed():
    try:
        from app import watchdog

        watchdog.feed()
    except Exception:
        pass


def _leave_seek(st, cancelled=False):
    """Idle + czarne paski — GIF znów może blitować."""
    _feed()
    try:
        st.set("SEEK off" if cancelled else "", "1")
    except Exception:
        pass
    try:
        from hw.display import clear_letterbox

        clear_letterbox()
    except Exception:
        pass
    _feed()
    # krótka pauza zanim GIF znów weźmie SPI/SD
    time.sleep_ms(80)
    _feed()


def _wait_gif_idle(timeout_ms=2500):
    """Poczekaj aż GIF nie ładuje / nie blitje — inaczej kamera+SD wieszają ESP."""
    try:
        from app import gif as g
    except Exception:
        return
    t0 = ticks_ms()
    while ticks_diff(ticks_ms(), t0) < timeout_ms:
        _feed()
        try:
            if g.is_stable():
                # jeszcze chwila, żeby zwolnić SPI po ostatnim blicie
                time.sleep_ms(50)
                _feed()
                return
        except Exception:
            if not getattr(g, "_in_cycle", False):
                return
        time.sleep_ms(30)
    print("SEEK: gif still busy, continue anyway")


def seek_once():
    """Szuka markera, zapisuje drawing.pgm, każe playerowi go pokazać."""
    global _seeking, _seek_req, _seek_cancel
    if _seek_cancel:
        _seek_req = False
        _seek_cancel = False
        return False

    _seeking = True
    _seek_req = False
    cancelled = False
    try:
        from app import status as st
        from app import ui

        _wait_gif_idle()
        if _seek_cancel:
            cancelled = True
            _leave_seek(st, cancelled=True)
            return False

        _feed()
        sd.init()
        _feed()
        if _seek_cancel:
            cancelled = True
            _leave_seek(st, cancelled=True)
            return False

        cam = camera.get("gray")
        _feed()
        if _seek_cancel:
            cancelled = True
            _leave_seek(st, cancelled=True)
            return False

        print("SEEK until first marker…")
        st.set("SEEK marker", "0")

        n = 0
        t0 = ticks_ms()

        while True:
            _feed()
            if _seek_cancel:
                cancelled = True
                print("SEEK aborted")
                _leave_seek(st, cancelled=True)
                return False

            time.sleep_ms(200)
            if _seek_cancel:
                cancelled = True
                print("SEEK aborted")
                _leave_seek(st, cancelled=True)
                return False

            _feed()
            buf = camera.capture_gray240(cam)
            _feed()
            if _seek_cancel:
                cancelled = True
                print("SEEK aborted")
                _leave_seek(st, cancelled=True)
                return False

            ok, finders, content, binary, msg = mlyny.detect_marker(
                buf, config.FRAME, config.FRAME, 4
            )
            _feed()
            n += 1

            if _seek_cancel:
                cancelled = True
                print("SEEK aborted")
                _leave_seek(st, cancelled=True)
                return False

            try:
                ui.show_seek(
                    buf,
                    finders=finders if ok else None,
                    content=content if ok else None,
                    msg=msg or "",
                    locked=bool(ok),
                )
            except Exception as e:
                if config.VERBOSE:
                    print("ui seek", e)
            _feed()

            if ticks_diff(ticks_ms(), t0) >= 1000:
                st.set("SEEK %s" % (msg or "…"), "0")
                if config.VERBOSE:
                    print("fps~%d" % n, "SEEK", msg)
                n = 0
                t0 = ticks_ms()

            if not ok:
                continue

            src = binary if binary is not None else buf
            drawing = mlyny.warp(
                src, config.FRAME, config.FRAME, content, config.FRAME, config.FRAME
            )
            _feed()
            if drawing is None:
                print("LOCK but warp failed, keep seeking")
                continue

            if _seek_cancel:
                cancelled = True
                print("SEEK aborted")
                _leave_seek(st, cancelled=True)
                return False

            print("LOCK", msg)
            from app.gif import change_gif

            st.set("LOCK ok", "1")
            try:
                ui.show_seek(buf, finders=finders, content=content, msg="LOCK", locked=True)
                time.sleep_ms(300)
            except Exception:
                pass
            _feed()

            io_lock.acquire()
            try:
                _save_pgm(config.DRAWING_PGM, drawing, config.FRAME, config.FRAME)
                change_gif("drawing.pgm", _locked=True)
            except Exception as e:
                print("LOCK save/play", e)
                st.set("LOCK err", "1")
            finally:
                io_lock.release()
            return True
    finally:
        _feed()
        # najpierw wyczyść cancel, dopiero potem _seeking=False (GIF czeka na busy())
        if cancelled:
            _seek_cancel = False
            time.sleep_ms(50)
            _feed()
            _seeking = False
            return
        _seek_cancel = False
        try:
            from app import status as st

            if not st.is_idle():
                msg = (st.get()[0] or "")
                if msg.upper().startswith("SEEK"):
                    st.set("", "1")
        except Exception:
            pass
        _seeking = False
        _feed()


def loop(auto=True):
    global _seeking, _seek_req, _seek_cancel
    from app import watchdog

    watchdog.start()
    if auto:
        time.sleep_ms(400)
        try:
            seek_once()
        except Exception as e:
            print("marker auto SEEK err", e)
            from app import status as st

            st.set("SEEK cam err", "1")
    while True:
        try:
            watchdog.feed()
            if _seek_req and not _seeking and not _seek_cancel:
                seek_once()
            else:
                if _seek_cancel and not _seeking:
                    _seek_cancel = False
                time.sleep_ms(50)
        except Exception as e:
            print("marker SEEK err", e)
            _seeking = False
            _seek_req = False
            time.sleep_ms(300)
            watchdog.feed()
