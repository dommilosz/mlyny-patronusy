import config

_cam = None


def init(mode="gray"):
    """
    Inicjalizuje OV2640.
    mode: "gray" (marker) albo "jpeg" (podgląd web).
    """
    global _cam
    if _cam is not None:
        return _cam

    from camera import Camera, PixelFormat, FrameSize

    if mode == "jpeg":
        cam = Camera(
            pixel_format=PixelFormat.JPEG,
            frame_size=FrameSize.R240X240,
            jpeg_quality=config.JPEG_QUALITY,
            fb_count=2,
        )
    else:
        cam = Camera(
            pixel_format=PixelFormat.GRAYSCALE,
            frame_size=FrameSize.R240X240,
            fb_count=2,
        )
    cam.init()
    if mode == "jpeg":
        try:
            cam.quality = config.JPEG_QUALITY
        except Exception:
            pass
    _cam = cam
    print("camera ok", mode, config.FRAME)
    return _cam


def get(mode="gray"):
    return init(mode)


def capture_bytes(cam=None):
    """Zwraca bajty klatki (JPEG albo grayscale)."""
    if cam is None:
        cam = get()
    buf = cam.capture()
    if callable(buf):
        buf = buf()
    if hasattr(buf, "bytearray"):
        buf = buf.bytearray()
    return bytes(memoryview(buf))


def capture_gray240(cam=None):
    raw = capture_bytes(cam)
    expected = config.FRAME * config.FRAME
    if len(raw) != expected:
        raise ValueError("expected %d bytes, got %d" % (expected, len(raw)))
    return bytearray(raw)
