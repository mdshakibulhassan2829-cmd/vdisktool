#!/data/data/com.termux/files/usr/bin/bash
# Install VDiskTool inside Termux. Run this from the extracted archive:
#   bash install.sh
# Requires pkg/apt network access; it installs qemu-utils and the Python
# dependencies from the Termux repositories (nothing is bundled).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
: "${PREFIX:=/data/data/com.termux/files/usr}"
: "${HOME:=/data/data/com.termux/files/home}"

if [ -z "${TERMUX_VERSION:-}" ] && [ ! -d "$PREFIX/bin" ]; then
    echo "This installer must run inside Termux." >&2
    exit 1
fi

echo "== VDiskTool :: Termux installer =="

echo "installing system dependencies (python, qemu-utils)..."
pkg install -y python qemu-utils

echo "installing Python dependencies..."
python -m pip install --disable-pip-version-check --upgrade \
    textual rich platformdirs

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
