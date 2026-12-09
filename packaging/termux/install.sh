#!/data/data/com.termux/files/usr/bin/bash
# Install VDiskTool inside Termux. Run this from the extracted archive:
#   bash install.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${PREFIX:=/data/data/com.termux/files/usr}"
: "${HOME:=/data/data/com.termux/files/home}"

if [ -z "${TERMUX_VERSION:-}" ] && [ ! -d "$PREFIX/bin" ]; then
    echo "This installer must run inside Termux." >&2
    exit 1
fi

echo "== VDiskTool :: Termux installer =="

if ! command -v python >/dev/null 2>&1; then
    echo "installing Python..."
    pkg install -y python
fi

echo "installing Python dependencies from the bundled wheels..."
python -m pip install --disable-pip-version-check --no-index \
    --find-links "$HERE/vendor/wheels" --upgrade \
    textual rich platformdirs

QEMU="$HERE/vendor/qemu/termux-aarch64/bin/qemu-img"
QEMU_LIB="$HERE/vendor/qemu/termux-aarch64/lib"
if [ -x "$QEMU" ] && LD_LIBRARY_PATH="$QEMU_LIB" "$QEMU" --version >/dev/null 2>&1; then
    echo "bundled qemu-img works."
else
    echo "bundled qemu-img is not usable here; installing Termux qemu-utils..."
    pkg install -y qemu-utils
fi

LAUNCHER="$PREFIX/bin/vdisktool"
cat > "$LAUNCHER" <<EOF
#!$PREFIX/bin/bash
export VDISKTOOL_HOME="$HERE"
export PYTHONPATH="$HERE/src\${PYTHONPATH:+:\$PYTHONPATH}"
exec python -m disktool "\$@"
EOF
chmod 755 "$LAUNCHER"

echo
echo "installed: $LAUNCHER"
echo "  vdisktool            # interactive TUI"
echo "  vdisktool tui        # interactive TUI"
echo "  vdisktool --help     # command line"
echo "  vdisktool selftest   # verify the installation"
