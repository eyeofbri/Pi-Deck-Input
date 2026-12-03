"""
Pi-Deck-Input v0.3.0
M5Stack peripherals as native Linux input devices.

Supported hardware:
- Joystick2 (U024-V2)
- Unit Scroll (U186)
- PbHub v1.1 (U041-B)
- Dual Button L
- Dual Button R

Features:
- Native mouse and keyboard
- Calibrated radial acceleration
- Vertical scrolling
- Left, right and middle mouse buttons
- Keyboard shortcuts
- Shared mouse button states
- Button debouncing
- Independent I2C error recovery
"""

import time
import math
from smbus2 import SMBus
from evdev import UInput, ecodes as e


VERSION = "0.3.0"
BUS = 1

# Joystick2
JOY_ADDRESS = 0x63
JOY_REG_ADC = 0x10
JOY_REG_BUTTON = 0x20

# Unit Scroll
SCROLL_ADDRESS = 0x40
SCROLL_REG_BUTTON = 0x20
SCROLL_REG_INCREMENT = 0x50

# PbHub
PBHUB_ADDRESS = 0x61

DUAL_L_RED = 0x45
DUAL_L_BLUE = 0x44
DUAL_R_RED = 0x55
DUAL_R_BLUE = 0x54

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

# Scroll configuration
SCROLL_INVERT = True
SCROLL_SENSITIVITY = 1.0

# Button configuration
BUTTON_DEBOUNCE = 0.03


class Button:
    """Track a debounced physical button."""

    def __init__(self, name):
        self.name = name
        self.state = False
        self.raw_state = False
        self.changed_at = time.monotonic()

    def update(self, pressed, now):
        if pressed != self.raw_state:
            self.raw_state = pressed
            self.changed_at = now

        if (
            self.raw_state != self.state
            and now - self.changed_at >= BUTTON_DEBOUNCE
        ):
            self.state = self.raw_state

            print(
                self.name + ":",
                "PRESSED" if self.state else "RELEASED"
            )

            return True

        return False

    def release(self):
        self.state = False
        self.raw_state = False
        self.changed_at = time.monotonic()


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


def read_joystick(bus):
    x, y = bus.read_i2c_block_data(
        JOY_ADDRESS, JOY_REG_ADC, 2
    )

    pressed = (
        bus.read_byte_data(
            JOY_ADDRESS, JOY_REG_BUTTON
        ) == 0
    )

    return x, y, pressed


def read_scroll_delta(bus):
    data = bus.read_i2c_block_data(
        SCROLL_ADDRESS,
        SCROLL_REG_INCREMENT,
        2
    )

    return int.from_bytes(
        bytes(data),
        byteorder="little",
        signed=True
    )


def read_scroll_button(bus):
    return bus.read_byte_data(
        SCROLL_ADDRESS,
        SCROLL_REG_BUTTON
    ) == 0


def read_pbhub_button(bus, register):
    return bus.read_byte_data(
        PBHUB_ADDRESS, register
    ) == 0


def send_alt_tab(keyboard):
    """Trigger Alt+Tab once per physical press."""

    keyboard.write(e.EV_KEY, e.KEY_LEFTALT, 1)
    keyboard.syn()

    try:
        keyboard.write(e.EV_KEY, e.KEY_TAB, 1)
        keyboard.syn()

        keyboard.write(e.EV_KEY, e.KEY_TAB, 0)
        keyboard.syn()

    finally:
        keyboard.write(e.EV_KEY, e.KEY_LEFTALT, 0)
        keyboard.syn()


