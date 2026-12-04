# Customize your controls

Pi-Deck-Input reads its settings when it starts. You do not need to edit Python files.

`config.toml` contains the tested defaults. For the installed service, edit `/etc/pi-deck-input/config.local.toml` with `sudoedit /etc/pi-deck-input/config.local.toml`, then run `sudo systemctl restart pi-deck-input`. For manual development, create `config.local.toml` beside `main.py` and restart the manual driver. These two locations are separate after the initial installation. Git ignores the checkout override, and the installer preserves the installed override. Only include settings you want to change.

```toml
[joystick]
max_speed = 800

[scroll]
sensitivity = 0.5
```

This example slows the pointer and halves the number of wheel steps. Remove the custom entries from your active override file to restore defaults.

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
| pbhub.dual_l_channel / dual_r_channel | PbHub ports 0–5. Use distinct ports when both modules are enabled. |
| buttons.debounce | Seconds an input must remain stable before it is accepted. |

Missing files or settings use built-in defaults. Invalid settings stop startup with an explanation. Addresses must be distinct for enabled devices. Calibration must leave room on both sides of the dead zone. Configuration is read from the project directory regardless of your working directory.

Disable unused button modules with `dual_l_enabled = false` or `dual_r_enabled = false` in `[pbhub]`. Only enabled modules are polled. Disable the PbHub if neither is connected. Do not leave enabled button ports empty: floating inputs may generate unwanted actions.

To diagnose inputs, enable `[general]` `debug = true` in your local file. The program requires Python 3.11 or newer for built-in TOML support.


## Change button actions

Add a `[mapping]` section to your local file. These are the defaults:

```toml
[mapping]
joystick = "middle_click"
scroll = "left_click"
dual_l_red = "left_click"
dual_l_blue = "right_click"
dual_r_red = "escape"
dual_r_blue = "alt+tab"
```

These settings affect button presses only, not joystick movement or wheel rotation.

| Action | Accepted names |
|---|---|
| No action | `none` |
| Mouse | `left_click`, `right_click`, `middle_click` |
| Letters and numbers | `a`–`z`, `0`–`9` |
| Function keys | `f1`–`f12` |
| Navigation | `escape`, `enter`, `space`, `tab`, `backspace`, `delete`, `home`, `end`, `page_up`, `page_down`, `up`, `down`, `left`, `right` |
| Modifiers | `ctrl`, `alt`, `shift`, `super` |
| Audio | `volume_up`, `volume_down`, `mute` |
| Shortcuts | One or more distinct modifiers followed by a key, e.g. `ctrl+c`, `ctrl+shift+z`, `alt+tab` |

Use lowercase names. Single keys and mouse buttons stay held until released; shortcuts run once per press. Multiple buttons mapped to the same held action share its state. A shortcut whose final key is already held by another mapped button is skipped to avoid disrupting that hold. Existing held modifiers can affect shortcuts. Linux or the application determines what a key or shortcut actually does. These protections track Pi-Deck-Input's own virtual device, not other keyboards.

## Example: one Dual Button module

```toml
[pbhub]
dual_l_enabled = true
dual_r_enabled = false

[mapping]
dual_l_red = "left_click"
dual_l_blue = "right_click"
```

Restart after editing. To restore defaults, move your local file out of the project directory.

## Control profiles

See the [profiles guide](profiles.md) for alternate layouts, selecting a startup profile, physical switching and optional RGB feedback.
