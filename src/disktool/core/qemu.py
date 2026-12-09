"""Thin subprocess helpers around the qemu-img binary."""

from __future__ import annotations

import subprocess
import sys

from .locate import QemuContext

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def creation_flags() -> int:
    return _CREATE_NO_WINDOW


def _startupinfo() -> subprocess.STARTUPINFO | None:
    """Explicit std handles so a no-console GUI parent never leaks invalid handles.

    When VDiskTool.exe is launched from Explorer (no console), the process has
    no valid stdin/stdout/stderr. Without STARTF_USESTDHANDLES, CreateProcess
    lets the child inherit those invalid handles and qemu-img can fail to start
    with ERROR_INVALID_HANDLE (WinError 6). By wiring DEVNULL pipes we give
    every child a valid, disposable handle set.
    """
    if sys.platform != "win32":
        return None
    null = subprocess.DEVNULL
    info = subprocess.STARTUPINFO()
    info.dwFlags |= subprocess.STARTF_USESTDHANDLES
    info.hStdInput = null
    info.hStdOutput = null
    info.hStdError = null
    return info


def run_capture(ctx: QemuContext, args: list[str], timeout: float = 300) -> subprocess.CompletedProcess:
    kwargs: dict[str, object] = {
        "capture_output": True,
        "text": True,
        "env": ctx.env,
        "timeout": timeout,
        "creationflags": _CREATE_NO_WINDOW,
    }
    startupinfo = _startupinfo()
    if startupinfo is not None:
        kwargs["startupinfo"] = startupinfo
    try:
        return subprocess.run([str(ctx.binary), *args], **kwargs)  # type: ignore[arg-type]
    except OSError:
        # Retry once without the explicit startupinfo in case a restricted
        # environment rejects STARTF_USESTDHANDLES.
        if startupinfo is not None:
            kwargs.pop("startupinfo")
            return subprocess.run([str(ctx.binary), *args], **kwargs)  # type: ignore[arg-type]
        raise


def output_of(proc: subprocess.CompletedProcess) -> str:
    return ((proc.stdout or "") + (proc.stderr or "")).strip()
