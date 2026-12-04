"""Opt-in profile cycling and non-blocking LED feedback."""
from core import settings as s
from core.actions import NAMES
from drivers import scroll

COLORS = {'desktop': (0, 24, 0), 'creative': (24, 0, 24), 'media': (0, 12, 32), 'custom': (32, 20, 0)}


class Profiles:
    def __init__(self, output):
        self.output = output
        self.active = s.ACTIVE_PROFILE
        self.switch = NAMES.index(s.PROFILE_SWITCH) if s.PROFILE_SWITCH != 'none' else None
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

    def update(self, buttons, switch_online):
        states = [b.state for b in buttons]
        if self.switch is None:
            self.output.buttons(states)
            return
        b = buttons[self.switch]
        # Don't cycle because of a disconnect or a button held during startup.
        if not switch_online:
            self.armed = self.seen_release = False
        elif not b.raw_state and not b.state:
            self.seen_release = True
        elif b.state and self.seen_release:
            self.armed = True
        self.output.buttons(states)
        if self.armed and switch_online and not any(x.state or x.raw_state for x in buttons):
            self.armed = False
            self.active = s.PROFILE_NAMES[(s.PROFILE_NAMES.index(self.active) + 1) % len(s.PROFILE_NAMES)]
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
