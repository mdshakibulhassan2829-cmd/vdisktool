#!/usr/bin/env bash
# Build the Termux aarch64 archive: Python sources and the installer.
# No qemu-img, no shared libraries, no wheels are bundled: the on-device
# installer pulls python + qemu-utils + the pure-Python deps from Termux.
#
#   bash build/build_termux.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-python3}"
VERSION="$("$PY" -c 'import sys; sys.path.insert(0, "src"); import disktool; print(disktool.__version__)')"
NAME="VDiskTool-termux-aarch64"
STAGE="$ROOT/dist/termux/$NAME"

echo "== VDiskTool $VERSION :: Termux archive =="

rm -rf "$STAGE"
mkdir -p "$STAGE/vendor"

cp -a src "$STAGE/src"
cp -a vendor/VERSIONS.yaml "$STAGE/vendor/VERSIONS.yaml"
cp -a LICENSES THIRD_PARTY_NOTICES.md README.md LICENSE "$STAGE/"
cp -a packaging/termux/install.sh "$STAGE/install.sh"
chmod 755 "$STAGE/install.sh"

cat > "$STAGE/QUICKSTART.txt" <<'EOF'
VDiskTool for Termux (Android aarch64)
======================================

1. Extract this archive somewhere persistent, e.g.:

     mkdir -p ~/apps && tar -xzf VDiskTool-termux-aarch64.tar.gz -C ~/apps

2. Install (downloads python and qemu-utils from Termux repos):

     bash ~/apps/VDiskTool-termux-aarch64/install.sh

3. Run:

     vdisktool            # TUI
     vdisktool --help     # CLI

Nothing is bundled; the installer uses `pkg install python qemu-utils`
and `pip install textual rich platformdirs`.
EOF

mkdir -p "$ROOT/dist"
ARCHIVE="$ROOT/dist/$NAME.tar.gz"
rm -f "$ARCHIVE"
tar -czf "$ARCHIVE" -C "$ROOT/dist/termux" "$NAME"

SIZE="$(du -h "$ARCHIVE" | cut -f1)"
echo "built $ARCHIVE ($SIZE)"
