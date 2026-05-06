"""A pixel-exact stand-in for MicroPython's framebuf and the SSD1306 driver.

Drawing follows MicroPython's extmod/modframebuf.c, including its built-in
8 x 8 font, so a screen rendered here matches the OLED pixel for pixel. The
tests use it to check layouts, and tools/simulate.py uses it to record the
firmware's screens as PNG images.
"""

import struct
import sys
import types
import zlib

from .font_petme128_8x8 import FONT

MONO_VLSB = 0
MONO_HLSB = 3


class FrameBuffer:
    """The subset of framebuf.FrameBuffer that iPulse draws with."""

    def __init__(self, buf, width, height, fmt, stride=None):
        self.width, self.height, self.format = width, height, fmt
        # 0 is off, 1 is a line or shape, 2 is text, so a preview can colour them.
        self.pixels = bytearray(width * height)
        self._lit = 1
        if fmt == MONO_HLSB and buf:
            row_bytes = (width + 7) // 8
            for y in range(height):
                for x in range(width):
                    if buf[y * row_bytes + x // 8] & (0x80 >> (x % 8)):
                        self.pixels[y * width + x] = 1

    def pixel(self, x, y, c=None):
        if not (0 <= x < self.width and 0 <= y < self.height):
            return None
        if c is None:
            return self.pixels[y * self.width + x]
        self.pixels[y * self.width + x] = self._lit if c else 0
        return None

    def fill(self, c):
        self.pixels[:] = bytes([1 if c else 0]) * len(self.pixels)

    def fill_rect(self, x, y, w, h, c):
        for yy in range(max(0, y), min(self.height, y + h)):
            for xx in range(max(0, x), min(self.width, x + w)):
                self.pixels[yy * self.width + xx] = 1 if c else 0

    def hline(self, x, y, w, c):
        self.fill_rect(x, y, w, 1, c)

    def vline(self, x, y, h, c):
        self.fill_rect(x, y, 1, h, c)

    def rect(self, x, y, w, h, c, f=False):
        if f:
            self.fill_rect(x, y, w, h, c)
            return
        self.fill_rect(x, y, w, 1, c)
        self.fill_rect(x, y + h - 1, w, 1, c)
        self.fill_rect(x, y, 1, h, c)
        self.fill_rect(x + w - 1, y, 1, h, c)

    def line(self, x1, y1, x2, y2, c):
        dx, dy = abs(x2 - x1), -abs(y2 - y1)
        sx, sy = (1 if x1 < x2 else -1), (1 if y1 < y2 else -1)
        err = dx + dy
        while True:
            self.pixel(x1, y1, c)
            if x1 == x2 and y1 == y2:
                return
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x1 += sx
            if e2 <= dx:
                err += dx
                y1 += sy

    def text(self, s, x0, y0, c=1):
        self._lit = 2
        self._text(s, x0, y0, c)
        self._lit = 1

    def _text(self, s, x0, y0, c):
        for ch in s:
            code = ord(ch)
            if code < 32 or code > 127:
                code = 127
            glyph = FONT[(code - 32) * 8:(code - 32) * 8 + 8]
            for column in glyph:
                if 0 <= x0 < self.width:
                    y = y0
                    while column:
                        if column & 1:
                            self.pixel(x0, y, c)
                        column >>= 1
                        y += 1
                x0 += 1

    def blit(self, src, x, y, key=-1, palette=None):
        for sy in range(src.height):
            for sx in range(src.width):
                col = src.pixels[sy * src.width + sx]
                if col != key:
                    self.pixel(x + sx, y + sy, col)


class SSD1306:
    """An SSD1306_I2C look-alike that keeps each frame passed to show()."""

    def __init__(self, width=128, height=64, on_show=None):
        self.fb = FrameBuffer(None, width, height, MONO_VLSB)
        self.width, self.height = width, height
        self.contrast_level = 255
        self.frames = []
        self._on_show = on_show

    def __getattr__(self, name):
        return getattr(self.fb, name)

    def contrast(self, level):
        self.contrast_level = level

    def show(self):
        frame = bytes(self.fb.pixels)
        self.frames.append(frame)
        if self._on_show is not None:
            self._on_show(frame)


def install() -> None:
    """Register this module as `framebuf`, for code that does `import framebuf`."""
    module = types.ModuleType("framebuf")
    module.FrameBuffer = FrameBuffer
    module.MONO_HLSB = MONO_HLSB
    module.MONO_VLSB = MONO_VLSB
    sys.modules["framebuf"] = module


# Colours for the preview, by kind of pixel: (lines and shapes, text).
# "colour" draws white text on a blue frame.
BLUE, WHITE = (0x3D, 0xB8, 0xFF), (0xE6, 0xF0, 0xFA)
PANELS = {
    "colour": (BLUE, WHITE),
    "blue": (BLUE, BLUE),
    "white": (WHITE, WHITE),
}
OFF = (0x07, 0x09, 0x0E)
GAP = (0x02, 0x03, 0x05)


def to_png(frame, width=128, height=64, scale=6, panel="colour"):
    """Encode a frame as a PNG that looks like a lit OLED, one square per pixel."""
    colours = [bytes(OFF)] + [bytes(c) for c in PANELS[panel]]
    gap = 1 if scale >= 4 else 0
    rows = []
    for y in range(height * scale):
        py, in_y = divmod(y, scale)
        row = bytearray([0])
        for x in range(width * scale):
            px, in_x = divmod(x, scale)
            if in_x >= scale - gap or in_y >= scale - gap:
                row += bytes(GAP)
            else:
                row += colours[frame[py * width + px]]
        rows.append(bytes(row))

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width * scale, height * scale, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))
