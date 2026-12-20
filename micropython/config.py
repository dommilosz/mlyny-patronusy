"""Piny i stałe sprzętowe (bez haseł — WiFi w /sd/wifi.txt)."""

# True = main.py sam odpala wątki po starcie. False = tylko REPL (wygodniej w Thonny).
AUTORUN = False

# Co startuje w start.run(). WEBSERVER włącza WiFi — na ESP32-S3/USB
# często zrywa połączenie z Thonny (raw-paste / execute_source).
START_GIF = True
# False = bez auto-SEEK; markery tylko po long-press D1
START_MARKER = False
# False przy pracy w Thonny (WiFi bywa zabójcze dla USB-CDC).
START_WEBSERVER = True
START_BUTTONS = True

# Mniej printów z wątków (mniej śmieci na UART / Thonny).
VERBOSE = False
# True = BOOT_T na UART. Na ESP32-S3 USB-CDC bez hosta print() blokuje ~0.5–1 s/linię
# → cold boot potrafi iść do ~20 s. Soft reboot z mpremote = OK. Trzymaj False na urządzeniu.
BOOT_TIMING = False

# Display ST7789
SPI_ID = 1
SPI_BAUD = 80_000_000
PIN_SCK = 4
PIN_MOSI = 5
PIN_RESET = 6
PIN_DC = 43
# Fizyczny panel (przed obrotem)
PANEL_W = 240
PANEL_H = 320
# Obrót obrazu CCW (w lewo): 0, 90, 180, 270
DISPLAY_ROTATION = 270
DISPLAY_HFLIP = True
DISPLAY_VFLIP = False
if DISPLAY_ROTATION % 180 == 90:
    DISPLAY_W, DISPLAY_H = PANEL_H, PANEL_W
else:
    DISPLAY_W, DISPLAY_H = PANEL_W, PANEL_H

# Przyciski XIAO D0/D1 (B1/B2 na schemacie)
PIN_BTN_D0 = 1  # B1: short=prev, long=WiFi
PIN_BTN_D1 = 2  # B2: short=next, long=marker
BTN_ACTIVE_LOW = False  # False = zwarcie do 3V3
BTN_LONG_MS = 1000
BTN_DEBOUNCE_MS = 40
BTN_COOLDOWN_MS = 350  # po akcji (dismiss/wifi/seek); prev/next i tak w kolejce
WIFI_UI_MS = 6000  # legacy / nieużywane (WiFi zostaje do kliknięcia)

# Watchdog — ostatnia deska; celem jest nie zawieszać wcale
WDT_ENABLE = True
WDT_MS = 12000

# SD (SDMMC slot 0)
SD_SLOT = 0
SD_SCK = 7
SD_CMD = 9
SD_DATA = [8]

# Camera / klatka na ekranie (240x240 na środku, paski czarne)
FRAME = 240
FRAME_X = (DISPLAY_W - FRAME) // 2
FRAME_Y = (DISPLAY_H - FRAME) // 2
JPEG_QUALITY = 12

# Network
# Prefiks AP — pełne SSID = "{AP_SSID}-{ostatnie 3 B unique_id}", np. mlyny-cam-A1B2C3
AP_SSID = "mlyny-cam"
AP_PASS = "mlyny1234"
HTTP_PORT = 80
WIFI_TIMEOUT_S = 10
BOOT_WIFI_TIMEOUT_S = 4  # na loaderze: szybciej STA→AP

# Paths
SD_MOUNT = "/sd"
RAM_MOUNT = "/ram"
WIFI_CFG = "/sd/wifi.txt"
STATUS_FILE = "/ram/status.txt"
CURRENT_GIF = "/sd/current.txt"
DRAWING_PGM = "/sd/drawing.pgm"
