"""Mapping regression tests using the existing simulated controller."""
import unittest
from unittest.mock import patch
from core import settings as s
from core.actions import parse
import test_controller as tc
from test_core import Bus


class MappingTests(unittest.TestCase):
    def setup_controller(self, **settings):
        patcher = patch.multiple(s, **settings)
        patcher.start()
        self.addCleanup(patcher.stop)
        f = tc.ControllerTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        return f

    def test_parser(self):
        self.assertEqual(parse('ctrl+shift+z')[0], 'shortcut')
        for bad in ('ctrl+ctrl+c', 'c+ctrl', 'alt+none', 'unknown', 1):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse(bad)

    def test_invalid_config(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'config.local.toml').write_text('[mapping]\njoystick="bad"\n')
            with self.assertRaisesRegex(s.ConfigError, 'mapping.joystick'):
                s.load(tmp)

    def test_shared_keyboard(self):
        f = self.setup_controller(MAP_JOYSTICK='space', MAP_SCROLL='space')
        f.bus.pressed = {(0x63,0x20),(0x40,0x20)}
        f.tick()
        f.bus.pressed.remove((0x63,0x20)); f.tick()
        self.assertEqual(f.keyboard.events, [(tc.e.EV_KEY,tc.e.KEY_SPACE,1)])
        f.bus.pressed.clear(); f.tick()
        self.assertEqual(f.keyboard.events[-1], (tc.e.EV_KEY,tc.e.KEY_SPACE,0))

    def test_shared_modifier(self):
        f = self.setup_controller(MAP_JOYSTICK='ctrl', MAP_SCROLL='ctrl+c')
        f.bus.pressed = {(0x63,0x20),(0x40,0x20)}; f.tick(); f.tick()
        self.assertEqual(f.keyboard.events, [(tc.e.EV_KEY,tc.e.KEY_LEFTCTRL,1),
            (tc.e.EV_KEY,tc.e.KEY_C,1),(tc.e.EV_KEY,tc.e.KEY_C,0)])
        f.bus.pressed.clear(); f.tick()
        self.assertEqual(f.keyboard.events[-1], (tc.e.EV_KEY,tc.e.KEY_LEFTCTRL,0))

    def test_held_primary(self):
        f = self.setup_controller(MAP_JOYSTICK='c', MAP_SCROLL='ctrl+c')
        f.bus.pressed = {(0x63,0x20),(0x40,0x20)}; f.tick()
        self.assertEqual(f.keyboard.events, [(tc.e.EV_KEY,tc.e.KEY_C,1)])
        f.c.output.close()
        self.assertEqual(f.keyboard.events[-1], (tc.e.EV_KEY,tc.e.KEY_C,0))

    def test_unassigned(self):
        f = self.setup_controller(MAP_JOYSTICK='none')
        f.bus.pressed = {(0x63,0x20)}; f.tick()
        self.assertEqual(f.mouse.events, [])
        self.assertEqual(f.keyboard.events, [])

    def test_disabled_channel(self):
        from drivers import pbhub
        bus = Bus()
        with patch.multiple(s, DUAL_L_ENABLED=False):
            self.assertEqual(pbhub.read(bus)[:2], [False,False])
        self.assertEqual(bus.calls, [(0x61,0x55),(0x61,0x54)])

    def test_keyboard_failure_release(self):
        f = self.setup_controller(MAP_DUAL_L_RED='space')
        f.bus.pressed = {(0x61,0x45)}; f.tick()
        f.bus.offline.add(0x61); f.tick()
        self.assertEqual(f.keyboard.events, [(tc.e.EV_KEY,tc.e.KEY_SPACE,1),
                                               (tc.e.EV_KEY,tc.e.KEY_SPACE,0)])
