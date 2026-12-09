"""Exception hierarchy shared by every frontend."""

from __future__ import annotations


class DisktoolError(Exception):
    """Base class for all VDiskTool errors."""


class QemuNotFound(DisktoolError):
    def __init__(self, message: str, attempts: list[str] | None = None) -> None:
        self.attempts = attempts or []
        super().__init__(message)


class QemuStartError(DisktoolError):
    """qemu-img exists but the process could not be started (missing DLL, wrong arch)."""


class QemuCommandError(DisktoolError):
    def __init__(self, argv: list[str], returncode: int, stderr: str) -> None:
        self.argv = argv
        self.returncode = returncode
        self.stderr = stderr
        detail = (stderr or "").strip().splitlines()
        short = detail[-1] if detail else f"exit code {returncode}"
        super().__init__(f"qemu-img failed: {short}")


class ConversionCancelled(DisktoolError):
    """Raised when the user cancels a running conversion."""
