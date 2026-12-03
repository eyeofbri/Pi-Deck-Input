"""Hardware-free regression tests. Run from the repository root."""
import unittest
from unittest.mock import patch
from core.buttons import Button
from core.pointer import Pointer, Wheel
from drivers import joystick2, scroll, pbhub


class Bus:
    def __init__(self):
        self.calls = []

    def read_i2c_block_data(self, address, register, length):
        self.calls.append((address, register, length))
        return [118, 128] if address == 0x63 else [0xFE, 0xFF]

    def read_byte_data(self, address, register):
        self.calls.append((address, register))
        return int(register != 0x45 and address != 0x63)


class CoreTests(unittest.TestCase):
    def test_center(self):
        p = Pointer()
        for x in (117, 118, 119, 127):
            self.assertEqual(p.update(x, 128, .01), (0, 0))

    def test_cardinal_directions(self):
        for x, y, expected in [(254,128,(-10,0)), (0,128,(10,0)),
                               (118,254,(0,-10)), (118,0,(0,10))]:
            self.assertEqual(Pointer().update(x,y,.01), expected)

    def test_diagonal(self):
        self.assertEqual(Pointer().update(254,254,.01), (-7,-7))

    def test_fractional_movement_and_reset(self):
        p = Pointer()
        self.assertGreater(sum(p.update(90,128,.01)[0] for _ in range(100)), 0)
        p.reset()
        self.assertEqual((p.x,p.y), (0,0))

    def test_wheel(self):
        w = Wheel()
        self.assertEqual(w.update(3), -3)
        self.assertEqual(w.update(-7), 7)
        with patch('core.settings.SCROLL_SENSITIVITY', .5):
            self.assertEqual(w.update(1), 0)
            self.assertEqual(w.update(1), -1)
        w.reset()
        self.assertEqual(w.remainder, 0)

    def test_button(self):
        b = Button('Test')
        self.assertFalse(b.update(True, 1))
        self.assertFalse(b.update(True, 1.02))
        self.assertTrue(b.update(True, 1.04))
        self.assertFalse(b.update(True, 2))
        self.assertFalse(b.update(False, 3))
        self.assertTrue(b.update(False, 3.04))
        b.release()
        self.assertFalse(b.state)

    def test_protocol(self):
        bus = Bus()
        self.assertEqual(joystick2.read(bus), (118,128,True))
        self.assertEqual(scroll.read_delta(bus), -2)
        self.assertFalse(scroll.read_button(bus))
        self.assertEqual(pbhub.read(bus), [True,False,False,False])
        self.assertEqual(bus.calls, [(0x63,0x10,2),(0x63,0x20),
            (0x40,0x50,2),(0x40,0x20),(0x61,0x45),(0x61,0x44),
            (0x61,0x55),(0x61,0x54)])


if __name__ == '__main__':
    unittest.main()
