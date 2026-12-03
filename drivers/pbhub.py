"""Read the four Dual Button inputs in L red/blue, R red/blue order."""
from core import settings as s

CHANNEL_BASES = (0x40, 0x50, 0x60, 0x70, 0x80, 0xA0)


def read(bus):
    registers = [CHANNEL_BASES[channel] + offset
                 for channel in (s.DUAL_L_CHANNEL, s.DUAL_R_CHANNEL)
                 for offset in (5, 4)]
    return [bus.read_byte_data(s.HUB_ADDRESS, register) == 0
            for register in registers]
