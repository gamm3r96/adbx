
markdown
█████ ██████ ██████ ██ ██
██ ██ ██ ██ ██ ██ ██ ██
███████ ██ ██ ██████ ███
██ ██ ██ ██ ██ ██ ██ ██
██ ██ ██████ ██████ ██ ██

text
adbx
Android Debug Bridge eXtended — a scriptable command-line toolkit for Android device operations.

https://img.shields.io/badge/python-3.8%2B-blue
https://img.shields.io/badge/license-MIT-green
https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-lightgrey

adbx wraps adb, am (Activity Manager), and pm (Package Manager) into a clean, scriptable CLI with friendly app names, JSON output, multi-device fan-out, and an interactive TUI menu. Standard library only — no pip dependencies for the core tool.

Author: gamm3r96

Table of contents
Features

Installation

Quick start

Interactive menu

Friendly app names

Command reference

Device & system

Applications

Permissions

Activity & services

Tasks & stacks

Users

Diagnostics

Raw passthrough

Global flags

JSON output

Environment variables

Project layout

Development

Limitations & safety

License

Features
Feature	Description
Full am coverage	start, startservice, stopservice, broadcast, force-stop, kill, kill-all, instrument, monitor, profile, dumpheap, set-debug-app, hang, restart, idle-maintenance, screen-compat, to-uri, switch-user, start-user, stop-user, stack *, lock-task, get-config, task list, dump
Full pm coverage	list *, path, dump, install, session install (create/write/commit/abandon), uninstall, clear, enable, disable, disable-user, disable-until-used, hide, unhide, grant, revoke, reset-permissions, set-app-link, get-app-link, move-package, move-primary-storage, set-install-location, get-install-location, create-user, remove-user, get-max-users
Friendly app names	--labels resolves com.whatsapp → WhatsApp via dumpsys or aapt2, with a local disk cache
Interactive TUI	Arrow-key menu with submenus, breadcrumbs, colored boxes, and a "Danger Zone" for privileged commands
JSON mode	--json on any command for scripting / CI pipelines
Multi-device	-s SERIAL for one device, --all to fan out across every attached device
Zero dependencies	Core tool is Python 3 stdlib only; pytest and aapt2 are optional
Installation
1. Clone the repository
sh
git clone https://github.com/gamm3r96/adbx.git
cd adbx
chmod +x adbx install.sh
2. Install dependencies
Run the installer — it detects your OS/distro, reports what's missing, and (with --yes) installs it:

sh
# macOS / Linux
./install.sh          # dry run — shows what's needed
./install.sh --yes    # install

# Windows (PowerShell as Admin)
.\install.ps1
.\install.ps1 -Yes
Or install manually:

Dependency	Required?	Purpose
Python ≥ 3.8	Yes	runs adbx
adb (platform-tools)	Yes	talks to devices
aapt2 (Android SDK build-tools)	Optional	--labels friendly names
pytest	Optional	running the test suite
3. Put it on your PATH (optional)
sh
# macOS / Linux
sudo cp adbx adbx_menu.py /usr/local/bin/

# Windows — add the repo folder to PATH, or
# copy adbx and adbx_menu.py to C:\Windows\System32\
4. Verify
sh
./adbx banner
./adbx --help
adb devices
Quick start
sh
# ─── device ───
./adbx devices                              # list connected devices
./adbx info                                 # model, Android version, build props
./adbx battery                              # battery state
./adbx storage                              # filesystem usage

# ─── apps (friendly names!) ───
./adbx apps list --labels --third-party     # WhatsApp, Instagram, Spotify…
./adbx apps install myapp.apk -r            # reinstall keeping data
./adbx apps clear com.example.app           # wipe app data
./adbx apps uninstall com.example.app -k    # uninstall keeping data

# ─── permissions ───
./adbx perm audit                           # which apps hold dangerous permissions?
./adbx perm grant com.example.app android.permission.CAMERA
./adbx perm revoke com.example.app android.permission.CAMERA

# ─── activity / intents ───
./adbx activity start -n com.example.app/.MainActivity -W
./adbx activity start -a android.intent.action.VIEW -d https://example.com
./adbx activity broadcast -a com.example.MY_ACTION -e key=value
./adbx activity force-stop com.example.app

