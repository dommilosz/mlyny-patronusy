import machine
import st7789plus as st7789

spi  = machine.SPI(1, baudrate=40000000, polarity=1, phase=1, sck=machine.Pin(4), mosi=machine.Pin(5))
spi  = machine.SPI(1, baudrate=20000000, polarity=1, phase=1, sck=machine.Pin(4), mosi=machine.Pin(5))
print(spi)

display = st7789.ST7789p(spi, 240, 320, xstart=0, ystart=0, reset=machine.Pin(6, machine.Pin.OUT), dc=machine.Pin(43, machine.Pin.OUT))
display.init()
display.fill(255)