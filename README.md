# <img src="assets/pi-deck-input.png" width="48" alt=""> Pi-Deck-Input

Customizable hardware input for Raspberry Pi cyberdecks.

Turn compatible M5Stack joysticks, scroll wheels and buttons into a Linux mouse and keyboard. Designed for compact desktops and portable builds; works alongside ordinary input devices.

**Status:** v0.9.0 development pre-release. Tested target: Raspberry Pi 4, Raspberry Pi OS 64-bit (Trixie), labwc. Other systems are not yet certified.

## Features

- Graphical Control Center with live pointer tuning and button mapping.
- Four customizable profiles, repeatable switching chords and RGB feedback.
- Interactive joystick calibration and live hardware diagnostics.
- Optional tray icon, numbered profile badges and automatic update discovery.
- Verified runtime updates and rollback; configuration export, import and selective reset.
- Reviewable diagnostic reports without background telemetry.

## Hardware

Raspberry Pi 4, M5Stack Joystick2 (U024-V2), Unit Scroll (U186), PbHub v1.1 (U041-B), two Dual Button units, passive Grove 1-to-3 hub and appropriate cables. See [wiring](docs/wiring.md) before connecting. Power off and unplug first; GPIO is not 5 V tolerant. Check exact module revisions and cable pin assignments.

## Quick start

Enable I2C using `sudo raspi-config`, then follow the [installation guide](docs/installation.md). From a normal desktop user's terminal:

```bash
sudo apt update
sudo apt install -y git
cd ~
git clone https://github.com/eyeofbri/Pi-Deck-Input.git
cd Pi-Deck-Input
git checkout v0.9.0
sudo bash install.sh
sudo bash install-gui.sh
sudo usermod -aG pi-deck-admin "$USER"
```

Review the release and scripts before running them as root. The installer starts the background driver; the optional GUI installer adds Control Center. The final command authorizes your trusted desktop account for daily driver controls. Log out/in or reboot, then open Accessories → Pi-Deck-Input. If already installed, use the existing update workflow instead of cloning again.

## Documentation

- [User Wiki](https://github.com/eyeofbri/Pi-Deck-Input/wiki) — beginner-friendly guides (publish separately).
- [Installation](docs/installation.md) · [Wiring](docs/wiring.md) · [Control Center](docs/control-center.md)
- [Configuration](docs/configuration.md) · [Profiles](docs/profiles.md) · [Updates and rollback](docs/updates.md) · [Service](docs/service.md)
- [Architecture](docs/architecture.md) · [Release readiness](docs/release-readiness.md) · [Changelog](CHANGELOG.md)

## Support

[Releases](https://github.com/eyeofbri/Pi-Deck-Input/releases) · [Report an issue](https://github.com/eyeofbri/Pi-Deck-Input/issues/new) · [Buy me a coffee](https://buymeacoffee.com/eyeofbri)

Developed by [eyeofbri](https://github.com/eyeofbri). See [LICENSE](LICENSE) for license terms.
