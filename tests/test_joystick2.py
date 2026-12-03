from smbus2 import SMBus
import time

BUS = 1
ADDRESS = 0x63

REG_ADC_8BIT = 0x10
REG_BUTTON = 0x20

print("Pi-Deck-Input | Joystick2 Test")
print("Move joystick and press button.")
print("Press Ctrl+C to exit.\n")

try:
    with SMBus(BUS) as bus:
        while True:
            x, y = bus.read_i2c_block_data(
                ADDRESS, REG_ADC_8BIT, 2
            )

            button = bus.read_byte_data(
                ADDRESS, REG_BUTTON
            )

            status = "PRESSED" if button == 0 else "RELEASED"

            print(
                f"\rX: {x:3d} | Y: {y:3d} | Button: {status:8s}",
                end="",
                flush=True
            )

            time.sleep(0.05)

except KeyboardInterrupt:
    print("\nTest finished.")
