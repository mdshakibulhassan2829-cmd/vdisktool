from __future__ import annotations

from disktool.core.convert import _PROGRESS_RE


def last_percent(text: str) -> float | None:
    matches = _PROGRESS_RE.findall(text)
    return float(matches[-1]) if matches else None


def test_standard_progress_line():
    assert last_percent("    (43.21/100%)") == 43.21


def test_padded_progress_line():
    assert last_percent("    ( 7.50/100%)") == 7.50


def test_carriage_return_split():
    assert last_percent("\r    (100.00/100%)\r") == 100.0


def test_integer_progress():
    assert last_percent("(0/100%)") == 0.0


def test_no_progress():
    assert last_percent("qemu-img: Could not open 'x': No such file") is None


def test_last_match_wins():
    text = "(1.00/100%)\r(2.00/100%)\r(50.00/100%)"
    assert last_percent(text) == 50.0
