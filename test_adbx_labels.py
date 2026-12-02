"""test_adbx_labels.py — label resolution tests."""
import json
from unittest import mock

import pytest
import adbx


@pytest.fixture
def tmp_cache(tmp_path, monkeypatch):
    cache_file = tmp_path / "labels.json"
    monkeypatch.setattr(adbx, "CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(adbx, "LABEL_CACHE_FILE", str(cache_file))
    return cache_file


@pytest.fixture
def single_device(monkeypatch):
    monkeypatch.setattr(adbx, "list_devices",
                        lambda: [{"serial": "emu", "state": "device"}])


def _ns(**kw):
    defaults = dict(third_party=True, system=False, filter=None,
                    labels=False, refresh_labels=False)
    defaults.update(kw)
    return adbx.argparse.Namespace(**defaults)


def test_label_from_dumpsys_nll(monkeypatch, tmp_cache):
    monkeypatch.setattr(adbx, "shell", lambda s, a, **k:
                        "Package [com.example]:\n    nonLocalizedLabel=MyApp\n")
    cache = {}
    assert adbx.get_app_label("emu", "com.example", cache) == "MyApp"
    assert cache["com.example"] == {"label": "MyApp", "method": "nll"}


def test_label_returns_none_when_nothing_works(monkeypatch, tmp_cache):
    monkeypatch.setattr(adbx, "shell", lambda s, a, **k: "")
    monkeypatch.setattr(adbx, "_find_aapt", lambda: None)
    assert adbx.get_app_label("emu", "com.example", {}) is None


def test_label_cache_hit_skips_adb(monkeypatch, tmp_cache):
    calls = {"n": 0}
    def fake_shell(s, a, **k):
        calls["n"] += 1
        return "nonLocalizedLabel=X\n"
    monkeypatch.setattr(adbx, "shell", fake_shell)
    cache = {"com.example": {"label": "Cached", "method": "nll"}}
    assert adbx.get_app_label("emu", "com.example", cache) == "Cached"
    assert calls["n"] == 0


def test_apps_list_without_labels_returns_strings(monkeypatch, single_device):
    monkeypatch.setattr(adbx, "pm_packages",
                        lambda s, tp, sy, f: ["com.whatsapp", "com.example"])
    result = adbx.h_apps_list(_ns(labels=False), "emu")
    assert result == ["com.whatsapp", "com.example"]
    assert all(isinstance(x, str) for x in result)


def test_apps_list_with_labels_returns_dicts(monkeypatch, single_device, tmp_cache):
    monkeypatch.setattr(adbx, "pm_packages",
                        lambda s, tp, sy, f: ["com.whatsapp"])
    monkeypatch.setattr(adbx, "get_app_label", lambda s, p, c: "WhatsApp")
    result = adbx.h_apps_list(_ns(labels=True), "emu")
    assert result == [{"label": "WhatsApp", "package": "com.whatsapp"}]


def test_apps_list_label_fallback_to_package(monkeypatch, single_device, tmp_cache):
    monkeypatch.setattr(adbx, "pm_packages",
                        lambda s, tp, sy, f: ["com.unknown"])
    monkeypatch.setattr(adbx, "get_app_label", lambda s, p, c: None)
    result = adbx.h_apps_list(_ns(labels=True), "emu")
    assert result == [{"label": "com.unknown", "package": "com.unknown"}]


def test_filter_matches_label(monkeypatch, single_device, tmp_cache):
    monkeypatch.setattr(adbx, "pm_packages",
                        lambda s, tp, sy, f: ["com.whatsapp", "com.example"])
    labels = {"com.whatsapp": "WhatsApp", "com.example": "Example"}
    monkeypatch.setattr(adbx, "get_app_label", lambda s, p, c: labels.get(p))
    result = adbx.h_apps_list(_ns(labels=True, filter="whats"), "emu")
    assert [r["package"] for r in result] == ["com.whatsapp"]


def test_filter_package_case_insensitive(monkeypatch, single_device, tmp_cache):
    monkeypatch.setattr(adbx, "pm_packages",
                        lambda s, tp, sy, f: ["com.whatsapp", "com.other"])
    monkeypatch.setattr(adbx, "get_app_label", lambda s, p, c: None)
    result = adbx.h_apps_list(_ns(labels=True, filter="WHATSAPP"), "emu")
    assert [r["package"] for r in result] == ["com.whatsapp"]


def test_refresh_bypasses_cache(monkeypatch, single_device, tmp_cache):
    tmp_cache.write_text(json.dumps(
        {"com.example": {"label": "Old", "method": "nll"}}))
    monkeypatch.setattr(adbx, "pm_packages",
                        lambda s, tp, sy, f: ["com.example"])
    monkeypatch.setattr(adbx, "get_app_label", lambda s, p, c: "New")
    result = adbx.h_apps_list(_ns(labels=True, refresh_labels=True), "emu")
    assert result[0]["label"] == "New"


def test_pretty_renders_labeled_list_aligned(capsys):
    adbx.pretty([
        {"label": "Gmail", "package": "com.google.android.gm"},
        {"label": "WhatsApp", "package": "com.whatsapp"},
    ])
    lines = [l for l in capsys.readouterr().out.splitlines() if "com." in l]
    assert len({l.index("com.") for l in lines}) == 1