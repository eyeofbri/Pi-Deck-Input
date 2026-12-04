#!/usr/bin/env bash
# Install a reviewed checkout as a system service. Run from the Pi.
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run: sudo bash install.sh' >&2; exit 1; }
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
source_dir=$PWD
app=/opt/pi-deck-input
cfg=/etc/pi-deck-input
unit=pi-deck-input.service
[[ $(ps -p 1 -o comm=) == systemd ]] || { echo 'A systemd-based Linux system is required.' >&2; exit 1; }
# Refuse a manually launched driver from this checkout (relative or absolute path).
for pid in $(pgrep -f '(^|/| )python3(\.[0-9]+)?( |$)' || true); do
    [[ -r /proc/$pid/cmdline ]] || continue
    args=$(tr '\0' ' ' < /proc/$pid/cmdline 2>/dev/null) || continue
    if [[ $args == *"$source_dir/main.py"* || $args == *' main.py '* && $(readlink -f /proc/$pid/cwd 2>/dev/null || true) == "$source_dir" ]]; then
        echo 'Stop the manual driver before installing.' >&2; exit 1
    fi
done
if ! /usr/bin/python3 -c 'import tomllib, smbus2, evdev' 2>/dev/null || ! command -v i2cdetect >/dev/null; then
    apt-get update
    apt-get install -y python3 python3-smbus2 python3-evdev i2c-tools
fi
/usr/bin/python3 -c 'import tomllib, smbus2, evdev' || { echo 'Python 3.11+ with smbus2 and evdev is required.' >&2; exit 1; }
getent group i2c >/dev/null || { echo 'Missing i2c group. Enable I2C using sudo raspi-config, then retry.' >&2; exit 1; }
# Stage only runtime files, not Git metadata, caches or personal settings.
stage=$(mktemp -d /opt/.pi-deck-input.XXXXXX)
trap 'rm -rf -- "$stage"' EXIT
chmod 755 "$stage"
install -d -m 755 "$stage/core" "$stage/drivers" "$cfg"
install -m 644 main.py config.toml "$stage/"
install -m 644 core/*.py "$stage/core/"
for file in __init__.py joystick2.py scroll.py pbhub.py; do
    install -m 644 "drivers/$file" "$stage/drivers/"
done
# Import local settings only on first installation; never overwrite saved settings.
if [[ ! -e "$cfg/config.local.toml" ]]; then
    if [[ -f config.local.toml ]]; then
        install -m 644 config.local.toml "$cfg/config.local.toml"
    else
        printf '# Personal overrides. See docs/configuration.md in your checkout.\n' > "$cfg/config.local.toml"
        chmod 644 "$cfg/config.local.toml"
    fi
fi
ln -s "$cfg/config.local.toml" "$stage/config.local.toml"
bus=$(cd "$stage" && /usr/bin/python3 -B -c 'from core.settings import load; print(load()["BUS"])')
[[ -c /dev/i2c-$bus ]] || { echo "Missing /dev/i2c-$bus. Enable I2C via sudo raspi-config and reboot." >&2; exit 1; }
modprobe uinput
[[ -c /dev/uinput ]] || { echo 'Missing /dev/uinput after modprobe.' >&2; exit 1; }
getent group pi-deck-admin >/dev/null || groupadd --system pi-deck-admin
getent group pi-deck-uinput >/dev/null || groupadd --system pi-deck-uinput
install -m 644 systemd/99-pi-deck-input.rules /etc/udev/rules.d/99-pi-deck-input.rules
install -m 644 systemd/pi-deck-input.conf /etc/modules-load.d/pi-deck-input.conf
udevadm control --reload-rules
udevadm trigger --action=add --subsystem-match=misc --sysname-match=uinput
udevadm settle
[[ $(stat -c '%G:%a' /dev/uinput) == pi-deck-uinput:660 ]] || { echo 'uinput permissions not applied. Check udev rules.' >&2; exit 1; }
# Replace only the managed installed files; source checkout remains untouched.
if systemctl cat "$unit" >/dev/null 2>&1; then systemctl stop "$unit"; fi
install -d -m 755 "$app" "$app/core" "$app/drivers"
install -m 644 "$stage/main.py" "$stage/config.toml" "$app/"
install -m 644 "$stage"/core/*.py "$app/core/"
install -m 644 "$stage"/drivers/*.py "$app/drivers/"
ln -sfn "$cfg/config.local.toml" "$app/config.local.toml"
install -m 644 systemd/pi-deck-input.service /etc/systemd/system/pi-deck-input.service
systemctl daemon-reload
systemctl enable "$unit"
systemctl restart "$unit"
sleep 2
systemctl is-active --quiet "$unit" || { journalctl -u "$unit" -n 20 --no-pager; exit 1; }
echo 'Installed and enabled. Check: systemctl status pi-deck-input --no-pager'
echo "Personal settings: $cfg/config.local.toml"

if [[ -f /usr/local/libexec/pi-deck-input-admin ]]; then
    bash install-gui.sh
fi
