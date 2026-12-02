#!/usr/bin/env python3
"""
adbx_menu.py — interactive TUI menu for adbx.
Author: gamm3r96

Requires adbx.py in same directory (or PYTHONPATH). Arrow-key navigation.
"""

from __future__ import annotations

import argparse
import os
import re
import select
import sys
import tty
import termios

import adbx


class C:
    RESET = "\033[0m"; BOLD = "\033[1m"; DIM = "\033[2m"
    RED = "\033[91m"; GREEN = "\033[92m"; YELLOW = "\033[93m"
    BLUE = "\033[94m"; MAGENTA = "\033[95m"; CYAN = "\033[96m"
    WHITE = "\033[97m"; GRAY = "\033[90m"


_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def _use_color() -> bool:
    return (sys.stdout.isatty()
            and os.environ.get("NO_COLOR") is None
            and os.environ.get("TERM") != "dumb")


def c(color: str, text: str) -> str:
    return f"{color}{text}{C.RESET}" if _use_color() else text


def _vlen(s: str) -> int:
    return len(_ANSI_RE.sub("", s))


WIDTH = 64
BOX_INNER = WIDTH - 2
ROW_INNER = WIDTH - 4


def _clear():
    sys.stdout.write("\033[H\033[2J"); sys.stdout.flush()


def _hide_cursor():
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25l"); sys.stdout.flush()


def _show_cursor():
    if sys.stdout.isatty():
        sys.stdout.write("\033[?25h"); sys.stdout.flush()


def _header(serial):
    status = (f"{c(C.GREEN, '●')} {c(C.WHITE, serial)}"
              if serial else f"{c(C.RED, '○')} no device")
    return "\n".join([
        f"  {c(C.CYAN + C.BOLD, 'ADBX')}  {c(C.GRAY, '·')}  "
        f"Android Operations CLI  {c(C.GRAY, '·')}  v{adbx.VERSION}",
        f"  {c(C.GRAY, 'by ' + adbx.AUTHOR)}",
        "",
        f"  device  {status}",
        c(C.GRAY, "  " + "─" * (WIDTH - 2)),
    ])


def _box_top(title: str) -> str:
    head = f"─ {title} "
    head += "─" * max(0, BOX_INNER - _vlen(head))
    return f"╭{head}╮"


def _box_bottom() -> str:
    return f"╰{'─' * BOX_INNER}╯"


def _box_row(content: str, selected: bool) -> str:
    prefix = "▸ " if selected else "  "
    full = f"{prefix}{content}"
    pad = " " * max(0, ROW_INNER - _vlen(full))
    if selected:
        return f"│ {c(C.CYAN + C.BOLD, full)}{pad} │"
    return f"│ {full}{pad} │"


class KeyReader:
    def __init__(self):
        self.is_unix = os.name == "posix"
        self.is_windows = os.name == "nt"
        self.fd = sys.stdin.fileno() if self.is_unix else None
        self.saved = None

    def __enter__(self):
        if self.is_unix:
            self.saved = termios.tcgetattr(self.fd)
            tty.setraw(self.fd)
        _hide_cursor(); return self

    def __exit__(self, *exc):
        _show_cursor()
        if self.is_unix and self.saved is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)

    def suspend(self):
        _show_cursor()
        if self.is_unix and self.saved is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.saved)

    def resume(self):
        if self.is_unix and self.saved is not None:
            tty.setraw(self.fd)
        _hide_cursor()

    def read_key(self) -> str:
        if self.is_unix: return self._read_unix()
        if self.is_windows: return self._read_windows()
        return "OTHER"

    def _read_unix(self) -> str:
        ch = sys.stdin.read(1)
        if ch == "\x1b":
            r, _, _ = select.select([self.fd], [], [], 0.05)
            if not r: return "ESC"
            ch2 = sys.stdin.read(1)
            if ch2 == "[":
                ch3 = sys.stdin.read(1)
                return {"A": "UP", "B": "DOWN", "C": "RIGHT", "D": "LEFT"}.get(ch3, "OTHER")
            return "ESC"
        if ch in ("\r", "\n"): return "ENTER"
        if ch == "\x03": return "CTRL-C"
        if ch == "\x04": return "CTRL-D"
        if ch in ("q", "Q"): return "QUIT"
        return "OTHER"

    def _read_windows(self) -> str:
        import msvcrt
        ch = msvcrt.getch()
        if ch in (b"\x00", b"\xe0"):
            ch2 = msvcrt.getch()
            return {b"H": "UP", b"P": "DOWN"}.get(ch2, "OTHER")
        if ch == b"\r": return "ENTER"
        if ch == b"\x03": return "CTRL-C"
        if ch == b"\x04": return "CTRL-D"
        if ch in (b"q", b"Q"): return "QUIT"
        return "OTHER"


