"""
MicroPyServer is a simple HTTP server for MicroPython projects.

@see https://github.com/troublegum/micropyserver

The MIT License

Copyright (c) 2019 troublegum. https://github.com/troublegum/micropyserver

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
"""
import re
import socket
import sys
import io


class MicroPyServer(object):

    def __init__(self, host="0.0.0.0", port=80):
        """ Constructor """
        self._host = host
        self._port = port
        self._routes = []
        self._connect = None
        self._body_prefix = b""
        self._on_request_handler = None
        self._on_not_found_handler = None
        self._on_error_handler = None
        self._sock = None

    def start(self):
        """ Start server """
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self._host, self._port))
        # backlog >1 — przeglądarka otwiera wiele połączeń naraz
        self._sock.listen(8)
        # krótki timeout: przy 2s accept „spał” do 2–6 s zanim wziął połączenie
        try:
            self._sock.settimeout(0.05)
        except Exception:
            pass
        print("Server start")
        while True:
            if self._sock is None:
                break
            self._connect = None
            try:
                try:
                    self._connect, address = self._sock.accept()
                except OSError:
                    # timeout accept — wróć do pętli (nie blokuj wątku na amen)
                    continue
                try:
                    self._connect.settimeout(5)
                except Exception:
                    pass
                request = self.get_request()
                if len(request) == 0:
                    continue
                if self._on_request_handler:
                    if not self._on_request_handler(request, address):
                        continue
                route = self.find_route(request)
                if route:
                    route["handler"](request, self._connect)
                else:
                    self._route_not_found(request)
            except Exception as e:
                try:
                    self._internal_error(e)
                except Exception:
                    pass
            finally:
                if self._connect is not None:
                    try:
                        self._connect.close()
                    except Exception:
                        pass
                    self._connect = None

    def stop(self):
        """ Stop the server """
        self._connect.close()
        self._sock.close()
        self._sock = None
        print("Server stop")

    def add_route(self, path, handler, method="GET"):
        """ Add new route  """
        self._routes.append(
            {"path": path, "handler": handler, "method": method})

    def send(self, data):
        """ Send data to client """
        if self._connect is None:
            raise Exception("Can't send response, no connection instance")
        self._connect.sendall(data.encode())

    def find_route(self, request):
        """ Find route """
        lines = request.split("\r\n")
        method = re.search("^([A-Z]+)", lines[0]).group(1)
        path = re.search("^[A-Z]+\\s+(/[-a-zA-Z0-9_.]*)", lines[0]).group(1)
        for route in self._routes:
            if method != route["method"]:
                continue
            if path == route["path"]:
                return route
            else:
                match = re.search("^" + route["path"] + "$", path)
                if match:
                    print(method, path, route["path"])
                    return route

    def get_request(self, buffer_length=1024):
        """Odbierz nagłówki HTTP — chunkami, NIE bajt-po-bajcie (to timeoutowało UI)."""
        buf = b""
        while b"\r\n\r\n" not in buf:
            try:
                chunk = self._connect.recv(buffer_length)
            except OSError:
                break
            if not chunk:
                break
            buf += chunk
            if len(buf) > 8192:
                break
        # Nagłówki kończą się na \r\n\r\n — wszystko dalej to już początek body
        # (np. binarnego uploadu). Odłóż to do self._body_prefix, żeby handler
        # dopisał te bajty, i dekoduj jako tekst tylko nagłówki.
        end = buf.find(b"\r\n\r\n")
        if end >= 0:
            head = buf[: end + 4]
            self._body_prefix = buf[end + 4 :]
        else:
            head = buf
            self._body_prefix = b""
        try:
            return str(head, "utf8")
        except Exception:
            return ""

    def on_request(self, handler):
        """ Set request handler """
        self._on_request_handler = handler

    def on_not_found(self, handler):
        """ Set not found handler """
        self._on_not_found_handler = handler

    def on_error(self, handler):
        """ Set error handler """
        self._on_error_handler = handler

    def _route_not_found(self, request):
        """ Route not found handler """
        if self._on_not_found_handler:
            self._on_not_found_handler(request)
        else:
            """ Default not found handler """
            self.send("HTTP/1.0 404 Not Found\r\n")
            self.send("Content-Type: text/plain\r\n\r\n")
            self.send("Not found")

    def _internal_error(self, error):
        """ Internal error handler """
        if self._on_error_handler:
            self._on_error_handler(error)
        else:
            """ Default internal error handler """
            if "print_exception" in dir(sys):
                output = io.StringIO()
                sys.print_exception(error, output)
                str_error = output.getvalue()
                output.close()
            else:
                str_error = str(error)
            self.send("HTTP/1.0 500 Internal Server Error\r\n")
            self.send("Content-Type: text/plain\r\n\r\n")
            self.send("Error: " + str_error)
            print(str_error)


