"""Declarative format/option metadata. Both the GUI and the TUI render from this."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

OptionKind = Literal["choice", "bool", "int", "size"]


@dataclass(frozen=True)
class Option:
    key: str
    label: str
    kind: OptionKind = "choice"
    choices: tuple[str, ...] = ()
    default: object = None
    help: str = ""
    min_version: tuple[int, int, int] = (0, 0, 0)
    advanced: bool = False

    def supported(self, version: tuple[int, int, int]) -> bool:
        return version >= self.min_version


@dataclass(frozen=True)
class FormatSpec:
    id: str
    label: str
    ext: str
    can_read: bool = True
    can_write: bool = True
    compression: bool = False
    group: str = "Primary"
    note: str = ""
    options: tuple[Option, ...] = ()

    def option(self, key: str) -> Option | None:
        for option in self.options:
            if option.key == key:
                return option
        return None


FORMATS: tuple[FormatSpec, ...] = (
    FormatSpec(
        id="qcow2",
        label="QCOW2 (QEMU, Proxmox, libvirt)",
        ext=".qcow2",
        compression=True,
        note="Native QEMU format. Supports snapshots, compression and thin provisioning.",
        options=(
            Option(
                "compat",
                "Compatibility level",
                choices=("1.1", "0.10"),
                default="1.1",
                help="0.10 is only needed by very old QEMU builds.",
            ),
            Option(
                "cluster_size",
                "Cluster size (bytes)",
                kind="int",
                default=None,
                advanced=True,
                help="Leave empty for the default 64 KiB. Must be 512..2097152 and a power of two.",
            ),
            Option(
                "preallocation",
                "Preallocation",
                choices=("off", "metadata", "falloc", "full"),
                default="off",
                help="metadata reserves the metadata; full writes zeros and needs the full size.",
            ),
            Option(
                "compression_type",
                "Compression algorithm",
                choices=("zlib", "zstd", "lz4"),
                default="zlib",
                min_version=(5, 1, 0),
                advanced=True,
                help="Only used together with the Compress switch.",
            ),
        ),
    ),
    FormatSpec(
        id="vmdk",
        label="VMDK (VMware)",
        ext=".vmdk",
        compression=True,
        note="Use streamOptimized for ESXi/OVF import; monolithicSparse for Workstation/Fusion.",
        options=(
            Option(
                "subformat",
                "Variant",
                choices=(
                    "monolithicSparse",
                    "monolithicFlat",
                    "twoGbMaxExtentSparse",
                    "twoGbMaxExtentFlat",
                    "streamOptimized",
                ),
                default="monolithicSparse",
                help="twoGbMax* splits the image into 2 GB extents (old FAT32 limits).",
            ),
            Option(
                "adapter_type",
                "Adapter type",
                choices=("lsilogic", "ide", "buslogic", "legacyESX"),
                default="lsilogic",
                advanced=True,
            ),
            Option("compat6", "VMDK 6 compatibility", kind="bool", default=False, advanced=True),
            Option("hwversion", "Hardware version", kind="int", default=None, advanced=True),
        ),
    ),
    FormatSpec(
        id="vdi",
        label="VDI (VirtualBox)",
        ext=".vdi",
        note="VirtualBox's native format.",
        options=(
            Option(
                "static",
                "Preallocate full size",
                kind="bool",
                default=False,
                help="Produces a fixed-size image instead of a dynamically growing one.",
            ),
        ),
    ),
    FormatSpec(
        id="vhdx",
        label="VHDX (Hyper-V)",
        ext=".vhdx",
        note="Hyper-V generation-2 disks. Fixed or dynamically expanding.",
        options=(
            Option("subformat", "Variant", choices=("dynamic", "fixed"), default="dynamic"),
            Option("block_size", "Block size (bytes)", kind="int", default=None, advanced=True),
            Option("log_size", "Log size (bytes)", kind="int", default=None, advanced=True),
            Option("force_size", "Force size", kind="bool", default=False, advanced=True),
        ),
    ),
    FormatSpec(
        id="vpc",
        label="VHD (Virtual PC / Hyper-V gen-1)",
        ext=".vhd",
        note="Legacy VHD container, limited to 2040 GiB unless force_size is set.",
        options=(
            Option("subformat", "Variant", choices=("dynamic", "fixed"), default="dynamic"),
            Option("force_size", "Force size beyond 2040 GiB", kind="bool", default=False, advanced=True),
        ),
    ),
    FormatSpec(
        id="raw",
        label="RAW (plain disk image)",
        ext=".img",
        note="No metadata, maximum compatibility, sizes on disk equal the virtual size.",
    ),
    FormatSpec(
        id="qcow",
        label="QCOW (legacy QEMU v1)",
        ext=".qcow",
        compression=True,
        group="Legacy",
        note="Obsolete. Use QCOW2 unless a tool demands v1.",
    ),
    FormatSpec(
        id="parallels",
        label="Parallels HDD",
        ext=".hdd",
        group="Legacy",
        can_write=False,
    ),
    FormatSpec(
        id="qed",
        label="QED (legacy QEMU)",
        ext=".qed",
        group="Legacy",
        can_write=False,
    ),
    FormatSpec(
        id="bochs",
        label="Bochs growable image",
        ext=".bochs",
        group="Legacy",
        can_write=False,
    ),
    FormatSpec(
        id="dmg",
        label="DMG (Apple disk image)",
        ext=".dmg",
        group="Archive",
        can_write=False,
        note="Read-only in qemu-img: good for inspecting macOS disk images.",
    ),
    FormatSpec(
        id="luks",
        label="LUKS encrypted container",
        ext=".luks",
        group="Archive",
        can_write=False,
        note="Encrypted; qemu-img will prompt for a passphrase.",
    ),
)

FORMAT_BY_ID: dict[str, FormatSpec] = {spec.id: spec for spec in FORMATS}


def get_format(format_id: str) -> FormatSpec:
    try:
        return FORMAT_BY_ID[format_id]
    except KeyError:
        raise KeyError(f"unknown format: {format_id!r}") from None


def read_formats() -> list[FormatSpec]:
    return [spec for spec in FORMATS if spec.can_read]


def write_formats() -> list[FormatSpec]:
    return [spec for spec in FORMATS if spec.can_write]


def visible_options(format_id: str, version: tuple[int, int, int], include_advanced: bool = True) -> list[Option]:
    spec = get_format(format_id)
    result = []
    for option in spec.options:
        if not include_advanced and option.advanced:
            continue
        if not option.supported(version):
            continue
        result.append(option)
    return result


def default_options(format_id: str) -> dict[str, object]:
    spec = get_format(format_id)
    return {option.key: option.default for option in spec.options if option.default not in (None, "")}
