# Pi-Deck-Input

Turn M5Stack buttons, a joystick and a scroll wheel into a mouse and keyboard for a Raspberry Pi.

Pi-Deck-Input is a small Python program for DIY cyberdecks and portable Linux computers. It lets you navigate the desktop, browse websites, click, drag and switch between applications using compact physical controls instead of a conventional mouse.

**Project status:** Early development. Version 0.4.2 passed hardware testing on Raspberry Pi 4 with Raspberry Pi OS (64-bit, Debian 13 Trixie, Wayland/Labwc). Version 0.5.0 adds automatic startup and is awaiting boot and installation testing.

## What can it do?

- Move the mouse pointer using a joystick, with slow, precise movement near the center and faster movement near the edge.
- Scroll pages using a physical rotary wheel.
- Left-click, right-click, middle-click and drag items.
- Press Escape or switch between open windows using physical buttons.
- Work alongside an existing mouse, keyboard and touchscreen.

Linux sees the controls as a virtual mouse and keyboard. No application-specific M5Stack integration is needed.

## What you need

| Hardware | Purpose |
| --- | --- |
| Raspberry Pi 4 | Runs the software |
| M5Stack Joystick2 (U024-V2) | Pointer movement and middle-click |
| M5Stack Unit Scroll (U186) | Scrolling and clicking |
| M5Stack PbHub v1.1 (U041-B) | Connects the two Dual Button units |
| Two M5Stack Dual Button units | Mouse clicks and keyboard shortcuts |
| M5Stack Grove 1-to-3 Hub | Connects the three I2C devices |
| Grove-to-female-Dupont cable and Grove cables | Connects the hardware to the Pi |

The input system uses four GPIO connections and does not occupy a USB port. A display, power supply and initial means of accessing the Pi (such as SSH) are also needed.

## How to get started

1. [Connect the hardware](docs/wiring.md). Turn off and unplug the Pi before wiring anything.
2. [Install the software](docs/installation.md). This guide explains each command.
3. Install Pi-Deck-Input from the project folder:

   ```bash
   cd ~/Pi-Deck-Input
   sudo bash install.sh
   ```

4. Try the controls. The installer starts the driver and enables it at boot. No terminal needs to remain open.

To check or stop the driver, use `systemctl status pi-deck-input` or `sudo systemctl stop pi-deck-input`. See the [service guide](docs/service.md) for updates, settings and removal.

## Default controls

| Control | Action |
| --- | --- |
| Joystick movement | Move the mouse |
| Joystick press | Middle-click |
| Scroll wheel up / down | Scroll up / down |
| Scroll wheel press | Left-click |
| Left Dual Button — red | Left-click |
| Left Dual Button — blue | Right-click |
| Right Dual Button — red | Escape |
| Right Dual Button — blue | Alt+Tab (switch windows) |

Hold either left-click button while moving the joystick to drag an item. Both left-click buttons can be held together without releasing the mouse button prematurely.

## Make the controls your own

For the installed service, edit `/etc/pi-deck-input/config.local.toml` using `sudoedit /etc/pi-deck-input/config.local.toml`. For manual development from a checkout, use `config.local.toml` next to `main.py`. Include only the settings you want to change. For example:

```toml
[joystick]
max_speed = 800

[mapping]
dual_r_red = "ctrl+z"
dual_r_blue = "ctrl+s"
```

This slows the pointer and changes the right buttons to Undo and Save. Restart the service with `sudo systemctl restart pi-deck-input` to apply your settings. The installer preserves your personal settings during updates.

You can also disable hardware you do not own. See the [configuration guide](docs/configuration.md) for supported actions and settings.

## What's next?

| Version | Planned improvement |
| --- | --- |
| v0.6.0 | Control profiles and RGB feedback |
| v0.7.0 | Graphical configuration interface |
| v1.0.0 | Stable, documented release |

Gamepad support is a future possibility, not a feature of the current version.

## More information

- [Hardware and wiring](docs/wiring.md)
- [Installation and troubleshooting](docs/installation.md)
- [Automatic startup and service management](docs/service.md)
- [Customize your controls](docs/configuration.md)
- [Version history](CHANGELOG.md)

Built by [Eye of Bri](https://github.com/eyeofbri) as part of a Raspberry Pi cyberdeck project.

Released under the [MIT License](LICENSE).
