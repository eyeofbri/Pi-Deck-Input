# How the driver is organized (v0.4.0)

Pi-Deck-Input still works the same way: run `sudo python3 main.py` from the project directory. The controls and wiring are unchanged.

The code is now divided into smaller files so each part can be maintained independently.

| File | What it does |
| --- | --- |
| `main.py` | Reads the peripherals in order and coordinates the mouse and keyboard. |
| `drivers/joystick2.py` | Reads the joystick position and switch. |
| `drivers/scroll.py` | Reads wheel movement and the scroll switch. |
| `drivers/pbhub.py` | Reads the four Dual Button switches. |
| `core/settings.py` | Stores the existing calibration, speed and timing defaults. |
| `core/pointer.py` | Converts joystick and wheel readings into movement. |
| `core/buttons.py` | Filters switch bounce and tracks held buttons. |
| `core/input_devices.py` | Sends native Linux mouse and keyboard events. |

No extra packages are required. TOML settings and remapping are planned for later updates.

## Testing an update

Stop any running driver with Ctrl+C first. From the repository root:

```sh
python3 -m compileall -q main.py core drivers tests
python3 -m unittest discover -s tests -p test_core.py
python3 -m unittest discover -s tests -p test_controller.py
sudo python3 main.py
```

The first command checks syntax. The next two run 11 automated tests with simulated hardware, including movement, scrolling, button states and recovery from a PbHub read error. The last starts the real driver. Check all controls on the desktop before publishing a release.

If you need to return to the last released version without changing the current branch, stop the driver and use `git worktree add --detach ~/Pi-Deck-Input-v031 v0.3.1`. Then run `cd ~/Pi-Deck-Input-v031` and `sudo python3 main.py`. This creates a separate checkout of the released code.
