import os
from unittest.mock import patch

import httpx2

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Providers.Clients.CustomClient import CustomClient
from PySubtrans.Providers.Gateways.Xindu import XINDU, XinduProvider
from PySubtrans.SettingsType import SettingsType
from PySubtrans.TranslationProvider import TranslationProvider
from scripts.subtrans_common import ResolveGatewayProvider


class TestXinduProvider(LoggedTestCase):
    """Xindu groups bare chat model IDs by maker and excludes non-chat models."""

    def test_definition_exposes_homepage_and_api_key_links(self) -> None:
        provider_without_key = XinduProvider(SettingsType({'api_key': ''}))
        info = provider_without_key.GetInformation()

        self.assertLoggedEqual("default model", "deepseek-v3.2", XinduProvider.default_model)
        self.assertLoggedEqual("default family", "DeepSeek", provider_without_key.model_family)
        self.assertLoggedEqual("api key url", "https://xindu.xyz", XINDU.api_key_url)
        self.assertLoggedEqual("homepage url", "https://xindu.xyz", XINDU.homepage_url)
        self.assertLoggedIn("api key link rendered", 'href="https://xindu.xyz"', info)

    def test_discovery_groups_bare_models_by_family_and_filters_non_chat_entries(self) -> None:
        rows = [
            {'id': 'deepseek-v3.2', 'owned_by': 'custom'},
            {'id': 'gpt-5.4', 'owned_by': 'openai'},
            {'id': 'gpt-5.4-mini', 'owned_by': 'custom'},
            {'id': 'claude-sonnet-4-6', 'owned_by': 'custom'},
            {'id': 'claude-opus-4-6', 'owned_by': 'custom'},
            {'id': 'gemini-2.5-pro', 'owned_by': 'custom'},
            {'id': 'gemini-2.5-flash', 'owned_by': 'custom'},
            {'id': 'text-embedding-3-large', 'owned_by': 'openai'},
            {'id': 'bge-reranker-v2-m3', 'owned_by': 'custom'},
            {'id': 'whisper-1', 'owned_by': 'openai'},
            {'id': 'tts-1', 'owned_by': 'openai'},
            {'id': 'gpt-image-1', 'owned_by': 'openai'},
            {'id': 'dall-e-3', 'owned_by': 'openai'},
            {'id': 'gemini-2.5-flash-image-preview', 'owned_by': 'custom'},
            {'id': 'custom-media-only', 'supported_endpoint_types': ['image-generation']},
            {'id': ''},
            None,
        ]
        response = httpx2.Response(200, json={'data': rows}, request=httpx2.Request('GET', 'https://xindu.xyz/v1/models'))
        provider = XinduProvider(SettingsType({'api_key': 'test-key'}))

        with patch('httpx2.Client') as client_class:
            client_class.return_value.__enter__.return_value.get.return_value = response
            deepseek_models = provider.GetAvailableModels()

        self.assertLoggedEqual("default DeepSeek family models", ['deepseek-v3.2'], deepseek_models)
        self.assertLoggedEqual("grouped families", ['Anthropic', 'DeepSeek', 'Google', 'OpenAI'], provider.available_model_families)
        self.assertLoggedEqual(
            "all chat models kept",
            [
                'claude-opus-4-6',
                'claude-sonnet-4-6',
                'deepseek-v3.2',
                'gemini-2.5-flash',
                'gemini-2.5-pro',
                'gpt-5.4',
                'gpt-5.4-mini',
            ],
            provider.all_available_models,
        )

        provider.UpdateSettings(SettingsType({'model_family': 'OpenAI'}))
        self.assertLoggedEqual("OpenAI family models", ['gpt-5.4', 'gpt-5.4-mini'], provider.GetAvailableModels())

    def test_cli_gateway_resolution_and_client_configuration(self) -> None:
        self.assertLoggedEqual("CLI gateway resolution", "Xindu", ResolveGatewayProvider("xindu"))
        self.assertLoggedIs("registered provider class", XinduProvider, TranslationProvider.get_providers().get("Xindu"))

        with patch.dict(os.environ, {'XINDU_API_KEY': 'test-env-key'}):
            provider = XinduProvider(SettingsType({'use_default_model': True}))
            client = provider.GetTranslationClient(SettingsType({'instructions': 'Translate the subtitles.'}))

        self.assertLoggedIsInstance("client type", client, CustomClient)
        assert isinstance(client, CustomClient)
        self.assertLoggedEqual("base url", "https://xindu.xyz/", client.base_url)
        self.assertLoggedEqual("endpoint", "v1/chat/completions", client.endpoint)
        self.assertLoggedEqual("default model", "deepseek-v3.2", client.model)
        self.assertLoggedEqual("authorization header", "Bearer test-env-key", client.headers.get('Authorization'))
        self.assertLoggedTrue("streaming enabled", client.supports_streaming)

