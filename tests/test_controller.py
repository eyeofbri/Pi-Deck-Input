"""Run the controller against simulated bus and Linux input devices."""
import unittest
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import patch

# Supply stand-ins only for this test module, not for production.
names = 'EV_REL EV_KEY REL_X REL_Y REL_WHEEL BTN_LEFT BTN_RIGHT BTN_MIDDLE KEY_ESC KEY_LEFTALT KEY_TAB'.split()
from core.actions import KEYS
names = list(dict.fromkeys(names + list(KEYS.values())))
e = SimpleNamespace(**{name: i for i, name in enumerate(names)})


class Device:
    def __init__(self):
        self.events = []
    def write(self, *event):
        self.events.append(event)
    def syn(self):
        pass


class Bus:
    def __init__(self):
        self.pressed = set()
        self.offline = set()
        self.delta = 0
    def read_i2c_block_data(self, address, register, length):
        if address in self.offline:
            raise OSError('offline')
        if address == 0x63:
            return [118, 128]
        data = self.delta.to_bytes(2, 'little', signed=True)
        self.delta = 0
        return list(data)
    def read_byte_data(self, address, register):
        if address in self.offline:
            raise OSError('offline')
        return int((address, register) not in self.pressed)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.saved = {name: sys.modules.pop(name, None) for name in ('main', 'core.input_devices')}
        self.addCleanup(self.restore)
        with patch.dict(sys.modules, {'evdev': SimpleNamespace(ecodes=e, UInput=None),
                                     'smbus2': SimpleNamespace(SMBus=None)}):
            self.module = importlib.import_module('main')
        self.bus, self.mouse, self.keyboard = Bus(), Device(), Device()
        self.c = self.module.Controller(self.bus, self.mouse, self.keyboard)
        self.c.start()
        self.now = 1
    def restore(self):
        for name, old in self.saved.items():
            sys.modules.pop(name, None)
            if old is not None:
                sys.modules[name] = old
    def tick(self):
        for _ in range(5):
            self.c.tick(self.now, .01)
            self.now += .01
    def test_shared_left(self):
        self.bus.pressed = {(0x40,0x20),(0x61,0x45)}
        self.tick()
        self.bus.pressed.remove((0x40,0x20))
        self.tick()
        self.assertEqual(self.mouse.events, [(e.EV_KEY,e.BTN_LEFT,1)])
        self.bus.pressed.clear()
        self.tick()
        self.assertEqual(self.mouse.events[-1], (e.EV_KEY,e.BTN_LEFT,0))
    def test_shortcut_once(self):
        self.bus.pressed.add((0x61,0x54))
        self.tick(); self.tick()
        self.assertEqual(self.keyboard.events, [(e.EV_KEY,e.KEY_LEFTALT,1),
            (e.EV_KEY,e.KEY_TAB,1),(e.EV_KEY,e.KEY_TAB,0),(e.EV_KEY,e.KEY_LEFTALT,0)])
    def test_failure_and_recovery(self):
        self.bus.pressed = {(0x61,0x44),(0x61,0x55)}
        self.tick()
        self.bus.offline.add(0x61)
        self.tick()
        self.assertEqual(self.mouse.events[-1], (e.EV_KEY,e.BTN_RIGHT,0))
        self.assertEqual(self.keyboard.events[-1], (e.EV_KEY,e.KEY_ESC,0))
        self.bus.delta = 2
        self.tick()
        self.assertEqual(self.mouse.events[-1], (e.EV_REL,e.REL_WHEEL,-2))
        self.bus.offline.clear()
        self.tick()
        self.assertEqual(self.mouse.events[-1], (e.EV_KEY,e.BTN_RIGHT,1))
    def test_middle_and_cleanup(self):
        self.bus.pressed.add((0x63,0x20))
        self.tick()
        self.assertEqual(self.mouse.events[-1], (e.EV_KEY,e.BTN_MIDDLE,1))
        self.c.output.close()
        self.assertEqual(self.mouse.events[-1], (e.EV_KEY,e.BTN_MIDDLE,0))
        self.assertEqual(self.keyboard.events, [])
