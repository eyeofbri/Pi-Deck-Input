# Hardware and wiring

This guide describes the hardware arrangement tested during development on a Raspberry Pi 4. It does not assume an X735 power management board is installed.

## Before connecting anything

Shut down the Pi with `sudo poweroff`, then disconnect power (including any other powered connections that could feed the Pi). Do not change GPIO wiring while powered.

The modules use a 5V supply and the documented revisions use 3.3V I2C logic. Raspberry Pi GPIO inputs are not 5V tolerant. Verify the exact module revision and signal voltage before using different hardware. Successful communication is not a measurement of electrical voltage.

## Connect the modules

```text
Raspberry Pi GPIO (I2C bus 1)
  |
  Grove-to-Dupont cable
  |
  Passive 1-to-3 Hub
  |-- Joystick2 (0x63)
  |-- Unit Scroll (0x40)
  `-- PbHub v1.1 (0x61)
      |-- CH0: Left Dual Button
      `-- CH1: Right Dual Button
```

The passive hub shares the I2C connection. The PbHub provides digital inputs for the Dual Buttons; it is not an I2C splitter for the joystick or scroll.

## GPIO pin assignments

Use physical pin numbers, not BCM GPIO numbers.

| Physical pin | Signal | BCM GPIO | Original M5Stack colors | Tested third-party cable colors |
| --- | --- | --- | --- | --- |
| 2 | 5V | — | Red | Red |
| 3 | SDA | GPIO 2 | Yellow | White |
| 5 | SCL | GPIO 3 | White | Yellow |
| 6 | Ground | — | Black | Black |

**Cable colors are not universal.** Our third-party cable reversed the yellow and white positions compared with the original M5Stack cable. Following the original colors caused an empty I2C scan. Correcting SDA and SCL resolved it. Compare connector positions with the locking tabs facing the same direction and verify power and ground before connecting. If unsure, use a continuity meter or seek help.

Reference: [Raspberry Pi GPIO documentation](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio).

## Dual Button mapping

Both buttons are active-low (0 = pressed, 1 = released).

| Module | Color | Channel | Input | Read register |
| --- | --- | --- | --- | --- |
| Left | Red | CH0 | IO1 | 0x45 |
| Left | Blue | CH0 | IO0 | 0x44 |
| Right | Red | CH1 | IO1 | 0x55 |
| Right | Blue | CH1 | IO0 | 0x54 |

Unused channels are ignored by the driver.

## Check the connection

After enabling I2C and installing `i2c-tools` (see the [installation guide](installation.md)), stop any running driver first, then run:

```bash
sudo i2cdetect -y 1
```

This scans I2C bus 1. Look for `40`, `61` and `63`. The Dual Buttons and passive hub do not have separate I2C addresses. If devices are missing, shut down and unplug the Pi before checking wiring or testing one module at a time.

## Future hardware

This guide does not certify compatibility with additional power management boards. Verify their wiring and power requirements separately.