# ─── diagnostics ───
./adbx logs --lines 300 --filter ActivityManager
./adbx screenshot shot.png
./adbx screenrecord rec.mp4 --time-limit 10

# ─── multi-device + JSON ───
./adbx --all --json info
./adbx --all apps list --labels --third-party
Interactive menu
sh
./adbx menu
text
  ADBX  ·  Android Operations CLI  ·  v0.1.0
  by gamm3r96

  device  ● emulator-5554
  ──────────────────────────────────────────────────────────

  ╭─ Main Menu ─────────────────────────────────────────────╮
  │ ▸ Device & System                                        │
  │   Applications                                           │
  │   Packages (listings)                                    │
  │   Permissions                                            │
  │   Activity & Services                                    │
  │   Tasks & Stacks                                         │
  │   Users                                                  │
  │   Diagnostics                                            │
  │   Intents → URI                                          │
  │   Danger Zone                                            │
  │   Execute shell command                                  │
  │   Switch device                                          │
  ╰──────────────────────────────────────────────────────────╯

  ↑↓ navigate  ·  ⏎ select  ·  esc back  ·  q quit
Keys: ↑/↓ navigate · Enter select · Esc back · q quit.

Every am and pm subcommand is reachable from the menu. The Danger Zone hosts am hang and am restart behind a confirmation prompt.

Friendly app names
By default, adbx apps list prints package names:

sh
$ ./adbx apps list --third-party
com.instagram.android
com.spotify.music
com.whatsapp
With --labels, it resolves the display name from the APK:

sh
$ ./adbx apps list --labels --third-party
Instagram    com.instagram.android
Spotify      com.spotify.music
WhatsApp     com.whatsapp
How resolution works (in order):

Cache — ~/.cache/adbx/labels.json. Hit = instant.

dumpsys package — parses nonLocalizedLabel=. Fast, works for many apps.

aapt2 dump badging — pulls base.apk and reads application-label:. Universal but slower (one-time per app).

The filter (--filter) matches either label or package name, case-insensitively. Use --refresh-labels after app updates.

Note: aapt2 must be installed for full coverage. If missing, --labels degrades gracefully — apps that can't be resolved fall back to their package name.

Command reference
Device & system
Command	Wraps	Description
adbx devices	adb devices -l	List connected devices
adbx info	getprop	Manufacturer, model, SDK, ABI, build type
adbx battery	dumpsys battery	Battery state
adbx storage	df -h	Filesystem usage
adbx get-config	am get-config	Device configuration
adbx idle-maintenance	am idle-maintenance	Run idle maintenance
adbx screen-compat on|off [PKG]	am screen-compat	Toggle compatibility mode
adbx am-dump [args…]	am dump	Dump activity manager state
Applications
Command	Wraps	Description
adbx apps list [--third-party|--system] [--filter T] [--labels] [--refresh-labels]	pm list packages	List installed packages
adbx apps path PKG	pm path	APK path(s)
adbx apps install PATH [-r] [-t] [-d]	pm install	Install a single APK
adbx apps uninstall PKG [-k]	pm uninstall	Uninstall a package
adbx apps clear PKG	pm clear	Wipe app data
adbx apps enable PKG [--user N]	pm enable	Re-enable a package
adbx apps disable PKG [--user N]	pm disable-user	Disable a package
adbx disable-until-used PKG	pm disable-until-used	Disable until first launch
adbx hide PKG / unhide PKG	pm hide / unhide	Hide / unhide a package
adbx dump-package PKG	pm dump	Dump package state
adbx move-package PKG VOLUME	pm move-package	Move app to storage volume
adbx move-primary-storage VOLUME	pm move-primary-storage	Move primary storage
adbx set-install-location {0,1,2}	pm set-install-location	Default install location
adbx get-install-location	pm get-install-location	Show default install location
adbx set-app-link PKG {always,ask,never,undefined}	pm set-app-link	App-link handling
adbx get-app-link PKG	pm get-app-link	Show app-link handling
Package listings:

