import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from core import settings as s
import test_controller as tc


class ProfileTests(unittest.TestCase):
    def fixture(self, **settings):
        p = patch.multiple(s, **settings)
        p.start()
        self.addCleanup(p.stop)
        f = tc.ControllerTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        return f

    def test_startup_profile(self):
        f = self.fixture(ACTIVE_PROFILE='creative')
        f.bus.pressed.add((0x61, 0x55)); f.tick()
        self.assertEqual(f.keyboard.events, [(tc.e.EV_KEY, tc.e.KEY_LEFTCTRL, 1),
            (tc.e.EV_KEY, tc.e.KEY_Z, 1), (tc.e.EV_KEY, tc.e.KEY_Z, 0),
            (tc.e.EV_KEY, tc.e.KEY_LEFTCTRL, 0)])

    def test_cycle_and_wrap(self):
        f = self.fixture(PROFILE_SWITCH='joystick')
        f.tick()
        for expected in ('creative', 'media', 'custom', 'desktop'):
            f.bus.pressed.add((0x63, 0x20)); f.tick(); f.tick()
            self.assertNotEqual(f.c.profiles.active, expected)
            f.bus.pressed.clear(); f.tick()
            self.assertEqual(f.c.profiles.active, expected)
        self.assertEqual(f.mouse.events, [])

    def test_wait_for_other_buttons(self):
        f = self.fixture(PROFILE_SWITCH='joystick')
        f.tick(); f.bus.pressed = {(0x63,0x20), (0x61,0x45)}; f.tick()
        f.bus.pressed.remove((0x63,0x20)); f.tick()
        self.assertEqual(f.c.profiles.active, 'desktop')
        self.assertEqual(f.mouse.events, [(tc.e.EV_KEY,tc.e.BTN_LEFT,1)])
        f.bus.pressed.clear(); f.tick()
        self.assertEqual(f.c.profiles.active, 'creative')
        self.assertEqual(f.mouse.events[-1], (tc.e.EV_KEY,tc.e.BTN_LEFT,0))

    def test_disconnect_does_not_switch(self):
        f = self.fixture(PROFILE_SWITCH='joystick')
        f.tick(); f.bus.pressed.add((0x63,0x20)); f.tick()
        f.bus.offline.add(0x63); f.tick()
        f.bus.offline.clear(); f.tick()
        f.bus.pressed.clear(); f.tick()
        self.assertEqual(f.c.profiles.active, 'desktop')

    def test_held_at_start_does_not_switch(self):
        f = self.fixture(PROFILE_SWITCH='joystick')
        f.bus.pressed.add((0x63,0x20)); f.tick()
        f.bus.pressed.clear(); f.tick()
        self.assertEqual(f.c.profiles.active, 'desktop')

    def test_rgb_writes_and_shutdown(self):
        f = self.fixture(PROFILE_RGB=True, PROFILE_SWITCH='joystick')
        f.bus.write_i2c_block_data = Mock()
        f.tick(); f.tick()
        f.bus.write_i2c_block_data.assert_called_once_with(0x40,0x30,[0,0,24,0])
        f.bus.pressed.add((0x63,0x20)); f.tick()
        f.bus.pressed.clear(); f.tick()
        f.bus.write_i2c_block_data.assert_called_with(0x40,0x30,[0,24,0,24])
        f.c.profiles.close(f.bus)
        f.bus.write_i2c_block_data.assert_called_with(0x40,0x30,[0,0,0,0])

    def test_rgb_failure_does_not_stop_input(self):
        f = self.fixture(PROFILE_RGB=True)
        f.bus.write_i2c_block_data = Mock(side_effect=OSError('offline LED'))
        f.bus.pressed.add((0x61,0x45)); f.tick()
        self.assertEqual(f.mouse.events[-1], (tc.e.EV_KEY,tc.e.BTN_LEFT,1))
        self.assertEqual(f.bus.write_i2c_block_data.call_count, 1)

    def test_invalid_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'config.local.toml'
            for text in ('[profiles]\nactive="bad"', '[profiles]\nswitch_button="bad"',
                         '[profiles]\nswitch_button="scroll"\n[scroll]\nenabled=false',
                         '[profile_media]\njoystick="bad"'):
                p.write_text(text)
                with self.subTest(text=text), self.assertRaises(s.ConfigError):
                    s.load(tmp)
