#!/usr/bin/env bash
# Build the Termux aarch64 archive: Python sources, pure-Python wheels and a
# bundled aarch64 qemu-img with its shared libraries.
#
# Cross-builds on any Debian/Ubuntu host (needs dpkg, binutils, python3, pip).
# The archive installs with `bash install.sh` on the device.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-python3}"
VERSION="$("$PY" -c 'import sys; sys.path.insert(0, "src"); import disktool; print(disktool.__version__)')"
NAME="VDiskTool-termux-aarch64"
STAGE="$ROOT/dist/termux/$NAME"

echo "== VDiskTool $VERSION :: Termux archive =="

echo "fetching qemu-img for Termux..."
"$PY" scripts/fetch_qemu_termux.py

echo "downloading pure-Python wheels..."
rm -rf vendor/wheels
mkdir -p vendor/wheels
"$PY" -m pip download --disable-pip-version-check --only-binary=:all: \
    --dest vendor/wheels textual rich platformdirs

rm -rf "$STAGE"
mkdir -p "$STAGE"

cp -a src "$STAGE/src"
mkdir -p "$STAGE/vendor/qemu"
cp -a vendor/qemu/termux-aarch64 "$STAGE/vendor/qemu/termux-aarch64"
cp -a vendor/VERSIONS.yaml "$STAGE/vendor/VERSIONS.yaml"
cp -a vendor/wheels "$STAGE/vendor/wheels"
cp -a LICENSES THIRD_PARTY_NOTICES.md README.md LICENSE "$STAGE/"
cp -a packaging/termux/install.sh "$STAGE/install.sh"
chmod 755 "$STAGE/install.sh"

cat > "$STAGE/QUICKSTART.txt" <<'EOF'
VDiskTool for Termux (Android aarch64)
======================================

1. Extract this archive somewhere persistent, e.g.:

     mkdir -p ~/apps && tar -xzf VDiskTool-termux-aarch64.tar.gz -C ~/apps

2. Install:

     bash ~/apps/VDiskTool-termux-aarch64/install.sh

3. Run:

     vdisktool            # TUI
     vdisktool --help     # CLI

The installer pulls Python from Termux and installs the bundled wheels
offline. If the bundled qemu-img does not run on your device it installs
qemu-utils automatically.
EOF

mkdir -p "$ROOT/dist"
ARCHIVE="$ROOT/dist/$NAME.tar.gz"
rm -f "$ARCHIVE"
tar -czf "$ARCHIVE" -C "$ROOT/dist/termux" "$NAME"

SIZE="$(du -h "$ARCHIVE" | cut -f1)"
echo "built $ARCHIVE ($SIZE)"
