"""Thin subprocess helpers around the qemu-img binary."""

from __future__ import annotations

import subprocess
import sys

from .locate import QemuContext

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def creation_flags() -> int:
    return _CREATE_NO_WINDOW


def run_capture(ctx: QemuContext, args: list[str], timeout: float = 300) -> subprocess.CompletedProcess:
    """Run qemu-img capturing stdout/stderr.

    On Windows the parent may be a GUI process (launched from Explorer) with
    no console and therefore invalid standard handles. Letting qemu-img
    inherit those invalid handles makes CreateProcess fail with
    ERROR_INVALID_HANDLE (WinError 6). Passing `stdin=DEVNULL` makes Python
    open the real NUL device and wire up valid handles for every std stream,
    so the child always starts regardless of the parent's handle state.
    """
    return subprocess.run(
        [str(ctx.binary), *args],
        stdin=subprocess.DEVNULL,   # a real NUL handle, never an inherited one
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=ctx.env,
        timeout=timeout,
        creationflags=_CREATE_NO_WINDOW,
    )


def output_of(proc: subprocess.CompletedProcess) -> str:
    return ((proc.stdout or "") + (proc.stderr or "")).strip()