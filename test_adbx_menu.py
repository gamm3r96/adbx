"""test_adbx_menu.py — layout and syntax regression tests."""
import pytest


def _import_menu():
    try:
        import adbx_menu
        return adbx_menu
    except ImportError:
        pytest.skip("adbx_menu not importable")


def test_box_top_plain_and_colored_have_same_visible_width():
    m = _import_menu()
    plain = m._box_top("Main Menu")
    colored = m._box_top(m.C.RED + "Danger Zone" + m.C.RESET)
    assert m._vlen(plain) == m._vlen(colored) == m.WIDTH


def test_box_row_padded_to_full_width():
    m = _import_menu()
    assert m._vlen(m._box_row("Device", selected=False)) == m.WIDTH
    assert m._vlen(m._box_row("Device", selected=True)) == m.WIDTH


def test_box_bottom_matches_width():
    m = _import_menu()
    assert m._vlen(m._box_bottom()) == m.WIDTH


def test_header_rule_line_width():
    m = _import_menu()
    rule = m._header("emulator-5554").splitlines()[-1]
    assert m._vlen(rule) == m.WIDTH


def test_pick_device_imports_without_syntax_error():
    m = _import_menu()
    assert callable(m._pick_device)