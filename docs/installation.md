# Installation and troubleshooting

These instructions target the tested Raspberry Pi OS 64-bit (Debian 13 Trixie) setup. Run commands on the Pi, either in a local terminal or through SSH (for example, Termius).

## 1. Enable I2C

```bash
sudo raspi-config
```

Choose **Interface Options > I2C > Enable**. This allows the Pi to communicate with the M5Stack modules.

## 2. Install dependencies

```bash
sudo apt update
sudo apt install -y git i2c-tools python3-smbus2 python3-evdev evtest
```

Git downloads the project, i2c-tools detects hardware, smbus2 communicates with the modules, evdev creates Linux input events, and evtest helps diagnose input events.

## 3. Prepare virtual input support

```bash
sudo modprobe uinput
```

This loads the kernel module used to create a virtual mouse and keyboard.

```bash
ls -l /dev/i2c-1 /dev/uinput
```

Both device paths should exist. If I2C is missing after enabling it, reboot the Pi and check again. If uinput is missing after reboot, repeat the modprobe command.

## 4. Download Pi-Deck-Input

```bash
cd ~
git clone https://github.com/eyeofbri/Pi-Deck-Input.git
cd Pi-Deck-Input
```

This downloads the public project into your home directory. If you already cloned the repository, skip the clone and enter the existing directory instead. No GitHub account or SSH key is needed to clone the public repository over HTTPS.

## 5. Connect and check the hardware

Follow the [wiring guide](wiring.md), then boot the Pi and run:

```bash
sudo i2cdetect -y 1
```

Look for addresses `40` (Scroll), `61` (PbHub) and `63` (Joystick2).

## 6. Start the driver

```bash
cd ~/Pi-Deck-Input
sudo python3 main.py
```

The program should report the enabled modules and create a virtual mouse and keyboard. Test the controls on the Pi desktop. Root permissions are used for the current development version to access the hardware and virtual input device. Do not use sudo for Git commands.

Press `Ctrl+C` to stop. Run only one copy of the driver at a time. Automatic startup and a restricted service account are not implemented yet.

## Updating

Stop the driver first, then run:

```bash
cd ~/Pi-Deck-Input
git pull --ff-only
sudo python3 main.py
```

The pull downloads changes without creating a merge commit. If Git refuses because of local changes, preserve those changes before proceeding.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| Empty I2C scan | Check cable positions, power, ground and SDA/SCL with power disconnected. |
| One missing module | Test it individually and check its cable. |
| No mouse or keyboard | Check `/dev/uinput`, dependencies and driver output. |
| Pointer drifts | The current calibration was measured on the development joystick; another unit may require adjustments to constants in `main.py`. |
| Cursor disappears on touch | This can be normal compositor behavior; move the joystick to show it again. |
| No automatic startup | Expected in this version; start the driver manually. |

### Hardware diagnostics

Stop the main driver before running any of these scripts. Run one at a time:

```bash
sudo python3 tests/test_joystick2.py
sudo python3 tests/test_scroll.py
sudo python3 tests/test_pbhub.py
```

Each script prints raw hardware readings. Press Ctrl+C before moving to the next script. The scroll diagnostic consumes incremental encoder readings, so it should not run alongside the main driver.