def prompt(msg, default=""):
    tail = f" {c(C.GRAY, '[' + default + ']')}" if default else ""
    try:
        raw = input(f"  {c(C.CYAN, '›')} {msg}{tail}: ").strip()
    except EOFError:
        raise KeyboardInterrupt
    return raw or (default or "")


def confirm(msg, default=False):
    suffix = "[Y/n]" if default else "[y/N]"
    try:
        raw = input(f"  {c(C.CYAN, '?')} {msg} {c(C.GRAY, suffix)}: ").strip().lower()
    except EOFError:
        raise KeyboardInterrupt
    return default if not raw else raw in ("y", "yes")


def prompt_int(msg, default=""):
    raw = prompt(msg, default)
    try:
        return int(raw)
    except ValueError:
        return default


def render(result):
    if result is None: return
    if isinstance(result, dict) and "error" in result:
        print(f"  {c(C.RED, '✗')} {result['error']}"); return
    if isinstance(result, dict) and "success" in result:
        mark = c(C.GREEN, "✓") if result["success"] else c(C.RED, "✗")
        print(f"  {mark} {'Success' if result['success'] else 'Failed'}")
        if result.get("output"):
            print(f"    {c(C.GRAY, result['output'])}")
        return
    if (isinstance(result, list) and result
            and all(isinstance(i, dict) and "label" in i and "package" in i
                    for i in result)):
        w = max(len(i["label"]) for i in result)
        for item in result:
            print(f"  {item['label']:<{w}}  {c(C.GRAY, item['package'])}")
        return
    adbx.pretty(result)


def run_action(serial, fn, *a, **kw):
    try:
        render(fn(*a, **kw))
    except adbx.AdbError as e:
        print(f"\n  {c(C.RED, '✗')} {e}")


def NS(**kw): return argparse.Namespace(**kw)


def _prompt_extras():
    extras = []
    while True:
        kv = prompt("Extra KEY=VALUE (blank to finish)")
        if not kv: break
        if "=" not in kv:
            print(f"  {c(C.RED, '✗')} must be KEY=VALUE"); continue
        extras.append(kv)
    return extras or None


def _prompt_intent():
    return NS(
        component=prompt("Component (-n)") or None,
        action=prompt("Action (-a)") or None,
        data=prompt("Data URI (-d)") or None,
        mime=prompt("MIME (-t)") or None,
        category=None,
        extra=_prompt_extras(),
    )


def pick_app(serial, title="Select app"):
    try:
        pkgs = adbx.pm_packages(serial, third_party=True)
    except adbx.AdbError as e:
        print(f"\n  {c(C.RED, '✗')} {e}"); return None
    if not pkgs:
        return prompt(title + " (package name)")
    cache = adbx._load_label_cache()
    labeled = [(adbx.get_app_label(serial, p, cache) or p, p) for p in pkgs]
    adbx._save_label_cache(cache)
    labeled.sort(key=lambda x: x[0].lower())
    print()
    print(f"  {c(C.GRAY, 'Enter a number, or type a package name')}\n")
    w = max(len(l) for l, _ in labeled)
    for i, (label, pkg) in enumerate(labeled, 1):
        print(f"  {c(C.WHITE, f'{i:>2}')}.  {label:<{w}}  {c(C.GRAY, pkg)}")
    print()
    try:
        raw = prompt(title)
    except (EOFError, KeyboardInterrupt):
        return None
    if not raw: return None
    if raw.isdigit():
        idx = int(raw) - 1
        if 0 <= idx < len(labeled):
            return labeled[idx][1]
        return None
    return raw


# ---- actions ---- #

def a_info(s):       run_action(s, adbx.h_info, NS(), s)
def a_battery(s):    run_action(s, adbx.h_battery, NS(), s)
def a_storage(s):    run_action(s, adbx.h_storage, NS(), s)
def a_get_config(s): run_action(s, adbx.h_am_get_config, NS(), s)
def a_idle_maint(s): run_action(s, adbx.h_am_idle_maintenance, NS(), s)

