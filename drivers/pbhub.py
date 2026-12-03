"""Read the four Dual Button inputs in L red/blue, R red/blue order."""
from core import settings as s

CHANNEL_BASES = (0x40, 0x50, 0x60, 0x70, 0x80, 0xA0)


def read(bus):
    readings = []
    for enabled, channel in ((s.DUAL_L_ENABLED, s.DUAL_L_CHANNEL),
                             (s.DUAL_R_ENABLED, s.DUAL_R_CHANNEL)):
        for offset in (5, 4):
            readings.append(bus.read_byte_data(s.HUB_ADDRESS,
                CHANNEL_BASES[channel] + offset) == 0 if enabled else False)
    return readings
