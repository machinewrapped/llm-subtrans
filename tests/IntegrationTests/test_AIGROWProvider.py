from unittest.mock import patch

import httpx2

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Providers.Gateways.AIGROW import AIGROWProvider
from PySubtrans.SettingsType import SettingsType


class TestAIGROWProvider(LoggedTestCase):
    """AIGROW offers only the text models it can translate with."""

    def test_discovery_keeps_text_models_that_accept_a_low_temperature(self) -> None:
        rows = [
            {'id': 'claude-haiku-5.5', 'architecture': {'output_modalities': ['text']}},
            {'id': 'gpt-6.1-sol', 'architecture': {'output_modalities': ['text']}},
            {'id': 'claude-opus-5.5', 'architecture': {'output_modalities': ['text']}},
            {'id': 'claude-opus-5.6', 'architecture': {'output_modalities': ['text']}},
            {'id': 'claude-sonnet-5.6', 'architecture': {'output_modalities': ['text']}},
            {'id': 'gpt-image-2.6-flare', 'architecture': {'output_modalities': ['image']}},
            {'id': 'muse-video-2.0'},
            {'id': ''},
            None,
        ]
        response = httpx2.Response(200, json={'data': rows}, request=httpx2.Request('GET', 'https://aigrow.gg/v1/models'))
        provider = AIGROWProvider(SettingsType({'api_key': 'test-key'}))

        with patch('httpx2.Client') as client_class:
            client_class.return_value.__enter__.return_value.get.return_value = response
            provider.GetAvailableModels()

        self.assertLoggedEqual("text models", ['claude-haiku-5.5', 'claude-opus-5.5', 'gpt-6.1-sol'], provider.all_available_models)
        self.assertLoggedEqual("one family", ['AIGROW'], provider.available_model_families)
