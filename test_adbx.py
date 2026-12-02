"""test_adbx.py — unit tests for the adbx CLI. No device required."""
import json
import subprocess
from unittest import mock

import pytest

import adbx


class FakeProc:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


@pytest.fixture
def fake_adb(monkeypatch):
    calls = []
    def _install(responder):
        def _run(cmd, **kw):
            calls.append(cmd)
            return responder(cmd)
        monkeypatch.setattr(subprocess, "run", _run)
        return calls
    return _install


@pytest.fixture
def single_device(monkeypatch):
    monkeypatch.setattr(adbx, "list_devices", lambda: [
        {"serial": "emulator-5554", "state": "device", "model": "sdk_gphone"}])
    return "emulator-5554"


def test_bare_invocation_prints_banner(capsys):
    rc = adbx.main([])
    out = capsys.readouterr().out
    assert rc == 0
    assert "█████" in out
    assert adbx.AUTHOR in out


def test_banner_subcommand(capsys):
    rc = adbx.main(["banner"])
    assert rc == 0
    assert "█████" in capsys.readouterr().out


def test_version_flag(capsys):
    rc = adbx.main(["--version"])
    assert rc == 0
    assert "adbx" in capsys.readouterr().out


def test_banner_rows_uniform_width():
    widths = {len(line) for line in adbx.BANNER.splitlines()}
    assert len(widths) == 1


def test_devices_empty(monkeypatch, capsys):
    monkeypatch.setattr(adbx, "list_devices", lambda: [])
    rc = adbx.main(["devices"])
    assert rc == 1
    assert "no devices" in capsys.readouterr().out


def test_devices_json(monkeypatch, capsys):
    monkeypatch.setattr(adbx, "list_devices", lambda: [
        {"serial": "abc123", "state": "device", "model": "pixel"}])
    rc = adbx.main(["--json", "devices"])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)[0]["serial"] == "abc123"


def test_multiple_devices_requires_flag(monkeypatch, capsys):
    monkeypatch.setattr(adbx, "list_devices", lambda: [
        {"serial": "a", "state": "device"},
        {"serial": "b", "state": "device"}])
    rc = adbx.main(["info"])
    assert rc == 2
    assert "multiple devices" in capsys.readouterr().err


def test_all_flag_targets_every_device(monkeypatch, capsys):
    monkeypatch.setattr(adbx, "list_devices", lambda: [
        {"serial": "a", "state": "device"},
        {"serial": "b", "state": "device"}])
    monkeypatch.setattr(adbx, "shell", lambda s, a, **k: "prop\n")
    rc = adbx.main(["--all", "--json", "info"])
    assert rc == 0
    assert set(json.loads(capsys.readouterr().out).keys()) == {"a", "b"}


def test_run_adb_missing_binary(monkeypatch):
    monkeypatch.setattr(adbx, "ADB", "/no/such/adb")
    with pytest.raises(adbx.AdbError, match="adb not found"):
        adbx.run_adb(["devices"])


def test_run_adb_nonzero_exit(fake_adb):
    fake_adb(lambda cmd: FakeProc(stderr="offline", returncode=1))
    with pytest.raises(adbx.AdbError, match="offline"):
        adbx.run_adb(["shell", "true"])


def test_apps_list_parses_pm_output(single_device, monkeypatch, capsys):
    monkeypatch.setattr(adbx, "shell",
                        lambda s, a, **k: "package:com.b\npackage:com.a\n")
    rc = adbx.main(["apps", "list"])
    assert rc == 0
    out = capsys.readouterr().out
    assert out.index("com.a") < out.index("com.b")


def test_apps_path_not_found(single_device, monkeypatch, capsys):
    monkeypatch.setattr(adbx, "shell", lambda s, a, **k: "")
    rc = adbx.main(["apps", "path", "com.missing"])
    assert rc == 1
    assert "package not found" in capsys.readouterr().err


def test_apps_install_missing_file(single_device, capsys):
    rc = adbx.main(["apps", "install", "/nope.apk"])
    assert rc == 1
    assert "no such file" in capsys.readouterr().err


def test_activity_start_requires_component_or_action(single_device, capsys):
    rc = adbx.main(["activity", "start"])
    assert rc == 1
    assert "specify -n" in capsys.readouterr().err


def test_activity_start_builds_intent(single_device, fake_adb):
    calls = fake_adb(lambda cmd: FakeProc(stdout="Starting\n"))
    rc = adbx.main(["activity", "start", "-n", "com.example/.Main",
                    "-e", "key=val", "-W"])
    assert rc == 0
    argv = calls[0]
    assert "am" in argv and "start" in argv
    assert "com.example/.Main" in argv
    assert "--es" in argv and "key" in argv and "val" in argv
    assert "-W" in argv


def test_json_mode_is_valid_json(single_device, monkeypatch, capsys):
    monkeypatch.setattr(adbx, "shell", lambda s, a, **k: "x\n")
    rc = adbx.main(["--json", "info"])
    assert rc == 0
    json.loads(capsys.readouterr().out)