def a_am_dump(s):
    args = prompt("Extra args (blank for default)")
    run_action(s, adbx.h_am_dump, NS(args=args.split() if args else []), s)

def _a_screen_compat(s, mode):
    pkg = prompt("Package (blank = all)")
    run_action(s, adbx.h_am_screen_compat,
               NS(mode=mode, package=pkg or None), s)

def a_screen_compat_on(s):  _a_screen_compat(s, "on")
def a_screen_compat_off(s): _a_screen_compat(s, "off")


def a_apps_list(s):
    third = confirm("Third-party only?", default=True)
    filt = prompt("Filter (label or package)")
    run_action(s, adbx.h_apps_list,
               NS(third_party=third, system=False, filter=filt or None,
                  labels=True, refresh_labels=False), s)

def a_apps_install(s):
    path = prompt("APK path")
    if not path: return
    reinstall = confirm("Keep data (-r)?", default=True)
    test = confirm("Allow test (-t)?", default=False)
    down = confirm("Allow downgrade (-d)?", default=False)
    run_action(s, adbx.h_apps_install,
               NS(path=path, reinstall=reinstall, test=test, downgrade=down), s)

def a_apps_uninstall(s):
    pkg = pick_app(s, "Uninstall which app?")
    if not pkg: return
    keep = confirm("Keep data (-k)?", default=False)
    run_action(s, adbx.h_apps_uninstall, NS(package=pkg, keep_data=keep), s)

def a_apps_clear(s):
    pkg = pick_app(s, "Clear data for which app?")
    if pkg and confirm(f"Wipe all data for {pkg}?"):
        run_action(s, adbx.h_apps_clear, NS(package=pkg), s)

def a_apps_enable(s):
    pkg = pick_app(s, "Enable which app?")
    if pkg: run_action(s, adbx.h_apps_enable, NS(package=pkg, user=None), s)

def a_apps_disable(s):
    pkg = pick_app(s, "Disable which app?")
    if pkg and confirm(f"Disable {pkg}?"):
        run_action(s, adbx.h_apps_disable, NS(package=pkg, user=0), s)

def a_apps_disable_user(s):
    pkg = pick_app(s, "Disable for user — app?")
    if not pkg: return
    uid = prompt_int("User ID", "0")
    run_action(s, adbx.h_apps_disable, NS(package=pkg, user=uid), s)

def a_apps_disable_until_used(s):
    pkg = pick_app(s, "Disable until used — app?")
    if pkg: run_action(s, adbx.h_pm_disable_until_used, NS(package=pkg), s)

def a_apps_hide(s):
    pkg = pick_app(s, "Hide which app?")
    if pkg: run_action(s, adbx.h_pm_hide, NS(package=pkg), s)

def a_apps_unhide(s):
    pkg = pick_app(s, "Unhide which app?")
    if pkg: run_action(s, adbx.h_pm_unhide, NS(package=pkg), s)

def a_apps_path(s):
    pkg = pick_app(s, "APK path for which app?")
    if pkg: run_action(s, adbx.h_apps_path, NS(package=pkg), s)

def a_apps_dump(s):
    pkg = pick_app(s, "Dump which app?")
    if pkg: run_action(s, adbx.h_pm_dump, NS(package=pkg), s)

def a_apps_move_package(s):
    pkg = pick_app(s, "Move which app?")
    if not pkg: return
    vol = prompt("Volume (internal or UUID)", "internal")
    run_action(s, adbx.h_pm_move_package, NS(package=pkg, volume=vol), s)

def a_apps_move_primary(s):
    vol = prompt("Volume (internal or UUID)", "internal")
    run_action(s, adbx.h_pm_move_primary_storage, NS(volume=vol), s)

def a_apps_set_install_loc(s):
    loc = prompt("Location (0=auto 1=internal 2=external)", "0")
    if loc in ("0", "1", "2"):
        run_action(s, adbx.h_pm_set_install_location, NS(location=int(loc)), s)

def a_apps_get_install_loc(s):
    run_action(s, adbx.h_pm_get_install_location, NS(), s)

