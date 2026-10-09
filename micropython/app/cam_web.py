"""
Web podgląd kamery OV2640 (JPEG MJPEG).

  >>> from app import cam_web
  >>> cam_web.main()          # AP: mlyny-cam / mlyny1234
  >>> cam_web.main(sta=True)  # STA z /sd/wifi.txt

Telefon/PC → http://<ip>/
"""

import socket
import time

import config
from hw import camera
from hw import wifi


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


def _send_all(conn, data):
    if isinstance(data, str):
        data = data.encode()
    mv = memoryview(data)
    while mv:
        n = conn.send(mv)
        if n is None or n <= 0:
            break
        mv = mv[n:]


def _handle(conn, cam):
    try:
        req = conn.recv(1024)
        if not req:
            return
        line = req.split(b"\r\n", 1)[0]
        parts = line.split(b" ")
        path = parts[1] if len(parts) >= 2 else b"/"

        if path == b"/" or path.startswith(b"/index"):
            _send_all(conn, INDEX_HTML)
            return

        if path.startswith(b"/shot"):
            jpg = camera.capture_bytes(cam)
            hdr = (
                "HTTP/1.0 200 OK\r\n"
                "Content-Type: image/jpeg\r\n"
                "Content-Length: %d\r\n"
                "Cache-Control: no-store\r\n"
                "Connection: close\r\n\r\n" % len(jpg)
            )
            _send_all(conn, hdr)
            _send_all(conn, jpg)
            return

        if path.startswith(b"/stream"):
            _send_all(
                conn,
                "HTTP/1.0 200 OK\r\n"
                "Content-Type: multipart/x-mixed-replace; boundary=frame\r\n"
                "Cache-Control: no-store\r\n"
                "Connection: close\r\n\r\n",
            )
            while True:
                jpg = camera.capture_bytes(cam)
                part = (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    b"Content-Length: %d\r\n\r\n" % len(jpg)
                )
                _send_all(conn, part)
                _send_all(conn, jpg)
                _send_all(conn, b"\r\n")
                time.sleep_ms(50)
            return

        _send_all(conn, b"HTTP/1.0 404 Not Found\r\nConnection: close\r\n\r\n404")
    except OSError:
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass


def main(sta=False):
    ip = wifi.connect(prefer_sta=sta)
    cam = camera.get("jpeg")

    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", config.HTTP_PORT))
    srv.listen(2)
    print("listening on http://%s:%d/" % (ip, config.HTTP_PORT))

    while True:
        try:
            conn, addr = srv.accept()
            print("client", addr)
            try:
                conn.settimeout(30)
            except OSError:
                pass
            _handle(conn, cam)
        except OSError as e:
            print("accept/handle", e)
            time.sleep_ms(100)


if __name__ == "__main__":
    main()
