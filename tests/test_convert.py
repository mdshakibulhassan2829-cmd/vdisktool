from __future__ import annotations

from pathlib import Path

import pytest

from disktool.core.convert import ConvertSpec, build_argv, effective_options
from disktool.core.locate import QemuContext


def make_context(version=(11, 1, 0)) -> QemuContext:
    return QemuContext(
        binary=Path("/usr/bin/qemu-img"),
        bin_dir=Path("/usr/bin"),
        lib_dir=None,
        env={},
        version=version,
        version_string="qemu-img 11.1.0",
        source="path",
    )


def test_basic_argv():
    spec = ConvertSpec(source=Path("in.qcow2"), target=Path("out.vdi"), target_format="vdi")
    argv = build_argv(make_context(), spec)
    assert argv[0].endswith("qemu-img")
    assert argv[1] == "convert"
    assert "-p" in argv
    assert argv[argv.index("-O") + 1] == "vdi"
    assert argv[-2:] == ["in.qcow2", "out.vdi"]


def test_source_format_is_optional():
    spec = ConvertSpec(source=Path("a"), target=Path("b"), target_format="raw")
    assert "-f" not in build_argv(make_context(), spec)

    spec2 = ConvertSpec(source=Path("a"), target=Path("b"), target_format="raw", source_format="qcow2")
    argv = build_argv(make_context(), spec2)
    assert argv[argv.index("-f") + 1] == "qcow2"


def test_compress_forces_stream_optimized_vmdk():
    spec = ConvertSpec(source=Path("a"), target=Path("b.vmdk"), target_format="vmdk", compress=True)
    options = effective_options(spec)
    assert options["subformat"] == "streamOptimized"
    argv = build_argv(make_context(), spec)
    assert "subformat=streamOptimized" in argv[argv.index("-o") + 1]


def test_explicit_vmdk_subformat_is_kept():
    spec = ConvertSpec(
        source=Path("a"),
        target=Path("b.vmdk"),
        target_format="vmdk",
        compress=True,
        options={"subformat": "monolithicSparse"},
    )
    assert effective_options(spec)["subformat"] == "monolithicSparse"


def test_booleans_become_on_off():
    spec = ConvertSpec(
        source=Path("a"),
        target=Path("b.vdi"),
        target_format="vdi",
        options={"static": True},
    )
    argv = build_argv(make_context(), spec)
    assert "static=on" in argv[argv.index("-o") + 1]


def test_empty_values_are_dropped():
    spec = ConvertSpec(
        source=Path("a"),
        target=Path("b.qcow2"),
        target_format="qcow2",
        options={"compat": "1.1", "cluster_size": "", "preallocation": None},
    )
    argv = build_argv(make_context(), spec)
    assert argv[argv.index("-o") + 1] == "compat=1.1"


def test_same_source_and_target_rejected():
    spec = ConvertSpec(source=Path("disk.img"), target=Path("disk.img"), target_format="raw")
    with pytest.raises(ValueError):
        build_argv(make_context(), spec)


def test_flags():
    spec = ConvertSpec(
        source=Path("a"),
        target=Path("b"),
        target_format="raw",
        skip_zeroes=True,
        parallel=4,
        cache="unsafe",
    )
    argv = build_argv(make_context(), spec)
    assert "-n" in argv
    assert argv[argv.index("-m") + 1] == "4"
    assert argv[argv.index("-t") + 1] == "unsafe"
