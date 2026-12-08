"""Opt-in profile cycling and non-blocking LED feedback."""
from core import settings as s
from core.actions import NAMES
from drivers import scroll
from core.chord import Chord

COLORS = {'desktop': (0, 24, 0), 'creative': (24, 0, 24), 'media': (0, 12, 32), 'custom': (32, 20, 0)}


class Profiles:
    def __init__(self, output):
        self.output = output
        self.active = s.ACTIVE_PROFILE
        self.switch = NAMES.index(s.PROFILE_SWITCH) if s.PROFILE_SWITCH != 'none' else None
        self.pending = None
        self.pending_mapping = None
        chord = s.PROFILE_CHORD
        self.chord = None if chord == "none" else Chord((0 if chord.startswith("joystick") else 1, *( (2,3) if chord.endswith("_l") else (4,5))), s.PROFILE_CHORD_WINDOW / 1000, s.DEBUG)
        if self.chord:
            print(f"Profile chord: {chord} ({s.PROFILE_CHORD_WINDOW} ms)")
        self.armed = False
        self.seen_release = False
        self.led = None
        self.retry_at = 0
        self.apply()

    def apply(self):
        prefix = 'MAP_' if self.active == 'desktop' else self.active.upper() + '_'
        actions = [getattr(s, prefix + name.upper()) for name in NAMES]
        if self.switch is not None:
            actions[self.switch] = 'none'
        self.output.set_mapping(actions)
        print('Profile:', self.active)
        for i, name in enumerate(NAMES):
            print(f'{name}: {"cycle profile" if i == self.switch else actions[i]}')

    def request_next(self):
        base = self.pending or self.active
        self.pending = s.PROFILE_NAMES[(s.PROFILE_NAMES.index(base) + 1) % len(s.PROFILE_NAMES)]

    def update(self, buttons, switch_online, now=0, online=None):
        states = [b.state for b in buttons]
        raw = [b.raw_state for b in buttons]
        if self.chord:
            connected = online and online['PbHub'] and online['Joystick' if self.chord.indices[0] == 0 else 'Scroll']
            states, triggered = self.chord.filter(states, raw, now, connected)
            if triggered: self.request_next()
        if self.switch is not None:
            b = buttons[self.switch]
            if not switch_online:
                self.armed = self.seen_release = False
            elif not b.raw_state and not b.state:
                self.seen_release = True
            elif b.state and self.seen_release:
                self.armed = True
            if self.armed and switch_online and not any(raw) and not any(states):
                self.armed = False
                self.request_next()
        self.output.buttons(states)
        # Never replace a mapping under a physical or synthesized held action.
        # Also wait out a consumed chord; ordinary profile cycling stays unchanged.
        if self.pending_mapping is not None and not any(raw) and not any(states):
            for name, value in self.pending_mapping.items():
                setattr(s, name, value)
            self.pending_mapping = None
            self.apply()
        # A recognized chord is already suppressed in the output. Only
        # unrelated physical buttons can prevent a safe mapping change.
        ignored = self.chord.indices if self.chord and self.chord.phase == 'consumed' else ()
        if self.pending and not any(v for i, v in enumerate(raw) if i not in ignored) and not any(states):
            self.active, self.pending = self.pending, None
            self.apply()

    def feedback(self, bus, online, now):
        if not s.PROFILE_RGB or not s.SCROLL_ENABLED:
            return
        if not online:
            self.led = None
            return
        color = COLORS[self.active]
        if self.led == color or now < self.retry_at:
            return
        try:
            scroll.set_rgb(bus, color)
        except OSError:
            self.retry_at = now + 2
            print('Scroll RGB: write failed; input remains enabled')
        else:
            self.led = color

    def close(self, bus):
        if s.PROFILE_RGB and s.SCROLL_ENABLED:
            try:
                scroll.set_rgb(bus, (0, 0, 0))
            except OSError:
                pass
