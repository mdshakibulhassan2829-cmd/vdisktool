# Installing the `qemu-img` dependency

VDiskTool is a wrapper around `qemu-img` from QEMU. It is **not bundled** with
the application — you install it with your system's package manager, or on
Windows via the one-time `setup.bat`. Everything else (Python, Qt, the TUI
libraries) is already inside the release bundle.

Check your setup at any time with:

```
vdisktool doctor
```

If `qemu-img` is missing, the app prints the right command for your platform
(see below).

## Windows

Two options — **option A is recommended** and automatic.

### A. Run the bundled setup script (recommended)

After extracting `VDiskTool-win-x64.zip`, double-click **`setup.bat`** (or run
`setup.ps1`). It:

1. reads the pinned QEMU version from `vendor\VERSIONS.yaml` (11.1.0),
2. downloads the installer from https://qemu.weilnetz.de/w64/2026/,
3. verifies the SHA-256 checksum,
4. extracts `qemu-img.exe` and only the DLLs it needs into
   `vendor\qemu\win-x64\bin`.

Needs internet the first time only. Re-running is a no-op once it's staged.

### B. Manual install

- Download the QEMU for Windows build from https://qemu.weilnetz.de/w64/
- Install/extract it, then add the folder containing `qemu-img.exe` to `PATH`.

## Debian / Ubuntu

```bash
sudo apt install qemu-utils
```

The `.deb` package already declares `Depends: qemu-utils`, so installing
`vdisktool_*.deb` with `sudo apt install ./vdisktool_*.deb` pulls it in
automatically.

## Fedora / RHEL / AlmaLinux

```bash
sudo dnf install qemu-img
```

## Arch / Manjaro

```bash
sudo pacman -S qemu
```

## openSUSE

```bash
sudo zypper install qemu-x86
```

## Termux (Android)

The Termux installer (`install.sh`) runs this for you:

```bash
pkg install qemu-utils
```

## Docker / containers

```bash
# Debian/Ubuntu
apt-get update && apt-get install -y qemu-utils
# Alpine
apk add qemu-img
```

## Source installs / other platforms

Install QEMU with `qemu-img` included from your distribution or build from
https://www.qemu.org/download/. Any recent QEMU (≥ 5.0) works; VDiskTool
feature-gates options by the version it detects.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `qemu-img was not found` | Run `vdisktool doctor` to see which location is checked and the install command for your OS. |
| Windows `setup.bat` fails | Check the download URL in `vendor\VERSIONS.yaml`, your internet connection, and antivirus quarantine. Re-run after fixing. |
| `qemu-img` on PATH not detected | It must be findable as `qemu-img` (or `qemu-img.exe`) — check the folder is really on `PATH` and restart the terminal. |
