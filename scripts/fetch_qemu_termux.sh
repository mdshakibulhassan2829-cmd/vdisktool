#!/usr/bin/env bash
# Stage a portable qemu-img for Termux. Run INSIDE Termux.
#   pkg install qemu-utils python
#   bash scripts/fetch_qemu_termux.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/vendor/qemu/termux-aarch64"

if [ -z "${TERMUX_VERSION:-}" ]; then
    echo "this script must run inside Termux" >&2
    exit 1
fi

SRC="$PREFIX/bin/qemu-img"
if [ ! -x "$SRC" ]; then
    echo "qemu-img missing. Run: pkg install qemu-utils" >&2
    exit 1
fi

rm -rf "$DEST"
mkdir -p "$DEST/bin" "$DEST/lib"
cp -L "$SRC" "$DEST/bin/qemu-img"

# Bundle Termux libraries; leave the Android/bionic runtime to the OS.
ldd "$SRC" | awk '/=> \//{print $3}' | while read -r lib; do
    base="$(basename "$lib")"
    case "$base" in
        libc.so|libm.so|libdl.so|liblog.so|libandroid.so|libstdc++.so|libc++_shared.so|ld-android.so|linker64) continue ;;
    esac
    cp -L "$lib" "$DEST/lib/"
done

LD_LIBRARY_PATH="$DEST/lib" "$DEST/bin/qemu-img" --version | head -n 1 | tee "$DEST/VERSION.txt"
echo "staged into $DEST"
