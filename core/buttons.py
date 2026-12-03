"""Debounce physical switches independently of Linux input events."""
import time
from core.settings import BUTTON_DEBOUNCE


class Button:
    def __init__(self, name):
        self.name = name
        self.state = False
        self.raw_state = False
        self.changed_at = time.monotonic()

    def update(self, pressed, now):
        if pressed != self.raw_state:
            self.raw_state = pressed
            self.changed_at = now
        if (self.raw_state != self.state
                and now - self.changed_at >= BUTTON_DEBOUNCE):
            self.state = self.raw_state
            print(self.name + ':', 'PRESSED' if self.state else 'RELEASED')
            return True
        return False

    def release(self):
        self.state = False
        self.raw_state = False
        self.changed_at = time.monotonic()
