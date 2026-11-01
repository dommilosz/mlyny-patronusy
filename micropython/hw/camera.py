import _thread
import time

import config

_cam = None
_mode = None
_lock = _thread.allocate_lock()


def _make(mode, fb_count):
    from camera import Camera, PixelFormat, FrameSize

    if mode == "jpeg":
        return Camera(
            pixel_format=PixelFormat.JPEG,
            frame_size=FrameSize.R240X240,
            jpeg_quality=config.JPEG_QUALITY,
            fb_count=fb_count,
        )
    return Camera(
        pixel_format=PixelFormat.GRAYSCALE,
        frame_size=FrameSize.R240X240,
        fb_count=fb_count,
    )


def init(mode="gray"):
    """
    Inicjalizuje OV2640.
    mode: "gray" (marker) albo "jpeg" (podgląd web).
    """
    global _cam, _mode
    if _cam is not None:
        return _cam

    last = None
    # fb_count=2 bywa EOPNOTSUPP przy starcie (PSRAM/timing) — fallback do 1 + retry
    for fb in (2, 1, 1):
        try:
            try:
                from app import watchdog

                watchdog.feed()
            except Exception:
                pass
            cam = _make(mode, fb)
            cam.init()
            if mode == "jpeg":
                try:
                    cam.quality = config.JPEG_QUALITY
                except Exception:
                    pass
            _cam = cam
            _mode = mode
            print("camera ok", mode, config.FRAME, "fb", fb)
            return _cam
        except Exception as e:
            last = e
            print("camera init fail", e, "fb", fb)
            try:
                cam.deinit()
            except Exception:
                pass
            time.sleep_ms(200)

    raise last if last else OSError("camera init failed")


def get(mode="gray"):
    return init(mode)


def capture_bytes(cam=None):
    """Zwraca bajty klatki (JPEG albo grayscale)."""
    if cam is None:
        cam = get()
    _lock.acquire()
    try:
        buf = cam.capture()
        if callable(buf):
            buf = buf()
        if hasattr(buf, "bytearray"):
            buf = buf.bytearray()
        return bytes(memoryview(buf))
    finally:
        _lock.release()


def capture_gray240(cam=None):
    raw = capture_bytes(cam)
    expected = config.FRAME * config.FRAME
    if len(raw) != expected:
        raise ValueError("expected %d bytes, got %d" % (expected, len(raw)))
    return bytearray(raw)


def gray_to_bmp8(buf, w, h):
    """8-bit grayscale BMP (bottom-up) — przeglądarka wyświetla bez JS."""
    row = (w + 3) & ~3
    pixel_size = row * h
    palette_size = 256 * 4
    offset = 14 + 40 + palette_size
    file_size = offset + pixel_size
    out = bytearray(file_size)

    # BITMAPFILEHEADER
    out[0] = 0x42
    out[1] = 0x4D
    out[2] = file_size & 0xFF
    out[3] = (file_size >> 8) & 0xFF
    out[4] = (file_size >> 16) & 0xFF
    out[5] = (file_size >> 24) & 0xFF
    out[10] = offset & 0xFF
    out[11] = (offset >> 8) & 0xFF

    # BITMAPINFOHEADER
    out[14] = 40
    out[18] = w & 0xFF
    out[19] = (w >> 8) & 0xFF
    out[22] = h & 0xFF
    out[23] = (h >> 8) & 0xFF
    out[26] = 1  # planes
    out[28] = 8  # bpp
    out[34] = pixel_size & 0xFF
    out[35] = (pixel_size >> 8) & 0xFF
    out[36] = (pixel_size >> 16) & 0xFF
    out[37] = (pixel_size >> 24) & 0xFF
    out[46] = 256 & 0xFF
    out[47] = (256 >> 8) & 0xFF
    out[50] = 256 & 0xFF
    out[51] = (256 >> 8) & 0xFF

    # grayscale palette
    pal = 14 + 40
    for i in range(256):
        out[pal + i * 4] = i
        out[pal + i * 4 + 1] = i
        out[pal + i * 4 + 2] = i

    # pixels bottom-up
    src = memoryview(buf)
    dest = offset
    for y in range(h - 1, -1, -1):
        row_off = y * w
        out[dest : dest + w] = src[row_off : row_off + w]
        dest += row
    return out
