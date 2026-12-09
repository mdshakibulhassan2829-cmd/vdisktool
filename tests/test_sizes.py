from __future__ import annotations

import pytest

from disktool.core.sizes import human_duration, human_rate, human_size, parse_size


def test_parse_size_suffixes():
    assert parse_size("1") == 1
    assert parse_size("10G") == 10 * 1024**3
    assert parse_size("512M") == 512 * 1024**2
    assert parse_size("1.5 GiB") == int(1.5 * 1024**3)
    assert parse_size("  64 k  ") == 64 * 1024


def test_parse_size_rejects_garbage():
    with pytest.raises(ValueError):
        parse_size("ten gigabytes")
    with pytest.raises(ValueError):
        parse_size("10X")


def test_human_size():
    assert human_size(0) == "0 B"
    assert human_size(1023) == "1023 B"
    assert human_size(1024) == "1.00 KiB"
    assert human_size(8 * 1024**3) == "8.00 GiB"
    assert human_size(None) == "unknown"


def test_human_rate_and_duration():
    assert human_rate(None) == "--"
    assert human_rate(0) == "--"
    assert human_rate(1024 * 1024) == "1.00 MiB/s"
    assert human_duration(None) == "--:--"
    assert human_duration(65) == "01:05"
    assert human_duration(3700) == "1:01:40"
