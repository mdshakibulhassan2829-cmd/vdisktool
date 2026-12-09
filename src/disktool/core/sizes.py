"""Size formatting and parsing (qemu uses power-of-two suffixes: 1K = 1024)."""

from __future__ import annotations

import re

_UNITS = {"": 1, "K": 1024, "M": 1024**2, "G": 1024**3, "T": 1024**4, "P": 1024**5}
_SIZE_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([KMGTP]?)\s*(?:i?B)?\s*$", re.IGNORECASE)
_HUMAN_UNITS = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]


def parse_size(text: str) -> int:
    """Parse '10G', '512M', '1.5 GiB' or a plain byte count into bytes."""
    match = _SIZE_RE.match(text)
    if not match:
        raise ValueError(f"invalid size: {text!r}")
    value = float(match.group(1))
    suffix = match.group(2).upper()
    return int(value * _UNITS[suffix])


def human_size(value: float | int | None) -> str:
    if value is None:
        return "unknown"
    negative = value < 0
    number = abs(float(value))
    index = 0
    while number >= 1024 and index < len(_HUMAN_UNITS) - 1:
        number /= 1024
        index += 1
    if index == 0:
        text = f"{number:.0f} {_HUMAN_UNITS[index]}"
    else:
        text = f"{number:.2f} {_HUMAN_UNITS[index]}"
    return f"-{text}" if negative else text


def human_rate(bytes_per_second: float | None) -> str:
    if not bytes_per_second or bytes_per_second <= 0:
        return "--"
    return f"{human_size(bytes_per_second)}/s"


def human_duration(seconds: float | None) -> str:
    if seconds is None or seconds < 0:
        return "--:--"
    seconds = int(seconds)
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"
