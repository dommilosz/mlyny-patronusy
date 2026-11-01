import machine
import os

import config

_mounted = False


def init():
    """Montuje kartę SD pod /sd (idempotentne)."""
    global _mounted
    if _mounted:
        return
    try:
        os.listdir(config.SD_MOUNT)
        _mounted = True
        return
    except OSError:
        pass

    sd = machine.SDCard(
        slot=config.SD_SLOT,
        width=1,
        cd=None,
        wp=None,
        sck=config.SD_SCK,
        cmd=config.SD_CMD,
        data=config.SD_DATA,
    )
    os.mount(sd, config.SD_MOUNT)
    _mounted = True
    if config.VERBOSE:
        print("sd ok", config.SD_MOUNT)
