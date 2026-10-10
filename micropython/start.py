"""Uruchomienie aplikacji.

Z Shella Thonny:

    import start
    start.run()

Sterowanie playerem z REPL (po starcie):

    start.ls()
    start.play("test.bin")
    start.play("drawing.pgm")
    start.now()

Wątki startują z opóźnieniem, żeby Thonny zdążył domknąć execute_source.
Jak pada zaraz po starcie — wyłącz WiFi na czas debugu: config.START_WEBSERVER = False
"""

import _thread
import time

import config

_started = False


def _log(*args):
    if config.VERBOSE:
        print(*args)


def play(name):
    from app.gif import play as _play

    return _play(name)


def now():
    from app.gif import now as _now

    return _now()


def ls():
    from app.gif import ls as _ls

    return _ls()


def _spawn_threads():
    # Oddaj REPL / protokół Thonny zanim ruszimy WiFi i pętle.
    time.sleep_ms(800)

    if config.START_GIF:
        from app.gif import loop as gif_loop

        _thread.start_new_thread(gif_loop, ())
        _log("thread gif")

    if config.START_MARKER:
        from app.marker import loop as marker_loop

        _thread.start_new_thread(marker_loop, ())
        _log("thread marker")

    if config.START_WEBSERVER:
        # WiFi najpierw w tym wątku, potem HTTP — bez race na wlan.connect
        time.sleep_ms(300)
        from hw import wifi

        ip = wifi.connect(prefer_sta=True)
        _log("wifi", ip)
        from app.webserver import loop as server_loop

        _thread.start_new_thread(server_loop, ())
        _log("thread webserver")
        if ip:
            print("web: http://%s/" % ip)


def run():
    global _started
    if _started:
        print("start: already running")
        return
    _started = True

    from hw import display
    from hw import ram

    display.init()
    ram.init()

    try:
        from app import hud

        hud.draw(force=True)
    except Exception:
        pass

    _thread.stack_size(1024 * 24)
    _thread.start_new_thread(_spawn_threads, ())
    print("start: ok")
    print("repl: start.ls()  start.play('plik.bin')  start.now()")
    if config.START_WEBSERVER:
        print("web: włączony (http://<ip>/ po WiFi)")
