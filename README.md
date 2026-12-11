# <img src="assets/pi-deck-input.png" width="48" alt=""> Pi-Deck-Input

Turn M5Stack buttons, a joystick and a scroll wheel into a mouse and keyboard for a Raspberry Pi.

Pi-Deck-Input is a small Python program for DIY cyberdecks and portable Linux computers. It lets you navigate the desktop, browse websites, click, drag and switch between applications using compact physical controls instead of a conventional mouse.

**Project status:** Development pre-release v0.8.5. v0.8.4 passed its reported acceptance checks with a calibration visualization issue identified. v0.8.5 adds configuration portability and corrects the inversion visualization.

## What can it do?

- Export and import saved driver settings, restore automatic backups and reset selected setting groups.

- Measure joystick resting center and a suggested dead zone, test axis direction and stage calibration settings.
- View live hardware connectivity, raw inputs, scroll activity and failed poll counters in Diagnostics.

- Choose common button actions or restore individual factory defaults, then apply changes.
- Generate a reviewable diagnostic report from System or About, copy or save it, and open a GitHub issue.

- Discover newer releases automatically, with shared caching, rate-limit protection and a header update button.
- Adjust live tuning using compact sliders, numeric entry and minus/plus buttons.
- Restore saved tuning in both the driver and the Control Center.
- Save button mappings for any of the four profiles without restarting the running driver when live control is available.

- Preview and save pointer speed, dead zone, acceleration and scroll sensitivity without restarting the running driver.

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

## Switch between control layouts

Profiles let you keep different button layouts for desktop work, creative applications and media. By default, nothing changes: your existing desktop mapping remains active.

To try profile switching, add this to your personal settings:

```toml
[profiles]
switch_button = "dual_r_blue"
rgb_enabled = true
```

Restart the service. Press and release the right blue button to cycle through Desktop, Creative, Media and Custom. The Scroll LED indicates the current profile. The selected switch button replaces its normal action in every profile. See the [profiles guide](docs/profiles.md) for customization and colors.

## Graphical Control Center


After installing the driver, run `sudo bash install-gui.sh` to install the optional desktop application. Open **Accessories > Pi-Deck-Input** from the application menu. The System tab enables the optional tray menu, checks GitHub releases and provides service controls and uninstall. The four profiles are numbered 1: Desktop, 2: Creative, 3: Media and 4: Custom. After activating a three-button chord, hold two buttons and tap the third to keep cycling. Optional tray badges briefly display the active profile number. See [Control Center](docs/control-center.md).

To enable password-free daily controls, run `sudo usermod -aG pi-deck-admin YOUR_USERNAME` and log out and back in. See [Control Center](docs/control-center.md) for details.

## Manual testing

If the installed service is running, stop it before testing code from your Git checkout:

```bash
sudo systemctl stop pi-deck-input
cd ~/Pi-Deck-Input
sudo python3 main.py
```

When finished, press Ctrl+C to stop the manual driver, then run:

```bash
sudo systemctl start pi-deck-input
```

This restores the installed background service, so your controls keep working after closing the terminal. Do not run the manual driver and the service at the same time. They would compete for hardware readings and generate duplicate input.

## What's next?

| Version | Planned improvement |
| --- | --- |
| v0.7.x | GUI and desktop integration refinements |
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

## Updating from Control Center

In System, choose **Check for updates**. Compatible releases with a verified GitHub runtime ZIP can be installed after administrator authentication. **Roll back runtime** restores the previous installed code, not personal settings. Reopen the Control Center and reboot or log out/in to refresh the tray after either operation. Releases that change system integration require the manual installer. See [update manager](docs/updates.md).

Maintainers: GitHub Actions automatically builds and attaches runtime packages for explicitly approved compatible releases. See the [release workflow instructions](docs/updates.md#maintainer).
