"""Inspect a disk image with `qemu-img info`."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .errors import QemuCommandError
from .locate import QemuContext
from .qemu import output_of, run_capture
from .sizes import human_size


@dataclass(frozen=True)
class SnapshotInfo:
    id: str
    tag: str
    vm_size: int | None = None
    date_sec: int | None = None


@dataclass(frozen=True)
class DiskInfo:
    path: Path
    format: str
    virtual_size: int
    actual_size: int | None = None
    cluster_size: int | None = None
    backing_file: str | None = None
    backing_format: str | None = None
    encrypted: bool = False
    dirty: bool = False
    corrupt: bool = False
    snapshots: tuple[SnapshotInfo, ...] = ()
    raw: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def is_sparse(self) -> bool:
        return self.actual_size is not None and self.actual_size < self.virtual_size

    def warnings(self) -> list[str]:
        notes: list[str] = []
        if self.backing_file:
            notes.append(
                f"Backing file chain detected ({self.backing_file}). "
                "Conversion flattens only the current layer unless the base is converted too."
            )
        if self.encrypted:
            notes.append("Image is encrypted; qemu-img will prompt for a passphrase.")
        if self.snapshots:
            notes.append(f"{len(self.snapshots)} internal snapshot(s) will not be carried over.")
        if self.dirty:
            notes.append("Image is marked dirty (an interrupted write was detected).")
        if self.corrupt:
            notes.append("qemu-img reports the image as corrupt.")
        return notes

    def summary(self) -> str:
        bits = [
            self.format.upper(),
            f"{human_size(self.virtual_size)} virtual",
            f"{human_size(self.actual_size)} on disk",
        ]
        return "  |  ".join(bits)


def _info_argv(path: Path, force_share: bool) -> list[str]:
    args = ["info", "--output=json"]
    if force_share:
        args.append("--force-share")
    args.append(str(path))
    return args


def probe(ctx: QemuContext, path: str | Path) -> DiskInfo:
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"image not found: {target}")

    proc = run_capture(ctx, _info_argv(target, force_share=True), timeout=120)
    if proc.returncode != 0:
        text = output_of(proc)
        if "force-share" in text or "unrecognized option" in text.lower():
            proc = run_capture(ctx, _info_argv(target, force_share=False), timeout=120)
        if proc.returncode != 0:
            raise QemuCommandError([str(ctx.binary), "info", str(target)], proc.returncode, output_of(proc))

    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise QemuCommandError([str(ctx.binary), "info", str(target)], proc.returncode, proc.stdout) from exc

    snapshots = tuple(
        SnapshotInfo(
            id=str(item.get("id", "")),
            tag=str(item.get("tag", "")),
            vm_size=item.get("vm-size"),
            date_sec=item.get("date-sec"),
        )
        for item in data.get("snapshots", [])
        if isinstance(item, dict)
    )

    return DiskInfo(
        path=target,
        format=str(data.get("format", "unknown")),
        virtual_size=int(data.get("virtual-size", 0)),
        actual_size=data.get("actual-size"),
        cluster_size=data.get("cluster-size"),
        backing_file=data.get("backing-filename"),
        backing_format=data.get("backing-filename-format"),
        encrypted=bool(data.get("encrypted", False)),
        dirty=bool(data.get("dirty-flag", False)),
        corrupt=bool(data.get("corrupt", False)),
        snapshots=snapshots,
        raw=data,
    )
