"""Native Linux output with shared held actions and edge-triggered shortcuts."""
from evdev import ecodes as e
from core.actions import MOUSE, KEYS, MODIFIERS, NAMES, parse
from core import settings as s

MOUSE_CAPABILITIES = {
    e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL],
    e.EV_KEY: [getattr(e, name) for name in MOUSE.values()],
}
KEYBOARD_CAPABILITIES = {e.EV_KEY: sorted({getattr(e, name) for name in KEYS.values()})}
MOD_CODES = {getattr(e, name) for name in MODIFIERS.values()}


class Output:
    def __init__(self, mouse, keyboard):
        self.mouse = mouse
        self.keyboard = keyboard
        self.states = {code: False for code in MOUSE_CAPABILITIES[e.EV_KEY]}
        self.held_keys = set()
        self.previous = [False] * len(NAMES)
        self.set_mapping([getattr(s, 'MAP_'+n.upper()) for n in NAMES])
        self.pending = False

    def set_mapping(self, actions):
        # Caller changes profiles only when all physical buttons are released.
        self.actions = [(kind, tuple(getattr(e, name) for name in names))
                        for kind, names in map(parse, actions)]

    def move(self, dx, dy):
        if dx or dy:
            self.mouse.write(e.EV_REL, e.REL_X, dx)
            self.mouse.write(e.EV_REL, e.REL_Y, dy)
            self.pending = True

    def wheel(self, steps):
        if steps:
            self.mouse.write(e.EV_REL, e.REL_WHEEL, steps)
            self.pending = True

    def key(self, code, pressed):
        self.keyboard.write(e.EV_KEY, code, int(pressed))
        if pressed:
            self.held_keys.add(code)
        else:
            self.held_keys.discard(code)
        self.keyboard.syn()

    def shortcut(self, codes):
        # Never release a key owned by another physical button. If the
        # main key is already held, skip rather than disrupt that hold.
        if codes[-1] in self.held_keys:
            return
        acquired = []
        try:
            for code in codes:
                if code not in self.held_keys:
                    acquired.append(code)
                    self.key(code, True)
        finally:
            for code in reversed(acquired):
                self.key(code, False)

    def buttons(self, pressed):
        desired_mouse = set()
        desired_keys = set()
        shortcuts = []
        for active, previous, (kind, codes) in zip(pressed, self.previous, self.actions):
            if not active:
                continue
            if kind == 'mouse':
                desired_mouse.update(codes)
            elif kind == 'key':
                desired_keys.update(codes)
            elif kind == 'shortcut' and not previous:
                shortcuts.append(codes)
        self.previous = list(pressed)
        for code, old in self.states.items():
            active = code in desired_mouse
            if active != old:
                self.mouse.write(e.EV_KEY, code, int(active))
                self.states[code] = active
                self.pending = True
        # Release ordinary keys before modifiers; press modifiers first.
        for code in sorted(self.held_keys - desired_keys, key=lambda k: (k in MOD_CODES, k)):
            self.key(code, False)
        for code in sorted(desired_keys - self.held_keys, key=lambda k: (k not in MOD_CODES, k)):
            self.key(code, True)
        for codes in shortcuts:
            self.shortcut(codes)

    def flush(self):
        if self.pending:
            self.mouse.syn()
            self.pending = False

    def close(self):
        for code in self.states:
            self.mouse.write(e.EV_KEY, code, 0)
            self.states[code] = False
        self.mouse.syn()
        for code in sorted(self.held_keys, key=lambda k: (k in MOD_CODES, k)):
            self.key(code, False)
        self.previous = [False] * len(NAMES)
