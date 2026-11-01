"""Ekran ładowania + pomiary czasu (BOOT TIMING)."""

import time

from app.drawing import io_lock
from hw import display as display_hw

_CYAN = 0x07FF
_DIM = 0x8410
_GREEN = 0x07E0
_YELLOW = 0xFFE0
_BG = 0x10A2
_RED = 0xF800
_WHITE = 0xFFFF

_active = False
_line_i = 0
_status_y = 0
_Y0 = 72
_LH = 16
_MAX = 11
_media_ready = False

# timing
_t0 = 0
_t_last = 0
_timings = []  # (name, abs_ms, delta_ms)


def busy():
    return _active


def media_is_ready():
    return _media_ready


def _disp():
    return display_hw.get()


def _timing_print(*args):
    """UART tylko gdy BOOT_TIMING — inaczej CDC potrafi zablokować cold boot na ~20 s."""
    try:
        import config

        if getattr(config, "BOOT_TIMING", False):
            print(*args)
    except Exception:
        pass


def _mark(name):
    """Zapisz punkt czasu od startu begin() / mark_start()."""
    global _t_last
    now = time.ticks_ms()
    if not _t0:
        return 0
    abs_ms = time.ticks_diff(now, _t0)
    delta = time.ticks_diff(now, _t_last) if _t_last else abs_ms
    _t_last = now
    _timings.append((name, abs_ms, delta))
    _timing_print("BOOT_T +%4d ms  d=%4d ms  %s" % (abs_ms, delta, name))
    return abs_ms


def mark_start():
    """Wywołaj PRZED display.init — punkt 0 timingów."""
    global _t0, _t_last, _timings
    _t0 = time.ticks_ms()
    _t_last = _t0
    _timings = []
    _timing_print("BOOT_T ---- start ----")


def mark(name):
    return _mark(name)


def begin():
    global _active, _line_i, _status_y, _media_ready
    if not _t0:
        mark_start()
    _active = True
    _media_ready = False
    _line_i = 0
    _mark("boot.begin")
    if not io_lock.acquire(True):
        return
    try:
        d = _disp()
        d.fill(_BG)
        try:
            d.text("mlyny", 12, 24, _CYAN)
            d.text("starting", 12, 44, _DIM)
        except Exception:
            pass
    finally:
        io_lock.release()
    _mark("boot.paint")
    try:
        import machine

        uid = machine.unique_id()
        tail = uid[-3:] if uid and len(uid) >= 3 else (uid or b"")
        sid = "".join("%02X" % b for b in tail) if tail else "?"
        step("id " + sid, ok=True)
    except Exception:
        pass
    _status_y = _Y0 + (_MAX - 1) * _LH


def step(msg, ok=None):
    global _line_i
    if not _active:
        _mark("step:" + str(msg)[:20])
        return
    if ok is True:
        col, prefix = _GREEN, "+ "
    elif ok is False:
        col, prefix = _RED, "! "
    else:
        col, prefix = _YELLOW, "> "
    txt = (prefix + str(msg))[:28]
    limit = _MAX - 1
    if _line_i >= limit:
        _line_i = limit - 1
    y = _Y0 + _line_i * _LH
    if io_lock.acquire(False):
        try:
            d = _disp()
            d.fill_rect(0, y, 240, _LH, _BG)
            try:
                d.text(txt, 12, y, col)
            except Exception:
                pass
            _line_i += 1
        finally:
            io_lock.release()
    _mark(str(msg)[:24])


def status(msg):
    if not _active:
        return
    txt = ("> " + str(msg))[:28]
    if not io_lock.acquire(False):
        return
    try:
        d = _disp()
        d.fill_rect(0, _status_y, 240, _LH, _BG)
        try:
            d.text(txt, 12, _status_y, _WHITE)
        except Exception:
            pass
    finally:
        io_lock.release()


def media_ready(name=""):
    global _media_ready
    if _media_ready:
        return
    _media_ready = True
    label = ("media " + str(name)[:18]) if name else "media ok"
    step(label, ok=True)


def wait_media(timeout_ms=5000):
    t0 = time.ticks_ms()
    n = 0
    _mark("wait_media.start")
    while not _media_ready:
        ms = time.ticks_diff(time.ticks_ms(), t0)
        if ms >= timeout_ms:
            step("media timeout", ok=False)
            _mark("wait_media.TIMEOUT")
            return False
        if n % 3 == 0:
            status("media %d.%ds" % (ms // 1000, (ms // 100) % 10))
        n += 1
        time.sleep_ms(100)
    _mark("wait_media.done")
    return True


def summary():
    """Wypisz tabelę timingów na UART (tylko BOOT_TIMING)."""
    try:
        import config

        if not getattr(config, "BOOT_TIMING", False):
            return
    except Exception:
        return
    print("BOOT_T ==== SUMMARY ====")
    if not _timings:
        print("BOOT_T (brak danych)")
        return
    total = _timings[-1][1]
    ranked = sorted(_timings, key=lambda x: -x[2])
    print("BOOT_T total %d ms" % total)
    print("BOOT_T -- by step --")
    for name, abs_ms, delta in _timings:
        print("BOOT_T %5d  d=%5d  %s" % (abs_ms, delta, name))
    print("BOOT_T -- slowest --")
    for name, abs_ms, delta in ranked[:8]:
        if delta < 5:
            continue
        pct = (100 * delta) // total if total else 0
        print("BOOT_T d=%5d (%2d%%)  %s" % (delta, pct, name))
    print("BOOT_T =================")


def done(msg="ready"):
    global _active
    if _active:
        step(msg, ok=True)
    _mark("boot.done")
    _active = False
    try:
        from hw.display import clear_letterbox

        clear_letterbox()
    except Exception:
        pass
    _mark("after_letterbox")
    summary()
    # bez UART — na cold boot print() po CDC potrafi wisieć sekundy
    try:
        total = _timings[-1][1] if _timings else 0
        if io_lock.acquire(False):
            try:
                d = _disp()
                d.fill_rect(0, 0, 240, 12, _BG)
                d.text("boot %dms" % total, 4, 2, _DIM)
            except Exception:
                pass
            finally:
                io_lock.release()
    except Exception:
        pass
