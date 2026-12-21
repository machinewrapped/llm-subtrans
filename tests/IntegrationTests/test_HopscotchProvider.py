from unittest.mock import patch

import httpx2

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Providers.Gateways.Hopscotch import HopscotchProvider
from PySubtrans.SettingsType import SettingsType


class TestHopscotchProvider(LoggedTestCase):
    """Hopscotch offers only chat models from its catalogue."""

    def test_discovery_keeps_chat_models_and_filters_other_endpoints(self) -> None:
        rows = [
            {'id': 'z-ai/glm-5.3', 'uniblock': {'endpoint_families': ['chat_completions']}},
            {'id': 'anthropic/claude-sonnet-5-5', 'uniblock': {'endpoint_families': ['chat_completions', 'messages']}},
            {'id': 'moonshot-kimi/kimi-k3.1-pro'},
            {'id': 'cohere/embed-english-v3.0', 'uniblock': {'endpoint_families': ['embeddings']}},
            {'id': 'openai-main/gpt-image-2', 'uniblock': {'endpoint_families': ['image_edits', 'image_generations']}},
            {'id': 'openai-main/gpt-5.5-pro', 'uniblock': {'endpoint_families': ['responses']}},
            {'id': ''},
            None,
        ]
        response = httpx2.Response(200, json={'data': rows}, request=httpx2.Request('GET', 'https://api.hopscotchlabs.ai/v1/models'))
        provider = HopscotchProvider(SettingsType({'api_key': 'test-key'}))

        with patch('httpx2.Client') as client_class:
            client_class.return_value.__enter__.return_value.get.return_value = response
            provider.GetAvailableModels()

        self.assertLoggedEqual("chat models", ['anthropic/claude-sonnet-5-5', 'moonshot-kimi/kimi-k3.1-pro', 'z-ai/glm-5.3'], provider.all_available_models)
        self.assertLoggedEqual("families from the id prefix", ['anthropic', 'moonshot-kimi', 'z-ai'], sorted(provider.available_model_families))
