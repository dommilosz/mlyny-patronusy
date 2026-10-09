#!/bin/bash
# Incremental rebuild of existing XIAO_CAM build dir (mlyny + camera)
set -eu
MP=/project
CAM_API=/camera-api
CAM_DRV=/esp32-camera
BUILD=build-ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM

# Never put camera into IDF components (breaks bootloader on IDF 5.5.x)
rm -f "${IDF_PATH}/components/esp32-camera" || true

cd "$MP/ports/esp32"
idf.py -D MICROPY_BOARD=ESP32_GENERIC_S3 \
       -D MICROPY_BOARD_VARIANT=SPIRAM_OCT \
       -D USER_C_MODULES=/mlyny/micropython_c/micropython.cmake \
       -D CAMERA_API_DIR="${CAM_API}" \
       -D ESP32_CAMERA_DIR="${CAM_DRV}" \
       -D MICROPY_CAMERA_MODEL=XIAO_ESP32S3 \
       -B "${BUILD}" \
       build

python makeimg.py \
  "${BUILD}/sdkconfig" \
  "${BUILD}/bootloader/bootloader.bin" \
  "${BUILD}/partition_table/partition-table.bin" \
  "${BUILD}/micropython.bin" \
  "${BUILD}/firmware.bin" \
  "${BUILD}/micropython.uf2"

ls -lh "${BUILD}/firmware.bin"
