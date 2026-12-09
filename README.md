# VDiskTool

Portable virtual disk image converter built on `qemu-img`. One core, three
frontends: a Qt GUI, a terminal UI that also works on Android/Termux, and a
scriptable CLI. Every release ships its own `qemu-img`; users do not install
QEMU themselves.

```
convert   raw → qcow2 → vmdk → vhdx → vdi → raw
inspect   format, virtual size, on-disk size, clusters, backing chain, snapshots
verify    qemu-img check (structure) and qemu-img compare (content)
```

## Screenshots

| GUI | TUI |
|---|---|
| ![VDiskTool GUI](docs/gui.png) | ![VDiskTool TUI](docs/tui.png) |

## Platforms

| Platform | UI | Artifact |
|---|---|---|
| Windows 10/11 x64 | GUI + TUI + CLI | `VDiskTool-win-x64.zip` (self-contained) |
| Linux x64 | GUI + TUI + CLI | `vdisktool_<ver>_amd64.deb` (glibc ≥ 2.38) |
| Termux, Android aarch64 | TUI + CLI | `VDiskTool-termux-aarch64.tar.gz` |

PySide6 does not run inside Termux, so the Android build deliberately has no
GUI. Everything else shares the same `disktool.core` package, so presets,
format metadata, progress reporting and error handling are identical across
frontends.

## Install

### Windows

1. Extract `VDiskTool-win-x64.zip` to a folder of your choice.
2. Run `VDiskTool.exe` for the GUI.
3. From a terminal in that folder:

```powershell
.\VDiskTool.exe tui
.\VDiskTool.exe info .\disk.qcow2
.\VDiskTool.exe convert .\disk.qcow2 .\disk.vdi --preset virtualbox
```

No Python, Qt or QEMU installation is required.

### Linux (Debian 13 / Ubuntu 24.04 or newer)

```bash
sudo apt install ./vdisktool_0.1.0_amd64.deb
vdisktool            # GUI
vdisktool tui        # terminal UI
vdisktool doctor     # environment check
```

