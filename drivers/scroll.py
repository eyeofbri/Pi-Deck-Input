"""Read the signed, little-endian incremental encoder and switch."""
ADDRESS = 0x40


def read_delta(bus):
    data = bus.read_i2c_block_data(ADDRESS, 0x50, 2)
    return int.from_bytes(bytes(data), 'little', signed=True)


def read_button(bus):
    return bus.read_byte_data(ADDRESS, 0x20) == 0
