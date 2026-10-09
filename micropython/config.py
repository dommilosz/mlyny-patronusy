"""Piny i stałe sprzętowe (bez haseł — WiFi w /sd/wifi.txt)."""

# True = main.py sam odpala wątki (bez Thonny). False = tylko REPL.
AUTORUN = False

# Co startuje w start.run(). WEBSERVER włącza WiFi — na ESP32-S3/USB
# często zrywa połączenie z Thonny (raw-paste / execute_source).
START_GIF = True
START_MARKER = True
# False przy pracy w Thonny (WiFi bywa zabójcze dla USB-CDC).
START_WEBSERVER = False

# Mniej printów z wątków (mniej śmieci na UART / Thonny).
VERBOSE = False

# Display ST7789
SPI_ID = 1
SPI_BAUD = 20_000_000
PIN_SCK = 4
PIN_MOSI = 5
PIN_RESET = 6
PIN_DC = 43
DISPLAY_W = 240
DISPLAY_H = 320

# SD (SDMMC slot 0)
SD_SLOT = 0
SD_SCK = 7
SD_CMD = 9
SD_DATA = [8]

# Camera
FRAME = 240
JPEG_QUALITY = 12

# Network
AP_SSID = "mlyny-cam"
AP_PASS = "mlyny1234"
HTTP_PORT = 80
WIFI_TIMEOUT_S = 10

# Paths
SD_MOUNT = "/sd"
RAM_MOUNT = "/ram"
WIFI_CFG = "/sd/wifi.txt"
STATUS_FILE = "/ram/status.txt"
CURRENT_GIF = "/sd/current.txt"
DRAWING_PGM = "/sd/drawing.pgm"
