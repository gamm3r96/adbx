# Changelog

All notable changes to `adbx` are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Planned
- `fzf`-style fuzzy picker for `pick_app()` when `fzf` is on `PATH`
- Compact single-screen menu variant (`adbx menu --compact`)
- Bulk multi-device actions from a menu submenu (install/clear across `--all`)
- Optional `--device` alias for `-s` to match `adb` conventions
- `adbx doctor` subcommand that runs the install.sh checks inline

---

## [0.1.0] — 2025-01-01

First public release. Standard-library-only Python 3.8+ CLI wrapping `adb`,
`am`, and `pm`.

### Added — Core CLI (`adbx`)
- **Device & system:** `devices`, `info`, `battery`, `storage`
- **Application management:** `apps list`, `apps path`, `apps install`,
  `apps uninstall`, `apps clear`, `apps enable`, `apps disable`
- **Permission control:** `perm list`, `perm grant`, `perm revoke`, `perm audit`
- **Activity & services:** `activity start`, `activity broadcast`,
  `activity force-stop`, `startservice`, `stopservice`, `kill`, `kill-all`,
  `instrument`, `monitor`, `profile start|stop`, `dumpheap`,
  `set-debug-app`, `clear-debug-app`
- **Tasks & stacks:** `task-list`, `stack list|info|start|movetask|resize`,
  `lock-task`, `lock-task-stop`
- **Users:** `list-users`, `switch-user`, `start-user`, `stop-user`,
  `create-user`, `remove-user`, `get-max-users`
- **Intents:** `to-uri`, `to-intent-uri`, `to-app-uri`
- **Session install:** `session-install create|write|commit|abandon`
- **Package listings:** `list-permission-groups`, `list-permissions`,
  `list-instrumentation`, `list-features`, `list-libraries`
- **Package storage & links:** `move-package`, `move-primary-storage`,
  `set-install-location`, `get-install-location`,
  `set-app-link`, `get-app-link`, `hide`, `unhide`, `disable-until-used`,
  `dump-package`, `reset-permissions`
- **Misc:** `screen-compat`, `idle-maintenance`, `get-config`, `am-dump`,
  `hang`, `restart`
- **Diagnostics:** `logs`, `screenshot`, `screenrecord`, `exec`
- **Meta:** `banner`, `menu`

### Added — CLI infrastructure
- Global flags: `-s SERIAL`, `--all`, `--json`, `--version`/`-V`
- JSON output mode on every subcommand (including error paths)
- Multi-device fan-out via `--all` with per-device error isolation
- Exit codes: `0` success · `1` command failure · `2` setup error
- Automatic device selection when exactly one device is attached
- `ADBX_ADB`, `ADBX_COLOR`, `NO_COLOR`, `TERM` env-var support
- `ANDROID_HOME` / `ANDROID_SDK_ROOT` auto-discovery for `aapt2`

### Added — Friendly app names
- `apps list --labels` resolves display names (`com.whatsapp` → WhatsApp)
- Resolution chain: on-disk cache → `dumpsys` `nonLocalizedLabel` → `aapt2`
- Cache persisted at `~/.cache/adbx/labels.json`
- `--refresh-labels` bypasses the cache
- `--filter` matches either label or package, case-insensitively
- Graceful degradation to package name when `aapt2` is unavailable

### Added — Interactive TUI (`adbx_menu.py`)
- Arrow-key navigation (`↑`/`↓`), `Enter` to select, `Esc` back, `q` quit
- Submenus with breadcrumbs
- ANSI-colored boxes with correct visible-width alignment
- `pick_app()` friendly app picker (number or package name)
- Danger Zone for `am hang` and `am restart` behind confirmation prompts
- Cross-platform raw key handling (`termios` on Unix, `msvcrt` on Windows)
- Non-TTY safety: refuses to launch when piped, never hangs on `input()`
- Terminal state restored on exit, Ctrl+C, and unexpected exceptions

### Added — Installers & docs
- `install.sh` (macOS/Linux) — detects OS & package manager, dry-run by
  default, `--yes` to install
- `install.ps1` (Windows) — Chocolatey / Scoop detection, `-Yes` to install
- `README.md` with full command reference, JSON examples, safety notes
- `LICENSE` (MIT)
- `.gitignore`, `CHANGELOG.md`

### Added — Tests
- `test_adbx.py` — 17 tests: banner, device resolution, adb plumbing,
  apps, permissions, activity, JSON validity
- `test_adbx_labels.py` — 12 tests: `get_app_label` chain, `h_apps_list
  --labels`, filter case-insensitivity, cache hit/refresh, `pretty()`
  alignment
- `test_adbx_menu.py` — 5 tests: box widths (plain and ANSI-colored),
  header rule, box row padding, Python <3.12 syntax regression
- All tests mock `subprocess.run` — no device or `adb` required to run

### Fixed
- ANSI-colored menu titles (`Danger Zone`) no longer render the box 9
  chars narrower than plain titles
- F-string escape in `_pick_device` no longer raises `SyntaxError` on
  Python < 3.12
- Cursor is hidden even when ANSI color is disabled (previously left
  visible on `NO_COLOR` terminals, causing arrow-key redraw artifacts)
- `--filter` on `apps list --labels` is now case-insensitive against
  package names (previously matched only on labels)
- `get_app_label` no longer leaks a pulled APK on disk if the pull
  succeeds but `aapt2` fails
- `pick_app()` no longer clears the screen a second time after
  `_run_cooked` already did, eliminating a visible flash

### Security
- No network access, no telemetry, no credential handling
- No APK injection, no traffic interception, no notification spoofing
- Privileged commands (`am hang`, `am restart`, `pm hide`, `am dumpheap`,
  `am profile`) documented as requiring system signature or root; menu
  surfaces permission errors cleanly rather than crashing

### Known limitations
- `am monitor` runs indefinitely by default; `adbx` caps it at
  `--timeout` seconds (default 15) and returns whatever was captured
- Split-APK install requires `/data/local/tmp` space for each split
- `aapt2` auto-discovery depends on `ANDROID_HOME` being set if not on
  `PATH`
- Terminal width is fixed at 64 columns in the menu (no reflow on resize)

[Unreleased]: https://github.com/gamm3r96/adbx/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/gamm3r96/adbx/releases/tag/v0.1.0