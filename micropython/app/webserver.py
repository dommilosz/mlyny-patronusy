"""HTTP panel + API + statyki z /www.

UI: GET /  (index.html.gz)
JS:  GET /app.js /file-manager.js /gif-processor.js /ui-manager.js /gifuct-js.min.js
API:
  GET  /status /files /play /delete /pull /pullplay
  GET  /wifi /wifi/scan
  POST /wifi          JSON {ssid, password, reconnect?}
  GET  /cam/frame.bmp  klatka grayscale jako BMP
  GET  /cam/markers    JSON finders + content quad
  POST /buttons        JSON {action:prev|next|wifi|seek} albo {btn:d0|d1, press:short|long}
  POST /upload?name=&play=1
"""

import json
import os
import re
import sys

import config
import sv_utils as utils
from micropyserver import MicroPyServer

from app import status
from app.drawing import io_lock
from app.gif import info, list_media, play
from hw import camera
from hw import sd
from hw import wifi
from util.file_download import download_file

_PROTECTED = frozenset(("wifi.txt", "wifi.txt.example", "current.txt"))
_WWW = "/www"
_UI_GZ = _WWW + "/index.html.gz"
_MAX_UPLOAD = 8 * 1024 * 1024
_CHUNK = 4096

_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".gz": "application/gzip",
    ".json": "application/json",
    ".png": "image/png",
    ".ico": "image/x-icon",
}

_STATIC_JS = (
    "app.js",
    "file-manager.js",
    "gif-processor.js",
    "ui-manager.js",
    "gifuct-js.min.js",
    "cam-wifi.js",
)

_server = None
_ip = ""
# małe pliki /www trzymane w RAM — serwuj bez FS przy każdym requestcie
_cache = {}
# lista plików tylko w RAM — /files NIGDY nie rusza SD w requeście
_files_list = []
_files_refresh_at = 0


def _params(request):
    return utils.get_request_query_params(request) or {}


def _header(request, key):
    key = key.lower()
    for line in request.split("\r\n")[1:]:
        if not line or ":" not in line:
            continue
        k, v = line.split(":", 1)
        if k.strip().lower() == key:
            return v.strip()
    return None


def _req_path(request):
    line = request.split("\r\n", 1)[0]
    m = re.search(r"^[A-Z]+\s+([^\s]+)", line)
    if not m:
        return "/"
    path = m.group(1).split("?", 1)[0]
    if not path.startswith("/"):
        path = "/" + path
    return path


def _safe_name(name):
    from app.gif import _basename

    return _basename(name or "")


def _as_ip(addr):
    if not addr:
        return ""
    if isinstance(addr, (tuple, list)):
        addr = addr[0]
    if isinstance(addr, bytes):
        addr = addr.decode()
    return str(addr)


def _send(server, body, code=200, content_type="text/plain", extra_headers=None):
    reason = {200: "OK", 400: "Bad Request", 404: "Not Found", 500: "Error"}.get(code, "OK")
    if isinstance(body, str):
        body = body.encode()
    extra = ""
    if extra_headers:
        for h in extra_headers:
            extra += h + "\r\n"
    hdr = (
        "HTTP/1.0 %d %s\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Cache-Control: no-store\r\n"
        "%s"
        "Content-Type: %s\r\n"
        "Content-Length: %d\r\n"
        "\r\n"
    ) % (code, reason, extra, content_type, len(body))
    conn = server._connect
    conn.sendall(hdr.encode())
    if body:
        conn.sendall(body)


def _json(server, obj, code=200):
    _send(server, json.dumps(obj), code, "application/json")


def _err(server, msg, code=400):
    _json(server, {"ok": False, "error": str(msg)}, code)


def _load_cache():
    """Wczytaj UI + JS do RAM (raz przy starcie)."""
    global _cache
    _cache = {}
    items = [(_UI_GZ, "text/html; charset=utf-8", "gzip")]
    for name in _STATIC_JS:
        gz = "%s/%s.gz" % (_WWW, name)
        raw = "%s/%s" % (_WWW, name)
        try:
            os.stat(gz)
            items.append((gz, "application/javascript; charset=utf-8", "gzip"))
        except OSError:
            items.append((raw, "application/javascript; charset=utf-8", None))
    for path, ctype, enc in items:
        try:
            with open(path, "rb") as f:
                data = f.read()
            key = path
            # klucz URL: / albo /name.js
            if path == _UI_GZ:
                url = "/"
            else:
                url = "/" + path.rsplit("/", 1)[-1]
                if url.endswith(".gz"):
                    url = url[:-3]
            _cache[url] = (data, ctype, enc)
        except OSError as e:
            print("www cache skip", path, e)
    print("www cache", len(_cache), "files", sum(len(v[0]) for v in _cache.values()), "B")


