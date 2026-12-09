"""Textual frontend: works in any terminal, including Termux."""

from __future__ import annotations

import threading
from pathlib import Path

from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.message import Message
from textual.widgets import (
    Button,
    Checkbox,
    Footer,
    Header,
    Input,
    Label,
    ProgressBar,
    RichLog,
    Select,
    Static,
)

from .. import APP_NAME, __version__
from ..core import presets as presets_mod
from ..core import registry
from ..core.convert import ConvertSpec, run_convert
from ..core.errors import DisktoolError, QemuNotFound
from ..core.locate import locate
from ..core.probe import probe
from ..core.sizes import human_duration, human_rate, human_size


class Tick(Message):
    def __init__(self, percent: float, speed: float | None, eta: float | None) -> None:
        self.percent = percent
        self.speed = speed
        self.eta = eta
        super().__init__()


class LogLine(Message):
    def __init__(self, text: str) -> None:
        self.text = text
        super().__init__()


class Finished(Message):
    def __init__(
        self,
        ok: bool,
        message: str,
        elapsed: float = 0.0,
        cancelled: bool = False,
    ) -> None:
        self.ok = ok
        self.message = message
        self.elapsed = elapsed
        self.cancelled = cancelled
        super().__init__()


CSS = """
Screen { background: $surface; }
#body { height: 1fr; }
#pane-left { width: 1fr; padding: 1 2; }
#pane-right { width: 1fr; padding: 1 2; }
Label.section { text-style: bold; color: $accent; margin-top: 1; }
#info { margin-top: 1; padding: 1; border: round $primary; min-height: 8; }
.row { height: auto; }
#convert { margin-top: 2; width: 100%; }
#progress-row { height: 3; padding: 0 2; }
#progress { width: 1fr; }
#status { width: auto; padding: 0 1; content-align: left middle; }
#log { height: 12; border: round $secondary; margin: 0 1; }
Input { margin-bottom: 1; }
#log { scrollbar-size-vertical: 1; scrollbar-color: $accent $surface; }
"""


def _blank(value: object) -> bool:
    """Select.NULL / Select.BLANK, whichever this Textual version uses."""
    return value is Select.NULL or value is Select.BLANK


