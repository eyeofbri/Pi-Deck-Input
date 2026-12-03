# Changelog

Development milestones are listed below. Earlier versions were tested locally and may not have separate Git tags or releases.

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
