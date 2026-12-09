"""Thin subprocess helpers around the qemu-img binary."""

from __future__ import annotations

import subprocess
import sys

from .locate import QemuContext

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def creation_flags() -> int:
    return _CREATE_NO_WINDOW


def run_capture(ctx: QemuContext, args: list[str], timeout: float = 300) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(ctx.binary), *args],
        capture_output=True,
        text=True,
        env=ctx.env,
        timeout=timeout,
        creationflags=_CREATE_NO_WINDOW,
    )


def output_of(proc: subprocess.CompletedProcess) -> str:
    return ((proc.stdout or "") + (proc.stderr or "")).strip()
