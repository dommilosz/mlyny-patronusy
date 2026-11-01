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
# przyciski: tylko kolejka Δ, bez SD w wątku buttons (spam = 1 zmiana)
_pending_delta = 0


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


def step_request(delta):
    """Przycisk: dopisz Δ do kolejki (scalane). Bez SD / bez io_lock."""
    global _pending_delta
    if not delta:
        return
    _pending_delta += int(delta)


def is_stable():
    """True gdy nie ładuje / nie gra cyklu / brak kolejki — bezpieczne dla kamery."""
    if _in_cycle:
        return False
    if _pending_delta:
        return False
    if _wanted and (_wanted != _loaded or _wanted_token != _loaded_token):
        return False
    return True


def _apply_pending_step():
    """Wywołaj z wątku GIFa między cyklami — jedna zmiana pliku na raz."""
    global _pending_delta
    if _ui_hold():
        return None
    d = _pending_delta
    if not d:
        return None
    _pending_delta = 0
    # spam next×5 → jeden skok o 5, nie 5× load
    name = _step(d)
    if name:
        print("step", d, "→", name)
    return name


def _step(delta):
    """Przesuń o delta w liście mediów (cyklicznie). Zwraca nową nazwę lub None."""
    if not delta:
        return None
    t0 = time.ticks_ms()
    while not io_lock.acquire(False):
        if time.ticks_diff(time.ticks_ms(), t0) > 500:
            # oddaj Δ z powrotem — spróbujemy w następnym cyklu
            global _pending_delta
            _pending_delta += delta
            print("prev/next: lock busy, defer", delta)
            return None
        time.sleep_ms(10)
        try:
            from app import watchdog

            watchdog.feed()
        except Exception:
            pass
    try:
        files = list_media(_locked=True)
        if not files:
            return None
        cur, _tok = read_path(_locked=True)
        try:
            i = files.index(cur) if cur else 0
        except ValueError:
            i = 0
        name = files[(i + delta) % len(files)]
        if name == cur and len(files) > 1 and (delta % len(files)) == 0:
            return cur
        change_gif(name, _locked=True)
        return name
    finally:
        io_lock.release()


def next():
    """Następny plik (REPL) — od razu; przyciski używają step_request."""
    return _step(1)


def prev():
    """Poprzedni plik (REPL)."""
    return _step(-1)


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
    t0 = time.ticks_ms()
    path = _sd_path(name)
    new = open_asset(path)
    t_open = time.ticks_diff(time.ticks_ms(), t0)
    # warmup (prefetch+blit) — podczas boota ODKŁADAMY: trzyma SPI ~1s i blokuje loader
    warm_ms = 0
    defer_warm = False
    try:
        from app import boot

        defer_warm = bool(boot.busy())
    except Exception:
        pass
    if getattr(new, "kind", None) == "gif" and not defer_warm:
        try:
            tw = time.ticks_ms()
            new.warmup(locked=True)
            warm_ms = time.ticks_diff(time.ticks_ms(), tw)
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
    total = time.ticks_diff(time.ticks_ms(), t0)
    if getattr(config, "BOOT_TIMING", False):
        print(
            "BOOT_T load %s kind=%s open=%dms warm=%dms total=%dms defer=%s"
            % (name, getattr(new, "kind", "?"), t_open, warm_ms, total, defer_warm)
        )
    try:
        from app import boot

        boot.mark("gif.load:%s" % name[:16])
    except Exception:
        pass
    if config.VERBOSE:
        print("play →", name, new.kind)
    return True


def _check_update(force=False):
    global _wanted, _wanted_token, _retry_at, _check_at
    # nie ładuj z SD gdy SEEK/WiFi — kamera + SD = hang (boot OK — ładujemy pod loaderem)
    if _ui_hold():
        return False
    now = time.ticks_ms()
    if not force and _check_at and time.ticks_diff(now, _check_at) < _CHECK_MS:
        return False
    _check_at = now
    ok = False

    io_lock.acquire()
    try:
        if _ui_hold():
            return False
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
            from hw.display import clear_letterbox

            clear_letterbox()
        except Exception:
            pass
        try:
            from app.hud import invalidate

            invalidate()
        except Exception:
            pass
    return ok


def _maybe_hud(force=False):
    # HUD wyłączony — paski góra/dół zostają czarne
    return


def _overlay_busy():
    """Boot / WiFi UI / SEEK — nie blitować po ekranie UI."""
    try:
        from app import boot

        if boot.busy():
            return True
    except Exception:
        pass
    return _ui_hold()


def _ui_hold():
    """WiFi / SEEK — też nie ładuj z SD (kamera). Boot NIE blokuje loada."""
    try:
        from app import ui

        return ui.busy()
    except Exception:
        return False


def _should_pause():
    """Pauza: HTTP / DL / UP / WIFI UI / SEEK."""
    if http_busy():
        return True
    if _overlay_busy():
        return True
    if status.is_idle():
        return False
    msg = (status.get()[0] or "").upper()
    for key in ("DL ", "UP ", "WIFI", "SEEK", "P "):
        if msg.startswith(key) or key.strip() in msg:
            return True
    if msg.startswith("P ") or msg.startswith("R "):
        return True
    return False


def _stop_play():
    """Stop między klatkami GIFa (HTTP / overlay / kolejka prev/next)."""
    if http_busy() or _overlay_busy():
        return True
    if _pending_delta:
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
    # boot: wolno ŁADOWAĆ media (postęp), ale nie blitować po loaderze
    try:
        from app import boot

        if boot.busy():
            _check_update(force=not _loaded)
            if _loaded:
                boot.media_ready(_loaded)
            time.sleep_ms(40)
            return 0, 0, 0
    except Exception:
        pass

    # najpierw pauza — bez load/warmup/blit nad WiFi/SEEK
    if _should_pause():
        time.sleep_ms(50 if http_busy() else 200)
        return 0, 0, 0

    # zmiana pliku z kolejki przycisków (między cyklami, nie w wątku buttons)
    _apply_pending_step()

    # zawsze force przy starcie / po zmianie — throttle nie może zablokować 1. load
    _check_update(force=not _loaded)
    if _loaded:
        try:
            from app import boot

            boot.media_ready(_loaded)
        except Exception:
            pass

    if _should_pause():
        time.sleep_ms(50 if http_busy() else 200)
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
            if _overlay_busy() or (not status.is_idle()):
                break
            if _pending_delta:
                break
            _maybe_hud()
            if _check_update():
                break
            if _player is not p:
                break
        return mx, avg, tot

    # GIF: stop między klatkami przy HTTP / WiFi UI / SEEK / pending step
    global _in_cycle
    _in_cycle = True
    try:
        mx, avg, tot = p.play_cycle(stop_fn=_stop_play)
    finally:
        _in_cycle = False
    _record_stats(p, _gap_ms)
    _cycle_end = time.ticks_ms()
    if not _stop_play():
        _maybe_hud()
        try:
            from app.webserver import refresh_files_idle

            refresh_files_idle()
        except Exception:
            pass
    return mx, avg, tot


def loop():
    global _loaded, _loaded_token
    from app import watchdog

    watchdog.start()
    while True:
        try:
            watchdog.feed()
            _proc()
        except Exception as e:
            print("play err", e)
            # wymuś reload tego samego pliku (token clear)
            _close_player()
            _loaded = ""
            _loaded_token = ""
            time.sleep_ms(200)
            watchdog.feed()
