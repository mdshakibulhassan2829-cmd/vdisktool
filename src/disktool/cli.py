"""Command line interface: convert / info / verify / doctor / formats / selftest."""

from __future__ import annotations

import argparse
import sys
import threading
from pathlib import Path

from . import APP_NAME, __version__
from .core import presets as presets_mod
from .core import registry
from .core.convert import ConvertSpec, run_convert
from .core.errors import ConversionCancelled, DisktoolError, QemuNotFound
from .core.locate import diagnostics, locate
from .core.probe import probe
from .core.sizes import human_duration, human_rate, human_size
from .core.verify import check, compare
from .selftest import run_selftest


def _parse_options(raw: list[str] | None) -> dict[str, str]:
    result: dict[str, str] = {}
    for item in raw or []:
        if "=" not in item:
            raise SystemExit(f"invalid -o value {item!r}, expected key=value")
        key, value = item.split("=", 1)
        result[key.strip()] = value.strip()
    return result


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vdisktool", description=f"{APP_NAME} {__version__}")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    sub = parser.add_subparsers(dest="command")

    info = sub.add_parser("info", help="inspect a disk image")
    info.add_argument("path")

    formats = sub.add_parser("formats", help="list supported formats")

    convert = sub.add_parser("convert", help="convert a disk image")
    convert.add_argument("source")
    convert.add_argument("target")
    convert.add_argument("-O", "--format", dest="target_format", help="target format id")
    convert.add_argument("-f", "--source-format", dest="source_format", default=None)
    convert.add_argument("-o", "--option", action="append", metavar="KEY=VALUE")
    convert.add_argument("-p", "--preset", help="platform preset id")
    convert.add_argument("-c", "--compress", action="store_true")
    convert.add_argument("-n", "--skip-zeroes", action="store_true")

    verify = sub.add_parser("verify", help="check and compare images")
    verify.add_argument("first")
    verify.add_argument("second", nargs="?")
    verify.add_argument("--format", dest="first_format", default=None)

    sub.add_parser("doctor", help="show environment diagnostics")
    sub.add_parser("selftest", help="run the built-in conversion round-trip")

    return parser


def _cmd_info(args) -> int:
    ctx = locate()
    info = probe(ctx, args.path)
    print(f"path        : {info.path}")
    print(f"format      : {info.format}")
    print(f"virtual size: {human_size(info.virtual_size)} ({info.virtual_size} bytes)")
    print(f"on disk     : {human_size(info.actual_size)}")
    if info.cluster_size:
        print(f"cluster     : {info.cluster_size} bytes")
    if info.backing_file:
        print(f"backing     : {info.backing_file}")
    if info.snapshots:
        print("snapshots   :")
        for snap in info.snapshots:
            print(f"  - {snap.tag or snap.id}")
    for warning in info.warnings():
        print(f"warning     : {warning}")
    return 0


def _cmd_formats(args) -> int:
    print(f"{'id':<12}{'w':<3}{'r':<3}label")
    for spec in registry.FORMATS:
        flags = ("Y" if spec.can_write else "-") + "  " + ("Y" if spec.can_read else "-") + "  "
        print(f"{spec.id:<12}{flags}{spec.label}")
    print("\npresets:")
    for preset in presets_mod.PRESETS:
        print(f"  {preset.id:<20}{preset.label}  ->  {preset.format}")
    return 0


def _cmd_convert(args) -> int:
    ctx = locate()
    preset = presets_mod.PRESET_BY_ID.get(args.preset) if args.preset else None
    target_format = args.target_format or (preset.format if preset else None)
    if not target_format:
        raise SystemExit("missing target format: pass -O or --preset")
    registry.get_format(target_format)

    options: dict[str, object] = dict(preset.options) if preset else {}
    options.update(_parse_options(args.option))

    spec = ConvertSpec(
        source=Path(args.source),
        target=Path(args.target),
        target_format=target_format,
        source_format=args.source_format,
        options=options,
        compress=args.compress,
        skip_zeroes=args.skip_zeroes,
    )

    source_info = probe(ctx, spec.source)
    print(f"source : {source_info.summary()}")
    print(f"target : {target_format} -> {spec.target}")

    cancel = threading.Event()

    def on_progress(p) -> None:
        sys.stderr.write(
            f"\r  {p.percent:6.2f}%  {human_rate(p.speed):>12}  ETA {human_duration(p.eta)}   "
        )
        sys.stderr.flush()

    try:
        result = run_convert(
            ctx,
            spec,
            on_progress=on_progress,
            cancel=cancel,
            total_bytes=source_info.actual_size or source_info.virtual_size,
        )
    except ConversionCancelled:
        sys.stderr.write("\r" + " " * 60 + "\r")
        print("cancelled")
        return 130
    except KeyboardInterrupt:
        cancel.set()
        print("\ncancelled")
        return 130

    sys.stderr.write("\r" + " " * 60 + "\r")
    print(f"done in {human_duration(result.elapsed)} -> {result.target}")
    return 0


def _cmd_verify(args) -> int:
    ctx = locate()
    if args.second:
        result = compare(ctx, args.first, args.second, first_format=args.first_format)
        print(("identical" if result.ok else "different") + f" (exit {result.code})")
        if result.output:
            print(result.output)
        return 0 if result.ok else 1
    result = check(ctx, args.first, fmt=args.first_format)
    print(result.summary)
    if result.output:
        print(result.output)
    return 0 if result.ok else 1


def _cmd_doctor(args) -> int:
    try:
        ctx = locate()
    except QemuNotFound as exc:
        print(f"{APP_NAME}: {exc}")
        for attempt in exc.attempts:
            print(f"  tried: {attempt}")
        return 1
    for key, value in diagnostics(ctx).items():
        print(f"{key:<14}: {value}")
    return 0


def _cmd_selftest(args) -> int:
    ctx = locate()
    print(f"using qemu-img {ctx.version_text} ({ctx.source}) at {ctx.binary}")
    ok = run_selftest(ctx)
    print("selftest: OK" if ok else "selftest: FAILED")
    return 0 if ok else 1


_COMMANDS = {
    "info": _cmd_info,
    "formats": _cmd_formats,
    "convert": _cmd_convert,
    "verify": _cmd_verify,
    "doctor": _cmd_doctor,
    "selftest": _cmd_selftest,
}


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    try:
        return _COMMANDS[args.command](args)
    except DisktoolError as exc:
        print(f"{APP_NAME}: {exc}", file=sys.stderr)
        attempts = getattr(exc, "attempts", None)
        for attempt in attempts or []:
            print(f"  tried: {attempt}", file=sys.stderr)
        return 2