def _send_bytes(server, data, content_type, encoding=None, cacheable=True):
    extra = ""
    if encoding:
        extra += "Content-Encoding: %s\r\n" % encoding
    if cacheable:
        extra += "Cache-Control: public, max-age=3600\r\n"
    else:
        extra += "Cache-Control: no-store\r\n"
    hdr = (
        "HTTP/1.0 200 OK\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Connection: close\r\n"
        "%s"
        "Content-Type: %s\r\n"
        "Content-Length: %d\r\n"
        "\r\n"
    ) % (extra, content_type, len(data))
    conn = server._connect
    conn.sendall(hdr.encode())
    # wyślij w kawałkach — nie blokuj GIL na jednym ogromnym sendall
    mv = memoryview(data)
    off = 0
    n = len(data)
    while off < n:
        end = off + _CHUNK if off + _CHUNK < n else n
        conn.sendall(mv[off:end])
        off = end


def _send_file(server, path, content_type=None, encoding=None):
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return _err(server, "not found", 404)
    if content_type is None:
        content_type = "application/octet-stream"
        logical = path[:-3] if path.endswith(".gz") else path
        for ext, mime in _MIME.items():
            if logical.endswith(ext):
                content_type = mime
                break
    _send_bytes(server, data, content_type, encoding, cacheable=False)


def _handle_ui(server, request):
    hit = _cache.get("/")
    if hit:
        return _send_bytes(server, hit[0], hit[1], hit[2], cacheable=True)
    _send_file(server, _UI_GZ, "text/html; charset=utf-8", encoding="gzip")


def _handle_static(server, request):
    path = _req_path(request)
    name = path.lstrip("/")
    if name not in _STATIC_JS:
        return _err(server, "not found", 404)
    hit = _cache.get("/" + name)
    if hit:
        return _send_bytes(server, hit[0], hit[1], hit[2], cacheable=True)
    gz = "%s/%s.gz" % (_WWW, name)
    raw = "%s/%s" % (_WWW, name)
    try:
        os.stat(gz)
        return _send_file(server, gz, "application/javascript; charset=utf-8", encoding="gzip")
    except OSError:
        pass
    _send_file(server, raw, "application/javascript; charset=utf-8")


def _files_invalidate():
    """Po upload/delete — odśwież listę (z pauzą GIFa)."""
    global _files_list, _files_refresh_at
    import time as _t
    from app import gif as gif_mod

    gif_mod.http_begin_wait(300)
    try:
        _files_list = list_media()
        _files_refresh_at = _t.ticks_ms()
    except Exception as e:
        print("files refresh", e)
    finally:
        gif_mod.http_end()


def refresh_files_idle():
    """Z wątku GIFa między cyklami — bez HTTP, lista świeża co ~10 s."""
    global _files_list, _files_refresh_at
    import time as _t

    now = _t.ticks_ms()
    if _files_refresh_at and _t.ticks_diff(now, _files_refresh_at) < 10000:
        return
    try:
        _files_list = list_media()
        _files_refresh_at = now
    except Exception:
        pass


def _handle_status(server, request):
    # bez SD — sam RAM cache playera
    data = info(sd_read=False)
    data["ok"] = True
    data["ip"] = _ip
    try:
        w = wifi.status_info()
        data["wifi"] = {
            "mode": w.get("mode"),
            "ip": w.get("ip") or _ip,
            "ssid_cfg": w.get("ssid_cfg"),
            "sta": w.get("sta"),
            "ap": w.get("ap"),
        }
    except Exception as e:
        data["wifi"] = {"ok": False, "error": str(e)}
    _json(server, data)


def _take_body_prefix(server):
    """Bajty body, które przyszły razem z nagłówkami (zostały w serwerze)."""
    pre = getattr(server, "_body_prefix", b"") or b""
    server._body_prefix = b""
    return pre


