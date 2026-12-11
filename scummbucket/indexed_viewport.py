"""Carry indexed viewport state forward and apply ordered background restores."""


class IndexedViewport:
    def __init__(self, width, height, camera_x, pixels):
        if width <= 0 or height <= 0 or len(pixels) != width * height:
            raise ValueError("Invalid indexed viewport geometry")
        self.width = width
        self.height = height
        self.camera_x = camera_x
        self.pixels = bytearray(pixels)
        self.known = bytearray(b"\1" * len(pixels))

    def scroll_to(self, camera_x):
        shift = camera_x - self.camera_x
        width = self.width
        left, right = max(0, -shift), min(width, width - shift)
        pixels, known = bytearray(len(self.pixels)), bytearray(len(self.known))
        if left < right:
            for row in range(0, len(pixels), width):
                dest = slice(row + left, row + right)
                src = slice(row + left + shift, row + right + shift)
                pixels[dest], known[dest] = self.pixels[src], self.known[src]
        self.camera_x, self.pixels, self.known = camera_x, pixels, known

    def restore(self, x, y, width, height, fill, background):
        if (x < 0 or y < 0 or width < 1 or height < 1
                or x + width > self.width or y + height > self.height
                or not -1 <= fill <= 255 or len(background) != len(self.pixels)):
            raise ValueError("Invalid indexed background restore")
        for row in range(y, y + height):
            start = row * self.width + x
            span = slice(start, start + width)
            self.pixels[span] = background[span] if fill == -1 else bytes([fill]) * width
            self.known[span] = b"\1" * width
