#!/usr/bin/env bash
# Stage a portable qemu-img for Linux x64 from the distro package.
# Run on Debian 13 (trixie) or any glibc x86_64 system with qemu-utils installed.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/vendor/qemu/linux-x64"

case "$(uname -m)" in
    x86_64) ;;
    *) echo "this script targets linux-x64; current arch: $(uname -m)" >&2; exit 1 ;;
esac

SRC="$(command -v qemu-img || true)"
if [ -z "$SRC" ]; then
    echo "qemu-img not installed. Run: sudo apt install qemu-utils" >&2
    exit 1
fi

rm -rf "$DEST"
mkdir -p "$DEST/bin" "$DEST/lib"
cp -L "$SRC" "$DEST/bin/qemu-img"

# Bundle everything except the C runtime / loader, which must come from the host.
ldd "$SRC" | awk '/=> \//{print $3}' | while read -r lib; do
    base="$(basename "$lib")"
    case "$base" in
        libc.so.*|libm.so.*|libpthread.so.*|libdl.so.*|librt.so.*|libresolv.so.*|libnss_*|ld-linux*) continue ;;
    esac
    cp -L "$lib" "$DEST/lib/"
done

if command -v patchelf >/dev/null 2>&1; then
    patchelf --set-rpath '$ORIGIN/../lib' "$DEST/bin/qemu-img"
else
    echo "warning: patchelf not installed; runtime will rely on LD_LIBRARY_PATH" >&2
fi

LD_LIBRARY_PATH="$DEST/lib" "$DEST/bin/qemu-img" --version | head -n 1 | tee "$DEST/VERSION.txt"

ACTUAL_VER="$(LD_LIBRARY_PATH="$DEST/lib" "$DEST/bin/qemu-img" --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n 1)"
PIN="$(awk '/^  linux-x64:/{f=1} f && /^    version:/{gsub(/[" ]/,"",$2); print $2; exit}' "$ROOT/vendor/VERSIONS.yaml")"
if [ -n "$PIN" ] && [ "$PIN" != "$ACTUAL_VER" ]; then
    echo "warning: staged qemu-img is $ACTUAL_VER but vendor/VERSIONS.yaml pins $PIN" >&2
    echo "         update the pin after testing this build, or pin qemu-utils in the image." >&2
fi

echo "staged into $DEST"
