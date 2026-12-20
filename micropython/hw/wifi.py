import _thread
import network
import time

import config
from hw import sd
from app import status

_lock = _thread.allocate_lock()


def _read_sta_credentials():
    """SSID/hasło z /sd/wifi.txt (linia 1 = ssid, linia 2 = hasło)."""
    sd.init()
    try:
        with open(config.WIFI_CFG, "rb") as f:
            ssid = f.readline().strip()
            pwd = f.readline().strip()
        return ssid, pwd
    except OSError:
        with open(config.WIFI_CFG, "wb") as f:
            f.write(b"\n\n")
        return b"", b""


def _sta():
    sta_if = getattr(network, "STA_IF", None)
    if sta_if is None:
        sta_if = network.WLAN.IF_STA
    return network.WLAN(sta_if)


def _ip_of(wlan):
    try:
        addr = wlan.ipconfig("addr4")
        ip = addr[0] if isinstance(addr, (tuple, list)) else addr
    except Exception:
        ip = wlan.ifconfig()[0]
    if isinstance(ip, bytes):
        ip = ip.decode()
    return str(ip)


def sta_ip():
    """IP STA jeśli już połączone, inaczej None (bez connect)."""
    try:
        wlan = _sta()
        if wlan.active() and wlan.isconnected():
            return _ip_of(wlan)
    except Exception:
        pass
    return None


def ap_ip():
    """IP AP jeśli Access Point już działa, inaczej None."""
    try:
        ap = _ap()
        if ap.active():
            return _ip_of(ap)
    except Exception:
        pass
    return None


