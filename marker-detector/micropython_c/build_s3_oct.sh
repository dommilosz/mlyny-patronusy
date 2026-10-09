#!/bin/bash
# Build MicroPython ESP32_GENERIC_S3 + SPIRAM_OCT + mlyny USER_C_MODULE
set -eu

MP=/project
MLYNY=/mlyny

cd "$MP"
echo "==> mpy-cross"
make -C mpy-cross -j"$(nproc)"

cd "$MP/ports/esp32"
echo "==> submodules"
make BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT submodules

echo "==> firmware build"
make BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT \
  USER_C_MODULES="${MLYNY}/micropython_c/micropython.cmake" \
  -j"$(nproc)"

echo "==> done"
ls -lh build-ESP32_GENERIC_S3-SPIRAM_OCT/firmware.bin
ls -lh build-ESP32_GENERIC_S3-SPIRAM_OCT/micropython.bin