Command	Wraps
adbx list-permission-groups	pm list permission-groups
adbx list-permissions [-g] [-f] [-s] [-d] [-u]	pm list permissions
adbx list-instrumentation [TARGET]	pm list instrumentation
adbx list-features	pm list features
adbx list-libraries	pm list libraries
adbx list-users	pm list users
Session install (for split APKs / app bundles):

sh
# 1. Create a session — note the session ID from the output
./adbx session-install create -r -t
# → Success: created install session [1234]

# 2. Write each split into the session
./adbx session-install write 1234 base.apk ./base.apk
./adbx session-install write 1234 split_config.arm64_v8a.apk ./split_config.arm64_v8a.apk

# 3. Commit (or abandon)
./adbx session-install commit 1234
./adbx session-install abandon 1234
Permissions
Command	Wraps	Description
adbx perm list PKG	dumpsys package	Currently granted runtime permissions
adbx perm grant PKG PERM	pm grant	Grant a runtime permission
adbx perm revoke PKG PERM	pm revoke	Revoke a runtime permission
adbx reset-permissions	pm reset-permissions	Reset all permissions to default
adbx perm audit [--all-packages] [--limit N]	mixed	Apps holding dangerous grants
Activity & services
Command	Wraps
adbx activity start [intent flags] [-W] [-S]	am start
adbx activity broadcast -a ACTION [-e KEY=VALUE]…	am broadcast
adbx activity force-stop PKG	am force-stop
adbx startservice [intent flags]	am startservice
adbx stopservice [intent flags]	am stopservice
adbx kill PKG	am kill
adbx kill-all	am kill-all
adbx instrument COMPONENT [-w] [-r] [-e K=V]…	am instrument
adbx monitor [--timeout S]	am monitor
adbx profile start PROC FILE / profile stop [PROC]	am profile
adbx dumpheap PROC FILE [-n]	am dumpheap
adbx set-debug-app PKG [-w] [--persistent]	am set-debug-app
adbx clear-debug-app	am clear-debug-app
adbx to-uri / to-intent-uri / to-app-uri	am to-*-uri
Intent flags (shared by activity start, startservice, stopservice, to-uri, etc.):

text
-n COMPONENT         # e.g. com.example/.MainActivity
-a ACTION            # e.g. android.intent.action.VIEW
-d DATA_URI          # e.g. https://example.com
-t MIME_TYPE         # e.g. text/plain
-c CATEGORY          # repeatable
-e KEY=VALUE         # string extra, repeatable
Tasks & stacks
Command	Wraps
adbx task-list	am task list
adbx stack list	am stack list
adbx stack info ID	am stack info
adbx stack start DISPLAY_ID [intent flags]	am stack start
adbx stack movetask TASK_ID STACK_ID true|false	am stack movetask
adbx stack resize STACK_ID L,T,R,B	am stack resize
adbx lock-task TASK_ID / lock-task-stop	am lock-task
Users
Command	Wraps
adbx list-users	pm list users
adbx switch-user ID	am switch-user
adbx start-user ID	am start-user
adbx stop-user ID	am stop-user
adbx create-user NAME [--profile-of N] [--managed]	pm create-user
adbx remove-user ID	pm remove-user
adbx get-max-users	pm get-max-users
Diagnostics
Command	Description
adbx logs [--lines N] [--filter TAG] [-o FILE]	Dump last N lines of logcat
adbx screenshot PATH	PNG screenshot via exec-out screencap -p
adbx screenrecord PATH [--time-limit S]	MP4 screen recording
adbx exec CMD…	Escape hatch — run any adb shell command
Raw passthrough
adbx exec runs any shell command through adb — useful when a first-class subcommand doesn't cover your case:

sh
./adbx exec getprop ro.build.version.sdk
./adbx exec dumpsys window displays
./adbx exec settings list global
Global flags
All commands accept these before the subcommand:

Flag	Effect
-s SERIAL	Target a specific device
--all	Run against every attached device
--json	Machine-readable JSON output
--version / -V	Print banner and exit
-h / --help	Show help
Auto-selection: with one device attached, -s is optional. With multiple devices, you must pass -s or --all or you get a clear error.

