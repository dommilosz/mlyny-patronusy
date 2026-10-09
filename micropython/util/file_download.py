import requests
import sd_init
import time
from status import set_status

BUFSIZE = 1024*128

buffer = memoryview(bytearray(BUFSIZE))

def download_file(url, name):
    resp = requests.get(url)
    socket = resp.raw
    size = None
    ln = 0
    print(f"Downloading: {name}")
    start_time = time.ticks_ms()
    set_status(f"P {name} - {ln}")
    with open(f"/sd/{name}", "wb") as fd:
        while (n := socket.readinto(buffer)) > 0:
            ln+=n
            if size is None:
                size = (buffer[0] << 24) | (buffer[1] << 16) | (buffer[2] << 8) | buffer[3]
            print(f"Progress: {ln}")
            set_status(f"P {name} - {ln} - {(ln*100//size)}%")
            fd.write(buffer[:n])
    end_time = time.ticks_ms()
    duration_ms = time.ticks_diff(end_time, start_time)
    set_status(f"R {name} - {ln}","1")
    ln/=1024
    print("Write: {} KB in {} ms ({} KB/s)".format(
        ln, duration_ms, round(ln / (duration_ms / 1000), 2)
    ))
    print(f"R: {name}")
    resp.close()

