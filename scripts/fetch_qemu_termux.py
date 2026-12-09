#!/usr/bin/env python3
"""Cross-stage Termux aarch64 qemu-img plus every shared library it needs.

Runs on any Linux host (Debian/Ubuntu) with dpkg-deb available. It reads the
Termux package index, resolves the dependency closure of qemu-utils, extracts
the .debs and copies qemu-img and the shared objects into

    vendor/qemu/termux-aarch64/{bin,lib}

so the Android/Termux archive does not need `pkg install qemu-utils`.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = "https://packages.termux.dev/apt/termux-main"
INDEX = f"{REPO}/dists/stable/main/binary-aarch64/Packages.gz"
PACKAGE = "qemu-utils"

# Supplied by Android / bionic, never bundle these.
SYSTEM_LIBS = {
    "libc.so",
    "libm.so",
    "libdl.so",
    "liblog.so",
    "libandroid.so",
    "libstdc++.so",
    "libc++_shared.so",
    "libEGL.so",
    "libGLESv2.so",
    "libOpenSLES.so",
    "libvulkan.so",
    "libjnigraphics.so",
    "ld-android.so",
    "linker64",
    "linker",
}


def parse_index(text: str) -> dict[str, dict[str, str]]:
    packages: dict[str, dict[str, str]] = {}
    stanza: dict[str, str] = {}
    last_key = ""
    for line in text.splitlines() + [""]:
        if not line.strip():
            if stanza.get("Package") and stanza.get("Filename"):
                packages[stanza["Package"]] = stanza
            stanza = {}
            last_key = ""
            continue
        if line[:1] in (" ", "\t") and last_key:
            stanza[last_key] += "\n" + line.strip()
            continue
        if ":" in line:
            key, value = line.split(":", 1)
            last_key = key.strip()
            stanza[last_key] = value.strip()
    return packages


def dep_names(value: str) -> list[str]:
    names: list[str] = []
    for group in value.split(","):
        group = group.strip()
        if not group:
            continue
        for alternative in group.split("|"):
            name = re.split(r"[ (:]", alternative.strip(), maxsplit=1)[0]
            if name:
                names.append(name)
                break
    return names


def resolve(packages: dict[str, dict[str, str]], root: str) -> list[dict[str, str]]:
    order: list[str] = []
    seen: set[str] = set()
    queue = [root]
    while queue:
        name = queue.pop(0)
        if name in seen:
            continue
        seen.add(name)
        stanza = packages.get(name)
        if stanza is None:
            print(f"warning: package {name!r} is not in the index", file=sys.stderr)
            continue
        order.append(name)
        queue.extend(dep_names(stanza.get("Depends", "")))
    return [packages[name] for name in order]


def download(stanza: dict[str, str], cache: Path) -> Path:
    filename = stanza["Filename"]
    local = cache / Path(filename).name
    if local.is_file() and local.stat().st_size == int(stanza.get("Size", "0") or 0):
        return local
    url = f"{REPO}/{filename}"
    print(f"fetching {url}")
    local.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url) as response, open(local, "wb") as handle:
        shutil.copyfileobj(response, handle)
    return local


def so_names(root: Path) -> set[str]:
    found: set[str] = set()
    libdir = root / "data/data/com.termux/files/usr/lib"
    if not libdir.is_dir():
        return found
    for path in libdir.rglob("*.so*"):
        if path.is_file() or path.is_symlink():
            found.add(path.name)
    return found


def needed_libraries(path: Path) -> list[str]:
    result = subprocess.run(
        ["readelf", "-d", str(path)],
        capture_output=True,
        text=True,
    )
    return re.findall(r"NEEDED\).*?\[(.+?)\]", result.stdout)


def stage(root: Path, packages: list[dict[str, str]], cache: Path, dest: Path) -> None:
    bin_dest = dest / "bin"
    lib_dest = dest / "lib"
    if dest.exists():
        shutil.rmtree(dest)
    bin_dest.mkdir(parents=True)
    lib_dest.mkdir(parents=True)

    qemu_img = None
    available: dict[str, Path] = {}

    for stanza in packages:
        deb = download(stanza, cache)
        extract = root / stanza["Package"]
        if extract.exists():
            shutil.rmtree(extract)
        extract.mkdir(parents=True)
        subprocess.run(["dpkg-deb", "-x", str(deb), str(extract)], check=True)

        candidate = extract / "data/data/com.termux/files/usr/bin/qemu-img"
        if candidate.is_file():
            qemu_img = candidate

        libdir = extract / "data/data/com.termux/files/usr/lib"
        if libdir.is_dir():
            for path in libdir.rglob("*.so*"):
                if not (path.is_file() or path.is_symlink()):
                    continue
                available.setdefault(path.name, path)

    if qemu_img is None:
        raise SystemExit("qemu-img not found in the extracted packages")

    # Copy only the transitive closure of shared objects qemu-img links to.
    copied: dict[str, Path] = {}
    missing: set[str] = set()
    scanned: set[Path] = set()
    queue: list[Path] = [qemu_img.resolve()]
    while queue:
        current = queue.pop(0)
        if current in scanned:
            continue
        scanned.add(current)
        for name in needed_libraries(current):
            if name in SYSTEM_LIBS or name in copied:
                continue
            source = available.get(name)
            if source is None:
                missing.add(name)
                continue
            real = source.resolve()
            shutil.copy2(real, lib_dest / name)
            copied[name] = real
            queue.append(real)

    shutil.copy2(qemu_img.resolve(), bin_dest / "qemu-img")
    os.chmod(bin_dest / "qemu-img", 0o755)

    if missing:
        raise SystemExit(
            "unresolved sonames (bundle would not load): " + ", ".join(sorted(missing))
        )

    total = sum(path.stat().st_size for path in lib_dest.iterdir())
    print(f"staged {len(copied)} libraries ({total / 1e6:.1f} MB) into {dest}")


def pinned_info(root: Path) -> dict[str, str]:
    """Read the termux-aarch64 block from vendor/VERSIONS.yaml without PyYAML."""
    path = root / "vendor" / "VERSIONS.yaml"
    if not path.is_file():
        return {}
    info: dict[str, str] = {}
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^  termux-aarch64:\s*$", line):
            inside = True
            continue
        if not inside:
            continue
        if line.startswith("    "):
            key, _, value = line.strip().partition(":")
            info[key.strip()] = value.strip().strip('"')
        elif line.startswith("  ") and not line.startswith("    "):
            break
    return info


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def check_pin(packages: dict[str, dict[str, str]], root: Path) -> None:
    info = pinned_info(root)
    pinned = info.get("package") or info.get("version")
    actual = packages[PACKAGE].get("Version", "?")
    if pinned and pinned != actual:
        if os.environ.get("VDISKTOOL_ALLOW_QEMU_DRIFT") == "1":
            print(f"warning: qemu-utils drifted from {pinned} to {actual}", file=sys.stderr)
        else:
            raise SystemExit(
                f"qemu-utils drifted: pinned {pinned}, repository has {actual}.\n"
                "Update vendor/VERSIONS.yaml (and re-test), or set "
                "VDISKTOOL_ALLOW_QEMU_DRIFT=1 to build anyway."
            )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=None)
    parser.add_argument("--cache", type=Path, default=None)
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    dest = args.dest or root / "vendor" / "qemu" / "termux-aarch64"
    cache = args.cache or root / ".cache" / "termux-debs"

    if shutil.which("dpkg-deb") is None:
        raise SystemExit("dpkg-deb is required (apt install dpkg)")

    print(f"reading {INDEX}")
    with urllib.request.urlopen(INDEX) as response:
        index = gzip.decompress(response.read()).decode("utf-8", "replace")

    packages = parse_index(index)
    check_pin(packages, root)
    closure = resolve(packages, PACKAGE)
    print("packages: " + ", ".join(stanza["Package"] for stanza in closure))

    with tempfile.TemporaryDirectory(prefix="termux-qemu-") as tmp:
        stage(Path(tmp), closure, cache, dest)

    info = pinned_info(root)
    deb = cache / Path(packages[PACKAGE]["Filename"]).name
    expected = info.get("sha256", "").lower()
    if deb.is_file():
        actual_hash = sha256_of(deb)
        if expected and actual_hash != expected:
            print(
                f"warning: qemu-utils sha256 is {actual_hash}, pin says {expected} "
                "(same version was rebuilt upstream?)",
                file=sys.stderr,
            )
        elif not expected:
            print(f"note: qemu-utils sha256 {actual_hash} (not pinned)")

    (dest / "VERSION.txt").write_text(
        f'qemu-utils {packages[PACKAGE].get("Version", "?")}\n'
        f'architecture {packages[PACKAGE].get("Architecture", "?")}\n'
        f'source {REPO}\n',
        encoding="utf-8",
    )
    (dest / "PACKAGES.txt").write_text(
        "".join(
            f'{stanza["Package"]} {stanza.get("Version", "?")}\n'
            for stanza in closure
        ),
        encoding="utf-8",
    )
    print(f"done: {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
