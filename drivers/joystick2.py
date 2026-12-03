"""Read the Joystick2 axes and active-low switch."""
from core import settings as s


def read(bus):
    x, y = bus.read_i2c_block_data(s.JOY_ADDRESS, 0x10, 2)
    return x, y, bus.read_byte_data(s.JOY_ADDRESS, 0x20) == 0
