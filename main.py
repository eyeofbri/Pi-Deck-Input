"""Pi-Deck-Input: coordinate M5Stack hardware and native Linux input."""
import time
import os
from core.live import Live, CalibrationLease
import signal
from threading import Event
from smbus2 import SMBus
from evdev import UInput
from drivers import joystick2, scroll, pbhub
from core import settings as s
from core.buttons import Button
from core.profiles import Profiles
from core.pointer import Pointer, Wheel
from core.input_devices import (Output,
                                MOUSE_CAPABILITIES, KEYBOARD_CAPABILITIES)

VERSION = '0.9.0'


class Controller:
    def __init__(self, bus, mouse, keyboard):
        self.bus = bus
        self.output = Output(mouse, keyboard)
        self.profiles = Profiles(self.output)
        self.pointer = Pointer()
        self.wheel = Wheel()
        self.joy = Button('Joystick')
        self.scroll = Button('Scroll')
        self.hub = [Button(name) for name in
                    ('Dual L Red', 'Dual L Blue', 'Dual R Red', 'Dual R Blue')]
        self.online = dict.fromkeys(('Joystick', 'Scroll', 'PbHub'), False)
        self.errors = dict.fromkeys(self.online, 0)
        self.raw_xy = None
        self.sequence = 0
        self.scroll_delta = 0
        self.scroll_total = 0
        self.scroll_activity = 0
        self.calibration = CalibrationLease()

    def diagnostics(self, now):
        enabled = {'Joystick': s.JOY_ENABLED, 'Scroll': s.SCROLL_ENABLED,
                   'PbHub': s.HUB_ENABLED and (s.DUAL_L_ENABLED or s.DUAL_R_ENABLED)}
        addresses = dict(zip(enabled, (s.JOY_ADDRESS, s.SCROLL_ADDRESS, s.HUB_ADDRESS)))
        buttons = [self.joy, self.scroll] + self.hub
        available = [enabled['Joystick'] and self.online['Joystick'],
                     enabled['Scroll'] and self.online['Scroll'],
                     *[enabled['PbHub'] and self.online['PbHub'] and flag
                       for flag in (s.DUAL_L_ENABLED, s.DUAL_L_ENABLED, s.DUAL_R_ENABLED, s.DUAL_R_ENABLED)]]
        return {'devices': {name: {'state': ('disabled' if not enabled[name] else
                        'connected' if self.online[name] else 'unavailable'),
                        'address': addresses[name], 'errors': self.errors[name]} for name in enabled},
                'buttons': [b.raw_state if valid else None for b,valid in zip(buttons,available)],
                'xy': self.raw_xy, 'sequence': self.sequence,
                'scroll_delta': self.scroll_delta, 'scroll_total': self.scroll_total,
                'scroll_activity': self.scroll_activity, 'poll_rate': s.POLL_RATE,
                'center': [s.CENTER_X,s.CENTER_Y], 'dead_zone': s.DEAD_ZONE,
                'range': [s.MIN_VALUE,s.MAX_VALUE], 'invert': [s.INVERT_X,s.INVERT_Y],
                'calibrating': self.calibration.active(now)}

    def reset_tuning(self):
        self.pointer.reset()
        self.wheel.reset()

    def connection(self, name, online):
        if not online: self.errors[name] += 1
        if self.online[name] != online:
            print(name + (': connected' if online else ': I2C error'))
        self.online[name] = online

    def start(self):
        if not s.SCROLL_ENABLED:
            return
        try:
            scroll.read_delta(self.bus)
            self.online['Scroll'] = True
        except OSError:
            self.errors['Scroll'] += 1
            print('Scroll: waiting for connection')

    def tick(self, now, dt):
        # Preserve the original device polling order.
        suppress = self.calibration.active(now)
        self.scroll_delta = 0
        if s.JOY_ENABLED:
            try:
                x, y, pressed = joystick2.read(self.bus)
            except OSError:
                self.connection('Joystick', False)
                self.raw_xy = None
                self.calibration.cancel()
                self.pointer.reset()
                self.joy.release()
            else:
                self.connection('Joystick', True)
                self.raw_xy = [x,y]
                self.sequence += 1
                if suppress: self.pointer.reset()
                else: self.output.move(*self.pointer.update(x, y, dt))
                self.joy.update(pressed, now)

        if s.SCROLL_ENABLED:
            try:
                delta = scroll.read_delta(self.bus)
                pressed = scroll.read_button(self.bus)
            except OSError:
                self.connection('Scroll', False)
                self.wheel.reset()
                self.scroll.release()
            else:
                if not self.online['Scroll']:
                    delta = 0
                self.connection('Scroll', True)
                self.scroll_delta = delta
                self.scroll_total += delta
                self.scroll_activity += abs(delta)
                self.output.wheel(self.wheel.update(delta))
                self.scroll.update(pressed, now)

        if s.HUB_ENABLED and (s.DUAL_L_ENABLED or s.DUAL_R_ENABLED):
            try:
                readings = pbhub.read(self.bus)
            except OSError:
                self.connection('PbHub', False)
                for button in self.hub:
                    button.release()
            else:
                self.connection('PbHub', True)
                for button, pressed in zip(self.hub, readings):
                    button.update(pressed, now)

        buttons = [self.joy, self.scroll] + self.hub
        switch = self.profiles.switch
        switch_online = switch is None or self.online[
            'Joystick' if switch == 0 else 'Scroll' if switch == 1 else 'PbHub']
        self.profiles.update(buttons, switch_online, now, self.online)
        self.profiles.feedback(self.bus, self.online['Scroll'], now)
        self.output.flush()


def main(stop=None):
    stop = Event() if stop is None else stop
    s.apply()
    print(f'Pi-Deck-Input v{VERSION}')
    for name, enabled in (('Joystick2', s.JOY_ENABLED),
                          ('Unit Scroll', s.SCROLL_ENABLED), ('PbHub', s.HUB_ENABLED)):
        print(f'{name}: {"enabled" if enabled else "disabled"}')
    print('Virtual mouse and keyboard enabled\nPress Ctrl+C to stop.\n')
    with SMBus(s.BUS) as bus, UInput(MOUSE_CAPABILITIES,
            name='Pi-Deck-Input Mouse') as mouse, UInput(KEYBOARD_CAPABILITIES,
            name='Pi-Deck-Input Keyboard') as keyboard:
        controller = Controller(bus, mouse, keyboard)
        live = None
        try:
            if os.environ.get("PI_DECK_LIVE") == "1":
                live = Live()
            controller.start()
            last_time = time.monotonic()
            while not stop.is_set():
                now = time.monotonic()
                dt = min(now - last_time, 0.05)
                last_time = now
                if live: live.poll(controller.profiles, controller.reset_tuning, controller, now)
                controller.tick(now, dt)
                stop.wait(1 / s.POLL_RATE)
        finally:
            if live: live.close()
            controller.output.close()
            controller.profiles.close(bus)


if __name__ == '__main__':
    stop = Event()
    signal.signal(signal.SIGTERM, lambda signum, frame: stop.set())
    try:
        main(stop)
        print('Pi-Deck-Input stopped.')
    except s.ConfigError as exc:
        print(f'Configuration error: {exc}', flush=True)
        raise SystemExit(2)
    except KeyboardInterrupt:
        print('\nPi-Deck-Input stopped.')
