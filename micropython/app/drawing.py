"""Silnik rysowania: custom RGB565 GIF (.bin) oraz PGM P5.

Szybkie blitowanie (viper + reuse buforów), twarde close przy zmianie pliku.
Jeden io_lock na SD+SPI — bez tego wątki marker/player wieszają ESP32.
"""

import _thread
import gc

import config
from hw import display as display_hw

# Współdzielony z gif.py / marker.py (nie reentrant).
io_lock = _thread.allocate_lock()

_MAX_FRAMES = 64
_MAX_W = 240
_MAX_H = 320
_CHUNK_LINES = 20

_lut255 = None
_raw_buf = None
_rgb_buf = None


def _disp():
    return display_hw.get()


def _lut_for(max_val):
    global _lut255
    if max_val == 255:
        if _lut255 is None:
            lut = bytearray(512)
            for g in range(256):
                c = ((g & 0xF8) << 8) | ((g & 0xFC) << 3) | (g >> 3)
                lut[g * 2] = (c >> 8) & 0xFF
                lut[g * 2 + 1] = c & 0xFF
            _lut255 = lut
        return _lut255
    lut = bytearray(512)
    mv = max_val if max_val else 1
    for g in range(256):
        val = (g * 255) // mv
        c = ((val & 0xF8) << 8) | ((val & 0xFC) << 3) | (val >> 3)
        lut[g * 2] = (c >> 8) & 0xFF
        lut[g * 2 + 1] = c & 0xFF
    return lut


def _ensure_chunk_bufs(width):
    global _raw_buf, _rgb_buf
    need = width * _CHUNK_LINES
    if _raw_buf is None or len(_raw_buf) < need:
        _raw_buf = bytearray(need)
        _rgb_buf = bytearray(need * 2)


@micropython.viper
def _gray_expand(src: ptr8, dst: ptr8, lut: ptr8, n: int):
    i = 0
    while i < n:
        g = int(src[i])
        j = g << 1
        k = i << 1
        dst[k] = lut[j]
        dst[k + 1] = lut[j + 1]
        i += 1


def _read_exact(f, n):
    data = f.read(n)
    if data is None or len(data) < n:
        raise ValueError("short read %s/%s" % (0 if not data else len(data), n))
    return data


def _parse_pgm_header(f):
    magic = f.readline().strip()
    if magic != b"P5":
        raise ValueError("tylko PGM P5")

    line = f.readline().strip()
    while line.startswith(b"#") or not line:
        line = f.readline().strip()
    parts = line.split()
    if len(parts) < 2:
        raise ValueError("bad pgm size")
    width, height = int(parts[0]), int(parts[1])

    max_val_line = f.readline().strip()
    while max_val_line.startswith(b"#") or not max_val_line:
        max_val_line = f.readline().strip()
    max_val = int(max_val_line)

    if width <= 0 or height <= 0 or width > _MAX_W or height > _MAX_H:
        raise ValueError("pgm size %sx%s" % (width, height))
    if max_val <= 0 or max_val > 255:
        raise ValueError("pgm maxval %s" % max_val)
    return width, height, max_val


def _safe_close_file(f):
    if f is None:
        return
    try:
        f.close()
    except Exception:
        pass


