"""Verify the Connect Trace button saves what Trace Engine issues, and nothing when it is not approved."""
from collections.abc import Callable
import logging
import threading
import time
from unittest.mock import patch

from tests.GuiTestSupport import ConfigureOffscreenPlatform

ConfigureOffscreenPlatform()

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from GuiSubtrans.SettingsDialog import SettingsDialog
from GuiSubtrans.Widgets.TraceConnectDialog import TraceConnectDialog
from PySubtrans.Auth.TraceEngineAuth import ConnectTraceOption, TraceEngineAuth, TraceEngineAuthError, TraceEngineConnection
from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Options import Options
from PySubtrans.SettingsType import SettingsType
from tests.GuiTests.test_SettingsDialogModelLoading import FakeModelProvider

ADDRESS = 'http://127.0.0.1:5000/v1'


class _FakeAuth(TraceEngineAuth):
    def __init__(self, error : TraceEngineAuthError|None = None):
        self.error = error

    def Connect(self, on_code : Callable[[str], None], cancel_event : threading.Event) -> TraceEngineConnection|None:
        on_code('TULIP-42')
        if self.error:
            raise self.error
        return TraceEngineConnection(server_address=ADDRESS, api_key='issued-key')


class TestTraceConnectDialog(LoggedTestCase):
    application : QApplication

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        existing = QApplication.instance()
        cls.application = existing if isinstance(existing, QApplication) else QApplication([])

    def _run_dialog(self, dialog : TraceConnectDialog) -> int:
        """Show the dialog and process events until it closes, without a nested event loop."""
        results : list[int] = []
        dialog.finished.connect(results.append)
        dialog.open()

        deadline = time.monotonic() + 5.0
        while not results and time.monotonic() < deadline:
            self.application.processEvents()

        self.assertLoggedEqual('dialog closed', 1, len(results))
        return results[0]

    def test_approval_accepts_with_the_connection(self) -> None:
        dialog = TraceConnectDialog(_FakeAuth())
        result = self._run_dialog(dialog)

        self.assertLoggedEqual('result', QDialog.DialogCode.Accepted, result)
        self.assertLoggedEqual('code shown', 'TULIP-42', dialog._code.text())
        self.assertLoggedIsNotNone('connection', dialog.connection)

    def test_denial_rejects_without_a_connection(self) -> None:
        dialog = TraceConnectDialog(_FakeAuth(TraceEngineAuthError("Denied")))
        with patch.object(QMessageBox, 'warning'), self.assertLogs(level=logging.WARNING):
            result = self._run_dialog(dialog)

        self.assertLoggedEqual('result', QDialog.DialogCode.Rejected, result)
        self.assertLoggedIsNone('connection', dialog.connection)

    def test_button_saves_address_and_returns_key(self) -> None:
        with patch.object(SettingsDialog, '_refresh_transcription_providers'), \
                patch.object(SettingsDialog, '_initialise_translation_provider'):
            with self.assertLogs(level=logging.WARNING):
                settings_dialog = SettingsDialog(Options({'provider': 'OpenRouter'}))

        provider = FakeModelProvider(SettingsType())
        settings_dialog.translation_provider = provider
        try:
            with patch('GuiSubtrans.SettingsDialog.TraceEngineAuth', _FakeAuth), \
                    patch.object(TraceConnectDialog, 'exec', lambda dialog: self._run_dialog(dialog)):
                key = settings_dialog._get_setting_action_handler(ConnectTraceOption)('')

            saved = settings_dialog.provider_settings.get_dict(provider.name)
            self.assertLoggedEqual('key', 'issued-key', key)
            self.assertLoggedEqual('address', ADDRESS, saved.get_str('server_address'))
        finally:
            settings_dialog.deleteLater()
            self.application.processEvents()
