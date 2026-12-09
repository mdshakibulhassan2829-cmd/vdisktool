from __future__ import annotations

import asyncio
import os

import pytest


def test_gui_main_window_builds():
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication

    from disktool.gui.main import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    try:
        assert window.format_combo.count() > 0
        assert window.convert_button.text() == "Convert"
        assert window.progress.maximum() == 100
    finally:
        window.close()
        app.processEvents()


def test_tui_boots_and_has_widgets():
    pytest.importorskip("textual")

    from disktool.tui.app import VDiskToolTUI

    async def scenario() -> None:
        app = VDiskToolTUI()
        async with app.run_test() as pilot:
            await pilot.pause()
            assert app.query_one("#source") is not None
            assert app.query_one("#format") is not None
            assert app.query_one("#convert") is not None

    asyncio.run(scenario())


def test_presets_are_offered_in_gui():
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication

    from disktool.core import presets
    from disktool.gui.main import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    try:
        labels = [window.preset_combo.itemText(i) for i in range(window.preset_combo.count())]
        for preset in presets.PRESETS:
            assert preset.label in labels
    finally:
        window.close()
        app.processEvents()


def test_gui_worker_converts_and_reports(tmp_path):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtCore import QCoreApplication

    from disktool.core.convert import ConvertSpec
    from disktool.core.errors import QemuNotFound
    from disktool.core.locate import locate
    from disktool.gui.worker import ConvertWorker

    try:
        context = locate()
    except QemuNotFound as exc:
        pytest.skip(f"qemu-img unavailable: {exc}")

    source = tmp_path / "worker-source.img"
    source.write_bytes(os.urandom(512 * 1024))
    target = tmp_path / "worker-target.vdi"

    app = QCoreApplication.instance() or QCoreApplication([])
    worker = ConvertWorker(
        context,
        ConvertSpec(source=source, target=target, target_format="vdi"),
        source.stat().st_size,
    )
    finished: list[tuple[str, object]] = []
    ticks: list[tuple[float, float, float]] = []
    worker.finished_ok.connect(lambda path, elapsed: finished.append(("ok", path)))
    worker.failed.connect(lambda message: finished.append(("failed", message)))
    worker.tick.connect(lambda *args: ticks.append(args))
    worker.run()

    assert finished and finished[0][0] == "ok", finished
    assert target.is_file() and target.stat().st_size > 0
    app.processEvents()


def test_tui_converts_end_to_end(tmp_path):
    pytest.importorskip("textual")
    os.environ.setdefault("COLUMNS", "120")

    from textual.widgets import Input, Select

    from disktool.core.errors import QemuNotFound
    from disktool.core.locate import locate
    from disktool.tui.app import VDiskToolTUI

    try:
        locate()
    except QemuNotFound as exc:
        pytest.skip(f"qemu-img unavailable: {exc}")

    source = tmp_path / "source.img"
    source.write_bytes(os.urandom(1024 * 1024))
    target = tmp_path / "target.vdi"

    async def scenario() -> None:
        app = VDiskToolTUI()
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            await pilot.click("#source")
            app.query_one("#source", Input).value = str(source)
            app.query_one("#format", Select).value = "vdi"
            await pilot.pause()
            app.query_one("#output", Input).value = str(target)

            await pilot.press("ctrl+r")
            for _ in range(600):
                await asyncio.sleep(0.05)
                if target.exists() and not app._converting:
                    break
            assert target.exists(), "TUI did not produce an output file"
            assert target.stat().st_size > 0

    asyncio.run(scenario())
