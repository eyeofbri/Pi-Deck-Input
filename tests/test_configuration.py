import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from core import settings as s
from core.pointer import Pointer, Wheel
from drivers import pbhub, joystick2, scroll
from test_core import Bus
import test_controller


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def write(self, text, local=False):
        (self.root / ('config.local.toml' if local else 'config.toml')).write_text(text)

    def test_defaults(self):
        self.assertEqual(s.load(self.root), s.DEFAULTS)
        self.assertEqual(s.load(s.ROOT), s.DEFAULTS)

    def test_overrides(self):
        self.write('[joystick]\nmax_speed=800\ndead_zone=15\n')
        self.write('[joystick]\nmax_speed=400\n[scroll]\nsensitivity=0.5\n', True)
        values = s.load(self.root)
        self.assertEqual((values['MAX_SPEED'], values['DEAD_ZONE']), (400,15))
        with patch.multiple(s, **values):
            self.assertEqual(Pointer().update(0,128,.01), (4,0))
            w = Wheel()
            self.assertEqual((w.update(1),w.update(1)), (0,-1))

    def test_invalid_values(self):
        for text in ('[general]\npoll_rate=0', '[joystick]\nenabled=1',
                     '[joystick]\ncenter_x=1', '[scroll]\nsensitivity=nan',
                     '[pbhub]\ndual_l_channel=1', '[scroll]\naddress=0x63',
                     '[general]\ntypo=true', '[bad]\nx=1', '[general'):
            with self.subTest(text=text):
                self.write(text)
                with self.assertRaises(s.ConfigError):
                    s.load(self.root)

    def test_custom_registers(self):
        bus = Bus()
        with patch.multiple(s, HUB_ADDRESS=0x62, DUAL_L_CHANNEL=5, DUAL_R_CHANNEL=3,
                            JOY_ADDRESS=0x64, SCROLL_ADDRESS=0x41):
            pbhub.read(bus)
            joystick2.read(bus)
            scroll.read_delta(bus)
            scroll.read_button(bus)
        self.assertEqual(bus.calls, [(0x62,0xA5),(0x62,0xA4),(0x62,0x75),(0x62,0x74),
                                    (0x64,0x10,2),(0x64,0x20),(0x41,0x50,2),(0x41,0x20)])

    def test_disabled_devices(self):
        fixture = test_controller.ControllerTests()
        fixture.setUp()
        try:
            bus = Bus()
            fixture.c.bus = bus
            with patch.multiple(s, JOY_ENABLED=False, SCROLL_ENABLED=False, HUB_ENABLED=False):
                fixture.c.start()
                fixture.c.tick(1,.01)
            self.assertEqual(bus.calls, [])
            self.assertEqual(fixture.mouse.events, [])
            self.assertEqual(fixture.keyboard.events, [])
        finally:
            fixture.doCleanups()

# Avoid rediscovering imported regression test class.