def a_apps_set_app_link(s):
    pkg = pick_app(s, "Set app link — app?")
    if not pkg: return
    mode = prompt("Mode (always|ask|never|undefined)", "ask")
    if mode in ("always", "ask", "never", "undefined"):
        run_action(s, adbx.h_pm_set_app_link, NS(package=pkg, mode=mode), s)

def a_apps_get_app_link(s):
    pkg = pick_app(s, "Get app link — app?")
    if pkg: run_action(s, adbx.h_pm_get_app_link, NS(package=pkg), s)


def a_pm_list_pkg(s):
    third = confirm("Third-party only?", default=False)
    system = confirm("System only?", default=False) if not third else False
    filt = prompt("Filter (label or package)")
    run_action(s, adbx.h_apps_list,
               NS(third_party=third, system=system, filter=filt or None,
                  labels=True, refresh_labels=False), s)

def a_pm_list_perm_groups(s): run_action(s, adbx.h_pm_list_permission_groups, NS(), s)

def a_pm_list_perms(s):
    run_action(s, adbx.h_pm_list_permissions,
               NS(group=confirm("-g group?", default=False),
                  full=confirm("-f full?", default=False),
                  short=confirm("-s short?", default=False),
                  dangerous=confirm("-d dangerous only?", default=False),
                  user_facing=confirm("-u user-facing only?", default=False)), s)

def a_pm_list_instr(s):
    tgt = prompt("Target package (blank = all)")
    run_action(s, adbx.h_pm_list_instrumentation, NS(target=tgt or None), s)

def a_pm_list_features(s):  run_action(s, adbx.h_pm_list_features, NS(), s)
def a_pm_list_libraries(s): run_action(s, adbx.h_pm_list_libraries, NS(), s)
def a_pm_list_users(s):     run_action(s, adbx.h_pm_list_users, NS(), s)


def a_session_create(s):
    run_action(s, adbx.h_pm_install_create,
               NS(reinstall=confirm("Keep data (-r)?", default=True),
                  test=confirm("Allow test (-t)?", default=False),
                  installer=prompt("Installer package (-i, blank skip)") or None), s)

def a_session_write(s):
    sid = prompt_int("Session ID")
    if not sid: return
    split = prompt("Split name", "base.apk")
    local = prompt("Local APK path")
    if not local: return
    run_action(s, adbx.h_pm_install_write,
               NS(session_id=sid, split_name=split, local_path=local), s)

def a_session_commit(s):
    sid = prompt_int("Session ID")
    if sid: run_action(s, adbx.h_pm_install_commit, NS(session_id=sid), s)

def a_session_abandon(s):
    sid = prompt_int("Session ID")
    if sid: run_action(s, adbx.h_pm_install_abandon, NS(session_id=sid), s)


def a_perm_list(s):
    pkg = pick_app(s, "Permissions for which app?")
    if pkg: run_action(s, adbx.h_perm_list, NS(package=pkg), s)

def a_perm_grant(s):
    pkg = pick_app(s, "Grant permission — app?")
    if not pkg: return
    perm = prompt("Permission", "android.permission.CAMERA")
    run_action(s, adbx.h_perm_grant, NS(package=pkg, permission=perm), s)

def a_perm_revoke(s):
    pkg = pick_app(s, "Revoke permission — app?")
    if not pkg: return
    perm = prompt("Permission", "android.permission.CAMERA")
    run_action(s, adbx.h_perm_revoke, NS(package=pkg, permission=perm), s)

def a_perm_reset(s):
    if confirm("Reset ALL runtime permissions on the device?"):
        run_action(s, adbx.h_pm_reset_permissions, NS(), s)

def a_perm_audit(s):
    allp = confirm("Include system packages?", default=False)
    lim = prompt_int("Scan limit (0 = no limit)", "0") or None
    run_action(s, adbx.h_perm_audit, NS(all_packages=allp, limit=lim), s)


def a_act_start(s):
    ns = _prompt_intent()
    if not (ns.component or ns.action):
        print(f"\n  {c(C.RED, '✗')} need -n or -a"); return
    ns.wait = confirm("Wait for launch (-W)?", default=True)
    ns.force_stop_first = confirm("Force-stop first (-S)?", default=False)
    run_action(s, adbx.h_activity_start, ns, s)

def a_act_startservice(s):
    ns = _prompt_intent()
    if not (ns.component or ns.action):
        print(f"\n  {c(C.RED, '✗')} need -n or -a"); return
    run_action(s, adbx.h_am_startservice, ns, s)

