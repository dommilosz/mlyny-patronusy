"""Sprzętowy WDT — reset przy zawieszeniu (spam SD/SPI / deadlock)."""

_wdt = None


def start(timeout_ms=None):
    global _wdt
    import config

    if not getattr(config, "WDT_ENABLE", True):
        return None
    if _wdt is not None:
        return _wdt
    if timeout_ms is None:
        timeout_ms = getattr(config, "WDT_MS", 8000)
    try:
        from machine import WDT

        _wdt = WDT(timeout=timeout_ms)
        if config.VERBOSE:
            print("wdt ok", timeout_ms, "ms")
    except Exception as e:
        if config.VERBOSE:
            print("wdt skip", e)
        _wdt = None
    return _wdt


def feed():
    w = _wdt
    if w is not None:
        try:
            w.feed()
        except Exception:
            pass
