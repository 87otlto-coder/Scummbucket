"""Coordinate conversion between a rendered frame and the editor canvas."""

from dataclasses import dataclass
from math import floor


@dataclass
class CanvasView:
    zoom: float | None = None
    pan: tuple[float, float] = (0, 0)

    def rect(self, viewport, frame):
        width, height = viewport
        fw, fh = frame
        scale = self.zoom or min(width / fw, height / fh)
        w, h = max(1, round(fw * scale)), max(1, round(fh * scale))
        return round((width - w) / 2 + self.pan[0]), round((height - h) / 2 + self.pan[1]), w, h

    def point(self, xy, viewport, frame, camera=(0, 0), *, clip=True):
        x, y, w, h = self.rect(viewport, frame)
        dx, dy = xy[0] - x, xy[1] - y
        if clip and not (0 <= dx < w and 0 <= dy < h):
            return None
        return floor(dx * frame[0] / w) + camera[0], floor(dy * frame[1] / h) + camera[1]

    def screen(self, xy, viewport, frame, camera=(0, 0)):
        x, y, w, h = self.rect(viewport, frame)
        return (x + (xy[0] - camera[0]) * w / frame[0],
                y + (xy[1] - camera[1]) * h / frame[1])

    def zoom_at(self, value, xy, viewport, frame):
        x, y, w, h = self.rect(viewport, frame)
        u, v = (xy[0] - x) / w, (xy[1] - y) / h
        self.zoom, self.pan = value, (0, 0)
        x, y, w, h = self.rect(viewport, frame)
        self.pan = xy[0] - x - u * w, xy[1] - y - v * h
