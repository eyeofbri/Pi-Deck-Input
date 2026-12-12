# Control Center

Run `sudo bash install.sh` then `sudo bash install-gui.sh` from the checkout. The latter installs optional GTK3 and Ayatana indicator packages. Open Accessories > Pi-Deck-Input. Run the GUI as your normal desktop user, not sudo. Daily changes use the authorized group described below; uninstall requires administrator authentication via pkexec. A desktop polkit authentication agent must be running. If authentication fails, use the existing terminal workflow.

Pointer, Buttons and Profiles edit installed configuration. Apply saves settings. Tuning and button-mapping changes are applied live when possible; other changes restart the service. Existing settings outside the GUI are retained; comments in the override file are not retained. Custom starts with desktop mappings and has a gold LED. Profile cycling now includes Custom.

System lets you start, stop and restart the service, toggle the tray, check releases and uninstall. The tray is opt-in and per desktop user; it needs a StatusNotifier-compatible panel. Its Next profile action changes the active profile live without restarting the driver.

From a terminal inside the desktop session (not sudo):

```bash
/usr/bin/python3 /opt/pi-deck-input/gui/app.py --tray-on
/usr/bin/python3 /opt/pi-deck-input/gui/app.py --tray-off
```

These enable/disable the autostart entry and current tray process. If the session does not process XDG autostart, launch `--tray` from the desktop session or configure labwc autostart. Check for updates queries GitHub, including prereleases, and can install compatible runtime assets after administrator authentication. See [Application updates](updates.md). Incompatible releases require the reviewed checkout installer (`git pull --ff-only`, `sudo bash install.sh`). No downloaded installer script is executed. Uninstall removes installed driver and GUI, retains personal configuration, checkout and dependencies. If uninstalling via terminal, disable tray first as your desktop user.

### v0.7.1: live profiles and authorization

After installing, explicitly authorize your desktop account with `sudo usermod -aG pi-deck-admin YOUR_USERNAME`, then log out and back in. Members of this group can access the local profile socket and, from an active local session, save configuration and manage only the Pi-Deck-Input service without authentication. Uninstall still requires administrator authentication. Remove membership with `sudo gpasswd -d YOUR_USERNAME pi-deck-admin` and log out/in.

The header's Next profile button and tray menu change the active profile without changing the startup profile or restarting the service. A pending change waits until physical buttons are released. Live controls are available for the installed service, not manual driver runs.

In Profiles, set Physical switch button to None before choosing a three-button chord (Joystick or Scroll press plus both buttons on Dual L or Dual R). Press all three within the configurable timing window (600 ms by default) to cycle immediately on the third debounced press. After the initial chord, hold two and tap the third to cycle repeatedly. Release all three to return to ordinary button actions. Other held buttons defer switching until safe. Individual participating buttons may have up to the configured timing window of extra latency when held, and quick taps are replayed on release. Other buttons are unaffected. The chord is off by default.

If the tray remains invisible, disable and enable it from the local desktop and inspect registration with `busctl --user get-property org.kde.StatusNotifierWatcher /StatusNotifierWatcher org.kde.StatusNotifierWatcher RegisteredStatusNotifierItems`. The themed icon and activation order have been adjusted; panel compatibility still requires testing.

### v0.7.2: chord timing and repeated edits

Set Physical switch button to None, choose a chord and apply. Hold the first button, press both Dual buttons within the timing window, then hold two and tap the third to cycle again. Release all three to end the chord session. The profile changes on the third press, not on release. Increase Chord timing window (ms) if needed (100–1500 ms); longer windows delay ordinary actions on those three buttons. Enable Debug logging in System and inspect `sudo journalctl -u pi-deck-input -f` to see physical transitions and chord recognition. The Control Center stays open after Apply.

### v0.7.3: profile editor and About

The Buttons tab contains four inner profile tabs. Apply saves edits across all four tabs and keeps the window open. About includes inline repository and developer links and a Buy me a coffee support link.

### v0.7.4: repeatable chords and tray badges

Profiles are numbered 1: Desktop, 2: Creative, 3: Media, 4: Custom. Configuration identifiers are unchanged. Once all three chord buttons are recognized, keep two held and tap the third repeatedly; no timing limit applies to repeat presses. Release all three to resume normal button actions. A disconnect cancels the session.

