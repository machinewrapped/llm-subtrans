"""Dialog that waits while the user approves the connection in Trace Engine."""

import logging
import threading

from PySide6.QtCore import QObject, Qt, QThreadPool, Signal, Slot
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QMessageBox, QVBoxLayout, QWidget

from PySubtrans.Auth.TraceEngineAuth import TraceEngineAuth, TraceEngineAuthError, TraceEngineConnection
from PySubtrans.Helpers.Localization import _

# Keep running workers referenced until they finish, so a closed dialog cannot leave a worker to be garbage collected
_active_workers : set['_ConnectWorker'] = set()


class _ConnectWorker(QObject):
    """
    Runs the blocking request on the global thread pool.
    The worker has GUI-thread affinity, so its signals are delivered on the GUI thread.
    """
    codeReceived = Signal(str)
    succeeded = Signal(object)
    failed = Signal(str)
    _finished = Signal()

    def __init__(self, auth : TraceEngineAuth):
        # Unparented, so closing the dialog cannot delete the worker while a request is in progress
        super().__init__()
        self.auth = auth
        self.cancel_event = threading.Event()
        self._finished.connect(self._on_finished)

    def start(self) -> None:
        _active_workers.add(self)
        QThreadPool.globalInstance().start(self._run)

    def _run(self) -> None:
        try:
            connection = self.auth.Connect(self.codeReceived.emit, self.cancel_event)
            if connection is not None:
                self.succeeded.emit(connection)

        except (TraceEngineAuthError, OSError, KeyError, ValueError) as e:
            self.failed.emit(str(e))

        finally:
            self._finished.emit()

    @Slot()
    def _on_finished(self) -> None:
        _active_workers.discard(self)


class TraceConnectDialog(QDialog):
    """
    Asks Trace Engine for a connection and shows the code to compare while the user approves it.
    The connection is set once the dialog is accepted.
    """
    def __init__(self, auth : TraceEngineAuth, parent : QWidget|None = None):
        super().__init__(parent)
        self.connection : TraceEngineConnection|None = None
        self._cancelled : bool = False

        self.setWindowTitle(_("Connect Trace"))
        self.setModal(True)

        layout = QVBoxLayout(self)
        self._message = QLabel(_("Opening Trace Engine..."), self)
        layout.addWidget(self._message)

        self._code = QLabel(self)
        font = self._code.font()
        font.setPointSize(font.pointSize() * 2)
        font.setBold(True)
        self._code.setFont(font)
        self._code.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._code.setVisible(False)
        layout.addWidget(self._code)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel, self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._worker = _ConnectWorker(auth)
        self._worker.codeReceived.connect(self._on_code)
        self._worker.succeeded.connect(self._on_succeeded)
        self._worker.failed.connect(self._on_failed)
        self._worker.start()

    def reject(self) -> None:
        """Stop waiting for approval."""
        self._cancelled = True
        self._worker.cancel_event.set()
        super().reject()

    @Slot(str)
    def _on_code(self, code : str) -> None:
        self._message.setText(_("Check that Trace Engine shows this code, then approve the request there."))
        self._code.setText(code)
        self._code.setVisible(True)
        self.adjustSize()

    @Slot(object)
    def _on_succeeded(self, connection : TraceEngineConnection) -> None:
        if self._cancelled:
            return

        self.connection = connection
        self.accept()

    @Slot(str)
    def _on_failed(self, message : str) -> None:
        if self._cancelled:
            return

        logging.warning(message)
        QMessageBox.warning(self, _("Connect Trace"), message)
        super().reject()
