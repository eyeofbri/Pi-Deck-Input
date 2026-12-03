"""Native Linux mouse and keyboard output."""
from evdev import ecodes as e

MOUSE_CAPABILITIES = {
    e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL],
    e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE],
}
KEYBOARD_CAPABILITIES = {
    e.EV_KEY: [e.KEY_ESC, e.KEY_LEFTALT, e.KEY_TAB],
}


def send_alt_tab(keyboard):
    keyboard.write(e.EV_KEY, e.KEY_LEFTALT, 1)
    keyboard.syn()
    try:
        keyboard.write(e.EV_KEY, e.KEY_TAB, 1)
        keyboard.syn()
        keyboard.write(e.EV_KEY, e.KEY_TAB, 0)
        keyboard.syn()
    finally:
        keyboard.write(e.EV_KEY, e.KEY_LEFTALT, 0)
        keyboard.syn()


class Output:
    def __init__(self, mouse, keyboard):
        self.mouse = mouse
        self.keyboard = keyboard
        self.states = {code: False for code in MOUSE_CAPABILITIES[e.EV_KEY]}
        self.escape = False
        self.pending = False

    def move(self, dx, dy):
        if dx or dy:
            self.mouse.write(e.EV_REL, e.REL_X, dx)
            self.mouse.write(e.EV_REL, e.REL_Y, dy)
            self.pending = True

    def wheel(self, steps):
        if steps:
            self.mouse.write(e.EV_REL, e.REL_WHEEL, steps)
            self.pending = True

    def buttons(self, left, right, middle, escape):
        desired = {e.BTN_LEFT: left, e.BTN_RIGHT: right, e.BTN_MIDDLE: middle}
        for code, pressed in desired.items():
            if pressed != self.states[code]:
                self.mouse.write(e.EV_KEY, code, int(pressed))
                self.states[code] = pressed
                self.pending = True
        if escape != self.escape:
            self.escape = escape
            self.keyboard.write(e.EV_KEY, e.KEY_ESC, int(escape))
            self.keyboard.syn()

    def flush(self):
        if self.pending:
            self.mouse.syn()
            self.pending = False

    def close(self):
        for code in self.states:
            self.mouse.write(e.EV_KEY, code, 0)
        self.mouse.syn()
        for code in (e.KEY_ESC, e.KEY_TAB, e.KEY_LEFTALT):
            self.keyboard.write(e.EV_KEY, code, 0)
        self.keyboard.syn()
