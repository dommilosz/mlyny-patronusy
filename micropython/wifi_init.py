import network
import sd_init
import time
from status import set_status

sta_if = network.WLAN(network.WLAN.IF_STA)
sta_if.active(True)

ssid = ""
pwd = ""
set_status("WIFI CONN")
try:
    with open("/sd/wifi.txt", "rb") as f:
            ssid = f.readline().strip()
            pwd = f.readline().strip()
except:
    with open("/sd/wifi.txt", "wb") as f:
            f.write("\n")
            f.write("\n")

print(f"Connecting to {ssid}")
set_status(f"WIFI CONN {ssid}")
sta_if.connect(ssid, pwd)
for i in range(10):
    if sta_if.isconnected():
        break
    time.sleep(1)
    
if sta_if.isconnected():
    print("Connected", sta_if.ipconfig('addr4'))
    set_status(f"WIFI SUCC {ssid} {str(sta_if.ipconfig('addr4'))}","1")
    
else:
    print("ERR connecting")
    set_status("WIFI CONN ERR")