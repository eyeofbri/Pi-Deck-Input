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

### v0.7.1: live profiles and authorization

After installing, explicitly authorize your desktop account with `sudo usermod -aG pi-deck-admin YOUR_USERNAME`, then log out and back in. Members of this group can access the local profile socket and, from an active local session, save configuration and manage only the Pi-Deck-Input service without authentication. Uninstall still requires administrator authentication. Remove membership with `sudo gpasswd -d YOUR_USERNAME pi-deck-admin` and log out/in.

The header's Next profile button and tray menu change the active profile without changing the startup profile or restarting the service. A pending change waits until physical buttons are released. Live controls are available for the installed service, not manual driver runs.

In Profiles, set Physical switch button to None before choosing a three-button chord (Joystick or Scroll press plus both buttons on Dual L or Dual R). Press all three within the configurable timing window (600 ms by default) to cycle immediately on the third debounced press. Release all three to rearm. Other held buttons defer switching until safe. Individual participating buttons may have up to the configured timing window of extra latency when held, and quick taps are replayed on release. Other buttons are unaffected. The chord is off by default.

If the tray remains invisible, disable and enable it from the local desktop and inspect registration with `busctl --user get-property org.kde.StatusNotifierWatcher /StatusNotifierWatcher org.kde.StatusNotifierWatcher RegisteredStatusNotifierItems`. The themed icon and activation order have been adjusted; panel compatibility still requires testing.

### v0.7.2: chord timing and repeated edits

Set Physical switch button to None, choose a chord and apply. Hold the first button, press both Dual buttons within the timing window, then release all three to rearm. The profile changes on the third press, not on release. Increase Chord timing window (ms) if needed (100–1500 ms); longer windows delay ordinary actions on those three buttons. Enable Debug logging in System and inspect `sudo journalctl -u pi-deck-input -f` to see physical transitions and chord recognition. The Control Center stays open after Apply.

### v0.7.3: profile editor and About

The Buttons tab contains four inner profile tabs. Apply saves edits across all four tabs and keeps the window open. About includes inline repository and developer links and a Buy me a coffee support link.
