# Control profiles

Pi-Deck-Input can use four different button layouts. Joystick movement, wheel rotation and hardware settings stay the same in every layout. The original Desktop layout is the default.

| Button | Desktop | Creative | Media |
| --- | --- | --- | --- |
| Joystick press | Middle-click | Middle-click | Middle-click |
| Scroll press | Left-click | Left-click | Space |
| Dual L red | Left-click | Left-click | Left-click |
| Dual L blue | Right-click | Right-click | Right-click |
| Dual R red | Escape | Undo (Ctrl+Z) | Volume down |
| Dual R blue | Alt+Tab | Save (Ctrl+S) | Volume up |

## Select the startup layout

Edit your personal settings (`/etc/pi-deck-input/config.local.toml` for the installed service or `config.local.toml` in your Git checkout for manual testing). Add or edit the existing section:

```toml
[profiles]
active = "creative"
switch_button = "none"
rgb_enabled = false
```

Restart the driver. Valid profile names are `desktop`, `creative`, `media` and `custom`. The Desktop profile uses your existing `[mapping]` settings. The other three profiles have separate mappings.

## Switch using a physical button

```toml
[profiles]
active = "desktop"
switch_button = "dual_r_blue"
rgb_enabled = true
```

Press and release the selected button to cycle 1: Desktop → 2: Creative → 3: Media → 4: Custom → 1: Desktop. The switch button is reserved in every profile; it does not also trigger its normal mapped action. The driver waits until all physical buttons are released before changing mappings. A held switch at startup or a disconnect of the switch device does not count as a completed press. Switching is temporary: restarting restores the configured startup profile.

Any enabled button name from `[mapping]` can be used as the switch. Use `none` to keep all normal actions. The four layouts are fixed names and cycle order in this version; custom mappings are supported, but arbitrary new named layouts are not.

## RGB feedback

With `rgb_enabled = true`, the Unit Scroll LED indicates the selected layout: green for Desktop, purple for Creative, blue for Media and gold for Custom. Colors are intentionally dim. The LED is turned off on orderly shutdown when communication is available. LED writes happen only on color changes or reconnects, and failed writes are retried with a delay without disabling input. RGB is off by default (no LED writes), and no joystick or PbHub LEDs are controlled in this release. The Scroll must be enabled for feedback.

The LED protocol uses the U186 register 0x30 and four bytes: LED index, red, green, blue. Reference: [M5Stack Unit Scroll Arduino implementation](https://community.m5stack.com/topic/7027/m5-unit-scroll-arduino-example). Physical LED behavior was validated on Raspberry Pi 4.

## Customize layouts

For example, change the Creative red and blue right buttons:

```toml
[profile_creative]
dual_r_red = "ctrl+c"
dual_r_blue = "ctrl+v"
```

Use `[profile_media]` to change Media. Use `[mapping]` to change Desktop. See [configuration](configuration.md) for action names. A reserved switch button takes precedence over the mapping. The example above assumes neither button is reserved for switching.

For an installed driver, apply changes using `sudo systemctl restart pi-deck-input`. For manual testing, stop and rerun the program. Do not run the service and manual driver together.

## Custom profile (v0.7.0)

Select `active = "custom"` under `[profiles]`. Customize all six buttons under `[profile_custom]`. The Custom profile is included after Media in physical cycling, and uses a dim gold RGB indicator.

## Repeatable chords and tray feedback (v0.7.4)

See [Control Center](control-center.md) for the three-button chord, repeat cycling and temporary numbered tray badges.
