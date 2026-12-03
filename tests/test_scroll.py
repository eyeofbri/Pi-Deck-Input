"""
Pi-Deck-Input v0.2.0
M5Stack Unit Scroll diagnostics
"""

import time
from smbus2 import SMBus

BUS = 1
ADDRESS = 0x40

REG_ENCODER = 0x10
REG_BUTTON = 0x20
REG_INCREMENT = 0x50


def read_int16(bus, register):
    data = bus.read_i2c_block_data(
        ADDRESS, register, 2
    )

    return int.from_bytes(
        bytes(data),
        byteorder="little",
        signed=True
    )


def main():
    print("Pi-Deck-Input | Unit Scroll Test")
    print("Rotate the wheel and press the button.")
    print("Press Ctrl+C to exit.\n")

    previous_button = None
    previous_position = None
    total = 0

    with SMBus(BUS) as bus:

        # Clear any accumulated movement
        read_int16(bus, REG_INCREMENT)

        while True:
            position = read_int16(
                bus, REG_ENCODER
            )

            increment = read_int16(
                bus, REG_INCREMENT
            )

            button = bus.read_byte_data(
                ADDRESS, REG_BUTTON
            )

            total += increment

            if (
                increment != 0
                or button != previous_button
                or position != previous_position
            ):
                print(
                    f"Position: {position:6d} | "
                    f"Delta: {increment:+5d} | "
                    f"Total: {total:6d} | "
                    f"Button raw: {button}"
                )

            previous_button = button
            previous_position = position

            time.sleep(0.05)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nScroll test finished.")
