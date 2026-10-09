class RamBlockDevice:
    def __init__(self, block_size=512, num_blocks=128):
        self.block_size = block_size
        self.num_blocks = num_blocks
        self.storage = [bytearray(block_size) for _ in range(num_blocks)]

    @micropython.native
    def readblocks(self, block_num, buf):
        buf[:] = self.storage[block_num]

    @micropython.native
    def writeblocks(self, block_num, buf):
        self.storage[block_num][:] = buf

    def ioctl(self, op, arg):
        if op == 4:
            return self.num_blocks
        if op == 5:
            return self.block_size
        if op == 6:
            blk = self.storage[arg]
            for i in range(len(blk)):
                blk[i] = 0
            return 0
        return 0
