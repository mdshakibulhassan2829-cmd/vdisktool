# Third-party notices

VDiskTool itself is licensed under the GNU General Public License v3.0 or
later. It bundles and invokes the third-party components below. Full license
texts are in `LICENSES/`.

## QEMU (`qemu-img`)

- Windows x64: 11.1.0, from https://qemu.weilnetz.de/w64/
- Linux x64: 10.0.13, from the Debian 13 (`trixie`) `qemu-utils` package
- Termux aarch64: 11.1.4 (package epoch `1:`), from the Termux
  `qemu-utils` package
- License: GNU General Public License v2.0 (`LICENSES/GPL-2.0.txt`)
- Upstream: https://www.qemu.org/ and https://gitlab.com/qemu-project/qemu

QEMU is distributed unmodified and invoked as a separate executable, never
linked into VDiskTool. Corresponding source for the bundled versions is
available from the upstream URLs above and from the distribution package
archives named in `vendor/VERSIONS.yaml`.

## Qt for Python (PySide6)

- License: GNU Lesser General Public License v3.0 (`LICENSES/LGPL-3.0.txt`)
- Source: https://code.qt.io/cgit/pyside/pyside-setup.git/
- Shipped dynamically as separate Qt shared libraries in a onedir bundle, so
  they can be replaced by the user as the LGPL requires.

## Textual / Rich and their dependencies

- Textual, Rich, Markdown-It-Py, mdit-py-plugins, mdurl, linkify-it-py,
  Pygments, platformdirs, typing_extensions
- Licenses: MIT (`LICENSES/MIT.txt`) and BSD-3-Clause where applicable
- Sources: https://github.com/Textualize/textual
  https://github.com/Textualize/rich https://github.com/Textualize/markdown-it-py
  https://github.com/executablebooks/mdit-py-plugins
  https://github.com/lyfeyaj/linkify-it-py
  https://github.com/pygments/pygments https://github.com/platformdirs/platformdirs

## Termux runtime libraries (Android aarch64 archive)

The Termux archive bundles the shared objects that `qemu-img` needs, extracted
unchanged from the Termux package repository. The exact package versions are
listed in `vendor/qemu/termux-aarch64/PACKAGES.txt`, and the library files are
in `vendor/qemu/termux-aarch64/lib/`.

| Component | License |
|---|---|
| GLib, GnuTLS, libnettle, libidn2, libunistring, libiconv, libtasn1, libssh, libnfs | LGPL-2.1+ or LGPL-3.0 (`LICENSES/LGPL-2.1.txt`, `LICENSES/LGPL-3.0.txt`) |
| libcurl, libssh2, libnghttp2, libnghttp3, libngtcp2, libffi, libandroid-support | MIT (`LICENSES/MIT.txt`) |
| p11-kit, PCRE2, zstd | BSD-3-Clause (`LICENSES/BSD-3-Clause.txt`) |
| zlib | zlib (`LICENSES/Zlib.txt`) |
| bzip2 | bzip2-1.0.6 (`LICENSES/bzip2-1.0.6.txt`) |
| OpenSSL, libcrypto, libssl | Apache-2.0 (`LICENSES/Apache-2.0.txt`) |
| GMP, nettle, hogweed | LGPL-3.0 or GPL-2.0 (dual) |

Termux packages carry their own `copyright` metadata upstream at
https://packages.termux.dev/. No Android/bionic system libraries are
redistributed; `libc`, `libm`, `libdl`, `liblog` and `libandroid` come from
the device.

## Note on the Python source archive

The Termux artifact also contains pure-Python wheels for the dependencies
listed above, installed with `pip --no-index` so no network access is needed
beyond `pkg install python`.
