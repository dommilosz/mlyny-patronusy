import network
import time

import config
from hw import sd
from app import status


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


def connect_sta(timeout_s=None):
    """Łączy do routera wg /sd/wifi.txt. Zwraca IP albo None."""
    if timeout_s is None:
        timeout_s = config.WIFI_TIMEOUT_S

    ssid, pwd = _read_sta_credentials()
    status.set("WIFI CONN")
    if config.VERBOSE:
        print("wifi sta →", ssid)

    sta_if = getattr(network, "STA_IF", None)
    if sta_if is None:
        sta_if = network.WLAN.IF_STA
    wlan = network.WLAN(sta_if)
    wlan.active(True)
    if not wlan.isconnected():
        status.set("WIFI CONN %s" % ssid)
        wlan.connect(ssid, pwd)
        for _ in range(timeout_s):
            if wlan.isconnected():
                break
            time.sleep(1)

    if wlan.isconnected():
        try:
            ip = wlan.ipconfig("addr4")
        except Exception:
            ip = wlan.ifconfig()[0]
        print("wifi sta ok", ip)
        status.set("WIFI SUCC %s %s" % (ssid, ip), "1")
        return ip

    print("wifi sta err")
    status.set("WIFI CONN ERR")
    return None


def start_ap(ssid=None, password=None):
    """Uruchamia Access Point. Zwraca IP."""
    ssid = ssid or config.AP_SSID
    password = password or config.AP_PASS
    ap_if = getattr(network, "AP_IF", None)
    if ap_if is None:
        ap_if = network.WLAN.IF_AP
    ap = network.WLAN(ap_if)
    ap.active(True)
    ap.config(essid=ssid, password=password, authmode=network.AUTH_WPA_WPA2_PSK)
    time.sleep_ms(500)
    ip = ap.ifconfig()[0]
    print("wifi ap ok SSID=%s http://%s/" % (ssid, ip))
    return ip


def connect(prefer_sta=True):
    """
    prefer_sta=True → najpierw /sd/wifi.txt, przy failu AP.
    prefer_sta=False → od razu AP (podgląd kamery).
    """
    if prefer_sta:
        ip = connect_sta()
        if ip:
            return ip
    return start_ap()
