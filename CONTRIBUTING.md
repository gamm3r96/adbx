# Contributing to adbx

Thanks for considering a contribution. `adbx` is a small tool with a narrow
scope — legitimate wrapping of `adb` / `am` / `pm` for device management, app
QA, and authorized security testing. Contributions that expand that scope
responsibly are welcome.

---

## Before you open an issue

- **Check the README** — the full command reference is there, including
  privileged-command notes and known limitations.
- **Run `adb shell am help` / `adb shell pm --help`** — `am` and `pm` flag
  syntax varies between Android releases. If a subcommand fails on your
  device, paste both the `adbx` output and the relevant help text.
- **Try `--help` on the specific subcommand** first.

---

## Ways to contribute

| Contribution | Notes |
|---|---|
| Bug reports | Include OS, Python version, `adb version`, device model + Android version, and the exact command + output |
| Feature requests | Explain the use case, not just the feature. Show the `adb`/`am`/`pm` command you'd otherwise run manually |
| New subcommands | Only if there's a real `adb`/`am`/`pm` primitive behind them — `adbx` doesn't invent behavior |
| Menu actions | New actions must reuse an existing `adbx.h_*` handler. Never duplicate logic |
| Tests | Always welcome. See [Writing tests](#writing-tests) below |
| Docs | The README is the primary doc; improvements to the command reference or examples are valuable |
| Installer improvements | New distros / package managers, or safer detection logic |

**Not accepted** (out of scope by design):

- Traffic interception, proxy injection, or TLS MITM
- Credential capture, phishing templates, or notification/SMS spoofing
- APK code injection or hooking without explicit user-supplied Frida/objection config
- Anything that targets users rather than apps
- Any feature whose primary use is deception

If your PR looks like one of the above, it will be closed with an explanation.
Nothing personal — it's a scope boundary.

---

## Development setup

```sh
# fork and clone
git clone https://github.com/<your-username>/adbx.git
cd adbx

# run the test suite (no device needed — tests mock subprocess.run)
python3 -m pip install --user pytest
pytest -q

# smoke-test with a device or emulator attached
adb devices
./adbx banner
./adbx info
./adbx menu