def a_act_stopservice(s):
    ns = _prompt_intent()
    if not (ns.component or ns.action):
        print(f"\n  {c(C.RED, '✗')} need -n or -a"); return
    run_action(s, adbx.h_am_stopservice, ns, s)

def a_act_broadcast(s):
    action = prompt("Broadcast action")
    if not action: return
    run_action(s, adbx.h_activity_broadcast,
               NS(action=action, extra=_prompt_extras()), s)

def a_act_force_stop(s):
    pkg = pick_app(s, "Force-stop which app?")
    if pkg and confirm(f"Force-stop {pkg}?"):
        run_action(s, adbx.h_activity_force_stop, NS(package=pkg), s)

def a_act_kill(s):
    pkg = pick_app(s, "Kill which app?")
    if pkg: run_action(s, adbx.h_am_kill, NS(package=pkg), s)

def a_act_kill_all(s):
    if confirm("Kill all background processes?"):
        run_action(s, adbx.h_am_kill_all, NS(), s)

def a_act_instrument(s):
    comp = prompt("Component (pkg/runner.Class)")
    if not comp: return
    run_action(s, adbx.h_am_instrument,
               NS(component=comp,
                  wait=confirm("Wait (-w)?", default=True),
                  raw=confirm("Raw (-r)?", default=False),
                  extra=_prompt_extras()), s)

def a_act_profile_start(s):
    proc = prompt("Process name or PID")
    if not proc: return
    out = prompt("Output file", "/data/local/tmp/adbx.trace")
    run_action(s, adbx.h_am_profile_start, NS(process=proc, output=out), s)

def a_act_profile_stop(s):
    proc = prompt("Process (blank = all)")
    run_action(s, adbx.h_am_profile_stop, NS(process=proc or None), s)

def a_act_dumpheap(s):
    proc = prompt("Process name or PID")
    if not proc: return
    out = prompt("Output file", "/data/local/tmp/adbx.hprof")
    native = confirm("Native heap (-n)?", default=False)
    run_action(s, adbx.h_am_dumpheap,
               NS(process=proc, output=out, native=native), s)

def a_act_set_debug(s):
    pkg = prompt("Package")
    if not pkg: return
    run_action(s, adbx.h_am_set_debug_app,
               NS(package=pkg,
                  wait=confirm("Wait for debugger (-w)?", default=False),
                  persistent=confirm("Persistent?", default=False)), s)

def a_act_clear_debug(s):
    run_action(s, adbx.h_am_clear_debug_app, NS(), s)


def a_task_list(s):  run_action(s, adbx.h_am_task_list, NS(), s)
def a_stack_list(s): run_action(s, adbx.h_am_stack_list, NS(), s)

def a_stack_info(s):
    sid = prompt_int("Stack ID")
    if sid: run_action(s, adbx.h_am_stack_info, NS(stack_id=sid), s)

def a_stack_start(s):
    did = prompt_int("Display ID", "0")
    ns = _prompt_intent()
    if not (ns.component or ns.action):
        print(f"\n  {c(C.RED, '✗')} need -n or -a"); return
    ns.display_id = did
    run_action(s, adbx.h_am_stack_start, ns, s)

def a_stack_movetask(s):
    tid = prompt_int("Task ID"); sid = prompt_int("Stack ID")
    if not (tid and sid): return
    run_action(s, adbx.h_am_stack_movetask,
               NS(task_id=tid, stack_id=sid,
                  to_top=confirm("Move to top?", default=True)), s)

def a_stack_resize(s):
    sid = prompt_int("Stack ID")
    if sid:
        run_action(s, adbx.h_am_stack_resize,
                   NS(stack_id=sid,
                      bounds=prompt("Bounds L,T,R,B", "0,0,1080,1920")), s)

def a_lock_task(s):
    tid = prompt_int("Task ID")
    if tid: run_action(s, adbx.h_am_lock_task, NS(task_id=tid), s)

def a_lock_task_stop(s): run_action(s, adbx.h_am_lock_task_stop, NS(), s)


def a_am_switch_user(s):
    uid = prompt_int("User ID")
    if uid: run_action(s, adbx.h_am_switch_user, NS(user_id=uid), s)