System > Show temporary profile number enables the tray badge, with a duration of 1–10 seconds (default 3.5). It updates immediately without Apply or a driver restart. Preferences are stored per desktop user in `~/.config/pi-deck-input/tray.json` (or under XDG_CONFIG_HOME). The existing tray process checks the active profile every 250 ms and uses pre-rendered icons. A newer detected profile change resets the timeout. The tray must be enabled. No badge is shown on initial connection. Very rapid intermediate changes may be skipped, but the latest observed profile is displayed.

Terminal preferences (as your desktop user):

```bash
/usr/bin/python3 -c 'import sys; sys.path.insert(0,"/opt/pi-deck-input"); from gui.profile_badge import save; save(True,3.5)'
```

Use `save(False,3.5)` to disable the badge. No service restart is needed. After upgrading, restart the tray or log out and back in to load the updated tray code.


### v0.7.7: visible scrollbars

All scrollable settings pages, including each inner profile tab, use traditional non-overlay vertical scrollbars. A contrasting thumb is visible whenever the page overflows; short pages do not show an unnecessary scrollbar. Horizontal scrolling is disabled.

The existing GTK3 Ayatana tray implementation is retained on Trixie. The newer `gir1.2-ayatanaappindicatorglib-2.0` is listed for Debian Forky and Sid, not Trixie, in the Debian package index. Do not mix unstable Debian repositories into Raspberry Pi OS to resolve the deprecation warning. The warning remains harmless for the validated tray implementation. Revisit the migration when a supported package is available.


### v0.8.0: live tuning

On Pointer, edit pointer speed, dead zone, acceleration or scroll sensitivity and select **Preview tuning**. The running driver applies all four values together, without changing the saved file or active profile. **Restore saved tuning** restores the running values from disk; the fields retain unsaved edits. Closing the window does not undo a preview. A driver restart also restores saved values.

**Apply settings** saves all edited fields. If only the four live tuning settings changed, the driver acknowledges the new values without restarting. Other changes (including inversion, calibration, device enablement and button mappings) use the normal restart path. If live control is unavailable, saving falls back to restarting. The footer reports which path was used. Live tuning requires the installed service and existing authorization group; manual driver runs still use configuration files. Invalid values are rejected as a group. Vertical scrollbars are now nominally 16 CSS pixels wide.

## v0.8.1 interface refinements

The four live tuning settings use one row each: label, slider, minus, editable number and plus. All share the same adjustment, retain the existing configuration limits and step sizes, and support Preview, Restore saved and Apply. Auto-preview is optional, off by default, and debounced by 250 ms. It does not save values; closing the window does not restore saved values. In v0.8.1, Restore saved cancelled pending preview and restored driver values without replacing unsaved field edits. See the v0.8.2 behavior below.

Center X/Y retain their numeric spin buttons. Profile mappings remain text entries (including arbitrary supported key combinations); their device and button labels now share the same row. In v0.8.1, mapping changes still required a restart.

Native kinetic touch scrolling is explicitly enabled and non-control pointer drags have a fallback, while persistent 16px scrollbars remain. Test on your actual touch controller; sliders and other interactive widgets should not be intercepted by the fallback.

## v0.8.2 live mappings and synchronized restore

Edit mappings in any of the four profile tabs, then select **Apply settings**. The installed service validates and queues the complete mapping set. It applies the new mappings after all raw and debounced/output button states have been released, preserving the active profile. The next profile switch uses the updated mapping immediately. The dedicated profile switch remains reserved. Mapping edits are saved to disk before being sent to the driver; if the live socket cannot acknowledge them, the usual restart fallback is used. Hardware, calibration, startup profile, chord and other non-live settings still use the restart path.

**Restore saved** cancels any scheduled automatic preview and restores the four live tuning values in the driver, the numeric entries and their sliders. Unrelated edits are retained. **Preview** is disabled when Auto-preview is enabled; neither preview mode saves changes. Apply settings saves them. Closing the application still does not undo an active temporary preview.

The GTK3 program name now matches `pi-deck-input.desktop` and the installed `pi-deck-input` icon. The D-Bus application ID, tray icon names and existing desktop launcher remain unchanged. Close and reopen Control Center after installing; log out or reboot if the panel still caches the old icon. The actual taskbar rendering must be verified on labwc/wf-panel-pi.

## v0.8.3 interface and issue reporting

Use the dropdown beside a button mapping to choose a common action, or use the reset icon to restore the shipped default for that specific profile and button. The text field still accepts custom supported shortcuts. Neither action saves until Apply settings is clicked. Apply is muted when staged driver settings match saved values. Desktop preferences continue saving independently. Restore saved resets tuning fields and running values; if you manually return fields to saved values while a previous temporary preview is active, use Restore saved to reset the driver as well.

