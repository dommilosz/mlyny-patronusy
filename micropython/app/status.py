"""Status w RAM FS + cache w pamięci (żeby HUD/player nie walili w FS co klatkę)."""

import time

import config
from hw import ram

_msg = ""
_flag = "1"
_loaded = False


def _write_fs(msg, flag):
    ram.init()
    with open(config.STATUS_FILE, "w") as f:
        f.write("%s\n" % msg)
        f.write("%s\n" % flag)


def set(msg, flag="0", ttl=10):
    """Zapisuje status (cache + FS). flag idle=1."""
    global _msg, _flag, _loaded
    if ttl <= 0:
        return
    _msg = msg if msg is not None else ""
    _flag = "1" if flag == "1" else "0"
    _loaded = True
    try:
        _write_fs(_msg, _flag)
    except OSError:
        time.sleep(0.1)
        set(msg, flag, ttl - 1)
        return
    try:
        from app.hud import invalidate

        invalidate()
    except Exception:
        pass


def get(ttl=10):
    """Szybki odczyt z cache; FS tylko przy pierwszym get."""
    global _msg, _flag, _loaded
    if _loaded:
        return (_msg or ":", _flag)
    if ttl <= 0:
        return (":", "1")
    ram.init()
    try:
        with open(config.STATUS_FILE, "r") as f:
            s1 = f.readline().strip() or ":"
            s2 = f.readline().strip() or "1"
        _msg, _flag, _loaded = s1, s2, True
        return (_msg, _flag)
    except OSError:
        time.sleep(0.1)
        return get(ttl - 1)


def is_idle():
    return get()[1] == "1"


# domyślnie idle
set("", "1")