The bundle contains a `qemu-img` built for glibc 2.38+. On an older
distribution run from source instead (see [Building](#building-from-source))
with the distribution's `qemu-utils` on `PATH`.

### Termux (Android aarch64)

```bash
mkdir -p ~/apps
tar -xzf VDiskTool-termux-aarch64.tar.gz -C ~/apps
bash ~/apps/VDiskTool-termux-aarch64/install.sh
vdisktool
```

The installer uses `pkg install python` when needed, installs the bundled
pure-Python wheels offline, and uses the bundled aarch64 `qemu-img`. If that
binary cannot run on a particular device it falls back to `pkg install
qemu-utils`; a system `qemu-img` under `$PREFIX/bin` always takes precedence.

## CLI

```text
vdisktool info <image>
vdisktool formats
vdisktool convert <source> <target> [-O FORMAT | --preset ID] [-o key=value ...]
vdisktool verify <image>                 # qemu-img check
vdisktool verify <first> <second>        # qemu-img compare
vdisktool doctor
vdisktool selftest
vdisktool tui
vdisktool gui
```

Examples:

```bash
# VirtualBox (VDI, dynamically allocated)
vdisktool convert disk.qcow2 disk.vdi --preset virtualbox

# ESXi / OVF upload (stream-optimized VMDK)
vdisktool convert disk.qcow2 disk.vmdk --preset esxi

# Hyper-V generation 2, with a custom block size
vdisktool convert disk.raw disk.vhdx --preset hyperv -o block_size=33554432

# Prove a conversion is byte-identical
vdisktool verify disk.raw disk.vhdx
```

Conversion is atomic with respect to failure: if `qemu-img` exits non-zero or
the job is cancelled, the partially written target is removed (unless it
already existed before the run).

### Presets

| ID | Target | Notes |
|---|---|---|
| `proxmox` | QCOW2 | Proxmox VE, libvirt, plain KVM |
| `virtualbox` | VDI | dynamically allocated |
| `vmware-workstation` | VMDK | `monolithicSparse`, LSI Logic |
| `esxi` | VMDK | `streamOptimized`, required for ESXi upload |
| `hyperv` | VHDX | generation 2, dynamic |
| `hyperv-gen1` | VHD | legacy dynamic VHD |
| `raw` | RAW | plain `dd` image |

### Formats

Writable: `qcow2`, `qcow`, `vmdk`, `vdi`, `vhdx`, `vpc`, `raw`.
Inspect-only: `dmg`, `luks`, `parallels`, `qed`, `bochs`.

The GUI and TUI build their option forms from `core/registry.py`, including
version-gated options (for example `compression_type` needs QEMU ≥ 5.1).

## How `qemu-img` is found

Resolution order:

1. `--qemu-img` / `VDISKTOOL_QEMU_IMG` / `QEMU_IMG`
2. Termux only: `$PREFIX/bin/qemu-img`
3. Bundled `vendor/qemu/<platform>/bin/`
4. `PATH`
5. Well-known install locations

`VDISKTOOL_HOME` overrides the project/installation root. Local shared
libraries are injected through `LD_LIBRARY_PATH` (Linux/Termux) or `PATH`
(Windows) without touching the user's environment.

Pinned versions live in `vendor/VERSIONS.yaml`:

| Platform | QEMU | Source |
|---|---|---|
| Windows x64 | 11.1.0 | weilnetz w64 build |
| Linux x64 | 10.0.13 | Debian 13 `qemu-utils` |
| Termux aarch64 | 11.1.4 | Termux `qemu-utils` |

## Building from source

Development requires Python ≥ 3.10. The repository uses a local virtual
environment; nothing is installed system-wide.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[gui,dev]"
```

Fetch the platform's QEMU into `vendor/`:

```bash
# Windows
powershell -ExecutionPolicy Bypass -File scripts/fetch_qemu_win.ps1
# Linux (run on the target distribution)
bash scripts/fetch_qemu_linux.sh
# Termux archive, cross-built on Linux
python3 scripts/fetch_qemu_termux.py
```

Run the tests and the end-to-end round trip:

```bash
pytest
python -m disktool selftest
```

Build native bundles:

```bash
# Windows: standalone Nuitka build; -MinGW downloads a MinGW toolchain,
# -Zip writes dist\VDiskTool-win-x64.zip
powershell -ExecutionPolicy Bypass -File build/build_win.ps1 -MinGW -Zip
# Linux: Nuitka standalone + .deb
bash build/build_linux.sh
# Termux: sources + wheels + aarch64 qemu-img
bash build/build_termux.sh
```

The fetch scripts verify what they stage against the pins in
`vendor/VERSIONS.yaml` (sha256 for Windows and Termux, version check for
Linux), so a release can never silently drift to a different QEMU build. To
update QEMU, bump the pin, re-test with `vdisktool selftest`, and record the
new checksum.

`.github/workflows/release.yml` runs the same three jobs on tags (`v*`) and
uploads the archives as artifacts. Windows and Linux builds compile Python to
C with Nuitka (onedir). The Termux artifact ships Python sources because
Nuitka cross-compilation to Android is not practical.

## Limitations

- Snapshot contents are not copied; converting a snapshot chain flattens only
  the current layer. The UI warns when snapshots or a backing file are found.
- Encrypted (LUKS) images are inspected read-only; conversion needs a
  passphrase and is not supported by the v1 frontends.
- `vpc` images are limited to 2040 GiB unless `force_size` is set.
- Verification with `qemu-img compare` reads both images completely, so it is
  slow on large disks. It is opt-in in the GUI and explicit in the CLI.

## License

VDiskTool is GPL-3.0-or-later; the full text is in `LICENSE`. Bundled QEMU is
GPL-2.0; bundled Qt/PySide6 is LGPL-3.0; the Termux libraries retain their
upstream licenses (LGPL, MIT, BSD, Apache-2.0, zlib). See
`THIRD_PARTY_NOTICES.md` and `LICENSES/`.
