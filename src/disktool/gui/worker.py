"""Background conversion worker for the Qt frontend."""

from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from ..core.convert import ConvertSpec, run_convert
from ..core.errors import DisktoolError
from ..core.locate import QemuContext
from ..core.verify import compare


class ConvertWorker(QThread):
    tick = Signal(float, float, float)  # percent, speed, eta
    log = Signal(str)
    finished_ok = Signal(str, float)
    failed = Signal(str)

    def __init__(
        self,
        context: QemuContext,
        spec: ConvertSpec,
        total_bytes: int | None,
        verify_after: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.context = context
        self.spec = spec
        self.total_bytes = total_bytes
        self.verify_after = verify_after
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:  # noqa: D401
        try:
            result = run_convert(
                self.context,
                self.spec,
                on_progress=lambda p: self.tick.emit(p.percent, p.speed or 0.0, p.eta or 0.0),
                on_log=self.log.emit,
                cancel=self._cancel,
                total_bytes=self.total_bytes,
            )
        except DisktoolError as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"unexpected error: {exc}")
            return

        if result.cancelled:
            self.failed.emit("cancelled")
            return

        if self.verify_after:
            self.log.emit("verifying: comparing source and target contents...")
            check = compare(self.context, self.spec.source, self.spec.target)
            if check.ok:
                self.log.emit("verify: contents identical")
            else:
                self.log.emit(f"verify: MISMATCH ({check.summary})")
                self.failed.emit("conversion finished but verification reported differences")
                return

        self.finished_ok.emit(str(result.target), result.elapsed)
