"""Platform identity: which OS/arch we are on, and whether it is Termux."""

from __future__ import annotations

import os
import platform as _platform
import sys


def is_windows() -> bool:
    return sys.platform == "win32"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def is_macos() -> bool:
    return sys.platform == "darwin"


def is_termux() -> bool:
    """Termux sets TERMUX_VERSION and a PREFIX under /data/data/com.termux/."""
    if os.environ.get("TERMUX_VERSION"):
        return True
    prefix = os.environ.get("PREFIX", "")
    return "/com.termux/" in prefix.replace("\\", "/")


def os_name() -> str:
    if is_windows():
        return "win"
    if is_linux():
        return "linux"
    if is_macos():
        return "macos"
    return sys.platform


def arch_name() -> str:
    machine = _platform.machine().lower()
    return {
        "x86_64": "x64",
        "amd64": "x64",
        "aarch64": "arm64",
        "arm64": "arm64",
        "i386": "x86",
        "i686": "x86",
    }.get(machine, machine or "unknown")


def termux_arch() -> str:
    """Termux package architectures use their own names."""
    machine = _platform.machine().lower()
    if machine in ("aarch64", "arm64"):
        return "aarch64"
    if machine.startswith("arm"):
        return "arm"
    if machine in ("x86_64", "amd64"):
        return "x86_64"
    return machine or "unknown"


def vendor_key() -> str:
    """Directory name under vendor/qemu/ for the current platform."""
    if is_termux():
        return f"termux-{termux_arch()}"
    return f"{os_name()}-{arch_name()}"


def gui_supported() -> bool:
    """Qt is not available inside Termux; that build is TUI + CLI only."""
    return not is_termux()


def description() -> str:
    bits = f"{os_name()}-{arch_name()}"
    if is_termux():
        bits = f"termux-{termux_arch()}"
    return bits
