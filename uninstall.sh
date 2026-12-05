#!/usr/bin/env bash
set -euo pipefail
[[ $EUID == 0 ]] || { echo 'Run: sudo bash uninstall.sh' >&2; exit 1; }
unit=pi-deck-input.service
if systemctl cat "$unit" >/dev/null 2>&1; then
    systemctl disable --now "$unit"
fi
rm -f /etc/systemd/system/pi-deck-input.service \
      /etc/udev/rules.d/99-pi-deck-input.rules \
      /etc/modules-load.d/pi-deck-input.conf
# Restore the restrictive default only if our dedicated group still owns the node.
if [[ -c /dev/uinput ]] && [[ $(stat -c %G /dev/uinput) == pi-deck-uinput ]]; then
    chown root:root /dev/uinput
    chmod 600 /dev/uinput
fi
udevadm control --reload-rules
udevadm trigger --action=add --subsystem-match=misc --sysname-match=uinput
udevadm settle
systemctl daemon-reload
rm -f /usr/local/libexec/pi-deck-input-admin /usr/local/share/applications/pi-deck-input.desktop /usr/local/share/icons/hicolor/256x256/apps/pi-deck-input.png
rm -f /usr/local/share/icons/hicolor/256x256/apps/pi-deck-input-[1-4].png
if command -v gtk-update-icon-cache >/dev/null; then gtk-update-icon-cache -f -t /usr/local/share/icons/hicolor || true; fi
rm -f /usr/local/libexec/pi-deck-input-control /etc/polkit-1/rules.d/49-pi-deck-input.rules
rm -rf -- /opt/pi-deck-input /opt/.pi-deck-input-rollback /opt/.pi-deck-input-recovery
echo 'Removed the service and installed code.'
echo 'Personal settings retained in /etc/pi-deck-input; checkout, packages, I2C and the dedicated group were left intact.'
