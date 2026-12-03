"""
Pi-Deck-Input v0.3.0
M5Stack PbHub v1.1 diagnostics
"""

import time
from smbus2 import SMBus

BUS = 1
ADDRESS = 0x61

CHANNEL_BASES = [
    0x40,
    0x50,
    0x60,
    0x70,
    0x80,
    0xA0
]

REG_IO0_READ = 0x04
REG_IO1_READ = 0x05


def read_channel(bus, channel):
    base = CHANNEL_BASES[channel]

    io0 = bus.read_byte_data(
        ADDRESS, base + REG_IO0_READ
    )

    io1 = bus.read_byte_data(
        ADDRESS, base + REG_IO1_READ
    )

    return io0, io1


def main():
    print("Pi-Deck-Input | PbHub Test")
    print("Monitoring all six channels.")
    print("Press Ctrl+C to exit.\n")

    previous = {}

    with SMBus(BUS) as bus:
        while True:
            for channel in range(6):
                try:
                    current = read_channel(
                        bus, channel
                    )

                    if current != previous.get(channel):
                        io0, io1 = current

                        print(
                            f"CH{channel} | "
                            f"IO0: {io0} | "
                            f"IO1: {io1}",
                            flush=True
                        )

                        previous[channel] = current

                except OSError as error:
                    print(
                        f"CH{channel} error: {error}"
                    )

            time.sleep(0.03)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nPbHub test finished.")
