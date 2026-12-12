# v0.9.0 release readiness

This is a pre-release, not an independent security certification or performance benchmark. The archived v0.8.5 runtime was compared byte-for-byte to the reconstructed source; 114 tests passed before changes. The circular guide adds two tests. No driver algorithm, dependencies, privilege rules, or package schema changes are intended.

## Static security review

- The systemd driver uses a dynamic non-root user, restricted device groups, NoNewPrivileges and read-only system/home protection. Device access remains necessary. Treat pi-deck-admin and uinput access as trusted privileges, not isolation from a malicious desktop user.
- The daily polkit helper restricts actions to save/start/stop/restart. The separate privileged helper supports installation, rollback and uninstall. Review installed ownership and polkit behavior on a clean Pi; root-level runtime code and installers must be trusted.
- The updater checks exact asset URLs, GitHub SHA-256 metadata, archive file allowlist, file type, size, manifest and Python syntax. SHA-256 is integrity verification, not independent signing; compromise of the release account is still a supply-chain risk. Enable GitHub account MFA, restrict release access, review workflow changes and consider immutable releases/signing before v1.0.
- Runtime directory replacement is not power-loss transactional; recovery snapshots may require manual intervention. The manual installer is not transactional either. Keep backups and stable power during changes.
- Diagnostic reports use selected information and filtered events. Review before public sharing. Saved configuration is not intended for secrets; local export/backup permissions are owner-only.
- Further review: privileged lock file ownership/path, concurrent configuration operations, failure paths during disk exhaustion and interruption, remote fetch redirect policy, dependency and GitHub Actions pinning. No exploit testing or clean hardware install was performed here.

## Pi performance checklist

Use the same hardware, settings and desktop session for each run. After boot settles, collect a baseline with Control Center closed and tray enabled, then with Pointer open, then Diagnostics open, then calibration open. Record whether the machine is on battery or mains and whether other apps are running. Repeat each condition for at least 60 seconds; report typical and peak process CPU/RSS, and any input lag. Do not claim results until measured.

```bash
systemctl show pi-deck-input -p MainPID -p MemoryCurrent -p CPUUsageNSec
ps -eo pid,pcpu,rss,args | grep -E '[p]i-deck-input/(main.py|gui/app.py)'
free -h
vcgencmd measure_temp
vcgencmd get_throttled
```

The first command gives service accounting (CPUUsageNSec is cumulative, not a percentage); ps displays lifetime-average CPU and RSS in KiB. For an interval view, run `top -b -d 2 -n 31 -p PID` replacing PID with the process ID from ps; ignore the first sample. RSS is not additive unique memory. free shows overall system memory, and vcgencmd reports Pi temperature and throttle flags. Some fields may be unavailable depending on OS accounting. Capture separate runs for the driver and GUI/tray as needed. Do not upload raw output without reviewing paths and command lines.

## Before v1.0

- Publish the separate Wiki and check links; add real screenshots (not simulated UI) from the tested Pi.
- Verify actual repository license, ignored files, current workflow, and release assets against this archive-based review.
- Fresh OS installation on spare storage, authorization, reboot, update, rollback, export/import and uninstall/reinstall.
- Measure idle and active resource use and document the tested hardware/OS limits.
- Complete security and recovery review; resolve any significant findings before stable release.
