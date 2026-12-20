"""Przyciski D0/D1: short = prev/next, long = WiFi UI / marker SEEK.

prev/next tylko kolejkują Δ w gif (bez SD w tym wątku) — spam nie wiesza.
"""

import time

import config
from machine import Pin

_cooldown_until = 0
_acting = False


def _cool_ok(now=None):
    if now is None:
        now = time.ticks_ms()
    if _acting:
        return False
    if _cooldown_until and time.ticks_diff(_cooldown_until, now) > 0:
        return False
    return True


def _arm_cooldown(ms=None):
    global _cooldown_until
    if ms is None:
        ms = getattr(config, "BTN_COOLDOWN_MS", 350)
    _cooldown_until = time.ticks_add(time.ticks_ms(), ms)


def _run(fn, cool_ms=None):
    global _acting
    if not _cool_ok():
        return
    _acting = True
    try:
        fn()
    except Exception as e:
        print("btn act err", e)
    finally:
        _acting = False
        _arm_cooldown(cool_ms)


def _show_wifi():
    def _act():
        from app import ui
        from app import marker

        if marker.busy():
            marker.cancel_seek()
        on = ui.toggle_wifi()
        print("btn wifi", "on" if on else "off → gif")

    _run(_act)


def _seek_marker():
    def _act():
        from app import marker
        from app import ui

        if ui.wifi_busy():
            ui.dismiss_wifi()
        on = marker.toggle_seek()
        print("btn marker", "SEEK on" if on else "SEEK off → gif")

    _run(_act)


def _prev():
    def _act():
        from app import gif
        from app import marker
        from app import ui

        if ui.wifi_busy() or marker.busy():
            if ui.wifi_busy():
                ui.dismiss_wifi()
            if marker.busy():
                marker.cancel_seek()
            return
        # tylko kolejka — bez SD tutaj
        gif.step_request(-1)

    # krótki cool: kolejne shorty i tak się scalają w Δ
    _run(_act, cool_ms=80)


def _next():
    def _act():
        from app import gif
        from app import marker
        from app import ui

        if ui.wifi_busy() or marker.busy():
            if ui.wifi_busy():
                ui.dismiss_wifi()
            if marker.busy():
                marker.cancel_seek()
            return
        gif.step_request(1)

    _run(_act, cool_ms=80)


class _Btn:
    __slots__ = ("pin", "on_short", "on_long", "down_at", "stable", "raw", "raw_at")

    def __init__(self, gpio, on_short, on_long):
        pull = Pin.PULL_UP if config.BTN_ACTIVE_LOW else Pin.PULL_DOWN
        self.pin = Pin(gpio, Pin.IN, pull)
        self.on_short = on_short
        self.on_long = on_long
        self.down_at = 0
        v = 1 if self.pin.value() else 0
        self.stable = v
        self.raw = v
        self.raw_at = time.ticks_ms()

    def _pressed(self, level):
        return (level == 0) if config.BTN_ACTIVE_LOW else (level == 1)

    def poll(self, now):
        raw = 1 if self.pin.value() else 0
        if raw != self.raw:
            self.raw = raw
            self.raw_at = now
            return
        if time.ticks_diff(now, self.raw_at) < config.BTN_DEBOUNCE_MS:
            return
        if raw == self.stable:
            return

        prev = self.stable
        self.stable = raw
        was = self._pressed(prev)
        now_pressed = self._pressed(raw)
        if now_pressed and not was:
            self.down_at = now
            return
        if (not now_pressed) and was and self.down_at:
            held = time.ticks_diff(now, self.down_at)
            self.down_at = 0
            if not _cool_ok(now):
                return
            try:
                if held >= config.BTN_LONG_MS:
                    self.on_long()
                else:
                    self.on_short()
            except Exception as e:
                print("btn err", e)


def simulate(action=None, btn=None, press=None):
    """Symulacja z HTTP: action=prev|next|wifi|seek albo btn=d0|d1 + press=short|long."""
    fn = None
    if action:
        key = str(action).strip().lower()
        fn = {
            "prev": _prev,
            "next": _next,
            "wifi": _show_wifi,
            "seek": _seek_marker,
            "marker": _seek_marker,
            "detect": _seek_marker,
        }.get(key)
    else:
        b = str(btn or "").strip().lower()
        p = str(press or "short").strip().lower()
        if b in ("d0", "b1", "0"):
            fn = _show_wifi if p in ("long", "hold") else _prev
        elif b in ("d1", "b2", "1"):
            fn = _seek_marker if p in ("long", "hold") else _next
    if fn is None:
        raise ValueError("unknown button action")
    fn()
    return True


def loop():
    from app import watchdog

    watchdog.start()
    btns = (
        _Btn(config.PIN_BTN_D0, _prev, _show_wifi),
        _Btn(config.PIN_BTN_D1, _next, _seek_marker),
    )
    if config.VERBOSE:
        print(
            "buttons: D0=prev/wifi D1=next/marker cool=%sms (step queue)"
            % getattr(config, "BTN_COOLDOWN_MS", 350)
        )
    while True:
        watchdog.feed()
        now = time.ticks_ms()
        for b in btns:
            b.poll(now)
        time.sleep_ms(10)
