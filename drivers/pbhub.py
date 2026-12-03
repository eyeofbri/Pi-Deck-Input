"""Read the four validated Dual Button inputs in L red/blue, R red/blue order."""
ADDRESS = 0x61
REGISTERS = (0x45, 0x44, 0x55, 0x54)


def read(bus):
    return [bus.read_byte_data(ADDRESS, register) == 0
            for register in REGISTERS]
