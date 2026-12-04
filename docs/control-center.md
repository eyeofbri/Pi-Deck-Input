# Control Center

Run `sudo bash install.sh` then `sudo bash install-gui.sh` from the checkout. The latter installs optional GTK3 and Ayatana indicator packages. Open Accessories > Pi-Deck-Input. Run the GUI as your normal desktop user, not sudo. Changes require administrator authentication via pkexec. A desktop polkit authentication agent must be running. If authentication fails, use the existing terminal workflow.

Pointer, Buttons and Profiles edit installed configuration. Apply saves settings and restarts the service. Existing settings outside the GUI are retained; comments in the override file are not retained. Custom starts with desktop mappings and has a gold LED. Profile cycling now includes Custom.

System lets you start, stop and restart the service, toggle the tray, check releases and uninstall. The tray is opt-in and per desktop user; it needs a StatusNotifier-compatible panel. Its Next startup profile action saves the next configured startup profile and restarts the driver after authentication; this is not live cycling and may briefly interrupt input. Physical switching remains live and temporary. Reopen the GUI after tray changes to avoid stale settings.

From a terminal inside the desktop session (not sudo):

```bash
/usr/bin/python3 /opt/pi-deck-input/gui/app.py --tray-on
/usr/bin/python3 /opt/pi-deck-input/gui/app.py --tray-off
```

These enable/disable the autostart entry and current tray process. If the session does not process XDG autostart, launch `--tray` from the desktop session or configure labwc autostart. Check for updates queries GitHub, including prereleases, and opens the release page for review/download. Installation remains the reviewed checkout workflow (`git pull --ff-only`, `sudo bash install.sh`). No downloaded code is automatically executed as root. Uninstall removes installed driver and GUI, retains personal configuration, checkout and dependencies. If uninstalling via terminal, disable tray first as your desktop user.
