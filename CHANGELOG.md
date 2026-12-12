# v0.9.0 — Public release preparation

- Circular calibration dead-zone guide; existing per-axis filtering remains unchanged.
- Shorter README, companion Wiki and release readiness documentation.
- Added two calibration guide regression tests.
- v0.8.5 passed all 54 reported acceptance checks.

## v0.8.5 — Configuration portability

- Export complete saved driver configuration as TOML; validate imports and show a change review before replacing settings.
- Create private automatic backups before import, restore and selective or full factory reset.
- Preserve separate desktop preferences and require explicit confirmation before discarding staged edits.
- Fix calibration plot to show effective axis direction immediately when inversion changes; retain raw numeric readings.
- Preserve schema-1 runtime compatibility and existing save/restart path.

## v0.8.4 — Calibration & hardware diagnostics

- Add Diagnostics tab with driver-owned device connectivity, physical input snapshots, raw joystick readings, scroll activity and failed-poll counters.
- Add joystick calibration wizard with two-second resting-center measurement, per-axis dead-zone recommendation and direction testing.
- Pause joystick motion only during a renewable two-second calibration lease; recover on cancel, disconnect or GUI failure.
- Stage calibration results for Apply settings; retain restart behavior for center and inversion changes.
- Expand issue reports with allowlisted live hardware details; no additional I2C probing or telemetry.
- Clarify that automatic update preferences save immediately.
- Preserve schema-1 runtime compatibility; 104 automated tests passed locally.

## v0.8.3 — Control Center polish and issue reporting

- Add common action menus and per-profile factory mapping resets.
- Mute Apply settings when no staged driver configuration changes remain; remove footer background.
- Strengthen headings, display active profile on two lines in its corresponding color, and move the color key above profile selection.
- Add profile swatches to the startup selector and center About content.
- Add reviewable issue reports, optional validated configuration and filtered connection events, clipboard/file export and GitHub issue templates.
- Preserve schema-1 runtime compatibility; no new dependencies or privileges.
- 95 automated regression tests passed locally; actual GTK and GitHub issue rendering pending.

## v0.8.2 — Expanded live configuration

- Save mappings across all four profiles without restarting the driver when live control is available. Changes activate after all physical and output button states are released; the current profile is preserved.
- Validate complete mapping requests and retain the normal restart fallback if live control is unavailable.
- Restore saved tuning now synchronizes all four numeric entries and sliders, cancels queued previews and preserves unrelated edits.
- Disable redundant Preview while Auto-preview is enabled; add explanatory tooltip.
- Match the GTK3 program name to the existing desktop launcher and themed icon for running-window identification on Wayland.
- Preserve schema-1 runtime update compatibility and existing tray assets.
- Add ten automated regression tests (85 total). Physical testing pending.

## v0.8.1 — Smart updates and interface refinement

- Added desktop-startup (tray), Control Center opening and configurable periodic release discovery.
- Shared persistent cache, process lock, ETags, manual cooldown, local request budget and retry/backoff handling.
- Added a conditional gold update/release button and profile separator in the header.
- Kept four live tuning controls on single rows with synchronized sliders, numeric entries and explicit minus/plus buttons.
- Added optional debounced auto-preview (off by default), compact tuning heading and six-row profile mappings.
- Explicitly enabled native kinetic scrolling and added pointer-drag fallback on non-control content; preserved 16px scrollbars. Physical touch verification pending.
- 75 automated tests; no new dependencies or changes to runtime schema.

## v0.8.0 — Live pointer and scroll tuning

- Preview four numeric tuning settings through the existing restricted local socket.
- Restore saved tuning without restarting. Preview changes are temporary until saved; closing the window does not revert them.
- Apply tuning-only changes without restarting when the running driver acknowledges them; other settings or unavailable live control use the existing restart path.
- Widened vertical scrollbars from 12 to 16 CSS pixels for stylus use.
- Added validation, socket and save-path regression tests. Physical testing pending.
- No new dependencies or integration changes; schema-1 runtime compatible.

## v0.7.7 — Persistent settings scrollbars

- Disabled overlay scrolling on every settings page, including all four inner profile tabs.
- Show a contrasting vertical scrollbar whenever content exceeds the viewport; hide it when content fits.
- Retained the validated GTK3 Ayatana tray backend because the GLib replacement is not packaged for Debian Trixie in the Debian package index.
- No new dependencies, assets or system integration changes; schema-1 runtime compatible.
- Physical GUI testing pending.

## v0.7.6 — Control Center visual refresh

- Added scoped dark GTK styling with cyan and gold accents, improved typography, larger controls and grouped settings.
- Added inline save confirmation and clearer service status.
- Updated GitHub Actions to Node.js 24-compatible action versions.
- Preserved schema-1 runtime compatibility and existing dependencies.
- 59 automated and 28 acceptance tests passed, including graphical update, rollback and reinstallation.

