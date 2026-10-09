import time

import config
from hw import ram


def set(msg, flag="0", ttl=10):
    """Zapisuje status na RAM FS (msg + flag idle=1)."""
    if ttl <= 0:
        return
    ram.init()
    try:
        with open(config.STATUS_FILE, "w") as f:
            f.write("%s\n" % msg)
            f.write("%s\n" % flag)
    except OSError:
        time.sleep(0.1)
        set(msg, flag, ttl - 1)


def get(ttl=10):
    if ttl <= 0:
        return (":", "1")
    ram.init()
    try:
        with open(config.STATUS_FILE, "r") as f:
            s1 = f.readline().strip() or ":"
            s2 = f.readline().strip()
        return (s1, s2)
    except OSError:
        time.sleep(0.1)
        return get(ttl - 1)


def is_idle():
    return get()[1] == "1"


# domyślnie idle po starcie modułu
set("", "1")