def a_am_start_user(s):
    uid = prompt_int("User ID")
    if uid: run_action(s, adbx.h_am_start_user, NS(user_id=uid), s)

def a_am_stop_user(s):
    uid = prompt_int("User ID")
    if uid: run_action(s, adbx.h_am_stop_user, NS(user_id=uid), s)

def a_pm_create_user(s):
    name = prompt("User name")
    if not name: return
    run_action(s, adbx.h_pm_create_user,
               NS(name=name,
                  profile_of=prompt_int("Profile-of user ID (0 = none)", "0") or None,
                  managed=confirm("Managed profile?", default=False)), s)

def a_pm_remove_user(s):
    uid = prompt_int("User ID")
    if uid and confirm(f"Remove user {uid}?"):
        run_action(s, adbx.h_pm_remove_user, NS(user_id=uid), s)

def a_pm_get_max_users(s): run_action(s, adbx.h_pm_get_max_users, NS(), s)


def a_logs(s):
    run_action(s, adbx.h_logs,
               NS(lines=prompt_int("Lines", "200") or 200,
                  filter=prompt("Tag filter (blank = all)") or None,
                  output=None), s)

def a_monitor(s):
    run_action(s, adbx.h_am_monitor,
               NS(timeout=prompt_int("Duration (seconds)", "15") or 15), s)

def a_screenshot(s):
    path = prompt("Save PNG to", "screenshot.png")
    if path: run_action(s, adbx.h_screenshot, NS(path=path), s)

def a_screenrecord(s):
    path = prompt("Save MP4 to", "record.mp4")
    if not path: return
    run_action(s, adbx.h_screenrecord,
               NS(path=path, time_limit=prompt_int("Seconds (max 180)", "15") or 15), s)


def _intent_to_uri(s, fn, name):
    ns = _prompt_intent()
    if not (ns.component or ns.action):
        print(f"\n  {c(C.RED, '✗')} need -n or -a"); return
    run_action(s, fn, ns, s)

def a_to_uri(s):        _intent_to_uri(s, adbx.h_am_to_uri,        "to-uri")
def a_to_intent_uri(s): _intent_to_uri(s, adbx.h_am_to_intent_uri, "to-intent-uri")
def a_to_app_uri(s):    _intent_to_uri(s, adbx.h_am_to_app_uri,    "to-app-uri")


def a_exec(s):
    cmd = prompt("adb shell command")
    if cmd: run_action(s, adbx.h_exec, NS(argv_cmd=cmd.split()), s)


def a_danger_hang(s):
    print(f"\n  {c(C.RED + C.BOLD, '⚠ WARNING')}  `am hang` will freeze the device.")
    allow = confirm("Allow watchdog restart?", default=True)
    if confirm("Really hang?"):
        run_action(s, adbx.h_am_hang, NS(allow_restart=allow), s)

def a_danger_restart(s):
    print(f"\n  {c(C.RED + C.BOLD, '⚠ WARNING')}  `am restart` restarts user-space.")
    if confirm("Really restart?"):
        run_action(s, adbx.h_am_restart, NS(), s)


