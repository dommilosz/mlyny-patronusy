# Patronus (Młyny) — dokumentacja techniczna

Dla prowadzących i osób, które chcą zmieniać kod lub firmware. Instrukcja dla uczestników: [INSTRUKCJA.md](INSTRUKCJA.md).

Sprzęt: Seeed XIAO ESP32S3 Sense (OV2640 + microSD na SDMMC), wyświetlacz ST7789 240×320 na SPI,
2 moduły dotykowe TTP223 (stan wysoki przy dotknięciu, `BTN_ACTIVE_LOW = False`). Wszystko łączy płytka PCB.

## Obrazy firmware (`marker-detector/firmware/`)

| Plik | Co zawiera | Adres |
|------|------------|-------|
| **`ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM-mlyny.bin`** | MicroPython + PSRAM OCT + kamera XIAO + moduł `mlyny` — **ten wgrywamy** | `0x0` |
| `ESP32_GENERIC_S3-SPIRAM_OCT-mlyny.bin` | jak wyżej, ale **bez kamery** (aplikacja nie zadziała: brak `camera`) | `0x0` |
| `micropython.bin` | sama aplikacja, bez bootloadera i tablicy partycji — tylko do podmiany na już wgranym systemie | `0x10000` |

## Konfiguracja (`micropython/config.py`)

- `AUTORUN` — `True`: `main.py` uruchamia aplikację po starcie; `False`: start ręczny `import start; start.run()`
  (wygodniejsze przy pracy w Thonny, bo WiFi na ESP32‑S3 potrafi zrywać USB).
- `START_GIF`, `START_MARKER`, `START_WEBSERVER`, `START_BUTTONS` — które wątki startują.
- `VERBOSE` — więcej logów. `WDT_ENABLE` / `WDT_MS` — watchdog (12 s).
- `AP_SSID` / `AP_PASS` — punkt dostępowy (`mlyny-cam-XXXXXX` / `mlyny1234`), gdy STA z `/sd/wifi.txt` nie wstanie.

## Orientacja obrazu

Obraz jest obracany i odbijany w poziomie, żeby po odbiciu w folii był prosty:
`DISPLAY_ROTATION = 270`, `DISPLAY_HFLIP = True` (ekran pracuje w poziomie, 320×240).
Jeśli w Twojej obudowie obraz jest do góry nogami albo lustrzany, zmień te dwie wartości
w `config.py` (rotacja 0/90/180/270, `DISPLAY_HFLIP` / `DISPLAY_VFLIP`).

## Karta SD

| Plik | Opis |
|------|------|
| `wifi.txt` | linia 1 = SSID, linia 2 = hasło (wzór `micropython/sd/wifi.txt.example`) |
| `*.bin` | animacje: GIF przekonwertowany w przeglądarce na RGB565 240×240 |
| `drawing.pgm` | ostatni zeskanowany rysunek (PGM P5 240×240) |
| `current.txt` | aktualnie odtwarzany plik |

## API HTTP

Endpointy: `GET /status`, `GET /files`, `GET /play?name=kot.bin`,
`GET /delete?name=kot.bin`, `GET /pullplay?url=…&name=…` (pobiera plik z internetu na SD i odtwarza),
`POST /upload?name=…&play=1`, `POST /buttons` z JSON `{"action": "prev|next|wifi|seek"}`
albo `{"btn": "d0|d1", "press": "short|long"}`. Pliki `wifi.txt` i `current.txt` są chronione przed usunięciem.

## Przebudowa panelu WWW

Edytujesz `micropython/www/*.html|*.js`, potem:

```bat
cd micropython
python tools\pack_www.py
:: tworzy pliki *.gz
```

Potem w Thonny prześlij katalog `www` na płytkę (*Prześlij do /*).

## Przebudowa firmware

Skrypty w `marker-detector/micropython_c/` to skrypty bash uruchamiane w kontenerze (Docker / WSL) z ESP‑IDF, w którym
MicroPython jest w `/project`, katalog `marker-detector` w `/mlyny`, a sterownik kamery
w `/esp32-camera` i `/camera-api`:

- `build_s3_oct_cam.sh` — pełny build z kamerą XIAO (to, czego używamy),
- `rebuild_cam.sh` — szybki przyrostowy rebuild,
- `build_s3_oct.sh` — build bez kamery.

Wynik: `ports/esp32/build-ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM/firmware.bin` — wgrywasz go
pod `0x0` esptool (patrz INSTRUKCJA.md, rozdział 4). API modułu `mlyny`: `marker-detector/micropython_c/README.md`.

## Struktura kodu (`micropython/`)

```
main.py     start (gdy AUTORUN = True)
start.py    start.run() — wątki: gif, przyciski, marker, WiFi + web
config.py   piny, rotacja ekranu, sieć, ścieżki
app/        gif, marker, webserver, ui, buttons, drawing, watchdog
hw/         display, sd, ram, camera, wifi
lib/        st7789, sdcard, micropyserver
util/ tools/ www/ sd/
```

## Przydatne komendy w REPL

```python
import start; start.run()     # uruchom aplikację
start.ls(); start.now()       # lista animacji, co gra
start.play("kot.bin"); start.next(); start.prev()
import tools.test_display     # test wyświetlacza
from tools.benchmark import run; run()
from app import buttons; buttons.simulate("seek")   # symulacja przycisku
```
