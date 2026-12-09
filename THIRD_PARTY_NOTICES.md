# Third-party notices

VDiskTool itself is licensed under the GNU General Public License v3.0 or
later. The license texts referenced below are in `LICENSES/`.

## QEMU (`qemu-img`)

VDiskTool does not bundle or redistribute QEMU. It invokes the `qemu-img`
program that is installed by the user:

- Windows: the version downloaded by `setup.bat` (pinned in
  `vendor/VERSIONS.yaml`, from https://qemu.weilnetz.de/w64/), or any QEMU
  install on `PATH`
- Linux: the distribution's `qemu-utils` package (the `.deb` declares
  `Depends: qemu-utils`)
- Termux: the `qemu-utils` package from the Termux repository

- License: GNU General Public License v2.0 (`LICENSES/GPL-2.0.txt`)
- Upstream: https://www.qemu.org/ and https://gitlab.com/qemu-project/qemu

QEMU is invoked as a separate executable, never linked into VDiskTool.

## Qt for Python (PySide6)

- License: GNU Lesser General Public License v3.0 (`LICENSES/LGPL-3.0.txt`)
- Source: https://code.qt.io/cgit/pyside/pyside-setup.git/
- Shipped dynamically as separate Qt shared libraries in the Windows and Linux
  onedir bundles, so they can be replaced by the user as the LGPL requires.

## Textual / Rich and their dependencies

- Textual, Rich, Markdown-It-Py, mdit-py-plugins, mdurl, linkify-it-py,
  Pygments, platformdirs, typing_extensions
- Licenses: MIT (`LICENSES/MIT.txt`) and BSD-3-Clause where applicable
- Sources: https://github.com/Textualize/textual
  https://github.com/Textualize/rich https://github.com/Textualize/markdown-it-py
  https://github.com/executablebooks/mdit-py-plugins
  https://github.com/lyfeyaj/linkify-it-py
  https://github.com/pygments/pygments https://github.com/platformdirs/platformdirs

On the Windows and Linux bundles these packages are compiled into the Nuitka
binary. On the Termux source archive they are installed from PyPI by
`install.sh`.
