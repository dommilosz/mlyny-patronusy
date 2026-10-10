"""HTTP panel + API + statyki z /www.

UI: GET /  (index.html.gz)
JS:  GET /app.js /file-manager.js /gif-processor.js /ui-manager.js /gifuct-js.min.js
API:
  GET  /status /files /play /delete /pull /pullplay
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
from app.gif import info, list_media, play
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
)

_server = None
_ip = ""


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


def _send_file(server, path, content_type=None, encoding=None):
    try:
        size = os.stat(path)[6]
    except OSError:
        return _err(server, "not found", 404)
    if content_type is None:
        content_type = "application/octet-stream"
        # ignoruj końcówkę .gz przy doborze MIME
        logical = path[:-3] if path.endswith(".gz") else path
        for ext, mime in _MIME.items():
            if logical.endswith(ext):
                content_type = mime
                break
    extra = ""
    if encoding:
        extra = "Content-Encoding: %s\r\n" % encoding
    hdr = (
        "HTTP/1.0 200 OK\r\n"
        "Access-Control-Allow-Origin: *\r\n"
        "Cache-Control: no-store\r\n"
        "%s"
        "Content-Type: %s\r\n"
        "Content-Length: %d\r\n"
        "\r\n"
    ) % (extra, content_type, size)
    conn = server._connect
    conn.sendall(hdr.encode())
    with open(path, "rb") as f:
        while True:
            chunk = f.read(_CHUNK)
            if not chunk:
                break
            conn.sendall(chunk)


def _handle_ui(server, request):
    _send_file(server, _UI_GZ, "text/html; charset=utf-8", encoding="gzip")


def _handle_static(server, request):
    path = _req_path(request)
    name = path.lstrip("/")
    if name not in _STATIC_JS:
        return _err(server, "not found", 404)
    # preferuj .gz (Content-Encoding: gzip), fallback na surowy plik
    gz = "%s/%s.gz" % (_WWW, name)
    raw = "%s/%s" % (_WWW, name)
    try:
        os.stat(gz)
        return _send_file(server, gz, "application/javascript; charset=utf-8", encoding="gzip")
    except OSError:
        pass
    _send_file(server, raw, "application/javascript; charset=utf-8")


def _handle_status(server, request):
    data = info()
    data["ok"] = True
    data["ip"] = _ip
    try:
        data["files"] = len(list_media())
    except Exception:
        data["files"] = 0
    _json(server, data)


def _handle_files(server, request):
    try:
        files = list_media()
        _json(server, {"ok": True, "files": files, "current": info().get("wanted")})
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
    try:
        os.remove("%s/%s" % (config.SD_MOUNT, name))
        _json(server, {"ok": True, "deleted": name})
    except OSError as e:
        _err(server, e, 404)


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
    status.set("UP %s" % name, "0")
    conn = server._connect
    left = length
    try:
        with open(path, "wb") as f:
            while left > 0:
                chunk = conn.recv(min(_CHUNK, left))
                if not chunk:
                    break
                f.write(chunk)
                left -= len(chunk)
    except Exception as e:
        status.set("UP ERR", "1")
        return _err(server, e, 500)

    if left > 0:
        status.set("UP ERR short", "1")
        try:
            os.remove(path)
        except OSError:
            pass
        return _err(server, "short body %d left" % left, 400)

    status.set("UP OK %s" % name, "1")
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


def _wrap(fn):
    def handler(request, conn):
        try:
            fn(_server, request)
        except Exception as e:
            sys.print_exception(e)
            try:
                _err(_server, e, 500)
            except Exception:
                pass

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


def loop():
    global _server, _ip
    sd.init()
    _ip = _as_ip(wifi.sta_ip() or wifi.connect(prefer_sta=True))
    status.set("HTTP %s" % (_ip or "?"), "1")

    try:
        os.mkdir("www")
    except OSError:
        pass

    _patch_find_route()
    _server = MicroPyServer(host="0.0.0.0", port=config.HTTP_PORT)

    _server.add_route("/", _wrap(_handle_legacy))
    _server.add_route("/status", _wrap(_handle_status))
    _server.add_route("/files", _wrap(_handle_files))
    _server.add_route("/play", _wrap(_handle_play))
    _server.add_route("/delete", _wrap(_handle_delete))
    _server.add_route("/pull", _wrap(lambda s, r: _handle_pull(s, r, False)))
    _server.add_route("/pullplay", _wrap(lambda s, r: _handle_pull(s, r, True)))
    _server.add_route("/upload", _wrap(_handle_upload), method="POST")

    for name in _STATIC_JS:
        _server.add_route("/" + name, _wrap(_handle_static))

    print("webserver http://%s:%d/  ui=%s" % (_ip or "0.0.0.0", config.HTTP_PORT, _UI_GZ))
    _server.start()
