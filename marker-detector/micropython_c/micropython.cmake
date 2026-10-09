# Combined USER_C_MODULES: mlyny + camera (OV2640)
# Pass this directory (or this file) as USER_C_MODULES to MicroPython ESP32 build.
#
# Required cmake -D flags:
#   -D MICROPY_CAMERA_MODEL=XIAO_ESP32S3
#   -D ESP32_CAMERA_DIR=/path/to/esp32-camera   (espressif/esp32-camera checkout)
#
# And IDF must see the camera component, e.g.:
#   ln -s $ESP32_CAMERA_DIR $IDF_PATH/components/esp32-camera

include(${CMAKE_CURRENT_LIST_DIR}/mlyny/micropython.cmake)

# Camera API (cnadler86/micropython-camera-API) — path via CAMERA_API_DIR or sibling clone
if(DEFINED CAMERA_API_DIR AND EXISTS "${CAMERA_API_DIR}/src/micropython.cmake")
    include(${CAMERA_API_DIR}/src/micropython.cmake)
elseif(EXISTS "${CMAKE_CURRENT_LIST_DIR}/../micropython-camera-API/src/micropython.cmake")
    include(${CMAKE_CURRENT_LIST_DIR}/../micropython-camera-API/src/micropython.cmake)
elseif(EXISTS "/camera-api/src/micropython.cmake")
    include(/camera-api/src/micropython.cmake)
else()
    message(WARNING "micropython-camera-API not found — building mlyny only")
endif()
