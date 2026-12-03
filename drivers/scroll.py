"""Read the signed, little-endian incremental encoder and switch."""
from core import settings as s


def read_delta(bus):
    data = bus.read_i2c_block_data(s.SCROLL_ADDRESS, 0x50, 2)
    return int.from_bytes(bytes(data), 'little', signed=True)


def read_button(bus):
    return bus.read_byte_data(s.SCROLL_ADDRESS, 0x20) == 0
