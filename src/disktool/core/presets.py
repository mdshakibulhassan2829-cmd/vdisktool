"""Friendly targets that map to a format plus a set of options."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Preset:
    id: str
    label: str
    description: str
    format: str
    options: dict[str, str] = field(default_factory=dict)


PRESETS: tuple[Preset, ...] = (
    Preset(
        id="proxmox",
        label="Proxmox VE / libvirt / KVM",
        description="QCOW2 with modern compatibility.",
        format="qcow2",
        options={"compat": "1.1"},
    ),
    Preset(
        id="virtualbox",
        label="VirtualBox",
        description="VDI, dynamically allocated.",
        format="vdi",
        options={"static": "off"},
    ),
    Preset(
        id="vmware-workstation",
        label="VMware Workstation / Fusion",
        description="VMDK, single sparse file.",
        format="vmdk",
        options={"subformat": "monolithicSparse", "adapter_type": "lsilogic"},
    ),
    Preset(
        id="esxi",
        label="ESXi / OVF import",
        description="VMDK, stream-optimized (required for upload).",
        format="vmdk",
        options={"subformat": "streamOptimized", "adapter_type": "lsilogic"},
    ),
    Preset(
        id="hyperv",
        label="Hyper-V (generation 2)",
        description="VHDX, dynamically expanding.",
        format="vhdx",
        options={"subformat": "dynamic"},
    ),
    Preset(
        id="hyperv-gen1",
        label="Hyper-V (generation 1)",
        description="Legacy VHD, dynamically expanding.",
        format="vpc",
        options={"subformat": "dynamic"},
    ),
    Preset(
        id="raw",
        label="Raw image (dd)",
        description="No container, maximum compatibility.",
        format="raw",
        options={},
    ),
)

PRESET_BY_ID: dict[str, Preset] = {preset.id: preset for preset in PRESETS}