def connect_sta(timeout_s=None, progress=None):
    """Łączy do routera wg /sd/wifi.txt. Zwraca IP albo None.

    progress(msg) — opcjonalny callback co ~200 ms (loader).
    """
    if timeout_s is None:
        timeout_s = config.WIFI_TIMEOUT_S

    _lock.acquire()
    try:
        existing = sta_ip()
        if existing:
            try:
                name = _decode(_sta().config("ssid"))
            except Exception:
                name = _decode(_read_sta_credentials()[0]) or "?"
            print("WiFi STA connected: %s  ip=%s" % (name, existing))
            return existing

        ssid, pwd = _read_sta_credentials()
        ssid_s = _decode(ssid)
        if not ssid_s:
            # pusty /sd/wifi.txt — nie ma do czego się łączyć, od razu AP
            print("WiFi STA: brak SSID w wifi.txt")
            return None
        status.set("WIFI CONN")
        print("WiFi STA connecting → %s" % (ssid_s or "(empty)"))
        if progress:
            try:
                progress("STA %s" % ssid_s[:16])
            except Exception:
                pass

        wlan = _sta()
        wlan.active(True)
        if not wlan.isconnected():
            status.set("WIFI CONN %s" % ssid_s)
            try:
                wlan.connect(ssid, pwd)
            except OSError:
                # równoległy connect / już w trakcie
                pass
            # poll co 200 ms — szybciej widać sukces (timeout bez zmian)
            n = int(timeout_s * 5) if timeout_s else 50
            for i in range(n):
                if wlan.isconnected():
                    break
                if progress and (i % 2) == 0:
                    try:
                        progress("WiFi %d.%ds" % (i // 5, (i * 2) % 10))
                    except Exception:
                        pass
                time.sleep_ms(200)

        if wlan.isconnected():
            # domyślny WiFi PS dokłada ~100–300 ms do każdego HTTP
            try:
                wlan.config(pm=0)
            except Exception:
                try:
                    wlan.config(pm=network.WLAN.PM_NONE)
                except Exception:
                    pass
            ip = _ip_of(wlan)
            print("WiFi STA connected: %s  ip=%s" % (ssid_s, ip))
            status.set("WIFI SUCC %s %s" % (ssid_s, ip), "1")
            return ip

        print("WiFi STA failed: %s" % (ssid_s or "(empty)"))
        status.set("WIFI CONN ERR")
        return None
    finally:
        _lock.release()


def device_suffix():
    """Unikalny sufiks z machine.unique_id() (ostatnie 3 bajty → 6 hex)."""
    try:
        import machine

        uid = machine.unique_id()
        if not uid:
            return "000000"
        # ESP32: unique_id ≈ MAC — ostatnie 3 B wystarczą na 20 urządzeń i czytelne SSID
        tail = uid[-3:] if len(uid) >= 3 else uid
        return "".join("%02X" % b for b in tail)
    except Exception:
        return "000000"


def ap_ssid():
    """SSID AP unikalne per płytka: mlyny-cam-A1B2C3."""
    base = (getattr(config, "AP_SSID", None) or "mlyny-cam").strip() or "mlyny-cam"
    return "%s-%s" % (base, device_suffix())


def start_ap(ssid=None, password=None):
    """Uruchamia Access Point. Zwraca IP. SSID domyślnie z nr seryjnego urządzenia."""
    ssid = ssid or ap_ssid()
    password = password or config.AP_PASS
    ap_if = getattr(network, "AP_IF", None)
    if ap_if is None:
        ap_if = network.WLAN.IF_AP
    ap = network.WLAN(ap_if)
    ap.active(True)
    ap.config(essid=ssid, password=password, authmode=network.AUTH_WPA_WPA2_PSK)
    time.sleep_ms(500)
    ip = ap.ifconfig()[0]
    if isinstance(ip, bytes):
        ip = ip.decode()
    print(
        "WiFi AP: SSID=%s  PASS=%s  http://%s/"
        % (_decode(ssid), _decode(password), ip)
    )
    return ip


def connect(prefer_sta=True, progress=None, sta_timeout_s=None):
    """
    prefer_sta=True → najpierw /sd/wifi.txt, przy failu AP.
    prefer_sta=False → od razu AP (podgląd kamery).
    """
    if prefer_sta:
        ip = connect_sta(timeout_s=sta_timeout_s, progress=progress)
        if ip:
            return ip
        if progress:
            try:
                progress("STA fail → AP")
            except Exception:
                pass
    return start_ap()


def _decode(s):
    if isinstance(s, bytes):
        try:
            return s.decode()
        except Exception:
            return s.decode("latin1")
    return str(s) if s is not None else ""


def read_sta_config():
    """(ssid, password) z /sd/wifi.txt — stringi (hasło tylko do zapisu/łączenia)."""
    ssid, pwd = _read_sta_credentials()
    return _decode(ssid), _decode(pwd)


def save_sta_config(ssid, password):
    """Zapis SSID/hasła do /sd/wifi.txt (linia 1 / linia 2)."""
    ssid = (ssid or "").strip()
    password = password if password is not None else ""
    sd.init()
    _lock.acquire()
    try:
        with open(config.WIFI_CFG, "wb") as f:
            f.write(ssid.encode() + b"\n")
            f.write(password.encode() + b"\n")
    finally:
        _lock.release()
    return ssid


def _ap():
    ap_if = getattr(network, "AP_IF", None)
    if ap_if is None:
        ap_if = network.WLAN.IF_AP
    return network.WLAN(ap_if)


def status_info():
    """Stan WiFi do API (bez hasła)."""
    ssid_cfg, _pwd = read_sta_config()
    info = {
        "ok": True,
        "ssid_cfg": ssid_cfg,
        "sta": {"active": False, "connected": False, "ip": None, "ssid": None, "rssi": None},
        "ap": {"active": False, "ip": None, "ssid": None},
        "mode": "off",
        "ip": None,
    }
    try:
        wlan = _sta()
        info["sta"]["active"] = bool(wlan.active())
        connected = bool(wlan.isconnected()) if wlan.active() else False
        info["sta"]["connected"] = connected
        if connected:
            info["sta"]["ip"] = _ip_of(wlan)
            try:
                info["sta"]["ssid"] = _decode(wlan.config("ssid"))
            except Exception:
                info["sta"]["ssid"] = ssid_cfg or None
            try:
                info["sta"]["rssi"] = wlan.status("rssi")
            except Exception:
                try:
                    info["sta"]["rssi"] = wlan.status()
                except Exception:
                    pass
            info["mode"] = "sta"
            info["ip"] = info["sta"]["ip"]
    except Exception as e:
        info["sta_error"] = str(e)

    try:
        ap = _ap()
        info["ap"]["active"] = bool(ap.active())
        if ap.active():
            info["ap"]["ip"] = _ip_of(ap)
            try:
                info["ap"]["ssid"] = _decode(ap.config("essid"))
            except Exception:
                try:
                    info["ap"]["ssid"] = _decode(ap.config("ssid"))
                except Exception:
                    info["ap"]["ssid"] = ap_ssid()
            if info["mode"] == "off":
                info["mode"] = "ap"
                info["ip"] = info["ap"]["ip"]
            elif info["mode"] == "sta":
                info["mode"] = "sta+ap"
    except Exception as e:
        info["ap_error"] = str(e)

    info["device_id"] = device_suffix()
    info["ap_ssid_default"] = ap_ssid()
    return info


def scan(limit=24):
    """Skan STA — lista {ssid, rssi, channel, auth}."""
    _lock.acquire()
    try:
        wlan = _sta()
        wlan.active(True)
        raw = wlan.scan() or []
    finally:
        _lock.release()
    out = []
    seen = set()
    for row in raw:
        try:
            ssid = _decode(row[0]).strip()
        except Exception:
            continue
        if not ssid or ssid in seen:
            continue
        seen.add(ssid)
        item = {"ssid": ssid, "rssi": int(row[3]) if len(row) > 3 else None}
        if len(row) > 2:
            item["channel"] = int(row[2])
        if len(row) > 4:
            item["auth"] = int(row[4])
        out.append(item)
        if len(out) >= limit:
            break
    out.sort(key=lambda x: -(x.get("rssi") or -999))
    return out


def disconnect_sta():
    _lock.acquire()
    try:
        wlan = _sta()
        if wlan.active():
            try:
                wlan.disconnect()
            except Exception:
                pass
    finally:
        _lock.release()


def reconnect_sta(timeout_s=None):
    """Rozłącz i połącz ponownie wg wifi.txt. Zwraca IP albo None."""
    disconnect_sta()
    time.sleep_ms(300)
    # wyczyść „już połączone”, żeby connect_sta faktycznie łączył
    return connect_sta(timeout_s=timeout_s)