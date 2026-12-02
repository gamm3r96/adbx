#!/usr/bin/env python3
"""
adbx — Android operations CLI.
Author: gamm3r96
Version: 0.1.0
License: MIT

A scriptable wrapper around `adb` for device management, app QA, and
authorized security testing. Every subcommand maps to a documented
adb/am/pm operation.

Standard library only. Global flags go BEFORE the subcommand:
    adbx [-s SERIAL | --all] [--json] <command> [args...]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

VERSION = "0.1.0"
AUTHOR = "gamm3r96"
ADB = os.environ.get("ADBX_ADB") or shutil.which("adb") or "adb"

BANNER = r"""
 █████   ██████   ██████   ██   ██
██   ██  ██   ██  ██   ██   ██ ██
███████  ██   ██  ██████     ███
██   ██  ██   ██  ██   ██   ██ ██
██   ██  ██████   ██████   ██   ██
""".strip("\n")

_COLORS = {
    "cyan":    "\033[96m", "blue":    "\033[94m",
    "green":   "\033[92m", "magenta": "\033[95m",
    "white":   "\033[97m",
}


def _supports_color() -> bool:
    return (sys.stdout.isatty()
            and os.environ.get("NO_COLOR") is None
            and os.environ.get("TERM") != "dumb")


def print_banner(color: str | None = None):
    use = color if _supports_color() else None
    code = _COLORS.get(use, "")
    reset = "\033[0m" if code else ""
    for line in BANNER.splitlines():
        print(f"{code}{line}{reset}")
    print()
    print(f"  adbx {VERSION} — Android operations CLI")
    print(f"  by {AUTHOR}")
    print("  " + "─" * 34)
    print()


# ---------------- adb plumbing ---------------- #

class AdbError(RuntimeError):
    pass


def _adb_cmd(serial, args):
    cmd = [ADB]
    if serial:
        cmd += ["-s", serial]
    cmd += args
    return cmd


def run_adb(args, serial=None, timeout=60, binary=False):
    cmd = _adb_cmd(serial, args)
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, text=not binary)
    except FileNotFoundError:
        raise AdbError(f"adb not found (looked for {ADB!r}). Install platform-tools or set ADBX_ADB.")
    except subprocess.TimeoutExpired:
        raise AdbError(f"adb timed out after {timeout}s: {' '.join(cmd)}")
    if p.returncode != 0:
        err = p.stderr.decode(errors="replace") if binary else p.stderr
        raise AdbError((err or f"adb exited {p.returncode}").strip())
    return p


def shell(serial, args, **kw):
    return run_adb(["shell", *args], serial=serial, **kw).stdout


def list_devices():
    out = run_adb(["devices", "-l"]).stdout
    devs = []
    for line in out.splitlines()[1:]:
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        meta = {}
        for tok in parts[2:]:
            if ":" in tok:
                k, v = tok.split(":", 1)
                meta[k] = v
        devs.append({"serial": serial, "state": state, **meta})
    return devs


def resolve_targets(args):
    devs = [d for d in list_devices() if d["state"] == "device"]
    if getattr(args, "all", False):
        if not devs:
            raise AdbError("no devices connected")
        return [d["serial"] for d in devs]
    if getattr(args, "serial", None):
        return [args.serial]
    if not devs:
        raise AdbError("no devices connected")
    if len(devs) == 1:
        return [devs[0]["serial"]]
    raise AdbError(f"multiple devices connected ({len(devs)}); use -s SERIAL or --all")


# ---------------- app label resolution ---------------- #

CACHE_DIR = os.path.expanduser(os.path.join("~", ".cache", "adbx"))
LABEL_CACHE_FILE = os.path.join(CACHE_DIR, "labels.json")


def _find_aapt() -> str | None:
    for name in ("aapt2", "aapt"):
        p = shutil.which(name)
        if p:
            return p
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if sdk:
        base = os.path.join(sdk, "build-tools")
        if os.path.isdir(base):
            for ver in sorted(os.listdir(base), reverse=True):
                for name in ("aapt2", "aapt"):
                    cand = os.path.join(base, ver, name)
                    if os.path.isfile(cand) and os.access(cand, os.X_OK):
                        return cand
    return None


def _load_label_cache() -> dict:
    try:
        with open(LABEL_CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_label_cache(cache: dict) -> None:
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(LABEL_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)
    except OSError:
        pass


def get_app_label(serial, package, cache=None) -> str | None:
    if cache is not None and package in cache:
        return cache[package].get("label")
    try:
        dump = shell(serial, ["dumpsys", "package", package])
        m = re.search(r"nonLocalizedLabel=([^\s]+)", dump)
        if m and m.group(1) not in ("null", ""):
            label = m.group(1)
            if cache is not None:
                cache[package] = {"label": label, "method": "nll"}
            return label
    except AdbError:
        pass
    aapt = _find_aapt()
    if not aapt:
        return None
    try:
        paths_out = shell(serial, ["pm", "path", package])
        paths = [l[len("package:"):].strip()
                 for l in paths_out.splitlines() if l.startswith("package:")]
        if not paths:
            return None
        base_apk = next((p for p in paths if p.endswith("base.apk")), paths[0])
        os.makedirs(CACHE_DIR, exist_ok=True)
        local = os.path.join(CACHE_DIR, f"{package.replace('.', '_')}.apk")
        try:
            run_adb(["pull", base_apk, local], serial=serial, timeout=180)
            p = subprocess.run([aapt, "dump", "badging", local],
                               capture_output=True, text=True, timeout=30)
            m = re.search(r"application-label(?:-[a-z]+)?:'([^']+)'", p.stdout)
            if m:
                label = m.group(1)
                if cache is not None:
                    cache[package] = {"label": label, "method": "aapt"}
                return label
        finally:
            try: os.remove(local)
            except OSError: pass
    except (AdbError, OSError, subprocess.TimeoutExpired):
        pass
    return None


# ---------------- rendering ---------------- #

def pretty(obj, indent=0):
    if (isinstance(obj, list) and obj
            and all(isinstance(i, dict) and "label" in i and "package" in i
                    for i in obj)):
        w = max(len(i["label"]) for i in obj)
        for item in obj:
            print(f"  {item['label']:<{w}}  {item['package']}")
        return
    pad = "  " * indent
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                print(f"{pad}{k}:")
                pretty(v, indent + 1)
            elif isinstance(v, (dict, list)):
                print(f"{pad}{k}: {'{}' if isinstance(v, dict) else '[]'}")
            else:
                print(f"{pad}{k}: {v}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, (dict, list)):
                pretty(item, indent); print()
            else:
                print(f"{pad}{item}")
    else:
        print(f"{pad}{obj}")


# ---------------- device handlers ---------------- #

def h_devices(args, serial):
    return list_devices()


def h_info(args, serial):
    keys = ["ro.product.manufacturer", "ro.product.model", "ro.product.device",
            "ro.build.version.release", "ro.build.version.sdk",
            "ro.build.version.security_patch", "ro.product.cpu.abi",
            "ro.build.type", "ro.debuggable", "ro.serialno"]
    return {k: shell(serial, ["getprop", k]).strip() for k in keys}


def h_battery(args, serial):
    out = shell(serial, ["dumpsys", "battery"])
    d = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            key = k.strip().lower().replace(" ", "_")
            if key:
                d[key] = v.strip()
    return d


def h_storage(args, serial):
    return shell(serial, ["df", "-h"]).rstrip()


# ---------------- apps (pm) ---------------- #

def pm_packages(serial, third_party=False, system=False, filt=None):
    flags = []
    if third_party:
        flags.append("-3")
    if system:
        flags.append("-s")
    out = shell(serial, ["pm", "list", "packages", *flags])
    pkgs = [l[len("package:"):].strip() for l in out.splitlines()
            if l.startswith("package:")]
    if filt:
        pkgs = [p for p in pkgs if filt in p]
    return sorted(pkgs)


def h_apps_list(args, serial):
    labels_wanted = getattr(args, "labels", False)
    refresh = getattr(args, "refresh_labels", False)
    pkgs = pm_packages(serial, args.third_party, args.system, None)
    if not labels_wanted:
        if args.filter:
            pkgs = [p for p in pkgs if args.filter in p]
        return pkgs
    cache = {} if refresh else _load_label_cache()
    out = []
    for p in pkgs:
        label = get_app_label(serial, p, cache) or p
        if args.filter:
            needle = args.filter.lower()
            if needle not in label.lower() and needle not in p.lower():
                continue
        out.append({"label": label, "package": p})
    _save_label_cache(cache)
    out.sort(key=lambda x: x["label"].lower())
    return out


def h_apps_path(args, serial):
    out = shell(serial, ["pm", "path", args.package])
    paths = [l[len("package:"):].strip() for l in out.splitlines()
             if l.startswith("package:")]
    if not paths:
        raise AdbError(f"package not found: {args.package}")
    return paths


def h_apps_install(args, serial):
    if not os.path.isfile(args.path):
        raise AdbError(f"no such file: {args.path}")
    cmd = ["install"]
    if args.reinstall:  cmd.append("-r")
    if args.test:       cmd.append("-t")
    if args.downgrade:  cmd.append("-d")
    cmd.append(os.path.abspath(args.path))
    out = run_adb(cmd, serial=serial, timeout=300).stdout.strip()
    return {"success": "Success" in out, "output": out}


def h_apps_uninstall(args, serial):
    cmd = ["uninstall"]
    if args.keep_data:
        cmd.append("-k")
    cmd.append(args.package)
    out = run_adb(cmd, serial=serial).stdout.strip()
    return {"success": "Success" in out, "output": out}


def h_apps_clear(args, serial):
    return shell(serial, ["pm", "clear", args.package]).strip()


def h_apps_disable(args, serial):
    user = args.user if args.user is not None else 0
    return shell(serial, ["pm", "disable-user", "--user", str(user), args.package]).strip()


def h_apps_enable(args, serial):
    cmd = ["pm", "enable"]
    if args.user is not None:
        cmd += ["--user", str(args.user)]
    cmd.append(args.package)
    return shell(serial, cmd).strip()


# ---------------- permissions ---------------- #

def h_perm_grant(args, serial):
    return shell(serial, ["pm", "grant", args.package, args.permission]).strip()


def h_perm_revoke(args, serial):
    return shell(serial, ["pm", "revoke", args.package, args.permission]).strip()


def h_perm_list(args, serial):
    dump = shell(serial, ["dumpsys", "package", args.package])
    if "Unable to find package" in dump or not dump.strip():
        raise AdbError(f"package not found: {args.package}")
    granted = sorted(set(re.findall(
        r"^\s*(android\.permission\.[A-Za-z0-9_]+): granted=true", dump, re.M)))
    return granted


def get_dangerous_permissions(serial):
    out = shell(serial, ["pm", "list", "permissions", "-d", "-g"])
    return sorted(set(re.findall(
        r"permission:(android\.permission\.[A-Za-z0-9_]+)", out)))


def h_perm_audit(args, serial):
    dangerous = get_dangerous_permissions(serial)
    pkgs = pm_packages(serial, third_party=not args.all_packages)
    if args.limit:
        pkgs = pkgs[: args.limit]
    report = {}
    for p in pkgs:
        dump = shell(serial, ["dumpsys", "package", p])
        held = sorted(perm for perm in dangerous
                      if re.search(rf"^\s*{re.escape(perm)}: granted=true", dump, re.M))
        if held:
            report[p] = held
    return {"dangerous_permissions_available": len(dangerous),
            "apps_with_dangerous_grants": report}


# ---------------- activity (am) ---------------- #

def build_intent(args):
    out = []
    if args.action:  out += ["-a", args.action]
    if args.data:    out += ["-d", args.data]
    if args.mime:    out += ["-t", args.mime]
    for c in (args.category or []):
        out += ["-c", c]
    if args.component: out += ["-n", args.component]
    for kv in (args.extra or []):
        if "=" not in kv:
            raise AdbError(f"--extra must be KEY=VALUE, got {kv!r}")
        k, v = kv.split("=", 1)
        out += ["--es", k, v]
    return out


def h_activity_start(args, serial):
    intent = build_intent(args)
    if not intent:
        raise AdbError("specify -n COMPONENT or -a ACTION")
    cmd = ["am", "start"]
    if args.wait: cmd.append("-W")
    if args.force_stop_first: cmd.append("-S")
    cmd += intent
    return shell(serial, cmd).strip()


def h_activity_broadcast(args, serial):
    cmd = ["am", "broadcast", "-a", args.action]
    for kv in (args.extra or []):
        if "=" not in kv:
            raise AdbError(f"--extra must be KEY=VALUE, got {kv!r}")
        k, v = kv.split("=", 1)
        cmd += ["--es", k, v]
    return shell(serial, cmd).strip()


def h_activity_force_stop(args, serial):
    return shell(serial, ["am", "force-stop", args.package]).strip()


# ---------------- diagnostics ---------------- #

def h_logs(args, serial):
    cmd = ["logcat", "-d", "-t", str(args.lines)]
    if args.filter:
        cmd += ["-s", args.filter]
    out = shell(serial, cmd)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out)
        return {"path": os.path.abspath(args.output), "lines": len(out.splitlines())}
    return out


def h_screenshot(args, serial):
    p = run_adb(["exec-out", "screencap", "-p"], serial=serial, binary=True, timeout=60)
    data = p.stdout
    if not data:
        raise AdbError("screencap returned no data")
    with open(args.path, "wb") as f:
        f.write(data)
    return {"path": os.path.abspath(args.path), "bytes": len(data)}


def h_screenrecord(args, serial):
    remote = "/sdcard/adbx_rec.mp4"
    shell(serial, ["screenrecord", "--time-limit", str(args.time_limit), remote],
          timeout=args.time_limit + 30)
    run_adb(["pull", remote, args.path], serial=serial, timeout=120)
    shell(serial, ["rm", "-f", remote])
    return {"path": os.path.abspath(args.path), "time_limit": args.time_limit}


def h_exec(args, serial):
    if not args.argv_cmd:
        raise AdbError("provide a command, e.g. adbx exec getprop ro.build.version.sdk")
    return shell(serial, args.argv_cmd).rstrip()


def h_banner(args, serial):
    print_banner()
    return None


# ---------------- extended am ---------------- #

def h_am_startservice(args, serial):
    intent = build_intent(args)
    if not intent:
        raise AdbError("specify -n COMPONENT or -a ACTION")
    return shell(serial, ["am", "startservice", *intent]).strip()


def h_am_stopservice(args, serial):
    intent = build_intent(args)
    if not intent:
        raise AdbError("specify -n COMPONENT or -a ACTION")
    return shell(serial, ["am", "stopservice", *intent]).strip()


def h_am_kill(args, serial):
    return shell(serial, ["am", "kill", args.package]).strip()


def h_am_kill_all(args, serial):
    return shell(serial, ["am", "kill-all"]).strip()


def h_am_instrument(args, serial):
    cmd = ["am", "instrument"]
    if args.wait: cmd.append("-w")
    if args.raw:  cmd.append("-r")
    for kv in (args.extra or []):
        if "=" not in kv:
            raise AdbError(f"--extra must be KEY=VALUE, got {kv!r}")
        k, v = kv.split("=", 1)
        cmd += ["-e", k, v]
    cmd.append(args.component)
    return shell(serial, cmd, timeout=600).strip()


def h_am_monitor(args, serial):
    cmd = _adb_cmd(serial, ["shell", "am", "monitor"])
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
        return p.stdout or "(no events)"
    except subprocess.TimeoutExpired as e:
        out = e.stdout or ""
        if isinstance(out, bytes):
            out = out.decode(errors="replace")
        return f"(monitored for {args.timeout}s)\n{out}"


def h_am_profile_start(args, serial):
    return shell(serial, ["am", "profile", "start", args.process, args.output]).strip()


def h_am_profile_stop(args, serial):
    cmd = ["am", "profile", "stop"]
    if args.process:
        cmd.append(args.process)
    return shell(serial, cmd).strip()


def h_am_dumpheap(args, serial):
    cmd = ["am", "dumpheap"]
    if args.native:
        cmd.append("-n")
    cmd += [args.process, args.output]
    return shell(serial, cmd, timeout=300).strip()


def h_am_set_debug_app(args, serial):
    cmd = ["am", "set-debug-app"]
    if args.wait: cmd.append("-w")
    if args.persistent: cmd.append("--persistent")
    cmd.append(args.package)
    return shell(serial, cmd).strip()


def h_am_clear_debug_app(args, serial):
    return shell(serial, ["am", "clear-debug-app"]).strip()


def h_am_hang(args, serial):
    cmd = ["am", "hang"]
    if args.allow_restart:
        cmd.append("--allow-restart")
    try:
        shell(serial, cmd, timeout=10)
        return "returned (device did not hang — likely permission denied)"
    except AdbError as e:
        if "timed out" in str(e):
            return "device hung (recover via hard reboot or watchdog)"
        raise


def h_am_restart(args, serial):
    return shell(serial, ["am", "restart"], timeout=120).strip()


def h_am_idle_maintenance(args, serial):
    return shell(serial, ["am", "idle-maintenance"]).strip()


def h_am_screen_compat(args, serial):
    cmd = ["am", "screen-compat", args.mode]
    if args.package:
        cmd.append(args.package)
    return shell(serial, cmd).strip()


def _am_intent_to_uri(serial, subcmd, args):
    intent = build_intent(args)
    if not intent:
        raise AdbError("specify -n COMPONENT or -a ACTION")
    return shell(serial, ["am", subcmd, *intent]).strip()


def h_am_to_uri(args, serial):        return _am_intent_to_uri(serial, "to-uri", args)
def h_am_to_intent_uri(args, serial): return _am_intent_to_uri(serial, "to-intent-uri", args)
def h_am_to_app_uri(args, serial):    return _am_intent_to_uri(serial, "to-app-uri", args)


def h_am_switch_user(args, serial):
    return shell(serial, ["am", "switch-user", str(args.user_id)]).strip()


def h_am_start_user(args, serial):
    return shell(serial, ["am", "start-user", str(args.user_id)]).strip()


def h_am_stop_user(args, serial):
    return shell(serial, ["am", "stop-user", str(args.user_id)]).strip()


def h_am_stack_list(args, serial):
    return shell(serial, ["am", "stack", "list"]).strip()


def h_am_stack_info(args, serial):
    return shell(serial, ["am", "stack", "info", str(args.stack_id)]).strip()


def h_am_stack_start(args, serial):
    intent = build_intent(args)
    if not intent:
        raise AdbError("specify -n COMPONENT or -a ACTION")
    return shell(serial, ["am", "stack", "start", str(args.display_id), *intent]).strip()


def h_am_stack_movetask(args, serial):
    return shell(serial, ["am", "stack", "movetask",
                          str(args.task_id), str(args.stack_id),
                          str(args.to_top).lower()]).strip()


def h_am_stack_resize(args, serial):
    return shell(serial, ["am", "stack", "resize",
                          str(args.stack_id), args.bounds]).strip()


def h_am_lock_task(args, serial):
    return shell(serial, ["am", "lock-task", str(args.task_id)]).strip()


def h_am_lock_task_stop(args, serial):
    return shell(serial, ["am", "lock-task", "stop"]).strip()


def h_am_get_config(args, serial):
    return shell(serial, ["am", "get-config"]).strip()


def h_am_task_list(args, serial):
    return shell(serial, ["am", "task", "list"]).strip()


def h_am_dump(args, serial):
    return shell(serial, ["am", "dump"] + (args.args or [])).strip()


# ---------------- extended pm ---------------- #

def h_pm_list_permission_groups(args, serial):
    return shell(serial, ["pm", "list", "permission-groups"]).strip()


def h_pm_list_permissions(args, serial):
    cmd = ["pm", "list", "permissions"]
    for flag, on in (("-g", args.group), ("-f", args.full),
                     ("-s", args.short), ("-d", args.dangerous),
                     ("-u", args.user_facing)):
        if on: cmd.append(flag)
    return shell(serial, cmd).strip()


def h_pm_list_instrumentation(args, serial):
    cmd = ["pm", "list", "instrumentation"]
    if args.target: cmd.append(args.target)
    return shell(serial, cmd).strip()


def h_pm_list_features(args, serial):
    return shell(serial, ["pm", "list", "features"]).strip()


def h_pm_list_libraries(args, serial):
    return shell(serial, ["pm", "list", "libraries"]).strip()


def h_pm_list_users(args, serial):
    return shell(serial, ["pm", "list", "users"]).strip()


def h_pm_dump(args, serial):
    return shell(serial, ["pm", "dump", args.package]).strip()


def h_pm_install_create(args, serial):
    cmd = ["pm", "install-create"]
    if args.reinstall: cmd.append("-r")
    if args.test:      cmd.append("-t")
    if args.installer: cmd += ["-i", args.installer]
    return shell(serial, cmd).strip()


def h_pm_install_write(args, serial):
    remote = f"/data/local/tmp/adbx_{args.split_name}"
    run_adb(["push", args.local_path, remote], serial=serial, timeout=300)
    try:
        return shell(serial, ["pm", "install-write", str(args.session_id),
                              args.split_name, remote]).strip()
    finally:
        shell(serial, ["rm", "-f", remote])


def h_pm_install_commit(args, serial):
    return shell(serial, ["pm", "install-commit", str(args.session_id)]).strip()


def h_pm_install_abandon(args, serial):
    return shell(serial, ["pm", "install-abandon", str(args.session_id)]).strip()


def h_pm_disable_until_used(args, serial):
    return shell(serial, ["pm", "disable-until-used", args.package]).strip()


def h_pm_hide(args, serial):
    return shell(serial, ["pm", "hide", args.package]).strip()


def h_pm_unhide(args, serial):
    return shell(serial, ["pm", "unhide", args.package]).strip()


def h_pm_reset_permissions(args, serial):
    return shell(serial, ["pm", "reset-permissions"]).strip()


def h_pm_set_app_link(args, serial):
    return shell(serial, ["pm", "set-app-link", args.package, args.mode]).strip()


def h_pm_get_app_link(args, serial):
    return shell(serial, ["pm", "get-app-link", args.package]).strip()


def h_pm_move_package(args, serial):
    return shell(serial, ["pm", "move-package", args.package, args.volume]).strip()


def h_pm_move_primary_storage(args, serial):
    return shell(serial, ["pm", "move-primary-storage", args.volume]).strip()


def h_pm_set_install_location(args, serial):
    return shell(serial, ["pm", "set-install-location", str(args.location)]).strip()


def h_pm_get_install_location(args, serial):
    return shell(serial, ["pm", "get-install-location"]).strip()


def h_pm_create_user(args, serial):
    cmd = ["pm", "create-user"]
    if args.profile_of is not None:
        cmd += ["--profileOf", str(args.profile_of)]
    if args.managed: cmd.append("--managed")
    cmd.append(args.name)
    return shell(serial, cmd).strip()


def h_pm_remove_user(args, serial):
    return shell(serial, ["pm", "remove-user", str(args.user_id)]).strip()


def h_pm_get_max_users(args, serial):
    return shell(serial, ["pm", "get-max-users"]).strip()


# ---------------- parser ---------------- #

def build_parser():
    p = argparse.ArgumentParser(
        prog="adbx",
        description="Android operations CLI — a scriptable wrapper around adb.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"Author: {AUTHOR}  ·  adbx {VERSION}",
    )
    p.add_argument("-s", "--serial", help="target device serial")
    p.add_argument("--all", action="store_true", help="run against all devices")
    p.add_argument("--json", action="store_true", help="JSON output")
    p.add_argument("--version", "-V", action="store_true", help="print banner and exit")

    def _add_intent_args(sp):
        sp.add_argument("-n", "--component")
        sp.add_argument("-a", "--action")
        sp.add_argument("-d", "--data")
        sp.add_argument("-t", "--mime")
        sp.add_argument("-c", "--category", action="append")
        sp.add_argument("-e", "--extra", action="append", metavar="KEY=VALUE")

    sub = p.add_subparsers(dest="command")

    sp = sub.add_parser("banner"); sp.set_defaults(func=h_banner)
    sp = sub.add_parser("devices"); sp.set_defaults(func=h_devices)
    sp = sub.add_parser("info"); sp.set_defaults(func=h_info)
    sp = sub.add_parser("battery"); sp.set_defaults(func=h_battery)
    sp = sub.add_parser("storage"); sp.set_defaults(func=h_storage)

    # apps
    apps = sub.add_parser("apps")
    asub = apps.add_subparsers(dest="apps_cmd", required=True)
    sp = asub.add_parser("list")
    g = sp.add_mutually_exclusive_group()
    g.add_argument("--third-party", action="store_true")
    g.add_argument("--system", action="store_true")
    sp.add_argument("--filter")
    sp.add_argument("--labels", action="store_true")
    sp.add_argument("--refresh-labels", action="store_true")
    sp.set_defaults(func=h_apps_list)

    sp = asub.add_parser("path"); sp.add_argument("package"); sp.set_defaults(func=h_apps_path)
    sp = asub.add_parser("install")
    sp.add_argument("path")
    sp.add_argument("-r", "--reinstall", action="store_true")
    sp.add_argument("-t", "--test", action="store_true")
    sp.add_argument("-d", "--downgrade", action="store_true")
    sp.set_defaults(func=h_apps_install)
    sp = asub.add_parser("uninstall")
    sp.add_argument("package")
    sp.add_argument("-k", "--keep-data", action="store_true")
    sp.set_defaults(func=h_apps_uninstall)
    sp = asub.add_parser("clear"); sp.add_argument("package"); sp.set_defaults(func=h_apps_clear)
    sp = asub.add_parser("disable")
    sp.add_argument("package"); sp.add_argument("--user", type=int)
    sp.set_defaults(func=h_apps_disable)
    sp = asub.add_parser("enable")
    sp.add_argument("package"); sp.add_argument("--user", type=int)
    sp.set_defaults(func=h_apps_enable)

    # perm
    perm = sub.add_parser("perm")
    psub = perm.add_subparsers(dest="perm_cmd", required=True)
    for name, fn in (("grant", h_perm_grant), ("revoke", h_perm_revoke)):
        sp = psub.add_parser(name)
        sp.add_argument("package"); sp.add_argument("permission")
        sp.set_defaults(func=fn)
    sp = psub.add_parser("list"); sp.add_argument("package"); sp.set_defaults(func=h_perm_list)
    sp = psub.add_parser("audit")
    sp.add_argument("--all-packages", action="store_true")
    sp.add_argument("--limit", type=int)
    sp.set_defaults(func=h_perm_audit)

    # activity
    act = sub.add_parser("activity")
    actsub = act.add_subparsers(dest="activity_cmd", required=True)
    sp = actsub.add_parser("start")
    _add_intent_args(sp)
    sp.add_argument("-W", "--wait", action="store_true")
    sp.add_argument("-S", "--force-stop-first", action="store_true")
    sp.set_defaults(func=h_activity_start)
    sp = actsub.add_parser("broadcast")
    sp.add_argument("-a", "--action", required=True)
    sp.add_argument("-e", "--extra", action="append", metavar="KEY=VALUE")
    sp.set_defaults(func=h_activity_broadcast)
    sp = actsub.add_parser("force-stop")
    sp.add_argument("package"); sp.set_defaults(func=h_activity_force_stop)

    # diagnostics
    sp = sub.add_parser("logs")
    sp.add_argument("--lines", type=int, default=200)
    sp.add_argument("--filter")
    sp.add_argument("-o", "--output")
    sp.set_defaults(func=h_logs)
    sp = sub.add_parser("screenshot"); sp.add_argument("path"); sp.set_defaults(func=h_screenshot)
    sp = sub.add_parser("screenrecord")
    sp.add_argument("path"); sp.add_argument("--time-limit", type=int, default=15)
    sp.set_defaults(func=h_screenrecord)
    sp = sub.add_parser("exec")
    sp.add_argument("argv_cmd", nargs=argparse.REMAINDER)
    sp.set_defaults(func=h_exec)

    # am extended
    sp = sub.add_parser("startservice"); _add_intent_args(sp); sp.set_defaults(func=h_am_startservice)
    sp = sub.add_parser("stopservice");  _add_intent_args(sp); sp.set_defaults(func=h_am_stopservice)
    sp = sub.add_parser("kill"); sp.add_argument("package"); sp.set_defaults(func=h_am_kill)
    sp = sub.add_parser("kill-all"); sp.set_defaults(func=h_am_kill_all)
    sp = sub.add_parser("instrument")
    sp.add_argument("component")
    sp.add_argument("-w", "--wait", action="store_true")
    sp.add_argument("-r", "--raw", action="store_true")
    sp.add_argument("-e", "--extra", action="append", metavar="KEY=VALUE")
    sp.set_defaults(func=h_am_instrument)
    sp = sub.add_parser("monitor")
    sp.add_argument("--timeout", type=int, default=15)
    sp.set_defaults(func=h_am_monitor)
    prof = sub.add_parser("profile")
    psub = prof.add_subparsers(dest="profile_cmd", required=True)
    sp = psub.add_parser("start"); sp.add_argument("process"); sp.add_argument("output")
    sp.set_defaults(func=h_am_profile_start)
    sp = psub.add_parser("stop"); sp.add_argument("process", nargs="?")
    sp.set_defaults(func=h_am_profile_stop)
    sp = sub.add_parser("dumpheap")
    sp.add_argument("process"); sp.add_argument("output")
    sp.add_argument("-n", "--native", action="store_true")
    sp.set_defaults(func=h_am_dumpheap)
    sp = sub.add_parser("set-debug-app")
    sp.add_argument("package")
    sp.add_argument("-w", "--wait", action="store_true")
    sp.add_argument("--persistent", action="store_true")
    sp.set_defaults(func=h_am_set_debug_app)
    sp = sub.add_parser("clear-debug-app"); sp.set_defaults(func=h_am_clear_debug_app)
    sp = sub.add_parser("hang"); sp.add_argument("--allow-restart", action="store_true"); sp.set_defaults(func=h_am_hang)
    sp = sub.add_parser("restart"); sp.set_defaults(func=h_am_restart)
    sp = sub.add_parser("idle-maintenance"); sp.set_defaults(func=h_am_idle_maintenance)
    sp = sub.add_parser("screen-compat")
    sp.add_argument("mode", choices=["on", "off"]); sp.add_argument("package", nargs="?")
    sp.set_defaults(func=h_am_screen_compat)
    for name, fn in (("to-uri", h_am_to_uri),
                     ("to-intent-uri", h_am_to_intent_uri),
                     ("to-app-uri", h_am_to_app_uri)):
        sp = sub.add_parser(name); _add_intent_args(sp); sp.set_defaults(func=fn)
    for name, fn in (("switch-user", h_am_switch_user),
                     ("start-user",  h_am_start_user),
                     ("stop-user",   h_am_stop_user)):
        sp = sub.add_parser(name); sp.add_argument("user_id", type=int); sp.set_defaults(func=fn)
    stack = sub.add_parser("stack")
    ssub = stack.add_subparsers(dest="stack_cmd", required=True)
    sp = ssub.add_parser("list"); sp.set_defaults(func=h_am_stack_list)
    sp = ssub.add_parser("info"); sp.add_argument("stack_id", type=int); sp.set_defaults(func=h_am_stack_info)
    sp = ssub.add_parser("start"); sp.add_argument("display_id", type=int); _add_intent_args(sp); sp.set_defaults(func=h_am_stack_start)
    sp = ssub.add_parser("movetask")
    sp.add_argument("task_id", type=int); sp.add_argument("stack_id", type=int)
    sp.add_argument("to_top", type=lambda x: x.lower() == "true")
    sp.set_defaults(func=h_am_stack_movetask)
    sp = ssub.add_parser("resize"); sp.add_argument("stack_id", type=int); sp.add_argument("bounds"); sp.set_defaults(func=h_am_stack_resize)
    sp = sub.add_parser("lock-task"); sp.add_argument("task_id", type=int); sp.set_defaults(func=h_am_lock_task)
    sp = sub.add_parser("lock-task-stop"); sp.set_defaults(func=h_am_lock_task_stop)
    sp = sub.add_parser("get-config"); sp.set_defaults(func=h_am_get_config)
    sp = sub.add_parser("task-list"); sp.set_defaults(func=h_am_task_list)
    sp = sub.add_parser("am-dump"); sp.add_argument("args", nargs="*"); sp.set_defaults(func=h_am_dump)

    # pm extended
    sp = sub.add_parser("list-permission-groups"); sp.set_defaults(func=h_pm_list_permission_groups)
    sp = sub.add_parser("list-permissions")
    for flag, kw in (("-g", "group"), ("-f", "full"),
                     ("-s", "short"), ("-d", "dangerous"), ("-u", "user_facing")):
        sp.add_argument(flag, dest=kw, action="store_true")
    sp.set_defaults(func=h_pm_list_permissions)
    sp = sub.add_parser("list-instrumentation"); sp.add_argument("target", nargs="?"); sp.set_defaults(func=h_pm_list_instrumentation)
    sp = sub.add_parser("list-features"); sp.set_defaults(func=h_pm_list_features)
    sp = sub.add_parser("list-libraries"); sp.set_defaults(func=h_pm_list_libraries)
    sp = sub.add_parser("list-users"); sp.set_defaults(func=h_pm_list_users)
    sp = sub.add_parser("dump-package"); sp.add_argument("package"); sp.set_defaults(func=h_pm_dump)
    sess = sub.add_parser("session-install")
    ssub = sess.add_subparsers(dest="sess_cmd", required=True)
    sp = ssub.add_parser("create")
    sp.add_argument("-r", "--reinstall", action="store_true")
    sp.add_argument("-t", "--test", action="store_true")
    sp.add_argument("-i", "--installer")
    sp.set_defaults(func=h_pm_install_create)
    sp = ssub.add_parser("write")
    sp.add_argument("session_id", type=int); sp.add_argument("split_name"); sp.add_argument("local_path")
    sp.set_defaults(func=h_pm_install_write)
    sp = ssub.add_parser("commit"); sp.add_argument("session_id", type=int); sp.set_defaults(func=h_pm_install_commit)
    sp = ssub.add_parser("abandon"); sp.add_argument("session_id", type=int); sp.set_defaults(func=h_pm_install_abandon)
    sp = sub.add_parser("hide"); sp.add_argument("package"); sp.set_defaults(func=h_pm_hide)
    sp = sub.add_parser("unhide"); sp.add_argument("package"); sp.set_defaults(func=h_pm_unhide)
    sp = sub.add_parser("disable-until-used"); sp.add_argument("package"); sp.set_defaults(func=h_pm_disable_until_used)
    sp = sub.add_parser("reset-permissions"); sp.set_defaults(func=h_pm_reset_permissions)
    sp = sub.add_parser("set-app-link")
    sp.add_argument("package"); sp.add_argument("mode", choices=["always", "ask", "never", "undefined"])
    sp.set_defaults(func=h_pm_set_app_link)
    sp = sub.add_parser("get-app-link"); sp.add_argument("package"); sp.set_defaults(func=h_pm_get_app_link)
    sp = sub.add_parser("move-package"); sp.add_argument("package"); sp.add_argument("volume"); sp.set_defaults(func=h_pm_move_package)
    sp = sub.add_parser("move-primary-storage"); sp.add_argument("volume"); sp.set_defaults(func=h_pm_move_primary_storage)
    sp = sub.add_parser("set-install-location"); sp.add_argument("location", type=int, choices=[0, 1, 2]); sp.set_defaults(func=h_pm_set_install_location)
    sp = sub.add_parser("get-install-location"); sp.set_defaults(func=h_pm_get_install_location)
    sp = sub.add_parser("create-user")
    sp.add_argument("name"); sp.add_argument("--profile-of", type=int); sp.add_argument("--managed", action="store_true")
    sp.set_defaults(func=h_pm_create_user)
    sp = sub.add_parser("remove-user"); sp.add_argument("user_id", type=int); sp.set_defaults(func=h_pm_remove_user)
    sp = sub.add_parser("get-max-users"); sp.set_defaults(func=h_pm_get_max_users)

    # menu (optional — wired in by adbx_menu.py if present)
    try:
        from adbx_menu import run_menu as _run_menu
        def h_menu(args, serial):
            _run_menu(default_serial=getattr(args, "serial", None))
            return None
        sp = sub.add_parser("menu"); sp.set_defaults(func=h_menu)
        p._adbx_menu = True
    except ImportError:
        pass

    return p


# ---------------- main ---------------- #

def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.command:
        print_banner(); parser.print_usage(); return 0

    if args.version or args.command == "banner":
        print_banner(); return 0

    if args.func is h_devices:
        try:
            devs = list_devices()
        except AdbError as e:
            print(f"adbx: {e}", file=sys.stderr); return 2
        if args.json:
            print(json.dumps(devs, indent=2)); return 0
        if not devs:
            print("no devices/emulators found"); return 1
        for d in devs:
            extra = " ".join(f"{k}={v}" for k, v in d.items()
                             if k not in ("serial", "state"))
            print(f"{d['serial']}\t{d['state']}" + (f"\t{extra}" if extra else ""))
        return 0

    # `menu` handles its own target — run before resolve_targets
    if args.command == "menu":
        try:
            args.func(args, getattr(args, "serial", None))
        except AdbError as e:
            print(f"adbx: {e}", file=sys.stderr); return 2
        return 0

    try:
        targets = resolve_targets(args)
    except AdbError as e:
        print(f"adbx: {e}", file=sys.stderr); return 2

    results = {}
    ok = True
    for s in targets:
        try:
            results[s] = args.func(args, s)
        except AdbError as e:
            results[s] = {"error": str(e)}; ok = False

    if args.json:
        data = results[targets[0]] if len(targets) == 1 else results
        print(json.dumps(data, indent=2, default=str))
    else:
        multi = len(targets) > 1
        for i, s in enumerate(targets):
            r = results[s]
            if multi:
                if i: print()
                print(f"== {s} ==")
            if r is None:
                pass
            elif isinstance(r, dict) and "error" in r:
                print(f"error: {r['error']}", file=sys.stderr)
            else:
                pretty(r)

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())