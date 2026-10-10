import time

import requests

import config
from app import status
from hw import sd

BUFSIZE = 1024 * 32
_buffer = memoryview(bytearray(BUFSIZE))


def _basename(name):
    if not name:
        return ""
    name = str(name).strip()
    if "/" in name or "\\" in name:
        name = name.replace("\\", "/").rstrip("/").split("/")[-1]
    if not name or name in (".", "..") or ".." in name:
        return ""
    return name


def download_file(url, name):
    """Pobiera url → /sd/<name>. Zwraca (ok, name|error)."""
    sd.init()
    name = _basename(name)
    if not name:
        return False, "bad name"
    if not url:
        return False, "bad url"

    path = "%s/%s" % (config.SD_MOUNT, name)
    status.set("DL %s" % name, "0")
    print("download", url, "→", name)
    start = time.ticks_ms()
    ln = 0
    last_st = 0
    resp = None
    try:
        resp = requests.get(url)
        sock = resp.raw
        with open(path, "wb") as fd:
            while True:
                n = sock.readinto(_buffer)
                if n is None or n <= 0:
                    break
                ln += n
                fd.write(_buffer[:n])
                if ln - last_st >= 65536:
                    last_st = ln
                    status.set("DL %s %dK" % (name, ln // 1024), "0")
    except Exception as e:
        status.set("DL ERR", "1")
        if resp is not None:
            try:
                resp.close()
            except Exception:
                pass
        return False, str(e)

    if resp is not None:
        try:
            resp.close()
        except Exception:
            pass

    dur = time.ticks_diff(time.ticks_ms(), start)
    kb = ln / 1024.0
    speed = round(kb / (dur / 1000.0), 1) if dur else 0
    status.set("DL OK %s" % name, "1")
    print("download ok %.1f KB in %d ms (%.1f KB/s)" % (kb, dur, speed))
    return True, name
