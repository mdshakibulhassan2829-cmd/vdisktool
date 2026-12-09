"""Entry point: `vdisktool` (GUI), `vdisktool tui`, `vdisktool <cli command>`."""

from __future__ import annotations

import sys

from .core import platform as plat


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if args and args[0] in ("gui", "--gui"):
        from .gui.main import run_gui

        return run_gui(args[1:])

    if args and args[0] in ("tui", "--tui"):
        from .tui.app import run_tui

        return run_tui(args[1:])

    if not args:
        if plat.gui_supported():
            from .gui.main import run_gui

            return run_gui([])
        from .tui.app import run_tui

        return run_tui([])

    from .cli import main as cli_main

    return cli_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
