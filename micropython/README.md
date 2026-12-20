# mlyny — firmware MicroPython (ESP32-S3 Sense)

Pełna instrukcja (wgranie firmware, kodu, obsługa): [../docs/INSTRUKCJA.md](../docs/INSTRUKCJA.md)

## Struktura

```
main.py          # start: gif + webserver + marker (wątki)
config.py        # piny i stałe (bez haseł)
hw/              # SD, RAM FS, display, kamera, WiFi
app/             # gif, marker, webserver, cam_web, drawing
lib/             # biblioteki trzecie (auto na sys.path)
util/            # ramfs, download
tools/           # test_display, benchmark
sd/              # dane na kartę (wifi.txt, gify, …)
```

## Start

Na urządzeniu skopiuj zawartość tego katalogu na flash (root FS).

`main.py` **nie** startuje wątków (żeby Thonny działał). Aplikacja:

```python
import start; start.run()
```

Samodzielnie bez Thonny: `config.AUTORUN = True`.

WiFi STA: `/sd/wifi.txt` (linia 1 = SSID, linia 2 = hasło).  
Wzór: `sd/wifi.txt.example`.

## Osobne tryby

```python
from app import cam_web
cam_web.main()        # AP mlyny-cam / mlyny1234 + MJPEG
cam_web.main(sta=True)

from tools import test_display   # paski kolorów
from tools.benchmark import run; run()
```