def _read_body(server, request, max_len=2048):
    """Odbierz body POST: początek z bufora nagłówków + reszta z socketa."""
    cl = _header(request, "Content-Length")
    need = 0
    if cl:
        try:
            need = int(cl)
        except ValueError:
            need = 0
    if need > max_len:
        raise ValueError("body too large")
    data = _take_body_prefix(server)
    if need and len(data) > need:
        data = data[:need]
    if need and len(data) < need:
        left = need - len(data)
        chunks = [data]
        conn = server._connect
        while left > 0:
            chunk = conn.recv(min(_CHUNK, left))
            if not chunk:
                break
            chunks.append(chunk)
            left -= len(chunk)
        data = b"".join(chunks)
    return data.decode() if data else ""


def _parse_wifi_body(server, request):
    """JSON albo form-urlencoded → dict."""
    raw = _read_body(server, request).strip()
    if not raw:
        # fallback: query string
        return dict(_params(request))
    if raw.startswith("{"):
        return json.loads(raw)
    return utils.parse_query_string(raw) or {}


def _xy_list(pts):
    """Lista punktów z mlyny → [[x,y], ...] (int)."""
    out = []
    if not pts:
        return out
    for p in pts:
        try:
            if isinstance(p, (tuple, list)) and len(p) >= 2:
                out.append([int(p[0]), int(p[1])])
            else:
                out.append([int(p.x), int(p.y)])
        except Exception:
            try:
                out.append([int(p[0]), int(p[1])])
            except Exception:
                pass
    return out


def _handle_buttons_post(server, request):
    """Symulacja B1/B2 z przeglądarki (short/long)."""
    try:
        raw = _read_body(server, request).strip()
        data = json.loads(raw) if raw.startswith("{") else dict(_params(request))
    except Exception as e:
        return _err(server, e, 400)
    try:
        from app import buttons

        action = data.get("action")
        btn = data.get("btn")
        press = data.get("press")
        buttons.simulate(action=action, btn=btn, press=press)
        _json(
            server,
            {
                "ok": True,
                "action": action,
                "btn": btn,
                "press": press or ("long" if action in ("wifi", "seek", "marker", "detect") else "short"),
            },
        )
    except ValueError as e:
        _err(server, e, 400)
    except Exception as e:
        _err(server, e, 500)


def _handle_wifi_get(server, request):
    try:
        info = wifi.status_info()
        info["ok"] = True
        _json(server, info)
    except Exception as e:
        _err(server, e, 500)


def _handle_wifi_scan(server, request):
    try:
        nets = wifi.scan()
        _json(server, {"ok": True, "networks": nets})
    except Exception as e:
        _err(server, e, 500)


def _handle_wifi_post(server, request):
    global _ip
    try:
        data = _parse_wifi_body(server, request)
    except Exception as e:
        return _err(server, e, 400)
    ssid = (data.get("ssid") or "").strip()
    if "password" in data:
        password = data.get("password")
        if password is None:
            password = ""
        else:
            password = str(password)
    else:
        # brak pola password → zostaw stare hasło
        _old_ssid, password = wifi.read_sta_config()
    if not ssid:
        return _err(server, "ssid required")
    try:
        wifi.save_sta_config(ssid, password)
    except Exception as e:
        return _err(server, e, 500)

    reconnect = str(data.get("reconnect") or "1").lower() in ("1", "true", "yes")
    ip = None
    if reconnect:
        status.set("WIFI SAVE…", "1")
        try:
            ip = wifi.reconnect_sta()
            if ip:
                _ip = _as_ip(ip)
                status.set("WIFI SUCC %s %s" % (ssid, _ip), "1")
            else:
                status.set("WIFI CONN ERR", "1")
        except Exception as e:
            status.set("WIFI ERR", "1")
            return _json(
                server,
                {
                    "ok": True,
                    "saved": True,
                    "ssid": ssid,
                    "reconnected": False,
                    "error": str(e),
                    "wifi": wifi.status_info(),
                },
            )
    _json(
        server,
        {
            "ok": True,
            "saved": True,
            "ssid": ssid,
            "reconnected": bool(ip),
            "ip": ip or _ip,
            "wifi": wifi.status_info(),
        },
    )


def _handle_cam_frame(server, request):
    """Klatka kamery (grayscale) jako BMP 8-bit."""
    try:
        cam = camera.get("gray")
        gray = camera.capture_gray240(cam)
        bmp = camera.gray_to_bmp8(gray, config.FRAME, config.FRAME)
        _send_bytes(server, bmp, "image/bmp", encoding=None, cacheable=False)
    except Exception as e:
        _err(server, e, 500)


