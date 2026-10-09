# mlyny — MicroPython USER_C_MODULE

Natywny moduł C: lokalny próg B/W, findery QR-like, warp nearest-neighbor + korekcja orientacji (3 kreski).

## Build (ESP32-S3)

Sklonuj MicroPython, potem:

```bash
cd micropython/ports/esp32
idf.py -D USER_C_MODULES="C:/Users/dommi/Downloads/mlyny-detector/micropython_c" \
       -D MICROPY_BOARD=ESP32_GENERIC_S3 \
       build
```

Albo Make (starsze setupy):

```bash
make BOARD=ESP32_GENERIC_S3 \
     USER_C_MODULES=/absolute/path/to/mlyny-detector/micropython_c
```

`USER_C_MODULES` musi wskazywać na katalog z plikiem `micropython.cmake` (ten folder).

## API

```python
import mlyny

# buf = bytearray grayscale w*h
bw = mlyny.threshold(buf, w, h)                    # bytearray B/W
ok, finders, content, binary, msg = mlyny.detect_marker(buf, w, h, 4)
warped = mlyny.warp(binary, w, h, content, 240, 240)  # z orientacją (kreski u góry)
ok, finders, content, warped, msg = mlyny.detect_warp(buf, w, h, 240, 4)
```

## Użycie w projekcie

`micropython/sense_ov2640.py` — Sense + OV2640, bezpośrednio `import mlyny`.
