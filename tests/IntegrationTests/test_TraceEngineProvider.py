import logging

from PySubtrans.Auth.TraceEngineAuth import ConnectTraceOption
from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Providers.Provider_TraceEngine import DEFAULT_MODEL, TraceEngineProvider
from PySubtrans.SettingsType import SettingsType
from tests.PySubtransTests.test_TraceEngineAuth import APPROVED_KEY, FakeGateway


class TraceEngineProviderTests(LoggedTestCase):
    """The provider offers the button until it has a key, then lists the models."""

    def test_not_connected_offers_only_the_button(self) -> None:
        provider = TraceEngineProvider(SettingsType({'api_key': ''}))
        options = provider.GetOptions(provider.settings)

        self.assertLoggedEqual('options', ['api_key'], list(options))
        self.assertLoggedEqual('option type', ConnectTraceOption, options['api_key'][0])
        self.assertLoggedFalse('valid', provider.ValidateSettings())
        self.assertLoggedEqual('models', [], provider.GetAvailableModels())

    def test_connected_lists_models_with_default_first(self) -> None:
        with FakeGateway() as gateway:
            provider = TraceEngineProvider(SettingsType({'api_key': APPROVED_KEY, 'server_address': gateway.address}))
            models = provider.GetAvailableModels()

        self.assertLoggedEqual('models', [DEFAULT_MODEL, 'gemma4:e4b', 'qwen3.8:27b'], models)
        self.assertLoggedTrue('valid', provider.ValidateSettings())

    def test_removed_app_lists_no_models(self) -> None:
        with FakeGateway() as gateway:
            provider = TraceEngineProvider(SettingsType({'api_key': 'removed', 'server_address': gateway.address}))
            with self.assertLogs(level=logging.WARNING):
                models = provider.GetAvailableModels()

        self.assertLoggedEqual('models', [], models)
