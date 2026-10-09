"""
Web podgląd kamery OV2640 (XIAO Sense) — MicroPython.

Startuje WiFi AP, serwuje stronę + strumień MJPEG.

  >>> import cam_web
  >>> cam_web.main()

Telefon/PC:
  1) połącz z WiFi  SSID: mlyny-cam   hasło: mlyny1234
  2) otwórz http://192.168.4.1/

Opcjonalnie STA (domowe WiFi) — ustaw WIFI_SSID / WIFI_PASS poniżej.
"""

import socket
import time

# --- WiFi ---
# Zostaw SSID=None → tryb AP. Podaj SSID → łączy do routera.
WIFI_SSID = ""          # np. "moje-wifi"
WIFI_PASS = ""
AP_SSID = "mlyny-cam"
AP_PASS = "mlyny1234"     # min. 8 znaków

FRAME = 240
PORT = 80
JPEG_QUALITY = 12         # niżej = mniejszy plik, szybciej


def wifi_connect():
    import network

    if WIFI_SSID:
        wlan = network.WLAN(network.STA_IF)
        wlan.active(True)
        if not wlan.isconnected():
            print("WiFi STA →", WIFI_SSID)
            wlan.connect(WIFI_SSID, WIFI_PASS or "")
            t0 = time.ticks_ms()
            while not wlan.isconnected():
                if time.ticks_diff(time.ticks_ms(), t0) > 15000:
                    raise OSError("WiFi STA timeout")
                time.sleep_ms(200)
        ip = wlan.ifconfig()[0]
        print("STA OK", ip)
        return ip

    ap = network.WLAN(network.AP_IF)
    ap.active(True)
    ap.config(essid=AP_SSID, password=AP_PASS, authmode=network.AUTH_WPA_WPA2_PSK)
    time.sleep_ms(500)
    ip = ap.ifconfig()[0]
    print("AP OK  SSID=%s  pass=%s  http://%s/" % (AP_SSID, AP_PASS, ip))
    return ip


def init_camera():
    from camera import Camera, PixelFormat, FrameSize

    cam = Camera(
        pixel_format=PixelFormat.JPEG,
        frame_size=FrameSize.R240X240,
        jpeg_quality=JPEG_QUALITY,
        fb_count=2,
    )
    cam.init()
    # jakość po inicjalizacji (API bywa różne)
    try:
        cam.quality = JPEG_QUALITY
    except Exception:
        pass
    print("camera JPEG %dx%d q=%d" % (FRAME, FRAME, JPEG_QUALITY))
    return cam


def capture_jpeg(cam):
    buf = cam.capture()
    if callable(buf):
        buf = buf()
    if hasattr(buf, "bytearray"):
        buf = buf.bytearray()
    return bytes(memoryview(buf))


INDEX_HTML = b"""\
HTTP/1.0 200 OK\r
Content-Type: text/html; charset=utf-8\r
Connection: close\r
\r
<!DOCTYPE html>
<html><head>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>mlyny cam</title>
<style>
 body{margin:0;background:#111;color:#eee;font:14px sans-serif;text-align:center}
 img{max-width:100%;height:auto;image-rendering:pixelated;background:#222}
 a{color:#8cf}
</style></head><body>
<h1>OV2640</h1>
<img src="/stream" width="240" height="240" alt="stream">
<p><a href="/shot.jpg">shot.jpg</a></p>
</body></html>
"""


def send_all(conn, data):
    if isinstance(data, str):
        data = data.encode()
    mv = memoryview(data)
    while mv:
        n = conn.send(mv)
        if n is None or n <= 0:
            break
        mv = mv[n:]


def handle_client(conn, cam):
    try:
        req = conn.recv(1024)
        if not req:
            return
        line = req.split(b"\r\n", 1)[0]
        parts = line.split(b" ")
        path = parts[1] if len(parts) >= 2 else b"/"

        if path == b"/" or path.startswith(b"/index"):
            send_all(conn, INDEX_HTML)
            return

        if path.startswith(b"/shot"):
            jpg = capture_jpeg(cam)
            hdr = (
                "HTTP/1.0 200 OK\r\n"
                "Content-Type: image/jpeg\r\n"
                "Content-Length: %d\r\n"
                "Cache-Control: no-store\r\n"
                "Connection: close\r\n\r\n" % len(jpg)
            )
            send_all(conn, hdr)
            send_all(conn, jpg)
            return

        if path.startswith(b"/stream"):
            # MJPEG — trzymaj połączenie, wysyłaj klatki
            send_all(
                conn,
                "HTTP/1.0 200 OK\r\n"
                "Content-Type: multipart/x-mixed-replace; boundary=frame\r\n"
                "Cache-Control: no-store\r\n"
                "Connection: close\r\n\r\n",
            )
            while True:
                jpg = capture_jpeg(cam)
                part = (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: %d\r\n\r\n" % len(jpg)
                )
                send_all(conn, part)
                send_all(conn, jpg)
                send_all(conn, b"\r\n")
                time.sleep_ms(50)
            return

        send_all(conn, b"HTTP/1.0 404 Not Found\r\nConnection: close\r\n\r\n404")
    except OSError:
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass


def main():
    ip = wifi_connect()
    cam = init_camera()

    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", PORT))
    srv.listen(2)
    print("listening on http://%s:%d/" % (ip, PORT))

    while True:
        try:
            conn, addr = srv.accept()
            print("client", addr)
            # timeout żeby wiszący stream nie blokował wiecznie accept innych
            try:
                conn.settimeout(30)
            except OSError:
                pass
            handle_client(conn, cam)
        except OSError as e:
            print("accept/handle", e)
            time.sleep_ms(100)


if __name__ == "__main__":
    main()
