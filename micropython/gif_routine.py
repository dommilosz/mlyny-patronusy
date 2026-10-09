# ESP8266
import machine
import sd_init
import ram_init
import time
from status import get_status, is_idle

from init_display import display
from drawing import Gif

def read_path():
    p = ""
    try:
        with open("/sd/current.txt", "r") as f:
            p = f.readline().strip()
    except:
        with open("/sd/current.txt", "w") as f:
            f.write("test.bin")
            p = "test.bin"
    return p

def check_gif_update():
    global gif, path
    p = read_path()
    if p == "":
        return False
    if p != path:
        if gif is not None:
            del gif
        path = p
        print(f"Gif change {path}")
        gif = Gif(f"sd/{path}")
        return True
    return False

path = ""
gif = None
max_frame_time = 0
avg_frame_time = -1
total_frame_time = 0

def gif_proc():
    end_time = time.ticks_ms()
    global max_frame_time, avg_frame_time, total_frame_time
    max_frame_time = 0
    avg_frame_time = -1
    total_frame_time = 0
    global gif, path
    check_gif_update()
    if not is_idle(): 
        display.text(f"{get_status()[0]}",0,0)
        time.sleep(1)
        return
  
    for frame in range(len(gif.frames)):
        start_time = end_time
        gif.draw(frame)
        end_time = time.ticks_ms()
        duration_ms = time.ticks_diff(end_time, start_time)
        max_frame_time = max(duration_ms,max_frame_time)
        total_frame_time += duration_ms
        if(duration_ms < gif.frames[frame][0][4]):
            time.sleep((gif.frames[frame][0][4]-duration_ms)/1000)
            pass
        end_time = time.ticks_ms()
        duration_ms = time.ticks_diff(end_time, start_time)
    avg_frame_time = total_frame_time / len(gif.frames)
        

def gif_loop():
    while True:
        try:
            gif_proc()
            print(f"T: max {max_frame_time} avg {avg_frame_time} tot {total_frame_time}")
        except:
            pass

def change_gif(new_path):
    with open("/sd/current.txt", "w") as f:
        f.write(new_path)
        
            
#while True:
#    draw_gif("sd/gif_rgb565 (8).bin",0,0)
#("obrazek_rgb565.bin", 0,0,240,240)
