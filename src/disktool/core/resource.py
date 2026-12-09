"""Filesystem layout: where the app lives, where vendored binaries live."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "VDiskTool"


def is_frozen() -> bool:
    """True inside a Nuitka-compiled build."""
    if getattr(sys, "frozen", False):
        return True
    return "__compiled__" in globals()


def executable_dir() -> Path:
    target = sys.executable or sys.argv[0]
    return Path(target).resolve().parent


def package_dir() -> Path:
    return Path(__file__).resolve().parents[1]


def project_root() -> Path:
    override = os.environ.get("VDISKTOOL_HOME")
    if override:
        return Path(override).expanduser().resolve()
    if is_frozen():
        return executable_dir()
    # src/disktool/core/resource.py -> repo root
    return Path(__file__).resolve().parents[3]


def vendor_dir() -> Path:
    return project_root() / "vendor"


def qemu_vendor_dir() -> Path:
    from .platform import vendor_key

    return vendor_dir() / "qemu" / vendor_key()


def asset_path(*parts: str) -> Path:
    return package_dir().joinpath("assets", *parts)


def user_data_dir() -> Path:
    from platformdirs import user_data_path

    path = user_data_path(APP_DIR_NAME, appauthor=False)
    path.mkdir(parents=True, exist_ok=True)
    return path
