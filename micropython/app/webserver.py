import json
import os

import sv_utils as utils
from micropyserver import MicroPyServer

from app.gif import change_gif, read_path
from hw import sd
from hw import wifi
from util.file_download import download_file


def _ok(server, body="OK", content_type="text"):
    server.send("HTTP/1.0 200 OK\r\n")
    server.send("Access-Control-Allow-Origin: *\r\n")
    server.send("Content-Type: %s\r\n\r\n" % content_type)
    server.send(body)


def _not_found(server):
    server.send("HTTP/1.0 404 NOT FOUND\r\n")
    server.send("Access-Control-Allow-Origin: *\r\n")
    server.send("Content-Type: text\r\n\r\n")
    server.send("404 NOT FOUND")


def loop():
    sd.init()
    wifi.connect_sta()

    def handle(request, conn):
        params = utils.get_request_query_params(request)
        print(params)
        action = params.get("action")

        if action == "PULL":
            download_file(params["url"], params["name"])
            _ok(server)
            return

        if action == "PULLPLAY":
            download_file(params["url"], params["name"])
            change_gif(params["name"])
            _ok(server)
            return

        if action == "PLAY":
            change_gif(params["name"])
            _ok(server)
            return

        if action == "LIST":
            payload = json.dumps(
                {"files": os.listdir("/sd"), "current": read_path()[0]}
            )
            _ok(server, payload, "application/json")
            return

        if action == "DELETE":
            os.unlink("/sd/%s" % params["name"])
            _ok(server)
            return

        _not_found(server)

    server = MicroPyServer()
    server.add_route("/", handle)
    server.start()
