"""Verify a transcription provider field writes to the settings of the provider its form was built for."""
import logging
from unittest.mock import Mock, patch

from tests.GuiTestSupport import ConfigureOffscreenPlatform

ConfigureOffscreenPlatform()

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox

from GuiSubtrans.MainWindow import MainWindow
from GuiSubtrans.ProjectDataModel import ProjectDataModel
from GuiSubtrans.SettingsDialog import SettingsDialog
from GuiSubtrans.Widgets.ProjectSettings import ProjectSettings
from GuiSubtrans.Widgets.OptionsWidgets import DropdownOptionWidget
from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Options import Options
from PySubtrans.SettingsType import SettingsType
from PySubtrans.Subtitles import OriginalTextPlacement
from PySubtrans.Transcription.TranscriptionProvider import TranscriptionProvider
from PySubtrans.TranslationProvider import ProviderKind
from tests.PySubtransTests.test_Transcription import FakeTranscriptionProvider
from tests.GuiTests.test_SettingsDialogModelLoading import FakeModelProvider


class TestTranscriptionProviderSettingBinding(LoggedTestCase):
    """A field must write to the settings of the provider its form was built for."""

    application : QApplication

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        existing = QApplication.instance()
        cls.application = existing if isinstance(existing, QApplication) else QApplication([])

    def _make_dialog(self) -> SettingsDialog:
        """Create a dialog without loading providers or model lists."""
        options = Options({'provider': 'OpenRouter'})

        with patch.object(SettingsDialog, '_refresh_transcription_providers'), \
                patch.object(SettingsDialog, '_initialise_translation_provider'):
            with self.assertLogs(level=logging.WARNING):
                return SettingsDialog(options)

    def test_setting_is_written_to_the_provider_namespace(self) -> None:
        """A transcription provider field writes to its own namespace."""
        dialog = self._make_dialog()
        try:
            provider = FakeTranscriptionProvider()
            dialog.transcription_provider = provider

            dialog._on_transcription_provider_setting_changed(provider.name, 'model', 'fake-model')

            namespace = dialog.settings.get_dict('provider_settings').get_dict(TranscriptionProvider.SettingsKey(provider.name))
            self.assertLoggedEqual('model recorded', 'fake-model', namespace.get('model'))
        finally:
            dialog.deleteLater()
            self.application.processEvents()

    def test_superseded_form_cannot_write_to_another_provider(self) -> None:
        """A change from a form for a provider that is no longer selected is ignored."""
        dialog = self._make_dialog()
        try:
            provider = FakeTranscriptionProvider()
            dialog.transcription_provider = provider

            dialog._on_transcription_provider_setting_changed('Some Other Provider', 'api_key', 'leaked-key')

            namespaces = dialog.settings.get_dict('provider_settings')
            for name, namespace in namespaces.items():
                if isinstance(namespace, dict):
                    self.assertLoggedNotIn('stale write ignored', 'leaked-key', list(namespace.values()), input_value=name)
        finally:
            dialog.deleteLater()
            self.application.processEvents()


class _GatewaySettingsProvider(FakeModelProvider):
    name = "Gateway Settings Test"
    kind = ProviderKind.Gateway


class _CloudSettingsProvider(FakeModelProvider):
    name = "Cloud Settings Test"
    kind = ProviderKind.Platform


class _DirectSettingsProvider(FakeModelProvider):
    name = "Direct Settings Test"
    kind = ProviderKind.Direct


