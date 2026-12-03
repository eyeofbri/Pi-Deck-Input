"""Read the Joystick2 axes and active-low switch."""
ADDRESS = 0x63


def read(bus):
    x, y = bus.read_i2c_block_data(ADDRESS, 0x10, 2)
    return x, y, bus.read_byte_data(ADDRESS, 0x20) == 0
