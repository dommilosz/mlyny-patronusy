import machine
import sdcard, os


#sd = machine.SDCard(slot=2, width=1, cd=None, wp=None, sck=7, miso=8, mosi=9,
#cs=21, cmd=None, data=None, freq=20000000)

sd = machine.SDCard(slot=0, width=1, cd=None, wp=None, sck=7, cmd=9, data=[8])

os.mount(sd, "/sd")
print("init sd")