class TestGatewaySettings(LoggedTestCase):
    """Gateways are offered only when enabled, and selections persist only when accepted."""

    application : QApplication

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        existing = QApplication.instance()
        cls.application = existing if isinstance(existing, QApplication) else QApplication([])

    def test_selector_updates_as_gateways_are_toggled(self) -> None:
        gateway = _GatewaySettingsProvider(SettingsType())
        direct = _DirectSettingsProvider(SettingsType())
        options = Options({'provider': gateway.name, 'available_providers': [direct.name, gateway.name], 'enabled_gateways': [gateway.name]})
        with patch.object(SettingsDialog, '_refresh_transcription_providers'):
            dialog = SettingsDialog(options, provider_cache={gateway.name: gateway, direct.name: direct})
        try:
            selector = dialog.widgets.get('provider')
            self.assertLoggedIsInstance("provider selector", selector, DropdownOptionWidget)
            if not isinstance(selector, DropdownOptionWidget):
                return
            self.assertLoggedIn("gateway initially available", gateway.name, selector.values)
            dialog.gateway_items[gateway.name].setCheckState(Qt.CheckState.Unchecked)
            selector = dialog.widgets.get('provider')
            self.assertLoggedIsInstance("provider selector after fallback", selector, DropdownOptionWidget)
            if not isinstance(selector, DropdownOptionWidget):
                return
            self.assertLoggedNotIn("disabled gateway removed", gateway.name, selector.values)
            self.assertLoggedEqual("selection switches to enabled provider", direct.name, selector.GetValue())
            self.assertLoggedEqual("provider form switches with selection", direct.name, dialog.translation_provider.name if dialog.translation_provider else None)
            dialog.gateway_items[gateway.name].setCheckState(Qt.CheckState.Checked)
            self.assertLoggedIn("re-enabled gateway restored", gateway.name, selector.values)
            self.assertLoggedEqual("current selection preserved", direct.name, selector.GetValue())
            dialog.reject()
            self.assertLoggedEqual("cancel leaves options unchanged", [gateway.name], options.get_str_list('enabled_gateways'))
        finally:
            dialog.close()
            dialog.deleteLater()
            self.application.processEvents()

    def test_cloud_provider_updates_selector_and_persists_in_dialog(self) -> None:
        cloud = _CloudSettingsProvider(SettingsType())
        direct = _DirectSettingsProvider(SettingsType())
        options = Options({'provider': direct.name, 'available_providers': [cloud.name, direct.name]})
        with patch.object(SettingsDialog, '_refresh_transcription_providers'):
            dialog = SettingsDialog(options, provider_cache={cloud.name: cloud, direct.name: direct})
        try:
            item = dialog.cloud_provider_items[cloud.name]
            self.assertLoggedEqual("cloud enabled by default", Qt.CheckState.Checked, item.checkState())
            item.setCheckState(Qt.CheckState.Unchecked)
            selector = dialog.widgets.get('provider')
            self.assertLoggedIsInstance("provider selector", selector, DropdownOptionWidget)
            if isinstance(selector, DropdownOptionWidget):
                self.assertLoggedNotIn("cloud removed immediately", cloud.name, selector.values)
            dialog.accept()
            self.assertLoggedEqual("disabled cloud saved", [cloud.name], dialog.settings.get_str_list('disabled_cloud_providers'))
            self.assertLoggedEqual("original options unchanged", [], options.get_str_list('disabled_cloud_providers'))
        finally:
            dialog.deleteLater()
            self.application.processEvents()

    def test_open_project_selector_refreshes_after_settings_change(self) -> None:
        cloud = _CloudSettingsProvider.name
        gateway = _GatewaySettingsProvider.name
        direct = _DirectSettingsProvider.name
        model = ProjectDataModel(options=SettingsType({'provider': None}))
        panel = ProjectSettings()
        panel.datamodel = model
        panel.provider_list = [cloud, direct, gateway]
        panel.settings = SettingsType({'provider': direct})
        panel.BuildForm(panel.settings)
        try:
            model.project_options['disabled_cloud_providers'] = [cloud]
            model.project_options['enabled_gateways'] = []
            window = Mock(spec=MainWindow)
            window.toolbar = Mock()
            window.project_settings = panel
            MainWindow._settings_changed(window, {'disabled_cloud_providers': [cloud], 'enabled_gateways': []})
            self.assertLoggedNotIn("selector hidden with one available provider", 'provider', panel.widgets)
            model.project_options['enabled_gateways'] = [gateway]
            MainWindow._settings_changed(window, {'enabled_gateways': [gateway]})
            selector = panel.widgets.get('provider')
            self.assertLoggedIsInstance("selector rebuilt", selector, QComboBox)
            if isinstance(selector, QComboBox):
                self.assertLoggedEqual("disabled cloud absent", -1, selector.findText(cloud))
                self.assertLoggedGreater("gateway restored", selector.findText(gateway), -1)
        finally:
            panel.deleteLater()
            self.application.processEvents()

    def test_disabled_active_project_provider_survives_unrelated_edit(self) -> None:
        direct = _DirectSettingsProvider.name
        gateway = _GatewaySettingsProvider.name
        cloud = _CloudSettingsProvider.name
        for active, visibility in ((gateway, {'enabled_gateways': []}), (cloud, {'disabled_cloud_providers': [cloud]})):
            with self.subTest(active=active):
                model = ProjectDataModel(options=SettingsType({'provider': None, **visibility}))
                panel = ProjectSettings()
                panel.datamodel = model
                panel.provider_list = [cloud, direct, gateway]
                panel.model_list = ['existing-model']
                panel.settings = SettingsType({'provider': active, 'model': 'existing-model'})
                panel.BuildForm(panel.settings)
                try:
                    selector = panel.widgets.get('provider')
                    self.assertLoggedIsInstance("provider selector", selector, QComboBox)
                    if not isinstance(selector, QComboBox):
                        continue
                    self.assertLoggedEqual("active provider displayed", active, selector.currentText())
                    self.assertLoggedFalse("disabled provider cannot be selected", bool(selector.model().flags(selector.model().index(selector.currentIndex(), 0)) & Qt.ItemFlag.ItemIsEnabled))
                    panel._text_changed()
                    settings = panel.GetSettings()
                    self.assertLoggedEqual("provider preserved after edit", active, settings.get_str('provider'))
                    self.assertLoggedEqual("model preserved after edit", 'existing-model', settings.get_str('model'))
                finally:
                    panel.deleteLater()
                    self.application.processEvents()

    def test_gateway_selection_and_fallback(self) -> None:
        gateway = _GatewaySettingsProvider(SettingsType())
        direct = _DirectSettingsProvider(SettingsType())
        names = [direct.name, gateway.name]
        options = Options({'provider': gateway.name, 'available_providers': names, 'enabled_gateways': [gateway.name, 'Uninstalled Gateway']})
        with patch.object(SettingsDialog, '_refresh_transcription_providers'):
            dialog = SettingsDialog(options, provider_cache={gateway.name: gateway, direct.name: direct})
        try:
            self.assertLoggedEqual("gateways listed", [gateway.name], list(dialog.gateway_items))
            self.assertLoggedEqual("enabled gateway is checked", Qt.CheckState.Checked, dialog.gateway_items[gateway.name].checkState())
            dialog.gateway_items[gateway.name].setCheckState(Qt.CheckState.Unchecked)
            dialog.accept()
            self.assertLoggedEqual("gateway removed, name without a list item kept", ['Uninstalled Gateway'], dialog.settings.get_str_list('enabled_gateways'))
            self.assertLoggedEqual("selected provider remains available", direct.name, dialog.settings.get_str('provider'))
            self.assertLoggedEqual("original options unchanged", [gateway.name, 'Uninstalled Gateway'], options.get_str_list('enabled_gateways'))
        finally:
            dialog.deleteLater()
            self.application.processEvents()

    def test_gateway_offered_only_once_enabled(self) -> None:
        gateway = _GatewaySettingsProvider(SettingsType())
        direct = _DirectSettingsProvider(SettingsType())
        options = Options({'provider': direct.name, 'available_providers': [direct.name, gateway.name], 'enabled_gateways': []})
        with patch.object(SettingsDialog, '_refresh_transcription_providers'):
            dialog = SettingsDialog(options, provider_cache={gateway.name: gateway, direct.name: direct})
        try:
            item = dialog.gateway_items[gateway.name]
            self.assertLoggedEqual("gateway not enabled is unchecked", Qt.CheckState.Unchecked, item.checkState())
            selector = dialog.widgets.get('provider')
            self.assertLoggedIsInstance("provider selector", selector, DropdownOptionWidget)
            if not isinstance(selector, DropdownOptionWidget):
                return
            self.assertLoggedNotIn("gateway not offered", gateway.name, selector.values)
            item.setCheckState(Qt.CheckState.Checked)
            self.assertLoggedIn("gateway offered once enabled", gateway.name, selector.values)
            dialog.accept()
            self.assertLoggedEqual("enabled gateway saved", [gateway.name], dialog.settings.get_str_list('enabled_gateways'))
        finally:
            dialog.deleteLater()
            self.application.processEvents()

    def test_information_shown_for_provider_not_enabled(self) -> None:
        gateway = _GatewaySettingsProvider(SettingsType())
        cloud = _CloudSettingsProvider(SettingsType())
        direct = _DirectSettingsProvider(SettingsType())
        options = Options({'provider': direct.name, 'available_providers': [cloud.name, direct.name, gateway.name], 'enabled_gateways': []})
        with patch.object(SettingsDialog, '_refresh_transcription_providers'):
            dialog = SettingsDialog(options, provider_cache={gateway.name: gateway, cloud.name: cloud, direct.name: direct})
        try:
            info = dialog.provider_details_info
            self.assertLoggedIsNotNone("information widget", info)
            if info is None:
                return

            gateway_item = dialog.gateway_items[gateway.name]
            gateway_list = gateway_item.listWidget()
            placeholder = info.GetValue()
            with patch.object(gateway, 'GetInformation', wraps=gateway.GetInformation) as gateway_information:
                gateway_list.setCurrentItem(gateway_item)
            self.assertLoggedEqual("gateway asked for its information", 1, gateway_information.call_count)
            self.assertLoggedTrue("information widget updated", info.GetValue() != placeholder)
            self.assertLoggedEqual("selecting does not enable", Qt.CheckState.Unchecked, gateway_item.checkState())

            cloud_item = dialog.cloud_provider_items[cloud.name]
            with patch.object(cloud, 'GetInformation', wraps=cloud.GetInformation) as cloud_information:
                cloud_item.listWidget().setCurrentItem(cloud_item)
            self.assertLoggedEqual("cloud provider asked for its information", 1, cloud_information.call_count)
            self.assertLoggedIsNone("gateway list selection cleared", gateway_list.currentItem())
        finally:
            dialog.deleteLater()
            self.application.processEvents()


class TestEnumSettingSelection(LoggedTestCase):
    """An enum setting loaded from the settings file selects its member in the dropdown."""

    application : QApplication

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        existing = QApplication.instance()
        cls.application = existing if isinstance(existing, QApplication) else QApplication([])

    def test_saved_member_name_selects_member(self) -> None:
        """A placement saved by member name is selected rather than the first option."""
        options = Options({'provider': 'OpenRouter', 'original_text_placement': 'TranslationAboveOriginal'})

        with patch.object(SettingsDialog, '_refresh_transcription_providers'), \
                patch.object(SettingsDialog, '_initialise_translation_provider'):
            with self.assertLogs(level=logging.WARNING):
                dialog = SettingsDialog(options)

        try:
            field = dialog.widgets.get('original_text_placement')
            self.assertLoggedIsNotNone('placement field', field)
            if field is not None:
                self.assertLoggedEqual('selected placement', OriginalTextPlacement.TranslationAboveOriginal, field.GetValue())
        finally:
            dialog.deleteLater()
            self.application.processEvents()