The header shows the current numbered profile in two lines, using readable colors corresponding to the LED colors. The Profiles tab shows the color key first and includes colored squares in the startup selector.

Report Issues is available in System → Application management and About. Review the report before copying, saving or opening GitHub. The default summary includes application/system details, configured hardware and live control status, not a physical I2C scan. Saved configuration and filtered recent connection events are optional and off by default. Only the short summary is included in the GitHub issue URL; use Copy report or Save report to share optional details manually. Exported files have owner-only permissions. No telemetry, credentials, raw journal output or automatic issue submission. If journal access is restricted, the report says that no readable matching events were found.

## v0.8.4 calibration and diagnostics

Open Diagnostics to see the latest driver-owned hardware snapshot. Connected means the last relevant input poll succeeded, not that every possible module is present. PbHub reports communication with its configured enabled channels; passive Dual Button units do not have separate I2C identities. Unavailable means an enabled module did not respond; disabled means it is not being polled. The error counters count failed polls since driver start, not independent disconnect incidents. Scroll raw total is signed; absolute activity accumulates movement in either direction. Button indicators show the latest raw state, not an event history. Brief taps may fall between GUI refreshes. No independent bus scan is performed.

Open Calibrate joystick from Pointer or Diagnostics. Use a touchscreen or another mouse, since joystick motion is paused during the wizard. Button and scroll actions remain active. Release the joystick and select Capture resting center. The wizard samples distinct driver readings over approximately two seconds, rejects unstable or edge positions, and recommends a dead zone based on observed per-axis variation plus a small margin. The square represents the existing per-axis dead zone, not a radial threshold. Move right/up and check the reported direction; adjust inversion if necessary. Use calibration stages center, inversion and dead zone in Pointer. Apply settings saves them; center or inversion changes restart the driver as before. Cancel does not modify configuration. The driver resumes pointer motion when the wizard closes, loses communication (lease expires after two seconds), or detects joystick disconnection. A stable but off-center held joystick can still fool the resting-center estimate: always release it before capture.

Diagnostics refreshes at approximately 10 Hz only while its tab is selected; calibration uses its own refresh while open. Polling the snapshot does not add hardware reads. Issue reports include an allowlisted snapshot when hardware information is selected; optional configuration and filtered events remain opt-in. Long GitHub issue URLs may omit trailing detail; copy/save retains the complete reviewed report.

Automatic update preferences (startup, opening Control Center, periodic checks) save immediately, independently of Apply settings. The Apply button stages driver configuration only.


## v0.8.5 configuration portability

In System → Configuration backups, Export configuration writes a complete TOML snapshot of saved driver settings, not temporary previews or staged edits. Desktop preferences (tray, badge, auto-preview and update checking) are separate and are not included. Import configuration accepts a complete export or ordinary TOML overrides; omitted keys use shipped defaults, not current personal values. Invalid settings and files larger than 64 KiB are rejected. Restore backup opens the same validated import flow, starting in the backup directory when available.

Factory reset lets you select pointer/scroll tuning, all profile button mappings, profile selection/switching, and hardware/driver settings independently. Selected settings return to shipped defaults; other saved values are retained. All combinations are validated together, so incompatible selective resets are rejected. Review the before/after changes and confirm Back up & apply. Unsaved GUI edits are discarded only after a successful operation; the application closes so you can reopen it with the new settings. A touchscreen or external mouse is recommended, especially when resetting hardware settings. Driver restart may be required. The regular Apply button and automatic desktop preference saving are unchanged.

Before each confirmed replacement, a complete private backup is written to `$XDG_CONFIG_HOME/pi-deck-input/backups` (normally `~/.config/pi-deck-input/backups`). If backup creation fails the replacement is not attempted. Exports and backups use owner-only file permissions. No automatic retention/deletion is performed. Backups are local; copy an export elsewhere before reinstalling the OS. The existing privileged save path validates again and restores the old file if restart fails. Backups are created by the Control Center before invoking that save path, not for ordinary edits or external terminal changes.

Calibration now displays effective direction in the gold dot, including both axis inversion settings, with positive effective Y downward. Numeric readings remain raw. The plot is centered on the measured center and scaled separately on each side of each axis; it indicates direction rather than actual accelerated pointer speed. The wizard still pauses pointer movement and stages results until Apply settings.

## v0.9.0 calibration display

The cyan circle is a conservative visual guide inside the per-axis dead-zone limits, not a radial input filter. The direction label still uses the actual per-axis threshold. Raw readings and inversion-aware gold position are unchanged.
