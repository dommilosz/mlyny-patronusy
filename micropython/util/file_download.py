import time

import requests

from app import status
from hw import sd

BUFSIZE = 1024 * 128
_buffer = memoryview(bytearray(BUFSIZE))


def download_file(url, name):
    sd.init()
    resp = requests.get(url)
    sock = resp.raw
    size = None
    ln = 0
    print("Downloading:", name)
    start = time.ticks_ms()
    status.set("P %s - %d" % (name, ln))

    with open("/sd/%s" % name, "wb") as fd:
        while True:
            n = sock.readinto(_buffer)
            if n <= 0:
                break
            ln += n
            if size is None:
                size = (
                    (_buffer[0] << 24)
                    | (_buffer[1] << 16)
                    | (_buffer[2] << 8)
                    | _buffer[3]
                )
            pct = (ln * 100 // size) if size else 0
            print("Progress:", ln)
            status.set("P %s - %d - %d%%" % (name, ln, pct))
            fd.write(_buffer[:n])

    dur = time.ticks_diff(time.ticks_ms(), start)
    status.set("R %s - %d" % (name, ln), "1")
    kb = ln / 1024
    speed = round(kb / (dur / 1000), 2) if dur else 0
    print("Write: {} KB in {} ms ({} KB/s)".format(kb, dur, speed))
    print("R:", name)
    resp.close()
