"""
Pi-Deck-Input v0.1.2
M5Stack Joystick2 - Linux Virtual Mouse

- Native Linux mouse movement
- Calibrated joystick axes
- Radial acceleration
- Middle mouse button support
- Button debouncing
- I2C error recovery
"""

import time
import math
from smbus2 import SMBus
from evdev import UInput, ecodes as e

# Hardware configuration
BUS = 1
ADDRESS = 0x63
REG_ADC_8BIT = 0x10
REG_BUTTON = 0x20

# Joystick calibration
CENTER_X = 118
CENTER_Y = 128
MIN_VALUE = 0
MAX_VALUE = 254

INVERT_X = True
INVERT_Y = True

# Mouse configuration
DEAD_ZONE = 12
MAX_SPEED = 1000
RESPONSE_CURVE = 2.0
POLL_RATE = 100

# Button configuration
BUTTON_CODE = e.BTN_MIDDLE
BUTTON_DEBOUNCE = 0.03


def normalize_axis(value, center, invert=False):
    delta = value - center

    if abs(delta) <= DEAD_ZONE:
        return 0.0

    if delta > 0:
        span = MAX_VALUE - center
    else:
        span = center - MIN_VALUE

    magnitude = (
        (abs(delta) - DEAD_ZONE)
        / (span - DEAD_ZONE)
    )

    magnitude = min(1.0, max(0.0, magnitude))
    result = math.copysign(magnitude, delta)

    return -result if invert else result


capabilities = {
    e.EV_REL: [
        e.REL_X,
        e.REL_Y,
        e.REL_WHEEL
    ],
    e.EV_KEY: [
        e.BTN_LEFT,
        e.BTN_RIGHT,
        e.BTN_MIDDLE
    ]
}


def main():
    print("Pi-Deck-Input v0.1.2")
    print("Joystick mouse driver started.")
    print("Radial acceleration enabled.")
    print("Middle mouse button enabled.")
    print("Press Ctrl+C to stop.\n")

    remainder_x = 0.0
    remainder_y = 0.0

    button_state = False
    raw_button_state = False
    button_changed_at = time.monotonic()

    with SMBus(BUS) as bus, UInput(
        capabilities,
        name="Pi-Deck-Input Mouse"
    ) as mouse:

        last_time = time.monotonic()

        try:
            while True:
                now = time.monotonic()
                dt = min(now - last_time, 0.05)
                last_time = now

                # Read joystick coordinates and button
                try:
                    x, y = bus.read_i2c_block_data(
                        ADDRESS, REG_ADC_8BIT, 2
                    )

                    pressed = (
                        bus.read_byte_data(
                            ADDRESS, REG_BUTTON
                        ) == 0
                    )

                except OSError:
                    remainder_x = 0.0
                    remainder_y = 0.0

                    if button_state:
                        mouse.write(
                            e.EV_KEY, BUTTON_CODE, 0
                        )
                        mouse.syn()

                    button_state = False
                    raw_button_state = False
                    button_changed_at = time.monotonic()

                    time.sleep(0.1)
                    continue

                # Normalize joystick axes
                nx = normalize_axis(
                    x, CENTER_X, INVERT_X
                )

                ny = normalize_axis(
                    y, CENTER_Y, INVERT_Y
                )

                # Apply radial acceleration
                magnitude = math.hypot(nx, ny)

                if magnitude > 0:
                    strength = min(magnitude, 1.0)
                    curved = strength ** RESPONSE_CURVE

                    nx = (nx / magnitude) * curved
                    ny = (ny / magnitude) * curved

                # Preserve subpixel movement
                remainder_x += nx * MAX_SPEED * dt
                remainder_y += ny * MAX_SPEED * dt

                move_x = int(remainder_x)
                move_y = int(remainder_y)

                remainder_x -= move_x
                remainder_y -= move_y

                event_pending = False

                # Send mouse movement
                if move_x or move_y:
                    mouse.write(
                        e.EV_REL, e.REL_X, move_x
                    )
                    mouse.write(
                        e.EV_REL, e.REL_Y, move_y
                    )
                    event_pending = True

                # Track raw button changes
                if pressed != raw_button_state:
                    raw_button_state = pressed
                    button_changed_at = now

                # Apply button debouncing
                if (
                    raw_button_state != button_state
                    and now - button_changed_at
                    >= BUTTON_DEBOUNCE
                ):
                    button_state = raw_button_state

                    mouse.write(
                        e.EV_KEY,
                        BUTTON_CODE,
                        int(button_state)
                    )

                    event_pending = True

                    print(
                        "Middle button:",
                        "PRESSED" if button_state
                        else "RELEASED"
                    )

                # Send pending events together
                if event_pending:
                    mouse.syn()

                time.sleep(1 / POLL_RATE)

        finally:
            # Release button before removing device
            if button_state:
                mouse.write(
                    e.EV_KEY, BUTTON_CODE, 0
                )
                mouse.syn()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nPi-Deck-Input stopped.")
