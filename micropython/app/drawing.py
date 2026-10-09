from hw import display as display_hw


def draw_file(file_ptr, x0, y0, width, height):
    disp = display_hw.get()
    chunk = file_ptr.read(width * height * 2)
    disp.blit_buffer(chunk, x0, y0, width, height)


def draw_img(path, x0, y0, width, height):
    with open(path, "rb") as f:
        draw_file(f, x0, y0, width, height)


class Gif:
    @micropython.native
    def __init__(self, path):
        self.file = open(path, "rb")
        self.frames = []

        header = self.file.read(4)
        if len(header) < 4:
            return
        self.size = (header[0] << 24) | (header[1] << 16) | (header[2] << 8) | header[3]

        (_, frameno) = self.file.read(2)
        self.frameno = frameno
        self.idx = 0

        for _ in range(frameno):
            chunk = self.file.read(6)
            x0, y0, w, h, d1, d2 = [int(x) for x in chunk]
            d = (d1 << 8) | d2
            self.frames.append([(x0, y0, w, h, d), None])

    @micropython.native
    def fetch_frame(self):
        (x0, y0, w, h, d), _ = self.frames[self.idx]
        data = self.file.read(w * h * 2)
        self.frames[self.idx][1] = data
        self.idx = (self.idx + 1) % self.frameno

    @micropython.native
    def draw(self, frame, _x0=0, _y0=0):
        while self.frames[frame][1] is None:
            self.fetch_frame()
        (x0, y0, w, h, d), data = self.frames[frame]
        display_hw.get().blit_buffer(data, x0 + _x0, y0 + _y0, w, h)
