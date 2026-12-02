#!/usr/bin/env bash
# install.sh — detect & install adbx dependencies (macOS/Linux)
# Usage:  ./install.sh          # report only
#         ./install.sh --yes    # install what's missing
set -euo pipefail
YES=0
[[ "${1:-}" == "--yes" ]] && YES=1

OS="$(uname -s)"; PKG=""; SUDO=""
if [[ "$OS" == "Darwin" ]]; then
    PKG="brew"
    command -v brew >/dev/null || { echo "Install Homebrew first."; exit 2; }
elif [[ "$OS" == "Linux" ]]; then
    if   command -v apt-get >/dev/null; then PKG="apt";   SUDO="sudo"
    elif command -v dnf     >/dev/null; then PKG="dnf";   SUDO="sudo"
    elif command -v pacman  >/dev/null; then PKG="pacman"; SUDO="sudo"
    elif command -v zypper  >/dev/null; then PKG="zypper"; SUDO="sudo"
    else echo "Unsupported distro."; exit 2
    fi
    [[ "$EUID" -eq 0 ]] && SUDO=""
else
    echo "Use install.ps1 on Windows."; exit 2
fi

have() { command -v "$1" >/dev/null 2>&1; }
ok()   { printf "  \033[32m✓\033[0m %-22s %s\n" "$1" "$2"; }
miss() { printf "  \033[31m✗\033[0m %-22s %s\n" "$1" "$2"; }
warn() { printf "  \033[33m!\033[0m %-22s %s\n" "$1" "$2"; }

declare -a MISSING=()
echo "── adbx dependency check ─────────────────────────────────"

if have python3; then
    PYV=$(python3 -c 'import sys;print("%d.%d"%sys.version_info[:2])')
    if python3 -c 'import sys;exit(0 if sys.version_info>=(3,8) else 1)' 2>/dev/null; then
        ok "python3" "$PYV"
    else
        miss "python3" "$PYV (need ≥3.8)"; MISSING+=("python3")
    fi
else miss "python3" "not found"; MISSING+=("python3"); fi

have adb && ok "adb" "$(adb version | head -1)" || { miss "adb" "not found"; MISSING+=("adb"); }

AAPT=""
if have aapt2; then AAPT="$(command -v aapt2)"; ok "aapt2" "$AAPT"
elif have aapt;  then AAPT="$(command -v aapt)";  warn "aapt" "$AAPT (older)"
elif [[ -n "${ANDROID_HOME:-}" ]] && [[ -d "$ANDROID_HOME/build-tools" ]]; then
    V=$(ls -1 "$ANDROID_HOME/build-tools" | sort -rV | head -n1)
    [[ -x "$ANDROID_HOME/build-tools/$V/aapt2" ]] && AAPT="$ANDROID_HOME/build-tools/$V/aapt2" && ok "aapt2" "$AAPT"
fi
[[ -z "$AAPT" ]] && { miss "aapt2 / aapt" "not found (labels fallback)"; MISSING+=("aapt"); }

have pytest && ok "pytest" "$(pytest --version | head -1)" || { miss "pytest" "not found (tests only)"; MISSING+=("pytest"); }

echo
[[ ${#MISSING[@]} -eq 0 ]] && { echo "✓ Everything present."; exit 0; }
echo "Missing: ${MISSING[*]}"; echo

declare -a CMD=()
add() { CMD+=("$1"); }
in()  { [[ " ${MISSING[*]} " =~ " $1 " ]]; }

if [[ "$PKG" == "brew" ]]; then
    in python3 && add "brew install python@3.11"
    in adb     && add "brew install --cask android-platform-tools"
    in aapt    && add "brew install --cask android-commandlinetools"
    in pytest  && add "python3 -m pip install --user pytest"
elif [[ "$PKG" == "apt" ]]; then
    $SUDO apt-get update -y
    in python3 && add "$SUDO apt-get install -y python3 python3-pip"
    in adb     && add "$SUDO apt-get install -y android-tools-adb"
    in aapt    && add "$SUDO apt-get install -y aapt"
    in pytest  && add "python3 -m pip install --user pytest"
elif [[ "$PKG" == "dnf" ]]; then
    in python3 && add "$SUDO dnf install -y python3 python3-pip"
    in adb     && add "$SUDO dnf install -y android-tools"
    in aapt    && add "$SUDO dnf install -y android-tools"
    in pytest  && add "python3 -m pip install --user pytest"
elif [[ "$PKG" == "pacman" ]]; then
    in python3 && add "$SUDO pacman -S --noconfirm python python-pip"
    in adb     && add "$SUDO pacman -S --noconfirm android-tools"
    in aapt    && add "$SUDO pacman -S --noconfirm android-tools"
    in pytest  && add "python3 -m pip install --user pytest"
elif [[ "$PKG" == "zypper" ]]; then
    in python3 && add "$SUDO zypper install -y python3 python3-pip"
    in adb     && add "$SUDO zypper install -y android-tools"
    in aapt    && add "$SUDO zypper install -y android-tools"
    in pytest  && add "python3 -m pip install --user pytest"
fi

echo "── planned commands ──────────────────────────────────────"
for c in "${CMD[@]}"; do echo "  $ $c"; done
echo
[[ "$YES" -ne 1 ]] && { echo "Dry run — re-run with --yes to execute."; exit 0; }

set +e
for c in "${CMD[@]}"; do echo "▶ $c"; eval "$c" || echo "  (warn: exit $?)"; done
set -e

echo; echo "── verification ──────────────────────────────────────────"
have python3 && ok "python3" "$(python3 --version)"
have adb     && ok "adb"     "$(adb version | head -1)"
have aapt2   && ok "aapt2"   "$(command -v aapt2)"
have pytest  && ok "pytest"  "$(pytest --version | head -1)"
echo; echo "Done. Try: ./adbx banner && ./adbx devices"