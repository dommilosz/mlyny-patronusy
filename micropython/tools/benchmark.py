"""Benchmark zapisu/odczytu RAM FS — uruchom: from tools.benchmark import run; run()"""

import os
import time

from hw import ram
from hw import sd


def file_write_benchmark(filename, size_kb):
    data = "A" * 1024
    start = time.ticks_ms()
    with open(filename, "w") as f:
        for _ in range(size_kb):
            f.write(data)
    dur = time.ticks_diff(time.ticks_ms(), start)
    print(
        "Write: {} KB in {} ms ({} KB/s)".format(
            size_kb, dur, round(size_kb / (dur / 1000), 2) if dur else 0
        )
    )
    return dur


@micropython.native
def file_read_benchmark(filename):
    start = time.ticks_ms()
    with open(filename, "r") as f:
        while f.read(1024 * 48):
            pass
    dur = time.ticks_diff(time.ticks_ms(), start)
    size_kb = os.stat(filename)[6] / 1024
    print(
        "Read: {} KB in {} ms ({} KB/s)".format(
            size_kb, dur, round(size_kb / (dur / 1000), 2) if dur else 0
        )
    )
    return dur


def run(filename="ram/testfile.txt", size_kb=4):
    sd.init()
    ram.init()
    print("write…")
    file_write_benchmark(filename, size_kb)
    print("read…")
    file_read_benchmark(filename)
    os.remove(filename)
    print("done")
