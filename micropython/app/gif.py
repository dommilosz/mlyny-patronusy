"""Pętla odtwarzania: GIF/bin lub PGM z /sd/current.txt.

Zmiana pliku: najpierw ładuje nowy asset, dopiero potem zamyka stary —
zły plik nie wywala poprzedniej animacji ani całego wątku.
"""

import gc
import time

import config
from app import status
from app.drawing import io_lock, open_asset
from hw import sd

_wanted = ""
_wanted_token = ""
_loaded = ""
_loaded_token = ""
_player = None
_retry_at = 0
_RETRY_MS = 2000
_STATIC_POLL_MS = 200
_check_at = 0
_CHECK_MS = 750  # nie czytaj SD co każdy cykl GIFa
_hud_at = 0
_HUD_MS = 1500
# ostatnie timingi klatek (z play_cycle) + gap między cyklami
_stats = None
_cycle_end = 0
_gap_ms = 0
_print_at = 0
_PRINT_MS = 2000
# HTTP: pauza GIFa między klatkami (nie w środku blit) + grace po ostatnim req
_http_hold = 0
_http_until = 0
_HTTP_GRACE_MS = 400
_in_cycle = False  # True podczas play_cycle — HTTP czeka zanim ruszy SD


def http_begin():
    """Webserver: zaczynamy request — GIF dokończy klatkę i stanie."""
    global _http_hold, _http_until
    _http_hold += 1
    _http_until = time.ticks_add(time.ticks_ms(), _HTTP_GRACE_MS)


def http_end():
    """Webserver: request skończony — jeszcze chwilę trzymaj pauzę (kolejne assety)."""
    global _http_hold, _http_until
    if _http_hold > 0:
        _http_hold -= 1
    _http_until = time.ticks_add(time.ticks_ms(), _HTTP_GRACE_MS)


def http_busy():
    if _http_hold > 0:
        return True
    if _http_until and time.ticks_diff(_http_until, time.ticks_ms()) > 0:
        return True
    return False


def http_begin_wait(timeout_ms=250):
    """Pauza + poczekaj aż GIF wyjdzie z play_cycle (bezpieczne SD/HTTP alloc)."""
    http_begin()
    t0 = time.ticks_ms()
    while _in_cycle and time.ticks_diff(time.ticks_ms(), t0) < timeout_ms:
        time.sleep_ms(5)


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


def read_path(_locked=False):
    """Zwraca (name, token). Token zmienia się przy każdym change_gif — wymusza reload.

    _locked=True gdy caller już trzyma io_lock.
    """
    if not _locked:
        io_lock.acquire()
    try:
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
    finally:
        if not _locked:
            io_lock.release()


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


def list_media(_locked=False):
    """Lista .bin / .pgm na /sd (bez printów). _locked=True = caller trzyma io_lock."""
    import os

    if not _locked:
        io_lock.acquire()
    try:
        sd.init()
        out = []
        for n in sorted(os.listdir(config.SD_MOUNT)):
            low = n.lower()
            if low.endswith(".bin") or low.endswith(".pgm"):
                out.append(n)
        return out
    finally:
        if not _locked:
            io_lock.release()


def ls():
    """REPL: wypisz media na /sd."""
    out = list_media()
    for n in out:
        print(n)
    return out


def info(sd_read=False):
    """Stan playera do API/REPL.

    Domyślnie bez SD (cache w RAM) — bezpieczne przy pollingu HTTP podczas GIFa.
    sd_read=True wymusza odczyt current.txt.
    """
    from app import status as st

    if sd_read or not (_wanted or _loaded):
        name, token = read_path()
    else:
        name, token = _wanted or _loaded, _wanted_token or _loaded_token
    out = {
        "wanted": name,
        "token": token,
        "loaded": _loaded,
        "kind": getattr(_player, "kind", None),
        "idle": st.is_idle(),
        "msg": st.get()[0],
    }
    if _stats:
        out.update(_stats)
    return out


def stats():
    """REPL: wypisz avg/max blit i lock wait (ms)."""
    s = _stats
    if not s:
        print("stats: brak (jeszcze nie grano)")
        return None
    print(
        "blit avg %s max %s | lock avg %s max %s | late %s overs %s | gap %s"
        % (
            s.get("blit_avg"),
            s.get("blit_max"),
            s.get("lock_avg"),
            s.get("lock_max"),
            s.get("late"),
            s.get("overs"),
            s.get("gap"),
        )
    )
    return s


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
    # dociągnij klatki + warmup blit (pierwszy cykl inaczej ~1s stutter)
    if getattr(new, "kind", None) == "gif":
        try:
            new.warmup(locked=True)
            if config.VERBOSE:
                print("warmup", getattr(new, "_warmup_ms", "?"), "ms")
        except Exception:
            new.close()
            raise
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


