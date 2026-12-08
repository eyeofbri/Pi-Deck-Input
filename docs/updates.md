# Application update manager

System > Check for updates checks public GitHub releases (including pre-releases). If the newest release includes the compatible runtime asset and GitHub SHA-256 digest, confirm installation and authenticate. The privileged helper independently retrieves the release metadata and downloads the fixed asset from the official repository. It checks the digest, exact file list, manifest, version and syntax. It does not execute a downloaded installer. GitHub release publishers are trusted; this is not independent signature verification.

The driver is stopped briefly, the staged runtime replaces the old one, and the service must respond to its local status request. On failed health check the previous runtime is restored. One previous runtime snapshot is kept. Roll back runtime swaps it with the current runtime. Personal TOML is external and unchanged, so incompatible settings can still prevent an older runtime from starting. Reopen the GUI and reboot or log out/in to reload the tray. Do not run the manual installer concurrently.

Schema 1 only updates Python runtime and config.toml. It cannot install new dependencies, systemd units, PolicyKit rules, launcher scripts, icons or new runtime modules. Such releases must omit the schema-1 asset and use the manual installation instructions. Do not publish a compatible asset if those changes are required.

## Maintainer

GitHub Actions builds and uploads the runtime ZIP automatically when a release is published (including pre-releases). The workflow checks out the exact tag, checks the version, runs all ten regression suites, validates the ZIP and uploads it with GitHub's built-in token. No personal access token is needed.

Before publishing each release, review compatibility with all installed schema-1 clients. Set `.github/runtime-release.txt` to the exact new tag (for example `v0.7.6`) **only** if the release is compatible with the schema-1 file list and requires no changes to dependencies, icons, privileged helpers, permissions, launchers or service definitions. A stale or missing marker deliberately skips packaging. This is a maintainer approval, not automatic compatibility detection. v0.7.5 is the initial approved runtime baseline; older versions must install it manually. Future incompatible changes may require a new runtime schema before automatic updates can resume.

For normal releases, publish the release as usual and check Actions > Build runtime release. The asset appears after the workflow succeeds. Existing assets are never overwritten automatically. If immutable releases are enabled, create and push the exact Git tag first, save a draft release using that tag, then run Actions > Build runtime release > Run workflow with that tag; publish only after the ZIP appears in the draft. Manual dispatch can also retry a failed upload if no asset exists. The workflow must be present on the default branch for manual dispatch.

For local development, run `python3 tools/build-runtime.py` from a reviewed complete checkout. GitHub-generated source ZIPs and incremental update ZIPs are not installable assets. Check that GitHub exposes the SHA-256 digest. Never upload a runtime ZIP for a release that requires manual system changes.

## Recovery

If interrupted during the directory swap, inspect `/opt/.pi-deck-input-recovery` (the previous runtime) and `/opt/pi-deck-input` before attempting another update. A power-loss-safe transaction is not implemented. The normal reviewed checkout installer remains the recovery path. Personal settings are in `/etc/pi-deck-input`.

## First live upgrade test (v0.7.5 to v0.7.6)

Keep the installed v0.7.5 runtime until the v0.7.6 GitHub release asset is published. Save pending edits, then use System > Check for updates and confirm the update. Reopen the application and reboot to reload the tray. Verify the new version, controls and settings. Use System > Roll back runtime, reopen and verify v0.7.5, then check for updates again to reinstall v0.7.6. Do not run install.sh before this test. The Git checkout and installed runtime are separate.

## Automatic discovery (v0.8.1)

The System tab offers startup checks (when the tray is enabled), Control Center opening checks and a configurable interval (6/12/24/48 hours or disabled, default 24). The GUI can also check periodically while open. Startup is delayed by 8–25 seconds. Automatic discovery shares a per-user cache in `~/.cache/pi-deck-input/update-cache.json` (or XDG cache directory); preferences use `~/.config/pi-deck-input/updates.json` (or XDG config directory). A file lock prevents simultaneous GUI/tray discovery. Automatic checks reuse results for 30 minutes; manual checks have a 60-second cooldown. A rolling 12-discovery-request per hour local budget preserves headroom on shared public IPs. Actual installation uses a separate privileged release validation request and does not trust cached metadata. No token is required.

Discovery uses ETags and retains cached results if offline; GitHub reset/retry headers and exponential backoff suppress repeated requests after errors. Cached results can be stale. A newer release with no verified runtime asset is presented as a release link, not an installable update. Automatic checks never download the runtime or install it. Discovery does not guarantee the shared IP will never be rate limited. Only the first 30 published releases are queried; the highest valid numeric version is selected.

To test an actual header update button, publish a subsequent compatible release after installing v0.8.1; the current version should not advertise itself.
