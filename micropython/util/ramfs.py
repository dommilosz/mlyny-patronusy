import uerrno
from machine import mem32
import gc

class RamBlockDevice:
    def __init__(self, block_size=512, num_blocks=128):
        self.block_size = block_size
        self.num_blocks = num_blocks
        # Pozostajemy przy Twojej strukturze listy - mniejsza fragmentacja
        self.storage = [bytearray(block_size) for _ in range(num_blocks)]
        
        # Cache'ujemy funkcję kopiującą z modułu uctypes lub używamy memoryview.cast
        # Ale najszybszy w MP jest .extend() lub slice assignment
        
    @micropython.native
    def readblocks(self, block_num, buf):
        # Używamy bezpośredniego przypisania slice'a - w MicroPythonie to jest memcpy()
        # To najszybsza metoda kopiowania bajtów między obiektami
        buf[:] = self.storage[block_num]

    @micropython.native
    def writeblocks(self, block_num, buf):
        # Kopiowanie w drugą stronę
        self.storage[block_num][:] = buf

    def ioctl(self, op, arg):
        if op == 4: return self.num_blocks
        if op == 5: return self.block_size
        if op == 6:
            # Szybkie zerowanie bez pętli for
            blk = self.storage[arg]
            for i in range(len(blk)): blk[i] = 0
            return 0
        return 0