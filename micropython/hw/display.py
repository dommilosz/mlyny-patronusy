import machine
import st7789plus as st7789

import config

_display = None


def clear_letterbox(disp=None):
    """Czarne paski nad/pod klatką 240x240 (z io_lock — bez race ze SPI GIFa)."""
    from app.drawing import io_lock

    d = disp or get()
    y0 = config.FRAME_Y
    y1 = y0 + config.FRAME
    if not io_lock.acquire(True):
        return
    try:
        if y0 > 0:
            d.fill_rect(0, 0, config.DISPLAY_W, y0, st7789.BLACK)
        if y1 < config.DISPLAY_H:
            d.fill_rect(0, y1, config.DISPLAY_W, config.DISPLAY_H - y1, st7789.BLACK)
    finally:
        io_lock.release()


def init():
    """Inicjalizuje ST7789 i zwraca singleton."""
    global _display
    if _display is not None:
        return _display

    spi = machine.SPI(
        config.SPI_ID,
        baudrate=config.SPI_BAUD,
        polarity=1,
        phase=1,
        sck=machine.Pin(config.PIN_SCK),
        mosi=machine.Pin(config.PIN_MOSI),
    )
    import time

    t0 = time.ticks_ms()
    _display = st7789.ST7789p(
        spi,
        config.DISPLAY_W,
        config.DISPLAY_H,
        xstart=0,
        ystart=0,
        reset=machine.Pin(config.PIN_RESET, machine.Pin.OUT),
        dc=machine.Pin(config.PIN_DC, machine.Pin.OUT),
    )
    t1 = time.ticks_ms()
    _display.init(
        rotation=getattr(config, "DISPLAY_ROTATION", 0),
        hflip=getattr(config, "DISPLAY_HFLIP", False),
        vflip=getattr(config, "DISPLAY_VFLIP", False),
    )
    t2 = time.ticks_ms()
    _display.fill(st7789.BLACK)
    clear_letterbox(_display)
    t3 = time.ticks_ms()
    if getattr(config, "BOOT_TIMING", False):
        print(
            "BOOT_T display ctor=%dms init=%dms fill=%dms total=%dms"
            % (
                time.ticks_diff(t1, t0),
                time.ticks_diff(t2, t1),
                time.ticks_diff(t3, t2),
                time.ticks_diff(t3, t0),
            )
        )
    if config.VERBOSE:
        print(
            "display ok",
            config.DISPLAY_W,
            "x",
            config.DISPLAY_H,
            "rot",
            getattr(config, "DISPLAY_ROTATION", 0),
            "hflip",
            getattr(config, "DISPLAY_HFLIP", False),
            "vflip",
            getattr(config, "DISPLAY_VFLIP", False),
            spi,
        )
    return _display


def get():
    return init()
