"""Model ID resolution must not be blocked by an unavailable model list.

Concrete providers cannot be imported by the unit suites (see tests/ProviderImportGuard.py),
so these checks live in the integration suite with the model lookup mocked out.
Gateways share GatewayProvider's lookup, which test_GatewayProvider checks for every registered gateway.
"""
from unittest.mock import patch

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Providers.Provider_OpenRouter import OpenRouterProvider
from PySubtrans.SettingsType import SettingsType


class TestProviderModelIds(LoggedTestCase):
    """A failed model lookup must not stop a translation client being created."""

    def test_openrouter_prefers_requested_family(self) -> None:
        provider = OpenRouterProvider(SettingsType({'api_key': 'test-key', 'model': 'Shared', 'model_family': 'First', 'use_default_model': False}))
        provider._cached_models = {'First': {'Shared': 'first/id'}, 'Second': {'Shared': 'second/id'}}
        with patch.object(OpenRouterProvider, '_populate_model_cache'):
            client = provider.GetTranslationClient(SettingsType({'instructions': 'Translate.', 'model_family': 'Second'}))
        self.assertLoggedEqual("request family overrides saved family", 'second/id', client.settings.get_str('model'))

    def test_client_creation_survives_a_failed_model_lookup(self) -> None:
        """A lookup failure leaves a saved model ID usable instead of aborting translation."""
        provider = OpenRouterProvider(SettingsType({'api_key': 'test-key', 'model': 'test-model-id'}))

        with patch.object(OpenRouterProvider, '_populate_model_cache', side_effect=RuntimeError("offline")):
            client = provider.GetTranslationClient(SettingsType({'instructions': 'Translate the subtitles.'}))

        self.assertLoggedEqual("saved model passed through", 'test-model-id', client.settings.get_str('model'))

    def test_display_name_still_resolves_from_a_populated_cache(self) -> None:
        """A populated cache still maps a display name to its model ID."""
        provider = OpenRouterProvider(SettingsType({'api_key': 'test-key', 'model': 'Gemini Flash'}))
        provider._cached_models = {'Google': {'Gemini Flash': 'google/gemini-flash'}}

        with patch.object(OpenRouterProvider, '_populate_model_cache'):
            model_id = provider._get_model_id('Gemini Flash')

        self.assertLoggedEqual('display name resolved to model ID', 'google/gemini-flash', model_id)
