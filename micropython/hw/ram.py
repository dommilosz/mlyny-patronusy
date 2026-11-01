import os

import config
from util.ramfs import RamBlockDevice

_mounted = False


def init():
    """RAM dysk FAT pod /ram (idempotentne)."""
    global _mounted
    if _mounted:
        return
    try:
        os.listdir(config.RAM_MOUNT)
        _mounted = True
        return
    except OSError:
        pass

    dev = RamBlockDevice(block_size=4096, num_blocks=64)
    os.VfsFat.mkfs(dev)
    os.mount(dev, config.RAM_MOUNT)
    _mounted = True
    if config.VERBOSE:
        print("ram ok", config.RAM_MOUNT)