class GifPlayer:
    """Własny format: size(4) + pad+frameno(2) + N×meta(6) + RGB565 streams."""

    kind = "gif"
    static = False

    def __init__(self, f, path=""):
        self.path = path
        self.file = f
        self.frames = []
        self.frameno = 0
        self._idx = 0
        self._closed = False

        try:
            header = _read_exact(f, 4)
            self.size = (header[0] << 24) | (header[1] << 16) | (header[2] << 8) | header[3]
            meta = _read_exact(f, 2)
            frameno = meta[1]
            if frameno < 1 or frameno > _MAX_FRAMES:
                raise ValueError("frameno %s" % frameno)

            for _ in range(frameno):
                chunk = _read_exact(f, 6)
                x0, y0, w, h = chunk[0], chunk[1], chunk[2], chunk[3]
                delay = (chunk[4] << 8) | chunk[5]
                if w < 1 or h < 1 or w > _MAX_W or h > _MAX_H:
                    raise ValueError("frame %sx%s" % (w, h))
                if x0 + w > _MAX_W or y0 + h > _MAX_H:
                    raise ValueError("frame offscreen")
                self.frames.append([(x0, y0, w, h, delay), None])
            self.frameno = frameno
        except Exception:
            self.close()
            raise

    def close(self):
        if self._closed:
            return
        self._closed = True
        f = self.file
        self.file = None
        frames = self.frames
        self.frames = []
        self.frameno = 0
        for i in range(len(frames)):
            frames[i][1] = None
            frames[i] = None
        _safe_close_file(f)

    def _fetch(self):
        if self._closed or self.file is None or not self.frames:
            raise OSError("gif closed")
        meta, _ = self.frames[self._idx]
        w, h = meta[2], meta[3]
        data = _read_exact(self.file, w * h * 2)
        self.frames[self._idx][1] = data
        self._idx = (self._idx + 1) % self.frameno

    def draw_frame(self, frame, xoff=None, yoff=None):
        """Caller powinien trzymać io_lock (albo użyć play_cycle)."""
        if xoff is None:
            xoff = config.FRAME_X
        if yoff is None:
            yoff = config.FRAME_Y
        if frame < 0 or frame >= self.frameno:
            raise ValueError("frame")
        while self.frames[frame][1] is None:
            self._fetch()
        (x0, y0, w, h, d), data = self.frames[frame]
        _disp().blit_buffer(data, x0 + xoff, y0 + yoff, w, h)
        return d

    def prefetch(self):
        """Dociągnij wszystkie klatki z SD do RAM (raz, przed płynnym play)."""
        if self._closed or not self.frames:
            return
        for i in range(self.frameno):
            if self.frames[i][1] is None:
                while self.frames[i][1] is None:
                    self._fetch()

    def warmup(self, locked=False):
        """Pierwszy blit bywa 10× wolniejszy (SPI cold) — spal przed play.

        locked=True gdy caller już trzyma io_lock (np. load GIFa).
        """
        import time

        if self._closed or self.frameno < 1:
            return
        self.prefetch()
        t0 = time.ticks_ms()
        if not locked:
            io_lock.acquire()
        try:
            # wystarczy 1. klatka — ogrzewa SPI/ścieżkę blit
            self.draw_frame(0)
        finally:
            if not locked:
                io_lock.release()
        self._warmup_ms = time.ticks_diff(time.ticks_ms(), t0)

    def play_cycle(self, stop_fn=None):
        """Odtwórz cykl z deadline'ami — bez driftu i bez I/O między klatkami.

        stop_fn() → True: wyjdź PO pełnej klatce (HTTP/pauza — bez freza w pół blit).
        """
        import time

        if self.frameno < 1:
            self.last_stats = None
            return 0, 0, 0

        self.prefetch()

        n = self.frameno
        max_blit = 0
        tot_blit = 0
        max_lock = 0
        tot_lock = 0
        late_n = 0
        overs = 0
        drawn = 0
        deadline = time.ticks_ms()

        for i in range(n):
            # pauza między klatkami (np. HTTP) — ekran zostaje na ostatniej pełnej
            if stop_fn and stop_fn():
                break

            now = time.ticks_ms()
            wait = time.ticks_diff(deadline, now)
            if wait > 0:
                # śpij w kawałkach, żeby szybciej zobaczyć stop_fn (HTTP)
                # GC wolny w sleep — HTTP/SD nie dostaje MemoryError przy gc.disable
                while wait > 0:
                    if stop_fn and stop_fn():
                        wait = -1
                        break
                    slice_ms = wait if wait < 20 else 20
                    time.sleep_ms(slice_ms)
                    now = time.ticks_ms()
                    wait = time.ticks_diff(deadline, now)
                if wait < 0 and stop_fn and stop_fn():
                    break
            elif wait < -2:
                late_n += 1

            t_acq = time.ticks_ms()
            io_lock.acquire()
            lock_ms = time.ticks_diff(time.ticks_ms(), t_acq)
            try:
                # GC off tylko na czas blit — nie przez cały cykl
                try:
                    gc.disable()
                except Exception:
                    pass
                try:
                    t0 = time.ticks_ms()
                    delay = self.draw_frame(i)
                    blit_ms = time.ticks_diff(time.ticks_ms(), t0)
                finally:
                    try:
                        gc.enable()
                    except Exception:
                        pass
            finally:
                io_lock.release()

            drawn += 1
            if lock_ms > max_lock:
                max_lock = lock_ms
            tot_lock += lock_ms
            if blit_ms > max_blit:
                max_blit = blit_ms
            tot_blit += blit_ms

            if delay < 1:
                delay = 1
            if (lock_ms + blit_ms) > delay:
                overs += 1

            deadline = time.ticks_add(deadline, delay)
            behind = time.ticks_diff(time.ticks_ms(), deadline)
            if behind > delay * 2:
                deadline = time.ticks_ms()

        if drawn < 1:
            self.last_stats = {
                "n": 0,
                "blit_avg": 0,
                "blit_max": 0,
                "lock_avg": 0,
                "lock_max": 0,
                "late": 0,
                "overs": 0,
                "tot_blit": 0,
            }
            return 0, 0, 0

        avg_blit = tot_blit // drawn
        avg_lock = tot_lock // drawn
        self.last_stats = {
            "n": drawn,
            "blit_avg": avg_blit,
            "blit_max": max_blit,
            "lock_avg": avg_lock,
            "lock_max": max_lock,
            "late": late_n,
            "overs": overs,
            "tot_blit": tot_blit,
        }
        return max_blit, avg_blit, tot_blit