JSON output
Every command supports --json for scripting:

sh
$ ./adbx --json info
{
  "ro.product.manufacturer": "Google",
  "ro.product.model": "Pixel 7",
  "ro.build.version.release": "14",
  ...
}

$ ./adbx --json apps list --labels --third-party
[
  {"label": "Instagram", "package": "com.instagram.android"},
  {"label": "Spotify",   "package": "com.spotify.music"},
  {"label": "WhatsApp",  "package": "com.whatsapp"}
]

$ ./adbx --all --json info
{
  "emulator-5554": { "ro.product.model": "sdk_gphone64_x86_64", ... },
  "R58M12345":     { "ro.product.model": "Pixel 7", ... }
}
Errors are also JSON in --json mode: {"error": "package not found: com.missing"}.

Environment variables
Variable	Effect
ADBX_ADB	Override the adb binary path
ADBX_COLOR	cyan, blue, green, magenta, white — banner color
NO_COLOR	Disable ANSI colors (any value)
TERM=dumb	Disable ANSI colors
ANDROID_HOME / ANDROID_SDK_ROOT	Locate aapt2 for --labels
Exit codes:

Code	Meaning
0	Success
1	Command failed (device error, adb error, handler error)
2	Setup error (no devices, multiple devices without -s, missing adb)
Project layout
text
adbx/
├── adbx                    # Main CLI (~900 lines, stdlib only)
├── adbx_menu.py            # Interactive TUI menu (~750 lines)
├── test_adbx.py            # Base CLI tests (mock adb, no device)
├── test_adbx_labels.py     # Label resolution tests
├── test_adbx_menu.py       # Menu layout + regression tests
├── install.sh              # macOS / Linux dependency installer
├── install.ps1             # Windows dependency installer
├── README.md               # this file
└── LICENSE                 # MIT
The label cache lives at ~/.cache/adbx/labels.json — delete it to force re-resolution.

Development
Run tests
sh
pip install pytest
pytest -q                       # ~34 tests, no device needed
pytest -q -v                    # verbose
pytest -q test_adbx_labels.py   # just label tests
All tests mock subprocess.run, so they pass in CI without adb or a device. Tests cover:

Banner rendering, width uniformity

Device resolution (empty, single, multiple, --all fan-out)

AdbError paths (missing binary, timeout, non-zero exit)

pm list parsing, pm path not-found, install guards

dumpsys grant parsing, perm audit report shape

am start intent assembly (-n, -a, -e KEY=VALUE, -W, -S)

JSON validity on success and error paths

Label resolution: dumpsys NLL, aapt2 fallback, cache hit, filter case-insensitivity

Menu box alignment and Python <3.12 syntax regression

Add a new command
Write h_<name>(args, serial) in adbx — returns anything pretty() can render.

Register it in build_parser() with sp.set_defaults(func=h_<name>).

To expose it in the menu, add a_<name>(serial) to adbx_menu.py and a tuple to the relevant MENUS[...] entry.

The dispatch, JSON output, error handling, and multi-device logic are all generic — you only write the handler and the parser entry.

Limitations & safety
adbx is a legitimate wrapper around documented Android tooling. It does not:

Intercept network traffic

Inject code into apps

Harvest credentials

Spoof notifications or SMS

Privileged commands (am hang, am restart, pm hide, am dumpheap, am profile) require system signature or root on most devices and will fail with a permission error on stock builds. The menu surfaces these errors cleanly rather than crashing.

Multi-user devices: a package may be installed/enabled for only some users. Use --user 0 (or all / current) explicitly when behavior is unexpected.

force-stop vs kill: force-stop terminates the whole package and blocks restart until the user reopens the app; kill only terminates processes that are safe to kill and won't disrupt what the user sees.

Android version drift: pm and am flags vary between Android releases. If a flag looks wrong on your device, run adb shell am help or adb shell pm --help to see the version-specific options.

License
MIT © gamm3r96

See LICENSE for the full text.

Acknowledgements
Built on top of Android Debug Bridge, the Android Activity Manager, and the Android Package Manager.

If adbx saves you time, star the repo ⭐