## v0.7.5 — Application update manager

- Added authenticated, digest-checked runtime updates and one-version rollback.
- Added release asset builder and update tests.
- System integration changes continue to require manual installation.

## v0.7.4 — Enhanced profile switching

- Repeat a recognized chord by releasing and pressing one button while holding the others.
- Numbered profile labels and optional temporary tray icon badges (3.5 seconds by default).
- Per-user badge duration and enable settings; no driver restart needed.
- Hardware and GTK retest pending.

# v0.7.0 — Control Center

## v0.7.3 — Profile tabs and instant chords

- Separate Buttons editor tabs for Desktop, Creative, Media and Custom.
- Inline repository, developer and support links in About.
- Recognized chords switch on the third debounced press, with release required to rearm. Other held actions still defer switching.
- 45 automated tests and 22 acceptance tests passed.

## v0.7.2 — Chord timing and Control Center fixes

- Added adjustable chord timing (600 ms default), full labels and debug diagnostics.
- Keep the Control Center open after applying settings; refresh the edit baseline after saving.
- All 21 acceptance tests and 43 automated tests passed.

## v0.7.1 — Live profiles and desktop integration

- Added local live profile control and optional three-button chords.
- Added opt-in restricted password-free daily controls.
- Refined GUI headings, grouped controls, About tab and README icon placement.
- Adjusted tray icon lookup and registration order.
- Physical testing pending.

- Optional GTK3 configuration GUI and Accessories launcher.
- Optional tray menu and Custom profile with gold LED.
- Release checker, authenticated configuration and service controls, uninstall.
- Physical desktop testing pending.

# Changelog

Development milestones are listed below. Earlier versions were tested locally and may not have separate Git tags or releases.

## v0.6.0 — Control profiles and RGB feedback (development)

- Added Desktop, Creative and Media button layouts with configurable mappings.
- Added optional hardware profile cycling and optional Scroll LED profile colors.
- Profile switching waits for all buttons to be released; disconnects cancel pending switch presses on the switch device.
- Existing desktop mappings remain unchanged by default.
- README now explains restarting the installed service after manual testing.
- Passed 33 simulated tests; physical profile and LED testing pending.

## v0.5.0 — Automatic startup

- Added installer, uninstaller, systemd service and persistent uinput loading.
- Runs an installed copy under a restricted, non-root service identity.
- Preserves personal configuration in `/etc/pi-deck-input` across updates and uninstall.
- Added graceful SIGTERM shutdown and configuration-error restart prevention.
- Passed 25 automated tests and all 20 acceptance checks, including installation, reboot and non-root service operation.

## v0.4.2 — Customizable buttons

- Added configurable mouse buttons, keyboard keys, shortcuts and unassigned actions.
- Added independent Dual L and Dual R enable settings.
- Shared held keys and buttons release only when their final physical owner releases.
- Added mapping regression tests. Passed 24 automated tests and all 19 acceptance checks.

## v0.4.1 — Configuration system

- Added TOML settings, local overrides and peripheral enable settings.
- Passed all 16 automated and 16 physical acceptance tests.

## v0.4.0 — Modular architecture

- Split hardware drivers and shared input logic into separate modules.
- Passed 11 automated and 18 physical acceptance tests.

## v0.3.1 — Documentation update

- Added a beginner-friendly README, hardware wiring and installation guides.
- Documented the tested control mappings and third-party cable color discrepancy.
- No driver changes from v0.3.0.

## v0.3.0 — Complete peripheral integration

- Added PbHub and four Dual Button inputs.
- Added virtual keyboard with Escape and Alt+Tab.
- Added shared left-click state for the scroll and left red buttons.
- Passed all 15 manual acceptance tests on the development Pi.

## v0.2.0 — Scroll integration

- Added vertical scrolling and scroll-button left-click.
- Combined joystick and scroll handling in `main.py`.
- Passed all 13 manual acceptance tests.

## v0.1.2 — Joystick middle-click

- Added debounced middle-click, hold and release handling.
- Passed all 10 manual acceptance tests.

## v0.1.1 — Radial acceleration

- Improved diagonal movement while preserving calibration and precision.
- Passed all seven manual acceptance tests.

## v0.1.0 — Native mouse movement

- Added calibrated pointer movement, dead zone and quadratic acceleration.
- Passed all 10 manual acceptance tests, with diagonal speed noted for refinement.

## v0.0.1–v0.0.2 — Hardware bring-up and diagnostics

- Enabled I2C and Linux uinput.
- Detected the three I2C devices after correcting the cable signal order.
- Measured joystick axis calibration.
