"""Uruchomienie aplikacji.

Z Shella Thonny:

    import start
    start.run()

Sterowanie: start.ls() / play() / next() / prev()
Przyciski D0/D1: short=prev/next, long=WiFi/marker.
"""

import _thread
import time

import config

_started = False
_wifi_ip = None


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


def next():
    from app.gif import next as _next

    return _next()


def prev():
    from app.gif import prev as _prev

    return _prev()


def _wifi_worker():
    """WiFi + web w tle; postęp na loaderze jeśli jeszcze aktywny."""
    global _wifi_ip
    from hw import wifi
    from app import boot

    boot.mark("wifi.worker_start")

    def prog(msg):
        try:
            if boot.busy():
                boot.status(msg)
        except Exception:
            pass

    timeout = getattr(config, "BOOT_WIFI_TIMEOUT_S", 4)
    ip = None
    try:
        boot.mark("wifi.connect_begin")
        ip = wifi.connect(prefer_sta=True, progress=prog, sta_timeout_s=timeout)
        boot.mark("wifi.connect_end")
    except Exception as e:
        print("wifi err", e)
        boot.mark("wifi.ERR")
        try:
            boot.step("WiFi err", ok=False)
        except Exception:
            pass
        return
    _wifi_ip = ip
    if ip:
        # po boot.done — jeden print OK; w trakcie loadera CDC potrafi blokować wątek WiFi
        if not boot.busy():
            print("web: http://%s/" % ip)
        try:
            if boot.busy():
                boot.step("IP " + str(ip), ok=True)
        except Exception:
            pass
    else:
        try:
            ssid = wifi.ap_ssid()
            if not boot.busy():
                print("wifi ap", ssid)
            if boot.busy():
                boot.step(ssid[:22], ok=True)
        except Exception:
            pass

    try:
        from app.webserver import loop as server_loop

        _thread.start_new_thread(server_loop, (ip,))
        boot.mark("webserver.started")
        _log("thread webserver", ip)
        if boot.busy():
            boot.step("web ok", ok=True)
    except Exception as e:
        print("web err", e)


def _spawn_threads():
    from app import boot

    boot.mark("spawn.enter")
    if not getattr(config, "AUTORUN", False):
        time.sleep_ms(200)
        boot.mark("spawn.after_thonny_delay")

    boot.step("core…")
    if config.START_GIF:
        from app.gif import loop as gif_loop

        _thread.start_new_thread(gif_loop, ())
        boot.mark("thread.gif")
        _log("thread gif")

    if getattr(config, "START_BUTTONS", False):
        from app.buttons import loop as buttons_loop

        _thread.start_new_thread(buttons_loop, ())
        boot.mark("thread.buttons")
        _log("thread buttons")

    if config.START_MARKER or getattr(config, "START_BUTTONS", False):
        from app.marker import loop as marker_loop

        _thread.start_new_thread(marker_loop, (bool(config.START_MARKER),))
        boot.mark("thread.marker")
        _log("thread marker")

    boot.step("core ok", ok=True)

    boot.step("media…")
    boot.wait_media(timeout_ms=6000)

    # WiFi PO media/loaderze — mniej walki o SD i zero printów CDC w trakcie ekranu start
    if config.START_WEBSERVER:
        boot.step("WiFi…")
        _thread.start_new_thread(_wifi_worker, ())
        boot.mark("thread.wifi")

    boot.done("ready")


def run():
    global _started
    if _started:
        print("start: already running")
        return
    _started = True

    from app import boot

    boot.mark_start()

    from hw import display
    from hw import ram

    boot.mark("before_display.init")
    display.init()
    boot.mark("after_display.init")

    boot.begin()

    boot.mark("before_ram.init")
    ram.init()
    boot.mark("after_ram.init")
    boot.step("RAM", ok=True)

    _thread.stack_size(1024 * 24)
    _thread.start_new_thread(_spawn_threads, ())
    boot.mark("spawn.thread_started")
    if config.VERBOSE:
        print("start: ok")
        if getattr(config, "START_BUTTONS", False):
            print("btn: D0 short=prev long=WiFi | D1 short=next long=marker")
