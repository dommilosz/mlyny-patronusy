"""UI na wyświetlaczu: WiFi (long D0) oraz podgląd kamery + markery (SEEK)."""

import time

import micropython

import config
from app.drawing import io_lock
from hw import display as display_hw

# RGB565
_BLACK = 0x0000
_WHITE = 0xFFFF
_DIM = 0x8410
_CYAN = 0x07FF
_GREEN = 0x07E0
_RED = 0xF800
_YELLOW = 0xFFE0
_BG = 0x10A2

_wifi_on = False
_CHUNK = 16
_raw = None
_rgb = None
_lut = None


def wifi_busy():
    return _wifi_on


def busy():
    """GIF ma stanąć gdy UI WiFi albo SEEK rysuje kamerę."""
    if _wifi_on:
        return True
    try:
        from app import marker

        if marker.busy():
            return True
    except Exception:
        pass
    return False


def dismiss_wifi():
    """Wyłącz ekran WiFi → z powrotem do GIFa."""
    global _wifi_on
    if not _wifi_on:
        return
    _wifi_on = False
    try:
        from app import status

        status.set("", "1")
    except Exception:
        pass
    try:
        from hw.display import clear_letterbox

        clear_letterbox()
    except Exception:
        pass
    print("ui wifi off → gif")


def toggle_wifi():
    """Long D0: pokaż WiFi albo zamknij."""
    if _wifi_on:
        dismiss_wifi()
        return False
    # nie mieszaj z SEEK
    try:
        from app import marker

        if marker.busy():
            marker.cancel_seek()
    except Exception:
        pass
    show_wifi()
    return True


def _disp():
    return display_hw.get()


def _ensure_bufs():
    global _raw, _rgb, _lut
    need = config.FRAME * _CHUNK
    if _raw is None or len(_raw) < need:
        _raw = bytearray(need)
        _rgb = bytearray(need * 2)
    if _lut is None:
        lut = bytearray(512)
        for g in range(256):
            c = ((g & 0xF8) << 8) | ((g & 0xFC) << 3) | (g >> 3)
            lut[g * 2] = (c >> 8) & 0xFF
            lut[g * 2 + 1] = c & 0xFF
        _lut = lut


@micropython.viper
def _expand(src: ptr8, dst: ptr8, lut: ptr8, n: int):
    i = 0
    while i < n:
        g = int(src[i])
        j = g << 1
        k = i << 1
        dst[k] = lut[j]
        dst[k + 1] = lut[j + 1]
        i += 1


def _blit_gray(disp, gray, x0, y0):
    """Gray 240x240 → RGB565 na ekran (chunkami, bez pełnego bufora)."""
    _ensure_bufs()
    w = config.FRAME
    lut = _lut
    rgb = _rgb
    n = len(gray)
    y = 0
    while y < config.FRAME:
        lines = _CHUNK if (config.FRAME - y) >= _CHUNK else (config.FRAME - y)
        nbytes = lines * w
        off = y * w
        if off + nbytes > n:
            break
        _raw[0:nbytes] = memoryview(gray)[off : off + nbytes]
        _expand(_raw, rgb, lut, nbytes)
        disp.blit_buffer(memoryview(rgb)[0 : nbytes * 2], x0, y0 + y, w, lines)
        y += lines


def _pt(p):
    if isinstance(p, (tuple, list)) and len(p) >= 2:
        return int(p[0]), int(p[1])
    return int(p[0]), int(p[1])


def _cross(disp, x, y, r, color):
    x += config.FRAME_X
    y += config.FRAME_Y
    disp.hline(x - r, y, 2 * r + 1, color)
    disp.vline(x, y - r, 2 * r + 1, color)


def _quad(disp, pts, color):
    if not pts or len(pts) < 4:
        return
    xy = [_pt(p) for p in pts]
    for i in range(4):
        x0, y0 = xy[i]
        x1, y1 = xy[(i + 1) % 4]
        disp.line(
            config.FRAME_X + x0,
            config.FRAME_Y + y0,
            config.FRAME_X + x1,
            config.FRAME_Y + y1,
            color,
        )


def _banner(disp, line1, line2=""):
    """Tekst w czarnym pasku nad obrazem."""
    h = config.FRAME_Y if config.FRAME_Y > 0 else 40
    disp.fill_rect(0, 0, config.DISPLAY_W, h, _BLACK)
    try:
        disp.text(line1[:28], 4, 8, _CYAN)
        if line2:
            disp.text(line2[:28], 4, 22, _WHITE)
    except Exception:
        pass
    # dolny pasek
    y1 = config.FRAME_Y + config.FRAME
    if y1 < config.DISPLAY_H:
        disp.fill_rect(0, y1, config.DISPLAY_W, config.DISPLAY_H - y1, _BLACK)


def show_wifi():
    """Ekran statusu WiFi — zostaje aż dismiss / toggle (jak SEEK)."""
    global _wifi_on
    from hw import wifi
    from app import status

    _wifi_on = True
    status.set("WIFI UI", "0")
    try:
        info = wifi.status_info()
    except Exception as e:
        info = {"ok": False, "error": str(e), "mode": "err"}

    mode = info.get("mode") or "off"
    lines = ["WiFi", "mode: " + str(mode)]
    if mode == "sta":
        sta = info.get("sta") or {}
        lines.append("SSID " + str(sta.get("ssid") or info.get("ssid_cfg") or "?"))
        lines.append("IP   " + str(sta.get("ip") or "—"))
        rssi = sta.get("rssi")
        if rssi is not None:
            lines.append("RSSI %s dBm" % rssi)
    elif mode == "ap":
        ap = info.get("ap") or {}
        lines.append("AP   " + str(ap.get("ssid") or info.get("ap_ssid_default") or "?"))
        lines.append("IP   " + str(ap.get("ip") or "—"))
    else:
        lines.append("cfg  " + str(info.get("ssid_cfg") or "—"))
        lines.append("not connected")
    lines.append("")
    lines.append("klik = powrot do GIFa")

    if not io_lock.acquire(True):
        return
    try:
        disp = _disp()
        disp.fill(_BG)
        y = 36
        for i, s in enumerate(lines):
            col = _CYAN if i == 0 else _WHITE
            try:
                disp.text(str(s)[:28], 12, y, col)
            except Exception:
                pass
            y += 18
    finally:
        io_lock.release()
    print("ui wifi on")


def show_seek(gray, finders=None, content=None, msg="", locked=False):
    """Podgląd kamery 240x240 + krzyne findery / content quad."""
    if not io_lock.acquire(False):
        return
    try:
        disp = _disp()
        title = "LOCK" if locked else "SEEK"
        _banner(disp, title, (msg or "")[:28])
        if gray is not None:
            _blit_gray(disp, gray, config.FRAME_X, config.FRAME_Y)
        if finders:
            for p in finders:
                try:
                    x, y = _pt(p)
                    _cross(disp, x, y, 6, _CYAN)
                except Exception:
                    pass
        if content:
            _quad(disp, content, _GREEN if locked else _YELLOW)
        if locked and content:
            # pogrubienie — drugi obrys
            _quad(disp, content, _GREEN)
    finally:
        io_lock.release()
