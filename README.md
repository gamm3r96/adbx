# adbx

A Python 3.8+ command-line tool that wraps `adb`, `am` (Android Activity
Manager), and `pm` (Android Package Manager) into a scriptable CLI plus an
interactive TUI menu. Runs on macOS, Linux, and Windows. **Standard library
only — no pip dependencies for the core tool.**

## Table of Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Command Reference](#command-reference)
- [Interactive Menu](#interactive-menu)
- [Project Structure](#project-structure)
- [Testing](#testing)
- [Scope & Non-Goals](#scope--non-goals)
- [Contributing](#contributing)
- [License](#license)

## Features

- **Scriptable CLI** — every Android debugging task is a single command with
  proper flags and `--help` at every level.
- **Interactive TUI menu** (`adbx menu`) — boxed, keyboard-driven menus built
  directly on top of the same CLI handlers; no duplicated logic.
- **Device inspection** — list connected devices, dump device info, show a
  quick banner summary.
- **Solid block banner** — renders ASCII text as a solid Unicode block banner
  (`█`) using a built-in 5×7 bitmap font; `solid`, `shade`, and `outline`
  styles. Stdlib only: `python3 banner.py "ADBX"`.
- **Package management** — list apps (all / third-party), resolve human-readable
  app labels, install/uninstall helpers via `pm`.
- **Activity manager** — start activities, inspect current focus, and other
  common `am` operations.
- **Zero dependencies** — pure Python standard library. Only `adb` needs to be
  on your `PATH`.
- **Cross-platform** — macOS, Linux, and Windows supported, with per-platform
  dependency installers.

## Requirements

- Python **3.8+**
- Android Debug Bridge (`adb`) available on `PATH`
- An Android device or emulator connected via USB or `adb connect`

## Installation

Clone the repository and make the CLI executable:

```sh
git clone https://github.com/<username>/adbx.git
cd adbx
chmod +x adbx            # macOS/Linux
```

Windows users can run `adbx` through the Python launcher:

```powershell
py .\adbx banner
```

Optionally, install helper dependencies (platform tools, etc.):

```sh
# macOS / Linux — dry-run by default
./install.sh

# Windows
pwsh ./install.ps1
```

Then drop `adbx` somewhere on your `PATH` (e.g. `~/.local/bin`) if you want it
available globally.

## Usage

```sh
./adbx banner                          # quick environment/device banner
./adbx devices                         # list connected devices
./adbx info                            # detailed device info
./adbx apps list --labels --third-party  # third-party apps with names
./adbx activity start <package>/<activity>
./adbx menu                            # launch the interactive TUI
```

Help is available at every level:

```sh
./adbx --help
./adbx apps --help
./adbx activity start --help
```

## Command Reference

| Command | Description |
|---|---|
| `adbx banner` | Show a quick banner with tool and device status |
| `adbx devices` | List devices visible to `adb` |
| `adbx info` | Dump information about the connected device |
| `adbx apps list` | List installed packages (`--labels`, `--third-party`) |
| `adbx activity start` | Start an activity via `am` |
| `adbx menu` | Launch the interactive TUI menu |

Run `./adbx <command> --help` for full flag documentation on any subcommand.

## Interactive Menu

`adbx menu` launches a boxed terminal UI. It imports the CLI module and calls
the same handlers, so anything available on the command line is reachable from
the menu.

The menu requires a TTY. In non-interactive contexts (pipes, CI) it prints a
notice and exits cleanly:

```sh
echo "" | ./adbx menu   # prints "requires interactive terminal", exit 0
```

## Project Structure

```
.
├── adbx                 # Main CLI (~900 lines): handlers, parser, main loop
├── adbx_menu.py         # Interactive TUI — imports adbx, reuses its handlers
├── test_adbx.py         # Base CLI tests (mocks subprocess.run)
├── test_adbx_labels.py  # App-label resolution tests + regressions
├── test_adbx_menu.py    # Menu layout + Python <3.12 syntax regression tests
├── install.sh           # macOS/Linux dependency installer (dry-run by default)
├── install.ps1          # Windows dependency installer
├── README.md            # This file
├── CHANGELOG.md         # Version history (Keep a Changelog format)
├── CONTRIBUTING.md      # Dev setup, coding style, PR checklist
└── LICENSE              # MIT
```

Note: `adbx` and `adbx_menu.py` are two separate files. The menu does
`import adbx` and never duplicates logic — adding a command to the CLI makes
it automatically available to the menu's plumbing.

## Testing

Tests use the standard library `unittest` machinery and mock `subprocess.run`,
so no device or `adb` binary is required:

```sh
python3 -m unittest test_adbx test_adbx_labels test_adbx_menu -v
```

## Scope & Non-Goals

`adbx` is a debugging/inspection convenience wrapper. It explicitly does **not**
provide — and will never accept contributions for:

- Network traffic interception, TLS MITM, or proxy injection
- Credential capture, phishing, or notification/SMS spoofing
- APK code injection or process hooking without explicit user configuration
- Anything whose primary purpose is deceiving end users

## Contributing

Contributions are welcome! Please read `CONTRIBUTING.md` for dev setup, coding
style rules, and the PR checklist before submitting.

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Add/update tests in the matching `test_*.py` file
4. Commit your changes (`git commit -m "Add amazing feature"`)
5. Push and open a Pull Request

Please also update `CHANGELOG.md` (Keep a Changelog format) with user-visible
changes.

## License

Distributed under the MIT License. See `LICENSE` for more information.