class VDiskToolTUI(App):
    TITLE = f"{APP_NAME} {__version__}"
    SUB_TITLE = "virtual disk image converter"
    CSS = CSS
    BINDINGS = [
        ("ctrl+r", "convert", "Convert"),
        ("ctrl+i", "inspect", "Inspect"),
        ("escape", "cancel", "Cancel"),
        ("ctrl+q", "quit", "Quit"),
    ]

    def __init__(self, start_path: str | None = None) -> None:
        super().__init__()
        self.start_path = start_path
        self._cancel = threading.Event()
        self._converting = False
        self.context = None
        self.qemu_error: str | None = None

    # ------------------------------------------------------------------ layout
    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="body"):
            with Vertical(id="pane-left"):
                yield Label("Source image", classes="section")
                yield Input(placeholder="path to a qcow2 / vmdk / vdi / vhdx / raw image", id="source")
                with Horizontal(classes="row"):
                    yield Button("Inspect", id="inspect", variant="primary")
                yield Static("No image loaded.", id="info")
                yield Label("Log", classes="section")
                yield RichLog(id="log", wrap=True, min_width=20, highlight=False)

            with VerticalScroll(id="pane-right"):
                yield Label("Target", classes="section")
                yield Select(
                    [(preset.label, preset.id) for preset in presets_mod.PRESETS],
                    prompt="Choose a platform preset",
                    id="preset",
                )
                yield Label("Output format", classes="section")
                yield Select(
                    [(spec.label, spec.id) for spec in registry.write_formats()],
                    prompt="Choose a format",
                    id="format",
                )
                yield Label("Output file", classes="section")
                yield Input(placeholder="path to write", id="output")
                yield Label("Extra options (-o key=value,...)", classes="section")
                yield Input(placeholder="e.g. cluster_size=1048576,preallocation=metadata", id="options")
                yield Checkbox("Compress output (qcow2/vmdk)", id="compress")
                yield Button("Convert", id="convert", variant="success")
        with Horizontal(id="progress-row"):
            yield ProgressBar(total=100, show_eta=False, id="progress")
            yield Static("idle", id="status")
        yield Footer()

    def on_mount(self) -> None:
        self._connect_qemu()
        if self.start_path:
            self.query_one("#source", Input).value = self.start_path
            self._inspect()

    def _connect_qemu(self) -> None:
        try:
            self.context = locate()
            self._log(f"qemu-img {self.context.version_text} ({self.context.source}) - {self.context.binary}")
        except QemuNotFound as exc:
            self.qemu_error = str(exc)
            self._log(f"ERROR: {exc}")
            self.query_one("#convert", Button).disabled = True

    # ------------------------------------------------------------------ helpers
    def _log(self, text: str) -> None:
        self.query_one("#log", RichLog).write(text)

    def _status(self, text: str) -> None:
        self.query_one("#status", Static).update(text)

    def _format_ext(self, fmt: str | None) -> str:
        if not fmt:
            return ""
        try:
            return registry.get_format(fmt).ext
        except KeyError:
            return ""

    def _suggest_output(self) -> None:
        source = self.query_one("#source", Input).value.strip()
        fmt = self.query_one("#format", Select).value
        if not source or _blank(fmt):
            return
        ext = self._format_ext(str(fmt))
        if not ext:
            return
        src = Path(source)
        candidate = src.with_name(src.stem + ext)
        try:
            if candidate.resolve() == src.resolve():
                candidate = src.with_name(f"{src.stem}_converted{ext}")
        except OSError:
            pass
        self.query_one("#output", Input).value = str(candidate)

    # ------------------------------------------------------------------ events
    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "preset" and not _blank(event.value):
            preset = presets_mod.PRESET_BY_ID.get(str(event.value))
            if preset:
                self.query_one("#format", Select).value = preset.format
                options = ",".join(f"{key}={value}" for key, value in preset.options.items())
                self.query_one("#options", Input).value = options
                self._suggest_output()
        elif event.select.id == "format":
            self._suggest_output()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "inspect":
            self._inspect()
        elif event.button.id == "convert":
            self._convert()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "source":
            self._inspect()

    def action_inspect(self) -> None:
        self._inspect()

    def action_convert(self) -> None:
        self._convert()

    def action_cancel(self) -> None:
        if self._converting:
            self._cancel.set()
            self._status("cancelling...")

    # ------------------------------------------------------------------ actions
    def _inspect(self) -> None:
        if self.context is None:
            return
        source = self.query_one("#source", Input).value.strip()
        if not source:
            self._log("choose a source image first")
            return
        try:
            info = probe(self.context, source)
        except DisktoolError as exc:
            self._log(f"ERROR: {exc}")
            return
        except FileNotFoundError as exc:
            self._log(f"ERROR: {exc}")
            return

        lines = [
            f"format      {info.format}",
            f"virtual     {human_size(info.virtual_size)}",
            f"on disk     {human_size(info.actual_size)}",
        ]
        if info.cluster_size:
            lines.append(f"cluster     {info.cluster_size} bytes")
        if info.backing_file:
            lines.append(f"backing     {info.backing_file}")
        if info.snapshots:
            lines.append(f"snapshots   {len(info.snapshots)}")
        self.query_one("#info", Static).update("\n".join(lines))

        for warning in info.warnings():
            self._log(f"warning: {warning}")

        fmt = info.format if info.format in registry.FORMAT_BY_ID else None
        if fmt and registry.FORMAT_BY_ID[fmt].can_write:
            select = self.query_one("#format", Select)
            if _blank(select.value):
                select.value = fmt
        self._suggest_output()

    def _convert(self) -> None:
        if self._converting or self.context is None:
            return
        source = Path(self.query_one("#source", Input).value.strip())
        target_text = self.query_one("#output", Input).value.strip()
        target = Path(target_text)
        fmt = self.query_one("#format", Select).value

        if not source.is_file():
            self._log(f"ERROR: source does not exist: {source}")
            return
        if _blank(fmt):
            self._log("ERROR: choose an output format")
            return
        if not target_text:
            self._log("ERROR: choose an output file")
            return
        if target.exists():
            self._log(f"refusing to overwrite: {target}")
            return

        options: dict[str, object] = {}
        raw_options = self.query_one("#options", Input).value.strip()
        for item in [part for part in raw_options.split(",") if part.strip()]:
            if "=" not in item:
                self._log(f"ERROR: invalid option {item!r}")
                return
            key, value = item.split("=", 1)
            options[key.strip()] = value.strip()

        spec = ConvertSpec(
            source=source,
            target=target,
            target_format=str(fmt),
            options=options,
            compress=self.query_one("#compress", Checkbox).value,
        )

        try:
            info = probe(self.context, source)
            total = info.actual_size or info.virtual_size
        except DisktoolError:
            total = None

        self._cancel.clear()
        self._converting = True
        self.query_one("#progress", ProgressBar).update(progress=0, total=100)
        self.query_one("#convert", Button).disabled = True
        self._status("starting...")
        self._log(f"convert {source.name} -> {target.name} ({fmt})")
        self._worker(spec, total)

    @work(thread=True, exclusive=True)
    def _worker(self, spec: ConvertSpec, total: int | None) -> None:
        assert self.context is not None
        try:
            result = run_convert(
                self.context,
                spec,
                on_progress=lambda p: self.post_message(Tick(p.percent, p.speed, p.eta)),
                on_log=lambda line: self.post_message(LogLine(line)),
                cancel=self._cancel,
                total_bytes=total,
            )
        except DisktoolError as exc:
            self.post_message(Finished(False, str(exc)))
            return
        except Exception as exc:  # noqa: BLE001
            self.post_message(Finished(False, f"unexpected error: {exc}"))
            return
        if result.cancelled:
            self.post_message(Finished(False, str(result.target), result.elapsed, cancelled=True))
            return
        self.post_message(Finished(True, str(result.target), result.elapsed))

    # ------------------------------------------------------------------ messages
    def on_tick(self, message: Tick) -> None:
        self.query_one("#progress", ProgressBar).update(progress=message.percent)
        speed = human_rate(message.speed)
        eta = human_duration(message.eta)
        self._status(f"{message.percent:5.1f}%  {speed}  {eta}")

    def on_log_line(self, message: LogLine) -> None:
        self._log(message.text)

    def on_finished(self, message: Finished) -> None:
        self._converting = False
        self.query_one("#convert", Button).disabled = False
        if message.ok:
            self.query_one("#progress", ProgressBar).update(progress=100)
            self._status("done")
            self._log(f"OK: wrote {message.message} in {human_duration(message.elapsed)}")
            self.notify("Conversion complete", severity="information")
        elif message.cancelled:
            self._status("cancelled")
            self._log("cancelled by user")
            self.notify("Conversion cancelled", severity="warning")
        else:
            self._status("failed")
            self._log(f"FAILED: {message.message}")
            self.notify("Conversion failed", severity="error")


def run_tui(argv: list[str] | None = None) -> int:
    paths = [arg for arg in (argv or []) if not arg.startswith("-")]
    start = paths[0] if paths else None
    VDiskToolTUI(start_path=start).run()
    return 0
