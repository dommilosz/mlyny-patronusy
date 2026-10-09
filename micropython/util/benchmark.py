import time
import os
import sd_init
import ram_init

def file_write_benchmark(filename, size_kb):
    """Writes a file of given size (in KB) and measures time taken."""
    data = 'A' * 1024  # 1 KB of data
    start_time = time.ticks_ms()
    with open(filename, 'w') as f:
        for _ in range(size_kb):
            f.write(data)
    end_time = time.ticks_ms()
    duration_ms = time.ticks_diff(end_time, start_time)
    print("Write: {} KB in {} ms ({} KB/s)".format(
        size_kb, duration_ms, round(size_kb / (duration_ms / 1000), 2)
    ))
    return duration_ms

@micropython.native
def file_read_benchmark(filename):
    """Reads a file and measures time taken."""
    start_time = time.ticks_ms()
    with open(filename, 'r') as f:
        while f.read(1024*48):  # read in 1KB chunks
            pass
    end_time = time.ticks_ms()
    duration_ms = time.ticks_diff(end_time, start_time)
    file_size = os.stat(filename)[6] / 1024  # in KB
    print("Read: {} KB in {} ms ({} KB/s)".format(
        file_size, duration_ms, round(file_size / (duration_ms / 1000), 2)
    ))
    return duration_ms

def run_benchmark():
    filename = 'ram/testfile.txt'
    size_kb = 4  # adjust to test larger/smaller files

    print("Starting file write benchmark...")
    write_time = file_write_benchmark(filename, size_kb)

    print("Starting file read benchmark...")
    read_time = file_read_benchmark(filename)

    os.remove(filename)
    print("Benchmark completed. Test file removed.")

# Run benchmark
run_benchmark()
