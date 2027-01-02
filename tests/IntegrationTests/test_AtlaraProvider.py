from unittest.mock import patch

import httpx2

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Providers.Gateways.Atlara import ATLARA, AtlaraProvider
from PySubtrans.SettingsType import SettingsType


class TestAtlaraProvider(LoggedTestCase):
    """Atlara offers only chat models from its catalogue."""

    def test_discovery_keeps_chat_ids_and_filters_other_models(self) -> None:
        rows = [
            {'id': 'DeepSeek-V4.1-Flash', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'GLM-5.3', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'qwen/qwen3.8-27b', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'gemini-embedding-2', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'openai/text-embedding-3-small', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'black-forest-labs/flux.2-klein-4b', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'openai/gpt-image-2', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'whisper-1', 'object': 'model', 'owned_by': 'atlara'},
            {'id': 'gpt-4o-mini-transcribe', 'object': 'model', 'owned_by': 'atlara'},
            {'id': ''},
            None,
        ]
        response = httpx2.Response(200, json={'object': 'list', 'data': rows}, request=httpx2.Request('GET', 'https://api.atlara.ai/v1/models'))
        provider = AtlaraProvider(SettingsType({'api_key': 'test-key'}))

        with patch('httpx2.Client') as client_class:
            client_class.return_value.__enter__.return_value.get.return_value = response
            models = provider.GetAvailableModels()

        self.assertLoggedEqual("chat models", ['DeepSeek-V4.1-Flash', 'GLM-5.3', 'qwen/qwen3.8-27b'], sorted(models))
        self.assertLoggedEqual("one family named after the gateway", [ATLARA.name], provider.available_model_families)
        self.assertLoggedEqual("default model", 'DeepSeek-V4.1-Flash', ATLARA.default_model)
