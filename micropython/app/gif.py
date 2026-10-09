import time

import config
from app import status
from app.drawing import Gif
from hw import display as display_hw
from hw import sd

_path = ""
_gif = None


def read_path():
    sd.init()
    try:
        with open(config.CURRENT_GIF, "r") as f:
            return f.readline().strip()
    except OSError:
        with open(config.CURRENT_GIF, "w") as f:
            f.write("test.bin")
        return "test.bin"


def change_gif(name):
    sd.init()
    with open(config.CURRENT_GIF, "w") as f:
        f.write(name)


def _check_update():
    global _gif, _path
    p = read_path()
    if not p or p == _path:
        return False
    if _gif is not None:
        try:
            _gif.file.close()
        except Exception:
            pass
        del _gif
    _path = p
    if config.VERBOSE:
        print("gif →", _path)
    _gif = Gif("/sd/%s" % _path)
    return True


def _proc():
    global _gif
    end_time = time.ticks_ms()
    max_ft = 0
    total_ft = 0

    _check_update()
    disp = display_hw.get()

    if not status.is_idle():
        disp.text("%s" % status.get()[0], 0, 0)
        time.sleep(1)
        return 0, 0, 0

    for frame in range(len(_gif.frames)):
        start = end_time
        _gif.draw(frame)
        end_time = time.ticks_ms()
        dur = time.ticks_diff(end_time, start)
        max_ft = max(dur, max_ft)
        total_ft += dur
        delay = _gif.frames[frame][0][4]
        if dur < delay:
            time.sleep((delay - dur) / 1000)
        end_time = time.ticks_ms()

    avg = total_ft / len(_gif.frames) if _gif.frames else 0
    return max_ft, avg, total_ft


def loop():
    while True:
        try:
            mx, avg, tot = _proc()
            if config.VERBOSE:
                print("T: max %s avg %s tot %s" % (mx, avg, tot))
        except Exception as e:
            if config.VERBOSE:
                print("gif err", e)
            time.sleep(0.5)