def _check_update(force=False):
    global _wanted, _wanted_token, _retry_at, _check_at
    now = time.ticks_ms()
    if not force and _check_at and time.ticks_diff(now, _check_at) < _CHECK_MS:
        return False
    _check_at = now
    ok = False

    io_lock.acquire()
    try:
        name, token = read_path(_locked=True)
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
        try:
            from app.hud import invalidate

            invalidate()
        except Exception:
            pass
    return ok


def _maybe_hud(force=False):
    global _hud_at
    from app import hud

    now = time.ticks_ms()
    if force or (not _hud_at) or time.ticks_diff(now, _hud_at) >= _HUD_MS:
        hud.draw(force=force)
        _hud_at = now


def _should_pause():
    """Pauza: HTTP / DL / UP / WIFI — nie SEEK."""
    if http_busy():
        return True
    if status.is_idle():
        return False
    msg = (status.get()[0] or "").upper()
    for key in ("DL ", "UP ", "WIFI CONN", "P "):
        if msg.startswith(key) or key.strip() in msg:
            return True
    if msg.startswith("P ") or msg.startswith("R "):
        return True
    return False


def _record_stats(p, gap):
    global _stats, _print_at
    s = getattr(p, "last_stats", None)
    if not s:
        return
    # kopia + gap między cyklami (HUD/SD/check)
    out = {
        "blit_avg": s.get("blit_avg", 0),
        "blit_max": s.get("blit_max", 0),
        "lock_avg": s.get("lock_avg", 0),
        "lock_max": s.get("lock_max", 0),
        "late": s.get("late", 0),
        "overs": s.get("overs", 0),
        "n": s.get("n", 0),
        "gap": gap,
    }
    _stats = out
    now = time.ticks_ms()
    # zawsze loguj gdy stutter sygnał (lock/late/overs/duży gap), albo co 2s
    # loguj stutter albo okresowo (HUD i tak pokazuje na bieżąco)
    interesting = (
        out["lock_max"] > 5
        or out["late"] > 0
        or out["overs"] > 0
        or gap > 40
        or out["blit_max"] > 80
        or out["blit_max"] > out["blit_avg"] * 2 + 8
    )
    due = (not _print_at) or time.ticks_diff(now, _print_at) >= _PRINT_MS
    if interesting or due:
        _print_at = now
        print(
            "T blit %s/%s lock %s/%s late %s overs %s gap %s"
            % (
                out["blit_avg"],
                out["blit_max"],
                out["lock_avg"],
                out["lock_max"],
                out["late"],
                out["overs"],
                gap,
            )
        )


def _proc():
    global _cycle_end, _gap_ms
    # zawsze force przy starcie / po zmianie — throttle nie może zablokować 1. load
    _check_update(force=not _loaded)

    if _should_pause():
        # podczas HTTP nie wal w SPI HUD-em — zostaw ostatnią pełną klatkę
        if not http_busy():
            _maybe_hud(force=True)
        time.sleep_ms(50 if http_busy() else 400)
        return 0, 0, 0

    p = _player
    if p is None:
        _maybe_hud()
        time.sleep_ms(200)
        return 0, 0, 0

    if _cycle_end:
        _gap_ms = time.ticks_diff(time.ticks_ms(), _cycle_end)
    else:
        _gap_ms = 0

    if p.static:
        mx, avg, tot = p.play_cycle()
        _record_stats(p, _gap_ms)
        _cycle_end = time.ticks_ms()
        _maybe_hud(force=True)
        while True:
            time.sleep_ms(_STATIC_POLL_MS)
            _maybe_hud()
            if _check_update():
                break
            if not status.is_idle():
                break
            if _player is not p:
                break
        return mx, avg, tot

    # GIF: cykl z możliwością stopu między klatkami (HTTP)
    global _in_cycle
    _in_cycle = True
    try:
        mx, avg, tot = p.play_cycle(stop_fn=http_busy)
    finally:
        _in_cycle = False
    _record_stats(p, _gap_ms)
    _cycle_end = time.ticks_ms()
    if not http_busy():
        _maybe_hud()
        try:
            from app.webserver import refresh_files_idle

            refresh_files_idle()
        except Exception:
            pass
    return mx, avg, tot


def loop():
    global _loaded, _loaded_token
    while True:
        try:
            _proc()
        except Exception as e:
            print("play err", e)
            # wymuś reload tego samego pliku (token clear)
            _close_player()
            _loaded = ""
            _loaded_token = ""
            time.sleep_ms(200)
