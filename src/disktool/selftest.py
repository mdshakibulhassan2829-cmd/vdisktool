"""Built-in round-trip test: raw -> qcow2 -> vmdk -> vhdx -> vdi -> raw."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

from .core.convert import ConvertSpec, run_convert
from .core.locate import QemuContext
from .core.probe import probe
from .core.verify import compare

SIZE = 8 * 1024 * 1024


def _write_random(path: Path, size: int) -> None:
    with open(path, "wb") as handle:
        remaining = size
        while remaining > 0:
            chunk = os.urandom(min(1024 * 1024, remaining))
            handle.write(chunk)
            remaining -= len(chunk)


def run_selftest(ctx: QemuContext, verbose: bool = True) -> bool:
    def say(message: str) -> None:
        if verbose:
            print(message)

    with tempfile.TemporaryDirectory(prefix="vdisktool-selftest-") as tmp:
        base = Path(tmp)
        raw = base / "base.img"
        _write_random(raw, SIZE)
        say(f"created {SIZE} bytes of random data at {raw}")

        chain = [
            (raw, base / "a.qcow2", "qcow2"),
            (base / "a.qcow2", base / "b.vmdk", "vmdk"),
            (base / "b.vmdk", base / "c.vhdx", "vhdx"),
            (base / "c.vhdx", base / "d.vdi", "vdi"),
            (base / "d.vdi", base / "e.img", "raw"),
        ]

        for source, target, fmt in chain:
            spec = ConvertSpec(source=source, target=target, target_format=fmt)
            result = run_convert(ctx, spec, total_bytes=SIZE)
            info = probe(ctx, target)
            if info.virtual_size != SIZE:
                say(f"FAIL {target.name}: expected {SIZE} bytes, got {info.virtual_size}")
                return False
            say(f"ok {source.name} -> {target.name} ({info.format}, {info.virtual_size} bytes)")

        result = compare(ctx, raw, base / "e.img")
        if not result.ok:
            say(f"FAIL compare: {result.output}")
            return False
        say("ok contents identical after five conversions")
        return True
