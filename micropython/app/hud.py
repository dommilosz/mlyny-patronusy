"""Pasek statusu pod obrazem 240x240 (y=240..319 na ekranie 240x320)."""

import framebuf
import time

import config
from app.drawing import io_lock
from hw import display as display_hw

HUD_Y = 240
HUD_H = config.DISPLAY_H - HUD_Y  # 80
_COLS = config.DISPLAY_W // 8  # 30

# kolory jak w framebuf.RGB565 (ten sam format co disp.text)
_BG = 0x10A2
_FG = 0xFFFF
_ACCENT = 0x07FF
_DIM = 0x8410

_last = None
_last_ms = 0
_MIN_MS = 400
_buf = None
_fb = None


def _ensure_fb():
    global _buf, _fb
    if _fb is None:
        _buf = bytearray(config.DISPLAY_W * HUD_H * 2)
        _fb = framebuf.FrameBuffer(_buf, config.DISPLAY_W, HUD_H, framebuf.RGB565)


def _clip(s, n=None):
    if n is None:
        n = _COLS
    s = "" if s is None else str(s)
    if len(s) <= n:
        return s
    return s[: n - 1] + "~"


_ip_cache = ""
_ip_at = 0


def _wifi_line():
    global _ip_cache, _ip_at
    now = time.ticks_ms()
    # IP rzadko się zmienia — nie pytaj co odświeżenie
    if (not _ip_at) or time.ticks_diff(now, _ip_at) > 5000:
        _ip_at = now
        try:
            from hw import wifi

            _ip_cache = wifi.sta_ip() or ""
        except Exception:
            _ip_cache = ""
    if _ip_cache:
        return "WiFi " + _clip(_ip_cache, _COLS - 5)
    return "WiFi ---"


def _play_line():
    try:
        from app import gif as g

        name = getattr(g, "_loaded", None) or "-"
        kind = ""
        p = getattr(g, "_player", None)
        if p is not None:
            kind = getattr(p, "kind", "") or ""
        if kind:
            return _clip("Play %s [%s]" % (name, kind))
        return _clip("Play " + name)
    except Exception:
        return "Play -"


def _timing_line():
    """avg/max blit + lock wait (ms) — diagnostyka stutter."""
    try:
        from app import gif as g

        s = getattr(g, "_stats", None)
        if not s:
            return "T ---"
        return _clip(
            "T %d/%d L%d/%d g%d"
            % (
                s.get("blit_avg", 0),
                s.get("blit_max", 0),
                s.get("lock_avg", 0),
                s.get("lock_max", 0),
                s.get("gap", 0),
            )
        )
    except Exception:
        return "T ?"


def _task_line():
    try:
        from app import status as st

        msg, flag = st.get()
        busy = flag != "1"
        msg = (msg or "").strip() or ("idle" if not busy else "busy")
        prefix = ">" if busy else " "
        return _clip(prefix + " " + msg)
    except Exception:
        return " ?"


def _compose():
    return (_wifi_line(), _play_line(), _timing_line(), _task_line())


def _paint(lines):
    _ensure_fb()
    fb = _fb
    fb.fill(_BG)
    # separator u góry paska
    for x in range(config.DISPLAY_W):
        fb.pixel(x, 0, _ACCENT)

    y = 4
    colors = (_ACCENT, _FG, 0xFFE0, _DIM)  # timing = żółty
    for i, line in enumerate(lines):
        col = colors[i] if i < len(colors) else _FG
        fb.text(line, 2, y, col)
        y += 13

    display_hw.get().blit_buffer(_buf, 0, HUD_Y, config.DISPLAY_W, HUD_H)


def draw(force=False):
    """Odśwież HUD (nieblokujące, jeśli SPI zajęte — pomija)."""
    global _last, _last_ms
    now = time.ticks_ms()
    if not force and _last_ms and time.ticks_diff(now, _last_ms) < _MIN_MS:
        return
    lines = _compose()
    if not force and lines == _last:
        _last_ms = now
        return

    if not io_lock.acquire(False):
        return
    try:
        _paint(lines)
        _last = lines
        _last_ms = now
    finally:
        io_lock.release()


def invalidate():
    global _last
    _last = None