MENUS = {
    "main": ("Main Menu", [
        ("Device & System",      "menu:device"),
        ("Applications",         "menu:apps"),
        ("Packages (listings)",  "menu:packages"),
        ("Permissions",          "menu:perm"),
        ("Activity & Services",  "menu:activity"),
        ("Tasks & Stacks",       "menu:tasks"),
        ("Users",                "menu:users"),
        ("Diagnostics",          "menu:diag"),
        ("Intents → URI",        "menu:intents"),
        (c(C.RED, "Danger Zone"),"menu:danger"),
        ("Execute shell command", a_exec),
        ("Switch device",        "switch_device"),
    ]),
    "device": ("Device & System", [
        ("Device info",                  a_info),
        ("Battery status",               a_battery),
        ("Storage usage",                a_storage),
        ("Get configuration (am)",       a_get_config),
        ("Run idle maintenance (am)",    a_idle_maint),
        ("Screen compat: on (am)",       a_screen_compat_on),
        ("Screen compat: off (am)",      a_screen_compat_off),
        ("Dump activity manager (am)",   a_am_dump),
    ]),
    "apps": ("Applications", [
        ("Install APK (pm install)",     a_apps_install),
        ("Session install",              "menu:session"),
        ("Uninstall package (pm)",       a_apps_uninstall),
        ("Clear app data (pm clear)",    a_apps_clear),
        ("Enable package (pm)",          a_apps_enable),
        ("Disable package (pm)",         a_apps_disable),
        ("Disable for user (pm)",        a_apps_disable_user),
        ("Disable until used (pm)",      a_apps_disable_until_used),
        ("Hide package (pm)",            a_apps_hide),
        ("Unhide package (pm)",          a_apps_unhide),
        ("Show APK path (pm)",           a_apps_path),
        ("Dump package (pm)",            a_apps_dump),
        ("Move package (pm)",            a_apps_move_package),
        ("Move primary storage (pm)",    a_apps_move_primary),
        ("Set install location (pm)",    a_apps_set_install_loc),
        ("Get install location (pm)",    a_apps_get_install_loc),
        ("Set app link (pm)",            a_apps_set_app_link),
        ("Get app link (pm)",            a_apps_get_app_link),
    ]),
    "session": ("Session Install", [
        ("Create  (install-create)",  a_session_create),
        ("Write   (install-write)",   a_session_write),
        ("Commit  (install-commit)",  a_session_commit),
        ("Abandon (install-abandon)", a_session_abandon),
    ]),
    "packages": ("Package Listings", [
        ("List packages (pm)",           a_pm_list_pkg),
        ("List permission groups (pm)",  a_pm_list_perm_groups),
        ("List permissions (pm)",        a_pm_list_perms),
        ("List instrumentation (pm)",    a_pm_list_instr),
        ("List features (pm)",           a_pm_list_features),
        ("List libraries (pm)",          a_pm_list_libraries),
        ("List users (pm)",              a_pm_list_users),
    ]),
    "perm": ("Permissions", [
        ("List granted for package",     a_perm_list),
        ("Grant permission (pm grant)",  a_perm_grant),
        ("Revoke permission (pm revoke)",a_perm_revoke),
        ("Reset all permissions (pm)",   a_perm_reset),
        ("Audit dangerous grants",       a_perm_audit),
    ]),
    "activity": ("Activity & Services", [
        ("Start activity (am)",          a_act_start),
        ("Start service (am)",           a_act_startservice),
        ("Stop service (am)",            a_act_stopservice),
        ("Send broadcast (am)",          a_act_broadcast),
        ("Force-stop package (am)",      a_act_force_stop),
        ("Kill package — safe (am)",     a_act_kill),
        ("Kill all background (am)",     a_act_kill_all),
        ("Run instrumentation (am)",     a_act_instrument),
        ("Start profiler (am)",          a_act_profile_start),
        ("Stop profiler (am)",           a_act_profile_stop),
        ("Dump heap (am)",               a_act_dumpheap),
        ("Set debug app (am)",           a_act_set_debug),
        ("Clear debug app (am)",         a_act_clear_debug),
    ]),
    "tasks": ("Tasks & Stacks", [
        ("List tasks (am)",              a_task_list),
        ("List stacks (am)",             a_stack_list),
        ("Stack info (am)",              a_stack_info),
        ("Start on display (am)",        a_stack_start),
        ("Move task to stack (am)",      a_stack_movetask),
        ("Resize stack (am)",            a_stack_resize),
        ("Lock task (am)",               a_lock_task),
        ("Stop lock task (am)",          a_lock_task_stop),
    ]),
    "users": ("Users", [
        ("List users (pm)",              a_pm_list_users),
        ("Switch user (am)",             a_am_switch_user),
        ("Start user (am)",              a_am_start_user),
        ("Stop user (am)",               a_am_stop_user),
        ("Create user (pm)",             a_pm_create_user),
        ("Remove user (pm)",             a_pm_remove_user),
        ("Get max users (pm)",           a_pm_get_max_users),
    ]),
    "diag": ("Diagnostics", [
        ("Tail logcat",                  a_logs),
        ("Monitor crashes/ANRs (am)",    a_monitor),
        ("Screenshot (PNG)",             a_screenshot),
        ("Screen record (MP4)",          a_screenrecord),
        ("Dump activity manager (am)",   a_am_dump),
    ]),
    "intents": ("Intents → URI", [
        ("Intent → URI (am to-uri)",             a_to_uri),
        ("Intent → intent: URI (am to-intent-uri)", a_to_intent_uri),
        ("Intent → app: URI (am to-app-uri)",    a_to_app_uri),
    ]),
    "danger": ("Danger Zone", [
        (c(C.RED, "Hang system (am hang)"),          a_danger_hang),
        (c(C.RED, "Restart user-space (am restart)"),a_danger_restart),
    ]),
}


