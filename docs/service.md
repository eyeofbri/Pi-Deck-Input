# Automatic startup and service management

Pi-Deck-Input can run automatically whenever the Pi boots. The service does not need a terminal, an SSH session or a desktop login to start.

## Install

Connect the hardware safely and enable I2C first (see [installation](installation.md)). Stop any manual driver with Ctrl+C. From a trusted checkout:

```bash
cd ~/Pi-Deck-Input
sudo bash install.sh
systemctl status pi-deck-input --no-pager
```

The installer copies the runtime files into `/opt/pi-deck-input`, creates a systemd service, loads uinput now and at boot, and grants the service access to I2C and uinput. It runs with a dynamically allocated non-root user and a dedicated uinput group. The group can generate keyboard and mouse events; do not add untrusted accounts to it. The service has access to I2C devices through the existing `i2c` group.

`active (running)` means the process is running; physically test the controls too. Use `systemctl is-enabled pi-deck-input` to confirm boot startup is enabled.

## Manage the driver

| Command | What it does |
| --- | --- |
| `sudo systemctl start pi-deck-input` | Start now |
| `sudo systemctl stop pi-deck-input` | Stop now (still enabled for next boot) |
| `sudo systemctl restart pi-deck-input` | Apply saved settings |
| `systemctl status pi-deck-input --no-pager` | Check status |
| `sudo journalctl -u pi-deck-input -n 50 --no-pager` | Read recent messages |
| `sudo journalctl -u pi-deck-input -f` | Watch live messages; Ctrl+C exits the viewer only |
| `sudo systemctl disable --now pi-deck-input` | Stop and disable automatic startup |
| `sudo systemctl enable --now pi-deck-input` | Start and enable automatic startup |

## Personal settings

```bash
sudoedit /etc/pi-deck-input/config.local.toml
sudo systemctl restart pi-deck-input
```

See [configuration](configuration.md) for setting names. The first installation imports the checkout's `config.local.toml` if present. Later installs preserve the installed override. The checkout's local override and the installed override are separate files after installation. No passwords should be stored in either. Invalid settings stop startup and are reported in the journal; correct them and restart. Unexpected process failures restart after five seconds.

## Update from GitHub

```bash
cd ~/Pi-Deck-Input
git pull --ff-only
sudo bash install.sh
```

Pulling alone does not update the installed copy. Rerun the installer after reviewing the new code. The installer starts and enables the service again. It validates the new configuration before replacing runtime files, but is not a transactional updater; if installation fails, read the error before retrying.

## Manual testing

```bash
sudo systemctl stop pi-deck-input
cd ~/Pi-Deck-Input
sudo python3 main.py
```

The manual driver uses the checkout's configuration. To test the exact installed configuration manually instead, run `sudo python3 /opt/pi-deck-input/main.py` while the service is stopped. Stop the manual driver with Ctrl+C, then restore the installed service:

```bash
sudo systemctl start pi-deck-input
```

This restores the background controls. Do not run both copies together: they compete for encoder readings and generate duplicate input.

## Remove

```bash
cd ~/Pi-Deck-Input
sudo bash uninstall.sh
```

This stops and disables the service, removes its installed runtime files and its own systemd, udev and module-loading files. It retains the Git checkout, personal settings, installed packages, I2C configuration and dedicated group. It does not unload uinput, which another program may use. To reinstall, run the installer again.

## Troubleshooting

- Permission denied: check `ls -l /dev/uinput /dev/i2c-1` and the journal. The installed uinput node should have group `pi-deck-uinput` and mode 0660; I2C normally uses group `i2c`.
- Configuration error: correct the installed TOML file and restart the service.
- Running but no input: stop the service before scanning I2C or running hardware diagnostics. Check wiring with power disconnected.
- Reboot test fails: inspect `sudo journalctl -b -u pi-deck-input --no-pager`.

The current installer is intended for Raspberry Pi OS with systemd, APT and Python 3.11+. Installation and boot testing passed for v0.5.0 on Raspberry Pi OS Trixie.
