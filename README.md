# VDiskTool

Portable virtual disk image converter built on `qemu-img`.

Converts between `raw`, `qcow2`, `qcow`, `vmdk`, `vdi`, `vhdx`, `vpc` and more,
with presets for the common hypervisors, live progress, inspection and
post-conversion verification.

## Platforms

| Platform | UI | Distribution |
|---|---|---|
| Windows x64 | GUI + TUI + CLI | native bundle (`qemu-img` included) |
| Linux x64 | GUI + TUI + CLI | native bundle / `.deb` |
| Termux (Android aarch64) | TUI + CLI | Python sources + `qemu-img` |

## Development

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[gui,dev]"
.venv\Scripts\python.exe -m disktool --selftest
.venv\Scripts\python.exe -m disktool tui
.venv\Scripts\python.exe -m disktool gui
```

`qemu-img` is resolved in this order: explicit override, bundled
`vendor/qemu/<platform>/`, `PATH`, then known install locations.
Fetch the Windows bundle with `scripts/fetch_qemu_win.ps1`.

## License

The application is GPL-3.0-or-later. Bundled QEMU is GPL-2.0; see
`LICENSES/` and `THIRD_PARTY_NOTICES.md`.
