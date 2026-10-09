#!/bin/bash
# Build: ESP32_GENERIC_S3 + SPIRAM_OCT + XIAO_ESP32S3 camera + mlyny
#
# Do NOT symlink esp32-camera into $IDF_PATH/components — that pulls
# espressif/esp_jpeg into the bootloader managed_components on IDF 5.5.x
# and breaks the build (missing freertos/FreeRTOS.h). Use idf_component.yml.
set -eu

MP=/project
MLYNY=/mlyny
CAM_API=/camera-api
CAM_DRV=/esp32-camera
BUILD=build-ESP32_GENERIC_S3-SPIRAM_OCT-XIAO_CAM
IDF_YML="$MP/ports/esp32/main/idf_component.yml"

echo "==> ensure esp32-camera via idf_component.yml (path, not IDF components/)"
# Remove any leftover global symlink from older builds (container-local, but safe)
rm -f "${IDF_PATH}/components/esp32-camera" || true

if ! grep -q 'esp32-camera' "$IDF_YML"; then
  # Insert before the final "idf:" key so YAML stays valid
  python3 - <<'PY'
from pathlib import Path
p = Path("/project/ports/esp32/main/idf_component.yml")
text = p.read_text()
block = """  espressif/esp32-camera:
    path: /esp32-camera
"""
if "esp32-camera" in text:
    raise SystemExit(0)
needle = "  idf:\n"
if needle not in text:
    raise SystemExit("idf: key not found in idf_component.yml")
p.write_text(text.replace(needle, block + needle, 1))
print("patched", p)
PY
else
  echo "    already present in idf_component.yml"
fi

cd "$MP"
echo "==> mpy-cross"
make -C mpy-cross -j"$(nproc)"

cd "$MP/ports/esp32"
echo "==> submodules"
make BOARD=ESP32_GENERIC_S3 BOARD_VARIANT=SPIRAM_OCT submodules

echo "==> clean previous camera build dir"
rm -rf "${BUILD}"

echo "==> idf.py build (mlyny + camera)"
idf.py -D MICROPY_BOARD=ESP32_GENERIC_S3 \
       -D MICROPY_BOARD_VARIANT=SPIRAM_OCT \
       -D USER_C_MODULES="${MLYNY}/micropython_c/micropython.cmake" \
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

echo "==> done"
ls -lh "${BUILD}/firmware.bin"
