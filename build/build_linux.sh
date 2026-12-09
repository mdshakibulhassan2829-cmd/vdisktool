#!/usr/bin/env bash
# Build a portable Linux bundle with Nuitka and package a Debian .deb.
# qemu-img is NOT bundled: the package depends on qemu-utils, which apt
# installs automatically. VDiskTool finds it on PATH.
#   sudo apt install patchelf dpkg-dev build-essential python3-venv qemu-utils
#   bash build/build_linux.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || { echo "create the venv first: python3 -m venv .venv"; exit 1; }

VERSION="$(PYTHONPATH="$ROOT/src" "$PY" -c 'import disktool; print(disktool.__version__)')"
export PYTHONPATH="$ROOT/src"

rm -rf dist
"$PY" -m nuitka \
    --standalone \
    --enable-plugin=pyside6 \
    --include-package=disktool \
    --include-data-file=vendor/VERSIONS.yaml=vendor/VERSIONS.yaml \
    --include-data-dir=LICENSES=LICENSES \
    --include-data-file=LICENSE=LICENSE \
    --include-data-file=THIRD_PARTY_NOTICES.md=THIRD_PARTY_NOTICES.md \
    --include-data-file=README.md=README.md \
    --nofollow-import-to=tkinter \
    --output-dir=dist \
    --output-filename=vdisktool \
    build/launcher.py

DIST="$ROOT/dist/launcher.dist"
[ -d "$DIST" ] || DIST="$ROOT/dist/vdisktool.dist"
[ -d "$DIST" ] || { echo "cannot find Nuitka output"; exit 1; }

# selftest needs qemu-img from qemu-utils; skip only if absent.
if command -v qemu-img >/dev/null 2>&1; then
    "$DIST/vdisktool" selftest
else
    echo "warning: qemu-img not on PATH; skipping selftest"
fi

# ------------------------------------------------------------------ .deb
PKG="$ROOT/build/deb"
rm -rf "$PKG"
mkdir -p "$PKG/DEBIAN" "$PKG/usr/lib/vdisktool" "$PKG/usr/bin"
cp -a "$DIST/." "$PKG/usr/lib/vdisktool/"
ln -sf /usr/lib/vdisktool/vdisktool "$PKG/usr/bin/vdisktool"

cat > "$PKG/DEBIAN/control" <<EOF
Package: vdisktool
Version: $VERSION
Section: utils
Priority: optional
Architecture: amd64
Depends: libc6 (>= 2.38), qemu-utils
Recommends: libgl1, libegl1, libxkbcommon-x11-0, libxcb-cursor0, libdbus-1-3
Maintainer: VDiskTool <noreply@example.invalid>
Description: Virtual disk image converter built on qemu-img
 Convert between raw, qcow2, qcow, vmdk, vdi, vhdx and vpc images
 with a GUI, a TUI and a CLI. Depends on qemu-utils for qemu-img.
EOF

dpkg-deb --build --root-owner-group "$PKG" "$ROOT/dist/vdisktool_${VERSION}_amd64.deb"
echo "built $ROOT/dist/vdisktool_${VERSION}_amd64.deb"
