"""Pi-Deck-Input: coordinate M5Stack hardware and native Linux input."""
import time
from smbus2 import SMBus
from evdev import UInput
from drivers import joystick2, scroll, pbhub
from core import settings as s
from core.buttons import Button
from core.pointer import Pointer, Wheel
from core.input_devices import (Output, send_alt_tab,
                                MOUSE_CAPABILITIES, KEYBOARD_CAPABILITIES)

VERSION = '0.4.1'


class Controller:
    def __init__(self, bus, mouse, keyboard):
        self.bus = bus
        self.output = Output(mouse, keyboard)
        self.pointer = Pointer()
        self.wheel = Wheel()
        self.joy = Button('Joystick')
        self.scroll = Button('Scroll')
        self.hub = [Button(name) for name in
                    ('Dual L Red', 'Dual L Blue', 'Dual R Red', 'Dual R Blue')]
        self.online = dict.fromkeys(('Joystick', 'Scroll', 'PbHub'), False)

    def connection(self, name, online):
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
            print('Scroll: waiting for connection')

    def tick(self, now, dt):
        # Preserve the original device polling order.
        if s.JOY_ENABLED:
            try:
                x, y, pressed = joystick2.read(self.bus)
            except OSError:
                self.connection('Joystick', False)
                self.pointer.reset()
                self.joy.release()
            else:
                self.connection('Joystick', True)
                self.output.move(*self.pointer.update(x, y, dt))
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
                self.output.wheel(self.wheel.update(delta))
                self.scroll.update(pressed, now)

        if s.HUB_ENABLED:
            try:
                readings = pbhub.read(self.bus)
            except OSError:
                self.connection('PbHub', False)
                for button in self.hub:
                    button.release()
            else:
                self.connection('PbHub', True)
                for index, (button, pressed) in enumerate(zip(self.hub, readings)):
                    changed = button.update(pressed, now)
                    if index == 3 and changed and button.state:
                        send_alt_tab(self.output.keyboard)

        left, right, escape, _ = self.hub
        self.output.buttons(self.scroll.state or left.state, right.state,
                            self.joy.state, escape.state)
        self.output.flush()


def main():
    s.apply()
    print(f'Pi-Deck-Input v{VERSION}')
    for name, enabled in (('Joystick2', s.JOY_ENABLED),
                          ('Unit Scroll', s.SCROLL_ENABLED), ('PbHub', s.HUB_ENABLED)):
        print(f'{name}: {"enabled" if enabled else "disabled"}')
    print('Dual L: left and right click\nDual R: Escape and Alt+Tab')
    print('Virtual mouse and keyboard enabled\nPress Ctrl+C to stop.\n')
    with SMBus(s.BUS) as bus, UInput(MOUSE_CAPABILITIES,
            name='Pi-Deck-Input Mouse') as mouse, UInput(KEYBOARD_CAPABILITIES,
            name='Pi-Deck-Input Keyboard') as keyboard:
        controller = Controller(bus, mouse, keyboard)
        try:
            controller.start()
            last_time = time.monotonic()
            while True:
                now = time.monotonic()
                dt = min(now - last_time, 0.05)
                last_time = now
                controller.tick(now, dt)
                time.sleep(1 / s.POLL_RATE)
        finally:
            controller.output.close()


if __name__ == '__main__':
    try:
        main()
    except s.ConfigError as exc:
        raise SystemExit(f'Configuration error: {exc}')
    except KeyboardInterrupt:
        print('\nPi-Deck-Input stopped.')
