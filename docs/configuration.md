# Customize your controls

Pi-Deck-Input reads its settings when it starts. You do not need to edit Python files.

`config.toml` contains the tested defaults. Create `config.local.toml` beside `main.py` for your own settings. Git ignores that local file, so updates will not overwrite it. Only include settings you want to change. Stop and restart the driver after editing.

```toml
[joystick]
max_speed = 800

[scroll]
sensitivity = 0.5
```

This example slows the pointer and halves the number of wheel steps. Delete the local override (or move it outside the repository) to restore the defaults.

| Setting | What it does |
|---|---|
| general.i2c_bus | Linux I2C bus number; normally 1. |
| general.poll_rate | Target loop frequency; actual rate depends on I2C overhead. |
| general.debug | Show button press/release messages. Connection messages remain visible. |
| joystick.enabled | Turn joystick polling off or on. |
| joystick.address | I2C address, normally 0x63. |
| joystick.center_x / center_y | Raw resting axis readings. |
| joystick.min_value / max_value | Shared raw axis endpoints. |
| joystick.invert_x / invert_y | Reverse a movement direction. |
| joystick.dead_zone | Ignore small movement near the center. |
| joystick.max_speed | Maximum generated relative movement units per second, before desktop processing. |
| joystick.response_curve | Higher values give finer low-speed control. 1 is linear. |
| scroll.enabled | Turn scroll polling off or on. |
| scroll.address | I2C address, normally 0x40. |
| scroll.invert | Reverse scrolling direction. |
| scroll.sensitivity | Wheel steps per encoder increment, on average. |
| pbhub.enabled | Enable or disable both Dual Button modules. |
| pbhub.address | I2C address, normally 0x61. |
| pbhub.dual_l_channel / dual_r_channel | PbHub ports 0–5. Use distinct ports with connected buttons. |
| buttons.debounce | Seconds an input must remain stable before it is accepted. |

Missing files or settings use built-in defaults. Invalid settings stop startup with an explanation. Addresses must be distinct for enabled devices. Calibration must leave room on both sides of the dead zone. Configuration is read from the project directory regardless of your working directory.

Button assignments are unchanged in v0.4.1. Individual Dual Button units are not separately disableable yet; disable the PbHub if neither is connected. Do not leave enabled button ports empty: floating inputs may generate unwanted actions.

To diagnose inputs, enable `[general]` `debug = true` in your local file. The program requires Python 3.11 or newer for built-in TOML support.
