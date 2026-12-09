"""PySide6 main window."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from ..core import presets as presets_mod
from ..core import registry
from ..core.convert import ConvertSpec
from ..core.errors import DisktoolError, QemuNotFound
from ..core.locate import locate
from ..core.probe import probe
from ..core.sizes import human_duration, human_rate, human_size
from . import theme
from .worker import ConvertWorker

IMAGE_FILTER = (
    "Disk images (*.qcow2 *.qcow *.vmdk *.vdi *.vhdx *.vhd *.img *.raw *.hdd *.dmg);;"
    "All files (*)"
)


def _make_icon() -> QIcon:
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(theme.ACCENT))
    painter.drawRoundedRect(2, 2, 60, 60, 15, 15)
    painter.setPen(QColor("#0B0D12"))
    painter.setFont(QFont("Segoe UI", 30, QFont.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "V")
    painter.end()
    return QIcon(pixmap)


class DropZone(QFrame):
    fileDropped = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(120)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(8)

        self.hint = QLabel("Drop a disk image here")
        self.hint.setAlignment(Qt.AlignCenter)
        hint_font = QFont()
        hint_font.setPointSize(12)
        hint_font.setBold(True)
        self.hint.setFont(hint_font)

        self.sub = QLabel("or use Browse below")
        self.sub.setObjectName("Muted")
        self.sub.setAlignment(Qt.AlignCenter)

        layout.addStretch(1)
        layout.addWidget(self.hint)
        layout.addWidget(self.sub)
        layout.addStretch(1)

    def _set_dragging(self, active: bool) -> None:
        self.setProperty("dragging", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._set_dragging(True)

    def dragLeaveEvent(self, event) -> None:
        self._set_dragging(False)

    def dropEvent(self, event) -> None:
        self._set_dragging(False)
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path:
                self.fileDropped.emit(path)


def section(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setObjectName("SectionLabel")
    return label


class MainWindow(QMainWindow):
    def __init__(self, initial_path: str | None = None) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.setMinimumSize(980, 720)
        self.setWindowIcon(_make_icon())

        self.context = None
        self.worker: ConvertWorker | None = None
        self.source_info = None
        self._option_widgets: dict[str, QWidget] = {}

        self._build_ui()
        self._connect_qemu()
        self._rebuild_options()

        if initial_path:
            self._set_source(initial_path)

    # ------------------------------------------------------------------ layout
    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(20, 18, 20, 14)
        outer.setSpacing(14)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        title = QLabel(APP_NAME)
        title.setObjectName("Title")
        subtitle = QLabel("Convert virtual disk images between hypervisor formats")
        subtitle.setObjectName("Subtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles)
        header.addStretch(1)
        self.qemu_label = QLabel("qemu-img: connecting...")
        self.qemu_label.setObjectName("Muted")
        self.qemu_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        header.addWidget(self.qemu_label)
        outer.addLayout(header)

        content = QHBoxLayout()
        content.setSpacing(14)
        content.addWidget(self._build_source_card(), 1)
        content.addWidget(self._build_target_card(), 1)
        outer.addLayout(content, 1)

        progress_row = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.status_label = QLabel("idle")
        self.status_label.setObjectName("Muted")
        self.status_label.setMinimumWidth(260)
        progress_row.addWidget(self.progress, 1)
        progress_row.addWidget(self.status_label)
        outer.addLayout(progress_row)

        actions = QHBoxLayout()
        self.convert_button = QPushButton("Convert")
        self.convert_button.setObjectName("Primary")
        self.convert_button.clicked.connect(self._start_convert)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setObjectName("Danger")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._cancel_convert)
        self.verify_check = QCheckBox("Verify contents after conversion")
        self.verify_check.setToolTip("Runs qemu-img compare. Reads both files fully, so slow on large images.")
        actions.addWidget(self.convert_button)
        actions.addWidget(self.cancel_button)
        actions.addSpacing(12)
        actions.addWidget(self.verify_check)
        actions.addStretch(1)
        outer.addLayout(actions)

        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("Log")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(2000)
        self.log_view.setPlaceholderText("qemu-img output appears here")
        self.log_view.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        outer.addWidget(self.log_view, 1)

        self.statusBar().showMessage("Ready")

    def _build_source_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        layout.addWidget(section("Source image"))

        self.drop = DropZone()
        self.drop.fileDropped.connect(self._set_source)
        layout.addWidget(self.drop)

        row = QHBoxLayout()
        self.source_edit = QLineEdit()
        self.source_edit.setPlaceholderText(r"C:\images\disk.qcow2")
        self.source_edit.returnPressed.connect(self._inspect_current)
        browse = QPushButton("Browse")
        browse.clicked.connect(self._pick_source)
        row.addWidget(self.source_edit, 1)
        row.addWidget(browse)
        layout.addLayout(row)

        self.badge = QLabel("no image")
        self.badge.setObjectName("Badge")
        self.badge.setStyleSheet(f"background: {theme.BORDER}; color: {theme.MUTED};")
        self.badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        self.info_label = QLabel("Load an image to see its format and size.")
        self.info_label.setObjectName("Muted")
        self.info_label.setWordWrap(True)
        self.info_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)

        self.warn_label = QLabel("")
        self.warn_label.setObjectName("Warning")
        self.warn_label.setWordWrap(True)

        layout.addWidget(self.badge, 0, Qt.AlignLeft)
        layout.addWidget(self.info_label)
        layout.addWidget(self.warn_label)
        layout.addStretch(1)
        return card

    def _build_target_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        layout.addWidget(section("Target"))

        self.preset_combo = QComboBox()
        self.preset_combo.addItem("Custom / choose format", "")
        for preset in presets_mod.PRESETS:
            self.preset_combo.addItem(preset.label, preset.id)
        self.preset_combo.currentIndexChanged.connect(self._on_preset_changed)
        layout.addWidget(self.preset_combo)

        layout.addWidget(section("Format"))
        self.format_combo = QComboBox()
        for spec in registry.write_formats():
            self.format_combo.addItem(spec.label, spec.id)
        self.format_combo.setCurrentIndex(0)
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        layout.addWidget(self.format_combo)

        layout.addWidget(section("Output file"))
        row = QHBoxLayout()
        self.output_edit = QLineEdit()
        self.output_edit.setPlaceholderText(r"C:\images\disk.vdi")
        browse = QPushButton("Save as")
        browse.clicked.connect(self._pick_output)
        row.addWidget(self.output_edit, 1)
        row.addWidget(browse)
        layout.addLayout(row)

        self.options_group = QGroupBox("Advanced options")
        self.options_form = QFormLayout(self.options_group)
        self.options_form.setLabelAlignment(Qt.AlignLeft)
        self.options_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.options_form.setContentsMargins(14, 8, 14, 12)
        layout.addWidget(self.options_group)

        self.compress_check = QCheckBox("Compress output (QCOW2 / VMDK)")
        layout.addWidget(self.compress_check)
        layout.addStretch(1)

        self._rebuild_options()
        return card

    # ------------------------------------------------------------------ qemu
    def _connect_qemu(self) -> None:
        try:
            self.context = locate()
            self.qemu_label.setText(
                f"qemu-img {self.context.version_text}  ·  {self.context.source}"
            )
            self.qemu_label.setToolTip(str(self.context.binary))
            self._log(f"qemu-img {self.context.version_text} ({self.context.source}) {self.context.binary}")
        except QemuNotFound as exc:
            self.context = None
            self.qemu_label.setText("qemu-img: NOT FOUND")
            self.qemu_label.setStyleSheet(f"color: {theme.DANGER};")
            self.convert_button.setEnabled(False)
            self._log(f"ERROR: {exc}")
            for attempt in exc.attempts:
                self._log(f"  tried: {attempt}")

    # ------------------------------------------------------------------ source
    def _pick_source(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose a disk image", "", IMAGE_FILTER)
        if path:
            self._set_source(path)

    def _set_source(self, path: str) -> None:
        self.source_edit.setText(path)
        self._inspect(path)

    def _inspect_current(self) -> None:
        path = self.source_edit.text().strip()
        if path:
            self._inspect(path)

    def _inspect(self, path: str) -> None:
        if self.context is None:
            return
        try:
            info = probe(self.context, path)
        except FileNotFoundError as exc:
            self._set_badge("missing", theme.DANGER)
            self.info_label.setText(str(exc))
            return
        except DisktoolError as exc:
            self._set_badge("error", theme.DANGER)
            self.info_label.setText(str(exc))
            self._log(f"ERROR: {exc}")
            return

        self.source_info = info
        self._set_badge(info.format.upper(), theme.format_color(info.format))
        rows = [
            f"Virtual size: {human_size(info.virtual_size)}",
            f"On disk: {human_size(info.actual_size)}",
        ]
        if info.cluster_size:
            rows.append(f"Cluster: {info.cluster_size} bytes")
        if info.backing_file:
            rows.append(f"Backing: {info.backing_file}")
        if info.snapshots:
            rows.append(f"Snapshots: {len(info.snapshots)}")
        self.info_label.setText("\n".join(rows))

        warnings = info.warnings()
        self.warn_label.setText("\n".join(f"• {item}" for item in warnings))
        for warning in warnings:
            self._log(f"warning: {warning}")

        self._suggest_output()

    def _set_badge(self, text: str, color: str) -> None:
        self.badge.setText(text)
        self.badge.setStyleSheet(f"background: {color}; color: #0B0D12;")

    # ------------------------------------------------------------------ target
    def _on_preset_changed(self) -> None:
        preset_id = self.preset_combo.currentData()
        if not preset_id:
            return
        preset = presets_mod.PRESET_BY_ID.get(preset_id)
        if preset is None:
            return
        index = self.format_combo.findData(preset.format)
        if index >= 0:
            self.format_combo.setCurrentIndex(index)
        self._rebuild_options(preset.options)
        self._suggest_output()

    def _on_format_changed(self) -> None:
        self._rebuild_options()
        self._suggest_output()

    def _current_format(self) -> str:
        return str(self.format_combo.currentData() or "qcow2")

    def _rebuild_options(self, values: dict[str, str] | None = None) -> None:
        while self.options_form.count():
            item = self.options_form.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._option_widgets.clear()

        values = values or {}
        version = self.context.version if self.context else (0, 0, 0)
        fmt = self._current_format()
        options = registry.visible_options(fmt, version)
        if not options:
            self.options_group.setVisible(False)
            return
        self.options_group.setVisible(True)

        for option in options:
            value = values.get(option.key, option.default)
            if option.kind == "bool":
                widget = QCheckBox()
                if isinstance(value, str):
                    widget.setChecked(value.lower() in ("on", "1", "true", "yes"))
                else:
                    widget.setChecked(bool(value))
            elif option.kind == "choice":
                widget = QComboBox()
                for choice in option.choices:
                    widget.addItem(choice, choice)
                if value not in (None, ""):
                    index = widget.findData(str(value))
                    if index >= 0:
                        widget.setCurrentIndex(index)
            else:
                widget = QLineEdit()
                widget.setPlaceholderText("default")
                if value not in (None, ""):
                    widget.setText(str(value))

            if option.help:
                widget.setToolTip(option.help)
            self.options_form.addRow(option.label, widget)
            self._option_widgets[option.key] = widget

    def _collect_options(self) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, widget in self._option_widgets.items():
            if isinstance(widget, QCheckBox):
                result[key] = "on" if widget.isChecked() else "off"
            elif isinstance(widget, QComboBox):
                result[key] = widget.currentData()
            elif isinstance(widget, QLineEdit):
                text = widget.text().strip()
                if text:
                    result[key] = text
        return result

    def _suggest_output(self) -> None:
        source = self.source_edit.text().strip()
        if not source:
            return
        ext = registry.get_format(self._current_format()).ext
        src = Path(source)
        candidate = src.with_name(src.stem + ext)
        try:
            if candidate.resolve() == src.resolve():
                candidate = src.with_name(f"{src.stem}_converted{ext}")
        except OSError:
            pass
        self.output_edit.setText(str(candidate))

    def _pick_output(self) -> None:
        ext = registry.get_format(self._current_format()).ext
        path, _ = QFileDialog.getSaveFileName(self, "Save converted image", self.output_edit.text(), IMAGE_FILTER)
        if path:
            if not Path(path).suffix:
                path += ext
            self.output_edit.setText(path)

    # ------------------------------------------------------------------ convert
    def _start_convert(self) -> None:
        if self.context is None or self.worker is not None:
            return
        source = Path(self.source_edit.text().strip())
        target = Path(self.output_edit.text().strip())
        fmt = self._current_format()

        if not source.is_file():
            QMessageBox.warning(self, APP_NAME, f"Source image not found:\n{source}")
            return
        if not str(target).strip():
            QMessageBox.warning(self, APP_NAME, "Choose an output file.")
            return
        if target.exists():
            answer = QMessageBox.question(
                self,
                APP_NAME,
                f"{target.name} already exists.\nOverwrite it?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
            try:
                target.unlink()
            except OSError as exc:
                QMessageBox.critical(self, APP_NAME, f"Cannot overwrite:\n{exc}")
                return

        total = None
        try:
            info = probe(self.context, source)
            total = info.actual_size or info.virtual_size
        except DisktoolError:
            pass

        spec = ConvertSpec(
            source=source,
            target=target,
            target_format=fmt,
            options=self._collect_options(),
            compress=self.compress_check.isChecked(),
        )

        self._log("")
        self._log(f"$ converting {source.name} -> {target.name} ({fmt})")
        self.progress.setValue(0)
        self.status_label.setText("starting...")
        self._set_inputs_enabled(False)
        self.cancel_button.setEnabled(True)

        self.worker = ConvertWorker(
            self.context,
            spec,
            total,
            verify_after=self.verify_check.isChecked(),
        )
        self.worker.tick.connect(self._on_tick)
        self.worker.log.connect(self._log)
        self.worker.finished_ok.connect(self._on_ok)
        self.worker.failed.connect(self._on_fail)
        self.worker.start()

    def _cancel_convert(self) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.status_label.setText("cancelling...")
            self.cancel_button.setEnabled(False)

    def _set_inputs_enabled(self, enabled: bool) -> None:
        for widget in (
            self.source_edit,
            self.preset_combo,
            self.format_combo,
            self.output_edit,
            self.options_group,
            self.compress_check,
            self.convert_button,
        ):
            widget.setEnabled(enabled)

    def _on_tick(self, percent: float, speed: float, eta: float) -> None:
        self.progress.setValue(int(percent))
        self.status_label.setText(
            f"{percent:5.1f}%   {human_rate(speed)}   ETA {human_duration(eta if eta else None)}"
        )

    def _on_ok(self, path: str, elapsed: float) -> None:
        self._finish()
        self.progress.setValue(100)
        self.status_label.setText(f"done in {human_duration(elapsed)}")
        self._log(f"OK: wrote {path}")
        self.statusBar().showMessage("Conversion complete", 8000)

    def _on_fail(self, message: str) -> None:
        self._finish()
        self.status_label.setText("failed")
        self._log(f"FAILED: {message}")
        self.statusBar().showMessage("Conversion failed", 8000)

    def _finish(self) -> None:
        self._set_inputs_enabled(True)
        self.cancel_button.setEnabled(False)
        if self.worker is not None:
            self.worker.wait(2000)
            self.worker.deleteLater()
            self.worker = None

    def _log(self, text: str) -> None:
        self.log_view.appendPlainText(text)

    # ------------------------------------------------------------------ lifecycle
    def closeEvent(self, event) -> None:
        if self.worker is not None:
            answer = QMessageBox.question(
                self,
                APP_NAME,
                "A conversion is running. Cancel it and quit?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                event.ignore()
                return
            self.worker.cancel()
            self.worker.wait(3000)
        event.accept()


def run_gui(argv: list[str] | None = None) -> int:
    if sys.platform == "win32":
        try:
            from ..core.resource import is_frozen

            if is_frozen():
                import ctypes

                ctypes.windll.kernel32.FreeConsole()
        except Exception:
            pass

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setStyle("Fusion")
    app.setWindowIcon(_make_icon())
    theme.apply_palette(app)
    app.setStyleSheet(theme.stylesheet())

    paths = [arg for arg in (argv or []) if not arg.startswith("-")]
    window = MainWindow(initial_path=paths[0] if paths else None)
    window.show()
    return app.exec()
