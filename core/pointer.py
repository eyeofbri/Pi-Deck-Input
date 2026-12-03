"""Calibrated radial movement and fractional scroll accumulation."""
import math
from core import settings as s


def normalize_axis(value, center, invert=False):
    delta = value - center
    if abs(delta) <= s.DEAD_ZONE:
        return 0.0
    span = s.MAX_VALUE - center if delta > 0 else center - s.MIN_VALUE
    magnitude = (abs(delta) - s.DEAD_ZONE) / (span - s.DEAD_ZONE)
    result = math.copysign(min(1.0, max(0.0, magnitude)), delta)
    return -result if invert else result


class Pointer:
    def __init__(self):
        self.reset()

    def reset(self):
        self.x = self.y = 0.0

    def update(self, x, y, dt):
        nx = normalize_axis(x, s.CENTER_X, s.INVERT_X)
        ny = normalize_axis(y, s.CENTER_Y, s.INVERT_Y)
        magnitude = math.hypot(nx, ny)
        if magnitude > 0:
            curved = min(magnitude, 1.0) ** s.RESPONSE_CURVE
            nx, ny = nx / magnitude * curved, ny / magnitude * curved
        self.x += nx * s.MAX_SPEED * dt
        self.y += ny * s.MAX_SPEED * dt
        dx, dy = int(self.x), int(self.y)
        self.x -= dx
        self.y -= dy
        return dx, dy


class Wheel:
    def __init__(self):
        self.reset()

    def reset(self):
        self.remainder = 0.0

    def update(self, delta):
        if s.SCROLL_INVERT:
            delta = -delta
        self.remainder += delta * s.SCROLL_SENSITIVITY
        steps = int(self.remainder)
        self.remainder -= steps
        return steps