def _handle_cam_markers(server, request):
    """Detekcja znacznika na bieżącej klatce → JSON."""
    try:
        import mlyny

        cam = camera.get("gray")
        gray = camera.capture_gray240(cam)
        ok, finders, content, _binary, msg = mlyny.detect_marker(
            gray, config.FRAME, config.FRAME, 4
        )
        _json(
            server,
            {
                "ok": True,
                "lock": bool(ok),
                "msg": msg or "",
                "w": config.FRAME,
                "h": config.FRAME,
                "finders": _xy_list(finders),
                "content": _xy_list(content),
            },
        )
    except Exception as e:
        _err(server, e, 500)


def _handle_files(server, request):
    """Czysty RAM — zero SD, zero czekania na GIF. Dlatego było 1–6 s."""
    try:
        st = info(sd_read=False)
        _json(
            server,
            {
                "ok": True,
                "files": _files_list,
                "current": st.get("loaded") or st.get("wanted"),
                "loaded": st.get("loaded"),
                "wanted": st.get("wanted"),
                "kind": st.get("kind"),
                "ip": _ip,
                "msg": st.get("msg"),
                "blit_avg": st.get("blit_avg"),
                "blit_max": st.get("blit_max"),
            },
        )
    except Exception as e:
        _err(server, e, 500)


def _handle_play(server, request):
    name = _safe_name(_params(request).get("name"))
    if not name:
        return _err(server, "name required")
    try:
        play(name)
        _json(server, {"ok": True, "name": name})
    except Exception as e:
        _err(server, e, 500)


def _handle_delete(server, request):
    name = _safe_name(_params(request).get("name"))
    if not name:
        return _err(server, "name required")
    if name in _PROTECTED or name.lower() in ("wifi.txt", "current.txt"):
        return _err(server, "protected")
    low = name.lower()
    if not (low.endswith(".bin") or low.endswith(".pgm")):
        return _err(server, "only .bin/.pgm")
    io_lock.acquire()
    try:
        os.remove("%s/%s" % (config.SD_MOUNT, name))
    except OSError as e:
        return _err(server, e, 404)
    finally:
        io_lock.release()
    _files_invalidate()
    _json(server, {"ok": True, "deleted": name})


def _handle_pull(server, request, and_play=False):
    p = _params(request)
    url = p.get("url") or ""
    name = _safe_name(p.get("name"))
    if not url or not name:
        return _err(server, "url and name required")
    ok, res = download_file(url, name)
    if not ok:
        return _err(server, res, 500)
    if and_play:
        try:
            play(res)
        except Exception as e:
            return _err(server, "downloaded but play failed: %s" % e, 500)
    _json(server, {"ok": True, "name": res, "played": and_play})