mouse_capabilities = {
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

keyboard_capabilities = {
    e.EV_KEY: [
        e.KEY_ESC,
        e.KEY_LEFTALT,
        e.KEY_TAB
    ]
}


def main():
    print(f"Pi-Deck-Input v{VERSION}")
    print("Joystick2: enabled")
    print("Unit Scroll: enabled")
    print("PbHub: enabled")
    print("Dual L: left and right click")
    print("Dual R: Escape and Alt+Tab")
    print("Virtual mouse and keyboard enabled")
    print("Press Ctrl+C to stop.\n")

    remainder_x = 0.0
    remainder_y = 0.0
    remainder_scroll = 0.0

    joy_button = Button("Joystick")
    scroll_button = Button("Scroll")

    dual_l_red = Button("Dual L Red")
    dual_l_blue = Button("Dual L Blue")
    dual_r_red = Button("Dual R Red")
    dual_r_blue = Button("Dual R Blue")

    hub_buttons = [
        (DUAL_L_RED, dual_l_red),
        (DUAL_L_BLUE, dual_l_blue),
        (DUAL_R_RED, dual_r_red),
        (DUAL_R_BLUE, dual_r_blue)
    ]

    mouse_states = {
        e.BTN_LEFT: False,
        e.BTN_RIGHT: False,
        e.BTN_MIDDLE: False
    }

    escape_state = False

    joy_online = False
    scroll_online = False
    hub_online = False

    with SMBus(BUS) as bus, UInput(
        mouse_capabilities,
        name="Pi-Deck-Input Mouse"
    ) as mouse, UInput(
        keyboard_capabilities,
        name="Pi-Deck-Input Keyboard"
    ) as keyboard:

        # Discard old scroll movement
        try:
            read_scroll_delta(bus)
            scroll_online = True
        except OSError:
            print("Scroll: waiting for connection")

        last_time = time.monotonic()

        try:
            while True:
                now = time.monotonic()
                dt = min(now - last_time, 0.05)
                last_time = now

                mouse_pending = False

                # -------------------------
                # Joystick2
                # -------------------------

                try:
                    x, y, pressed = read_joystick(bus)

                    if not joy_online:
                        print("Joystick: connected")

                    joy_online = True

                    nx = normalize_axis(
                        x, CENTER_X, INVERT_X
                    )

                    ny = normalize_axis(
                        y, CENTER_Y, INVERT_Y
                    )

                    magnitude = math.hypot(nx, ny)

                    if magnitude > 0:
                        strength = min(magnitude, 1.0)
                        curved = strength ** RESPONSE_CURVE

                        nx = (nx / magnitude) * curved
                        ny = (ny / magnitude) * curved

                    remainder_x += nx * MAX_SPEED * dt
                    remainder_y += ny * MAX_SPEED * dt

                    move_x = int(remainder_x)
                    move_y = int(remainder_y)

                    remainder_x -= move_x
                    remainder_y -= move_y

                    if move_x or move_y:
                        mouse.write(
                            e.EV_REL, e.REL_X, move_x
                        )

                        mouse.write(
                            e.EV_REL, e.REL_Y, move_y
                        )

                        mouse_pending = True

                    joy_button.update(pressed, now)

                except OSError:
                    if joy_online:
                        print("Joystick: I2C error")

                    joy_online = False

                    remainder_x = 0.0
                    remainder_y = 0.0

                    joy_button.release()

                # -------------------------
                # Unit Scroll
                # -------------------------

                try:
                    delta = read_scroll_delta(bus)
                    pressed = read_scroll_button(bus)

                    if not scroll_online:
                        print("Scroll: connected")
                        delta = 0

                    scroll_online = True

                    if SCROLL_INVERT:
                        delta = -delta

                    remainder_scroll += (
                        delta * SCROLL_SENSITIVITY
                    )

                    wheel_steps = int(remainder_scroll)
                    remainder_scroll -= wheel_steps

                    if wheel_steps:
                        mouse.write(
                            e.EV_REL,
                            e.REL_WHEEL,
                            wheel_steps
                        )

                        mouse_pending = True

                    scroll_button.update(pressed, now)

                except OSError:
                    if scroll_online:
                        print("Scroll: I2C error")

                    scroll_online = False
                    remainder_scroll = 0.0
                    scroll_button.release()

                # -------------------------
                # PbHub and Dual Buttons
                # -------------------------

                hub_readings = None

                try:
                    hub_readings = [
                        read_pbhub_button(bus, register)
                        for register, button in hub_buttons
                    ]

                    if not hub_online:
                        print("PbHub: connected")

                    hub_online = True

                except OSError:
                    if hub_online:
                        print("PbHub: I2C error")

                    hub_online = False

                    for register, button in hub_buttons:
                        button.release()

                if hub_readings is not None:
                    for index, entry in enumerate(hub_buttons):
                        register, button = entry

                        changed = button.update(
                            hub_readings[index], now
                        )

                        if (
                            button is dual_r_blue
                            and changed
                            and button.state
                        ):
                            send_alt_tab(keyboard)

                # -------------------------
                # Shared mouse button states
                # -------------------------

                desired_mouse_states = {
                    e.BTN_LEFT: (
                        scroll_button.state
                        or dual_l_red.state
                    ),
                    e.BTN_RIGHT: dual_l_blue.state,
                    e.BTN_MIDDLE: joy_button.state
                }

                for code, pressed in desired_mouse_states.items():

                    if pressed != mouse_states[code]:
                        mouse.write(
                            e.EV_KEY,
                            code,
                            int(pressed)
                        )

                        mouse_states[code] = pressed
                        mouse_pending = True

                # -------------------------
                # Keyboard state
                # -------------------------

                if dual_r_red.state != escape_state:
                    escape_state = dual_r_red.state

                    keyboard.write(
                        e.EV_KEY,
                        e.KEY_ESC,
                        int(escape_state)
                    )

                    keyboard.syn()

                if mouse_pending:
                    mouse.syn()

                time.sleep(1 / POLL_RATE)

        finally:
            # Release all inputs before shutdown

            for code in mouse_states:
                mouse.write(e.EV_KEY, code, 0)

            mouse.syn()

            keyboard.write(e.EV_KEY, e.KEY_ESC, 0)
            keyboard.write(e.EV_KEY, e.KEY_TAB, 0)
            keyboard.write(e.EV_KEY, e.KEY_LEFTALT, 0)
            keyboard.syn()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nPi-Deck-Input stopped.")
