import machine
import st7789plus as st7789

import config

_display = None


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
    _display = st7789.ST7789p(
        spi,
        config.DISPLAY_W,
        config.DISPLAY_H,
        xstart=0,
        ystart=0,
        reset=machine.Pin(config.PIN_RESET, machine.Pin.OUT),
        dc=machine.Pin(config.PIN_DC, machine.Pin.OUT),
    )
    _display.init()
    _display.fill(255)
    print("display ok", spi)
    return _display


def get():
    return init()