class PgmPlayer:
    """Statyczny PGM P5 → RGB565 (viper, wspólne bufory linii)."""

    kind = "pgm"
    static = True

    def __init__(self, f, path=""):
        self.path = path
        self.file = f
        self._closed = False
        self._drawn = False
        self.width = 0
        self.height = 0
        self.max_val = 255
        self._lut = None
        self.frameno = 1
        try:
            self.width, self.height, self.max_val = _parse_pgm_header(f)
            self._lut = _lut_for(self.max_val)
            _ensure_chunk_bufs(self.width)
        except Exception:
            self.close()
            raise

    def close(self):
        if self._closed:
            return
        self._closed = True
        f = self.file
        self.file = None
        self._lut = None
        _safe_close_file(f)

    def _reopen(self):
        if not self.path:
            raise OSError("pgm reopen without path")
        _safe_close_file(self.file)
        self.file = None
        f = open(self.path, "rb")
        try:
            self.width, self.height, self.max_val = _parse_pgm_header(f)
            self._lut = _lut_for(self.max_val)
            self.file = f
            self._drawn = False
            self._closed = False
        except Exception:
            _safe_close_file(f)
            raise

    def draw(self, x0=None, y0=None):
        """Rysuje PGM (bierze io_lock)."""
        io_lock.acquire()
        try:
            self._draw_unlocked(x0, y0)
        finally:
            io_lock.release()

    def _draw_unlocked(self, x0=None, y0=None):
        if x0 is None:
            x0 = config.FRAME_X
        if y0 is None:
            y0 = config.FRAME_Y
        if self._closed:
            raise OSError("pgm closed")
        if self._drawn:
            self._reopen()
        if self.file is None:
            raise OSError("pgm closed")

        f = self.file
        w = self.width
        h = self.height
        lut = self._lut
        disp = _disp()
        _ensure_chunk_bufs(w)
        raw = _raw_buf
        rgb = _rgb_buf

        y = 0
        while y < h:
            lines = _CHUNK_LINES if (h - y) >= _CHUNK_LINES else (h - y)
            nbytes = lines * w
            n = f.readinto(memoryview(raw)[:nbytes])
            if n is None or n <= 0:
                break
            if n < nbytes:
                lines = n // w
                if lines <= 0:
                    break
                nbytes = lines * w
            _gray_expand(raw, rgb, lut, nbytes)
            # spi.write lubi memoryview; dokładna długość = nbytes*2
            disp.blit_buffer(memoryview(rgb)[0 : nbytes * 2], x0, y0 + y, w, lines)
            y += lines

        self._drawn = True

    def play_cycle(self):
        import time

        t_acq = time.ticks_ms()
        io_lock.acquire()
        lock_ms = time.ticks_diff(time.ticks_ms(), t_acq)
        try:
            t0 = time.ticks_ms()
            self._draw_unlocked()
            blit_ms = time.ticks_diff(time.ticks_ms(), t0)
        finally:
            io_lock.release()
        self.last_stats = {
            "n": 1,
            "blit_avg": blit_ms,
            "blit_max": blit_ms,
            "lock_avg": lock_ms,
            "lock_max": lock_ms,
            "late": 0,
            "overs": 0,
            "tot_blit": blit_ms,
        }
        return blit_ms, blit_ms, blit_ms


def open_asset(path):
    """Otwiera GIF/bin albo PGM (rozszerzenie lub magic P5). Ownership pliku przejmuje player."""
    if not path:
        raise ValueError("empty path")
    low = path.lower()
    f = open(path, "rb")
    owned = True
    try:
        if low.endswith(".pgm"):
            p = PgmPlayer(f, path)
            owned = False
            return p
        magic = f.read(2)
        f.seek(0)
        if magic == b"P5":
            p = PgmPlayer(f, path)
            owned = False
            return p
        p = GifPlayer(f, path)
        owned = False
        return p
    finally:
        if owned:
            _safe_close_file(f)


def draw_pgm(path, x0=None, y0=None):
    """Jednorazowe narysowanie PGM."""
    p = open_asset(path)
    try:
        if p.kind != "pgm":
            raise ValueError("not pgm")
        p.draw(x0, y0)
    finally:
        p.close()


class Gif(GifPlayer):
    """Kompatybilność ze starym API."""

    def __init__(self, path):
        f = open(path, "rb")
        try:
            GifPlayer.__init__(self, f, path)
        except Exception:
            _safe_close_file(f)
            raise

    def fetch_frame(self):
        self._fetch()

    def draw(self, frame, _x0=None, _y0=None):
        self.draw_frame(frame, _x0, _y0)
