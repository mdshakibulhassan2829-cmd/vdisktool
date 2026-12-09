"""Run `qemu-img check` and `qemu-img compare`."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .locate import QemuContext
from .qemu import output_of, run_capture


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    code: int
    output: str

    @property
    def summary(self) -> str:
        if self.ok:
            return "No errors found."
        first = self.output.splitlines()[-1] if self.output else f"exit code {self.code}"
        return first


def check(ctx: QemuContext, path: str | Path, fmt: str | None = None, timeout: float = 1200) -> VerifyResult:
    args = ["check"]
    if fmt:
        args += ["-f", fmt]
    args.append(str(path))
    proc = run_capture(ctx, args, timeout=timeout)
    return VerifyResult(ok=proc.returncode == 0, code=proc.returncode, output=output_of(proc))


def compare(
    ctx: QemuContext,
    first: str | Path,
    second: str | Path,
    first_format: str | None = None,
    second_format: str | None = None,
    timeout: float = 3600,
) -> VerifyResult:
    args = ["compare"]
    if first_format:
        args += ["-f", first_format]
    if second_format:
        args += ["-F", second_format]
    args += [str(first), str(second)]
    proc = run_capture(ctx, args, timeout=timeout)
    return VerifyResult(ok=proc.returncode == 0, code=proc.returncode, output=output_of(proc))