def _handle_upload(server, request):
    p = _params(request)
    name = _safe_name(p.get("name"))
    if not name:
        return _err(server, "name required")
    low = name.lower()
    if not (low.endswith(".bin") or low.endswith(".pgm")):
        return _err(server, "only .bin/.pgm")
    if name in _PROTECTED:
        return _err(server, "protected")

    cl = _header(request, "Content-Length")
    if not cl:
        return _err(server, "Content-Length required")
    try:
        length = int(cl)
    except ValueError:
        return _err(server, "bad Content-Length")
    if length < 0 or length > _MAX_UPLOAD:
        return _err(server, "size limit %d" % _MAX_UPLOAD)

    path = "%s/%s" % (config.SD_MOUNT, name)
    status.set("UP %s" % name, "0")  # pauzuje GIFa
    # daj playerowi dokończyć klatkę / puścić lock
    try:
        import time as _t

        _t.sleep_ms(80)
    except Exception:
        pass
    conn = server._connect
    left = length
    # początek pliku mógł przyjść w tym samym pakiecie co nagłówki
    pre = _take_body_prefix(server)
    if len(pre) > left:
        pre = pre[:left]
    io_lock.acquire()
    try:
        with open(path, "wb") as f:
            if pre:
                f.write(pre)
                left -= len(pre)
            while left > 0:
                chunk = conn.recv(min(_CHUNK, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
    except Exception as e:
        status.set("UP ERR", "1")
        return _err(server, e, 500)
    finally:
        io_lock.release()

    if left > 0:
        status.set("UP ERR short", "1")
        io_lock.acquire()
        try:
            os.remove(path)
        except OSError:
            pass
        finally:
            io_lock.release()
        return _err(server, "short body %d left" % left, 400)

    status.set("UP OK %s" % name, "1")
    _files_invalidate()
    played = False
    if (p.get("play") or "") in ("1", "true", "yes"):
        try:
            play(name)
            played = True
        except Exception as e:
            return _json(
                server, {"ok": True, "name": name, "played": False, "play_error": str(e)}
            )
    _json(server, {"ok": True, "name": name, "bytes": length, "played": played})


def _handle_legacy(server, request):
    p = _params(request)
    action = (p.get("action") or "").upper()
    if not action:
        return _handle_ui(server, request)
    if action == "LIST":
        return _handle_files(server, request)
    if action == "PLAY":
        return _handle_play(server, request)
    if action == "DELETE":
        return _handle_delete(server, request)
    if action == "PULL":
        return _handle_pull(server, request, False)
    if action == "PULLPLAY":
        return _handle_pull(server, request, True)
    _err(server, "unknown action", 404)


def _handle_root(server, request):
    """GET / → UI; GET /?action=… → stare API."""
    if _params(request).get("action"):
        return _handle_legacy(server, request)
    return _handle_ui(server, request)


def _wrap(fn, pause_gif=True):
    """pause_gif=False dla lekkiego /status /files — bez zatrzymywania animacji."""

    def handler(request, conn):
        from app import gif as gif_mod

        if pause_gif:
            gif_mod.http_begin()
        try:
            fn(_server, request)
        except Exception as e:
            sys.print_exception(e)
            try:
                _err(_server, e, 500)
            except Exception:
                pass
        finally:
            if pause_gif:
                gif_mod.http_end()

    return handler


def _patch_find_route():
    """MicroPyServer łapie tylko jeden segment ścieżki — rozszerz."""

    def find_route(self, request):
        lines = request.split("\r\n")
        method = re.search("^([A-Z]+)", lines[0]).group(1)
        path = _req_path(request)
        for route in self._routes:
            if method != route["method"]:
                continue
            if path == route["path"]:
                return route
        return None

    MicroPyServer.find_route = find_route


def loop(ip=None):
    """ip — adres z wątku WiFi (start._wifi_worker). Bez niego: STA/AP, który już
    działa; łączymy od nowa tylko gdy żaden nie jest aktywny (inaczej w trybie AP
    było drugie 10 s próby STA + restart AP, a GIF stał)."""
    global _server, _ip
    sd.init()
    if not ip:
        ip = wifi.sta_ip() or wifi.ap_ip() or wifi.connect(prefer_sta=True)
    _ip = _as_ip(ip)
    status.set("HTTP %s" % (_ip or "?"), "1")

    try:
        os.mkdir("www")
    except OSError:
        pass

    _patch_find_route()
    _load_cache()
    try:
        _files_invalidate()  # start: raz SD zanim GIF zapełni CPU
    except Exception as e:
        print("files cache", e)
    _server = MicroPyServer(host="0.0.0.0", port=config.HTTP_PORT)

    _server.add_route("/", _wrap(_handle_root, pause_gif=True))
    _server.add_route("/index.html", _wrap(_handle_ui, pause_gif=True))
    # lekki polling — bez pauzy GIFa
    _server.add_route("/status", _wrap(_handle_status, pause_gif=False))
    _server.add_route("/files", _wrap(_handle_files, pause_gif=False))
    _server.add_route("/play", _wrap(_handle_play, pause_gif=True))
    _server.add_route("/delete", _wrap(_handle_delete, pause_gif=True))
    _server.add_route("/pull", _wrap(lambda s, r: _handle_pull(s, r, False), pause_gif=True))
    _server.add_route("/pullplay", _wrap(lambda s, r: _handle_pull(s, r, True), pause_gif=True))
    _server.add_route("/upload", _wrap(_handle_upload, pause_gif=True), method="POST")

    _server.add_route("/wifi", _wrap(_handle_wifi_get, pause_gif=False))
    _server.add_route("/wifi", _wrap(_handle_wifi_post, pause_gif=True), method="POST")
    _server.add_route("/wifi/scan", _wrap(_handle_wifi_scan, pause_gif=True))
    _server.add_route("/cam/frame.bmp", _wrap(_handle_cam_frame, pause_gif=True))
    _server.add_route("/cam/markers", _wrap(_handle_cam_markers, pause_gif=True))
    _server.add_route("/buttons", _wrap(_handle_buttons_post, pause_gif=True), method="POST")

    for name in _STATIC_JS:
        _server.add_route("/" + name, _wrap(_handle_static, pause_gif=True))

    print("webserver http://%s:%d/  ui=%s" % (_ip or "0.0.0.0", config.HTTP_PORT, _UI_GZ))
    _server.start()
