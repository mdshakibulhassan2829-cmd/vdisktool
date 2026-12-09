"""Locate and validate the qemu-img binary for this platform.

Resolution order:
  1. explicit override argument / QEMU_IMG / VDISKTOOL_QEMU_IMG
  2. bundled vendor/qemu/<platform>/bin
  3. PATH
  4. well-known install locations
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import platform as plat
from .errors import QemuNotFound
from .resource import qemu_vendor_dir

_VERSION_RE = re.compile(r"qemu-img\s+(?:version\s+)?(\d+)\.(\d+)(?:\.(\d+))?", re.IGNORECASE)
_ANY_VERSION_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")

EXE_NAME = "qemu-img.exe" if plat.is_windows() else "qemu-img"


@dataclass(frozen=True)
class QemuContext:
    binary: Path
    bin_dir: Path
    lib_dir: Path | None
    env: dict[str, str]
    version: tuple[int, int, int]
    version_string: str
    source: str

    @property
    def version_text(self) -> str:
        return ".".join(str(part) for part in self.version)

    def at_least(self, major: int, minor: int, patch: int = 0) -> bool:
        return self.version >= (major, minor, patch)


def build_env(bin_dir: Path | None, lib_dir: Path | None = None) -> dict[str, str]:
    env = dict(os.environ)
    prefix: list[str] = []
    if bin_dir is not None:
        prefix.append(str(bin_dir))
    if lib_dir is not None and plat.is_windows():
        prefix.append(str(lib_dir))
    if prefix:
        env["PATH"] = os.pathsep.join(prefix + [env.get("PATH", "")])
    if lib_dir is not None and not plat.is_windows():
        key = "DYLD_LIBRARY_PATH" if plat.is_macos() else "LD_LIBRARY_PATH"
        current = env.get(key, "")
        env[key] = os.pathsep.join([str(lib_dir)] + ([current] if current else []))
    return env


def _read_version(exe: Path, env: dict[str, str]) -> tuple[tuple[tuple[int, int, int], str] | None, str]:
    try:
        proc = subprocess.run(
            [str(exe), "--version"],
            capture_output=True,
            text=True,
            env=env,
            timeout=25,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"{exe}: {exc}"
    output = ((proc.stdout or "") + (proc.stderr or "")).strip()
    if proc.returncode != 0:
        return None, f"{exe}: exit {proc.returncode}: {output[:200]}"
    match = _VERSION_RE.search(output) or _ANY_VERSION_RE.search(output)
    if not match:
        return None, f"{exe}: unparseable version output {output[:120]!r}"
    version = (int(match.group(1)), int(match.group(2)), int(match.group(3) or 0))
    first_line = output.splitlines()[0] if output else ""
    return (version, first_line), ""


def _bundled_candidate() -> tuple[Path, Path, Path | None, str]:
    base = qemu_vendor_dir()
    bin_dir = base / "bin"
    lib_dir = base / "lib"
    # "bundled" = shipped inside the app folder. On Windows this is populated
    # by setup.bat; on older bundles it was committed. Same location either way.
    return bin_dir / EXE_NAME, bin_dir, (lib_dir if lib_dir.is_dir() else None), "bundled"


def _known_paths():
    if plat.is_windows():
        roots = (
            os.environ.get("ProgramFiles"),
            os.environ.get("ProgramW6432"),
            os.environ.get("LOCALAPPDATA"),
        )
        for root in roots:
            if root:
                yield Path(root) / "qemu" / "qemu-img.exe"
        yield Path(r"C:\qemu\qemu-img.exe")
    elif plat.is_termux():
        prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
        yield Path(prefix) / "bin" / "qemu-img"
    else:
        for path in ("/usr/bin/qemu-img", "/usr/local/bin/qemu-img", "/snap/bin/qemu-img"):
            yield Path(path)


def _setup_help() -> str:
    if plat.is_windows():
        return (
            "Windows: run setup.bat once in the VDiskTool folder to download\n"
            "the pinned qemu-img (needs internet), or add a manual QEMU install\n"
            "to PATH (https://qemu.weilnetz.de/w64/)."
        )
    if plat.is_termux():
        return "Termux: run  pkg install qemu-utils python  then try again."
    return (
        "Linux: install qemu-utils, e.g.  sudo apt install qemu-utils  (Debian/Ubuntu)\n"
        "  or  sudo dnf install qemu-img  (Fedora)  /  sudo pacman -S qemu-img  (Arch)."
    )


def _not_found_message() -> str:
    expected = qemu_vendor_dir()
    lines = [
        "qemu-img was not found.",
        f"Checked location: {expected}",
        _setup_help(),
    ]
    return "\n".join(lines)


def locate(override: str | Path | None = None) -> QemuContext:
    failures: list[str] = []

    def consider(exe: Path, bin_dir: Path, lib_dir: Path | None, source: str) -> QemuContext | None:
        exe = Path(exe)
        if not exe.exists():
            return None
        env = build_env(bin_dir, lib_dir)
        result, error = _read_version(exe, env)
        if result is None:
            failures.append(error)
            return None
        version, version_string = result
        return QemuContext(
            binary=exe,
            bin_dir=bin_dir,
            lib_dir=lib_dir,
            env=env,
            version=version,
            version_string=version_string,
            source=source,
        )

    explicit = override or os.environ.get("VDISKTOOL_QEMU_IMG") or os.environ.get("QEMU_IMG")
    if explicit:
        exe = Path(explicit).expanduser()
        context = consider(exe, exe.parent, None, "override")
        if context:
            return context
        raise QemuNotFound(f"Configured qemu-img is not usable: {explicit}", failures)

    if plat.is_termux():
        # On Termux the packaged qemu-img matches the Android prefix exactly and
        # is refreshed by `pkg upgrade`; prefer it over our cross-built copy.
        for candidate in _known_paths():
            context = consider(candidate, candidate.parent, None, "known")
            if context:
                return context

    exe, bin_dir, lib_dir, source = _bundled_candidate()
    context = consider(exe, bin_dir, lib_dir, source)
    if context:
        return context

    which = shutil.which("qemu-img")
    if which:
        path = Path(which)
        context = consider(path, path.parent, None, "path")
        if context:
            return context

    for candidate in _known_paths():
        context = consider(candidate, candidate.parent, None, "known")
        if context:
            return context

    raise QemuNotFound(_not_found_message(), failures)


def diagnostics(context: QemuContext | None) -> dict[str, str]:
    info = {
        "platform": plat.description(),
        "termux": str(plat.is_termux()),
        "vendor_dir": str(qemu_vendor_dir()),
    }
    if context is not None:
        info.update(
            {
                "qemu_img": str(context.binary),
                "qemu_version": context.version_text,
                "qemu_source": context.source,
                "qemu_lib_dir": str(context.lib_dir) if context.lib_dir else "",
            }
        )
    return info
