from micropyserver import MicroPyServer
import json
import sv_utils as utils
import wifi_init
from util.file_download import download_file
from gif_routine import change_gif, read_path
import os
import socket
import sys

def server_loop():
    def show_params(request, conn):
        ''' request handler '''
        params = utils.get_request_query_params(request)	
        print(params)

        if params["action"] == "PULL":
            url = params["url"]
            name = params["name"]

            server.send("HTTP/1.0 200 OK\r\n")
            server.send("Access-Control-Allow-Origin: *\r\n")
            server.send("Content-Type: text\r\n\r\n")
            
            download_file(url,name)
            
            server.send("OK")
            return
        
        if params["action"] == "PULLPLAY":
            url = params["url"]
            name = params["name"]

            server.send("HTTP/1.0 200 OK\r\n")
            server.send("Access-Control-Allow-Origin: *\r\n")
            server.send("Content-Type: text\r\n\r\n")
            
            download_file(url,name)
            change_gif(params["name"])
            
            server.send("OK")
            return
        
        if params["action"] == "PLAY":
            server.send("HTTP/1.0 200 OK\r\n")
            server.send("Access-Control-Allow-Origin: *\r\n")
            server.send("Content-Type: text\r\n\r\n")
            
            change_gif(params["name"])
            
            server.send("OK")
            return
        
        if params["action"] == "LIST":
            server.send("HTTP/1.0 200 OK\r\n")
            server.send("Access-Control-Allow-Origin: *\r\n")
            server.send("Content-Type: application/json\r\n\r\n")
            
            json_str = json.dumps({"files":os.listdir("/sd"),"current":read_path()})
            server.send(json_str)
            return
        
        if params["action"] == "DELETE":
            server.send("HTTP/1.0 200 OK\r\n")
            server.send("Access-Control-Allow-Origin: *\r\n")
            server.send("Content-Type: text\r\n\r\n")
            name = params["name"]
            os.unlink(f"sd/{name}")
            server.send("OK")
            return
        
        server.send("HTTP/1.0 404 NOT FOUND\r\n")
        server.send("Access-Control-Allow-Origin: *\r\n")
        server.send("Content-Type: text\r\n\r\n")
        server.send("404 NOT FOUND")
        return
        
    server = MicroPyServer()
    server.add_route("/", show_params)
    server.start()