def _pick_device():
    try:
        devs = [d for d in adbx.list_devices() if d["state"] == "device"]
    except adbx.AdbError as e:
        print(f"\n  {c(C.RED, '✗')} {e}")
        try: input(f"  {c(C.GRAY, 'Press Enter…')}")
        except (EOFError, KeyboardInterrupt): pass
        return None
    if not devs:
        print(f"\n  {c(C.YELLOW, '!')} no devices connected")
        try: input(f"  {c(C.GRAY, 'Press Enter…')}")
        except (EOFError, KeyboardInterrupt): pass
        return None
    if len(devs) == 1:
        return devs[0]["serial"]
    print(f"\n  {c(C.CYAN, 'Multiple devices detected')}\n")
    for i, d in enumerate(devs, 1):
        model = d.get("model", "?")
        print(f"    {c(C.WHITE, str(i))}.  {d['serial']}  {c(C.GRAY, '(' + model + ')')}")
    print()
    while True:
        try:
            raw = prompt("Select device number")
            idx = int(raw) - 1
            if 0 <= idx < len(devs):
                return devs[idx]["serial"]
        except (ValueError, KeyboardInterrupt):
            pass
        print(f"  {c(C.RED, '✗')} invalid selection")


def _select_initial_device(default_serial):
    if default_serial: return default_serial
    try:
        devs = [d for d in adbx.list_devices() if d["state"] == "device"]
    except adbx.AdbError:
        return None
    if len(devs) == 1: return devs[0]["serial"]
    if len(devs) > 1:  return _pick_device()
    return None


def _draw(serial, current, stack, selected):
    _clear()
    print(_header(serial)); print()
    if stack:
        crumbs = " › ".join(
            ["Main"] + [MENUS[k][0] for k, _ in stack] + [MENUS[current][0]])
        print(f"  {c(C.GRAY, crumbs)}"); print()
    title, items = MENUS[current]
    print(_box_top(title))
    for i, (label, _) in enumerate(items):
        print(_box_row(label, i == selected))
    print(_box_bottom()); print()
    print(f"  {c(C.GRAY, '↑↓ navigate  ·  ⏎ select  ·  esc back  ·  q quit')}")
    sys.stdout.flush()


def _run_cooked(handler, serial):
    _clear(); print(_header(serial)); print()
    try:
        handler(serial)
    except adbx.AdbError as e:
        print(f"\n  {c(C.RED, '✗')} {e}")
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"\n  {c(C.RED, '✗')} unexpected error: {e}")
    print()
    try: input(f"  {c(C.GRAY, 'Press Enter to return…')}")
    except (EOFError, KeyboardInterrupt): pass


def _run_interactive(default_serial):
    serial = _select_initial_device(default_serial)
    stack, current, selected = [], "main", 0

    try:
        with KeyReader() as reader:
            while True:
                _draw(serial, current, stack, selected)
                key = reader.read_key()
                if key in ("QUIT", "CTRL-C", "CTRL-D"):
                    break
                if key == "ESC":
                    if stack: current, selected = stack.pop()
                    else: break
                    continue
                if key == "UP":
                    selected = (selected - 1) % len(MENUS[current][1]); continue
                if key == "DOWN":
                    selected = (selected + 1) % len(MENUS[current][1]); continue
                if key != "ENTER": continue

                _, handler = MENUS[current][1][selected]
                if isinstance(handler, str):
                    if handler.startswith("menu:"):
                        stack.append((current, selected))
                        current = handler[5:]; selected = 0; continue
                    if handler == "switch_device":
                        reader.suspend()
                        try: new = _pick_device()
                        finally: reader.resume()
                        if new: serial = new
                        continue

                reader.suspend()
                try: _run_cooked(handler, serial)
                finally: reader.resume()
    except KeyboardInterrupt:
        pass
    finally:
        _show_cursor(); _clear()


def run_menu(default_serial=None):
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print("adbx menu requires an interactive terminal (TTY).", file=sys.stderr)
        return
    _run_interactive(default_serial)


if __name__ == "__main__":
    run_menu()