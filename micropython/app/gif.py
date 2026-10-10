"""Pętla odtwarzania: GIF/bin lub PGM z /sd/current.txt.

Zmiana pliku: najpierw ładuje nowy asset, dopiero potem zamyka stary —
zły plik nie wywala poprzedniej animacji ani całego wątku.
"""

import gc
import time

import config
from app import status
from app.drawing import io_lock, open_asset
from hw import display as display_hw
from hw import sd

_wanted = ""
_wanted_token = ""
_loaded = ""
_loaded_token = ""
_player = None
_retry_at = 0
_RETRY_MS = 2000
_STATIC_POLL_MS = 200


def _basename(name):
    if not name:
        return ""
    name = name.strip()
    if not name or name in (".", ".."):
        return ""
    # tylko nazwa w /sd — bez ścieżek
    if "/" in name or "\\" in name:
        name = name.replace("\\", "/").rstrip("/").split("/")[-1]
    if not name or name in (".", "..") or ".." in name:
        return ""
    return name


def _sd_path(name):
    return "%s/%s" % (config.SD_MOUNT, name)


def read_path():
    """Zwraca (name, token). Token zmienia się przy każdym change_gif — wymusza reload."""
    sd.init()
    try:
        with open(config.CURRENT_GIF, "r") as f:
            name = _basename(f.readline())
            token = f.readline().strip()
        return name, token
    except OSError:
        with open(config.CURRENT_GIF, "w") as f:
            f.write("test.bin\n0\n")
        return "test.bin", "0"


def change_gif(name, _locked=False):
    """Ustawia plik do odtworzenia (gif/bin/pgm). _locked=True gdy caller trzyma io_lock."""
    sd.init()
    name = _basename(name)
    if not name:
        raise ValueError("bad name")
    if not _locked:
        io_lock.acquire()
    try:
        with open(config.CURRENT_GIF, "w") as f:
            f.write(name)
            f.write("\n")
            f.write(str(time.ticks_ms()))
            f.write("\n")
    finally:
        if not _locked:
            io_lock.release()
    return name


def play(name):
    """REPL: play('test.bin') / play('drawing.pgm') — przełącza odtwarzanie."""
    name = change_gif(name)
    print("play →", name)
    return name


def now():
    """REPL: co jest wybrane / co faktycznie załadowane."""
    name, token = read_path()
    print("wanted:", name, "token:", token)
    print("loaded:", _loaded or "-", "kind:", getattr(_player, "kind", "-"))
    return name


def list_media():
    """Lista .bin / .pgm na /sd (bez printów)."""
    import os

    sd.init()
    out = []
    for n in sorted(os.listdir(config.SD_MOUNT)):
        low = n.lower()
        if low.endswith(".bin") or low.endswith(".pgm"):
            out.append(n)
    return out


def ls():
    """REPL: wypisz media na /sd."""
    out = list_media()
    for n in out:
        print(n)
    return out


def info():
    """Stan playera do API/REPL."""
    from app import status as st

    name, token = read_path()
    return {
        "wanted": name,
        "token": token,
        "loaded": _loaded,
        "kind": getattr(_player, "kind", None),
        "idle": st.is_idle(),
        "msg": st.get()[0],
    }


def _close_player():
    global _player
    p = _player
    _player = None
    if p is not None:
        try:
            p.close()
        except Exception:
            pass
        gc.collect()


def _try_load_unlocked(name, token):
    """Ładuje nowy player. Wymaga io_lock. Przy błędzie zostawia stary."""
    global _player, _loaded, _loaded_token, _retry_at
    path = _sd_path(name)
    new = open_asset(path)
    old = _player
    _player = new
    _loaded = name
    _loaded_token = token
    _retry_at = 0
    if old is not None:
        try:
            old.close()
        except Exception:
            pass
    if config.VERBOSE:
        print("play →", name, new.kind)
    return True


def _check_update():
    global _wanted, _wanted_token, _retry_at
    now = time.ticks_ms()
    ok = False

    io_lock.acquire()
    try:
        name, token = read_path()
        if not name:
            return False

        if name == _loaded and token == _loaded_token and _player is not None:
            return False

        if name != _wanted or token != _wanted_token:
            _wanted = name
            _wanted_token = token
            _retry_at = 0
        elif _retry_at and time.ticks_diff(now, _retry_at) < 0:
            return False

        try:
            ok = _try_load_unlocked(name, token)
        except Exception as e:
            _retry_at = time.ticks_add(now, _RETRY_MS)
            if config.VERBOSE:
                print("load fail", name, e)
            return False
    finally:
        io_lock.release()

    if ok:
        gc.collect()
    return ok


def _proc():
    _check_update()
    disp = display_hw.get()

    if not status.is_idle():
        try:
            disp.text("%s" % status.get()[0], 0, 0)
        except Exception:
            pass
        time.sleep_ms(1000)
        return 0, 0, 0

    p = _player
    if p is None:
        time.sleep_ms(200)
        return 0, 0, 0

    if p.static:
        # PGM: jedna klatka, potem tylko czekaj na zmianę pliku / status
        mx, avg, tot = p.play_cycle()
        while True:
            time.sleep_ms(_STATIC_POLL_MS)
            if _check_update():
                break
            if not status.is_idle():
                break
            if _player is not p:
                break
        return mx, avg, tot

    return p.play_cycle()


def loop():
    global _loaded
    while True:
        try:
            mx, avg, tot = _proc()
            if config.VERBOSE and tot:
                print("T: max %s avg %s tot %s" % (mx, avg, tot))
        except Exception as e:
            if config.VERBOSE:
                print("play err", e)
            _close_player()
            _loaded = ""
            time.sleep_ms(500)
