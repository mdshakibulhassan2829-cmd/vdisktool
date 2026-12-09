# Third-party notices

VDiskTool itself is licensed under the GNU General Public License v3.0 or later.

It bundles and invokes the following third-party components.

## QEMU (`qemu-img`)

- Version: pinned per platform in `vendor/VERSIONS.yaml`
  (Windows 11.1.0, Linux from the distribution package, Termux 11.1.2)
- License: GNU General Public License v2.0
- Source: https://www.qemu.org/ , https://gitlab.com/qemu-project/qemu
- Windows builds: https://qemu.weilnetz.de/

QEMU is distributed unmodified as a separate executable and invoked as a
subprocess. Corresponding source for the bundled QEMU versions is available
from the URLs above; a written offer is included in each release.

## Qt for Python (PySide6)

- License: GNU Lesser General Public License v3.0 (LGPL-3.0-only)
- Source: https://code.qt.io/cgit/pyside/pyside-setup.git/
- Bundled dynamically (onedir). The Qt shared libraries are shipped as separate
  files under `_internal/` and may be replaced by the user.

## Textual / Rich

- License: MIT
- Source: https://github.com/Textualize/textual , https://github.com/Textualize/rich

## platformdirs

- License: MIT
- Source: https://github.com/platformdirs/platformdirs

Full license texts live in `LICENSES/`.
