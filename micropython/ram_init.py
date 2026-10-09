import uos
import os
from util.ramfs import RamBlockDevice
dev = RamBlockDevice(block_size=4096, num_blocks=64)

# Format with 
os.VfsFat.mkfs(dev)

uos.mount(dev, '/ram')
