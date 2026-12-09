"""Build and execute a `qemu-img convert` job with live progress."""

from __future__ import annotations

import os
import queue
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .errors import ConversionCancelled, QemuCommandError, QemuStartError
from .locate import QemuContext
from .qemu import creation_flags

_PROGRESS_RE = re.compile(r"\(\s*(\d+(?:\.\d+)?)\s*/\s*100%\s*\)")
_MAX_LOG_LINES = 200


@dataclass
class ConvertSpec:
    source: Path
    target: Path
    target_format: str
    source_format: str | None = None
    options: dict[str, object] = field(default_factory=dict)
    compress: bool = False
    skip_zeroes: bool = False
    parallel: int = 0
    cache: str | None = None


@dataclass(frozen=True)
class Progress:
    percent: float
    elapsed: float
    speed: float | None = None
    eta: float | None = None


@dataclass(frozen=True)
class ConvertResult:
    returncode: int
    elapsed: float
    cancelled: bool
    target: Path
    removed_partial: bool


def _option_string(options: dict[str, object]) -> str:
    parts: list[str] = []
    for key, value in options.items():
        if value is None or value == "":
            continue
        if isinstance(value, bool):
            value = "on" if value else "off"
        parts.append(f"{key}={value}")
    return ",".join(parts)


def effective_options(spec: ConvertSpec) -> dict[str, object]:
    options = dict(spec.options)
    # qemu-img only compresses VMDK with the stream-optimized subformat.
    if spec.compress and spec.target_format == "vmdk" and not options.get("subformat"):
        options["subformat"] = "streamOptimized"
    return options


def build_argv(ctx: QemuContext, spec: ConvertSpec) -> list[str]:
    if spec.source.resolve() == spec.target.resolve():
        raise ValueError("source and target must be different files")

    argv = [str(ctx.binary), "convert", "-p"]
    if spec.source_format and spec.source_format not in ("auto", ""):
        argv += ["-f", spec.source_format]
    argv += ["-O", spec.target_format]
    if spec.compress:
        argv.append("-c")
    if spec.skip_zeroes:
        argv.append("-n")
    if spec.parallel and spec.parallel > 0:
        argv += ["-m", str(spec.parallel)]
    if spec.cache:
        argv += ["-t", spec.cache]
    options = _option_string(effective_options(spec))
    if options:
        argv += ["-o", options]
    argv += [str(spec.source), str(spec.target)]
    return argv


def _spawn(ctx: QemuContext, argv: list[str]) -> subprocess.Popen:
    try:
        return subprocess.Popen(
            argv,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            bufsize=0,
            env=ctx.env,
            creationflags=creation_flags(),
        )
    except OSError as exc:
        raise QemuStartError(f"could not start qemu-img ({ctx.binary}): {exc}") from exc


def _pump(pipe, sink: "queue.Queue[bytes | None]") -> None:
    try:
        fd = pipe.fileno()
        while True:
            data = os.read(fd, 4096)
            if not data:
                break
            sink.put(data)
    except OSError:
        pass
    finally:
        sink.put(None)


def _terminate(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            pass


def _remove_partial(target: Path, created_by_us: bool) -> bool:
    if not created_by_us:
        return False
    try:
        if target.exists():
            target.unlink()
            return True
    except OSError:
        pass
    return False


def run_convert(
    ctx: QemuContext,
    spec: ConvertSpec,
    *,
    on_progress: Callable[[Progress], None] | None = None,
    on_log: Callable[[str], None] | None = None,
    cancel: threading.Event | None = None,
    total_bytes: int | None = None,
) -> ConvertResult:
    """Run the conversion. Raises QemuCommandError on failure."""
    argv = build_argv(ctx, spec)
    created_by_us = not spec.target.exists()
    start = time.monotonic()
    proc = _spawn(ctx, argv)
    assert proc.stderr is not None

    sink: "queue.Queue[bytes | None]" = queue.Queue()
    threading.Thread(target=_pump, args=(proc.stderr, sink), daemon=True).start()

    pending = ""
    percent = 0.0
    last_emit = 0.0
    cancelled = False
    log_lines: list[str] = []

    def emit(now: float) -> None:
        if on_progress is None:
            return
        elapsed = now - start
        speed = None
        eta = None
        if total_bytes and percent > 0 and elapsed > 0:
            done = total_bytes * percent / 100.0
            speed = done / elapsed
            if speed > 0:
                eta = (total_bytes - done) / speed
        on_progress(Progress(percent, elapsed, speed, eta))

    try:
        while True:
            try:
                item = sink.get(timeout=0.1)
            except queue.Empty:
                item = b""

            if item is None:
                break

            now = time.monotonic()
            if item:
                text = item.decode("utf-8", "replace")
                pending += text
                if len(pending) > 8192:
                    pending = pending[-4096:]
                # scan the carry buffer so a token split across reads is still seen
                matches = _PROGRESS_RE.findall(pending)
                if matches:
                    percent = float(matches[-1])
                parts = re.split(r"[\r\n]", pending)
                pending = parts[-1]
                for line in parts[:-1]:
                    cleaned = _PROGRESS_RE.sub("", line).strip()
                    if not cleaned:
                        continue
                    log_lines.append(cleaned)
                    if len(log_lines) > _MAX_LOG_LINES:
                        del log_lines[0]
                    if on_log:
                        on_log(cleaned)

            if cancel is not None and cancel.is_set():
                cancelled = True
                _terminate(proc)
                break

            if now - last_emit >= 0.1:
                last_emit = now
                emit(now)
    except KeyboardInterrupt:
        _terminate(proc)
        _remove_partial(spec.target, created_by_us)
        raise ConversionCancelled("cancelled by user") from None

    proc.wait()
    elapsed = time.monotonic() - start

    if cancelled:
        removed = _remove_partial(spec.target, created_by_us)
        return ConvertResult(proc.returncode or -1, elapsed, True, spec.target, removed)

    if proc.returncode != 0:
        _remove_partial(spec.target, created_by_us)
        raise QemuCommandError(argv, proc.returncode, "\n".join(log_lines[-40:]))

    if on_progress:
        on_progress(Progress(100.0, elapsed, None, 0.0))
    return ConvertResult(0, elapsed, False, spec.target, False)
