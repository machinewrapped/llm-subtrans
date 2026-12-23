"""Blank settings must mean unset - httpx2 rejects an empty proxy URL with an obscure error."""
from typing import Any
from unittest.mock import MagicMock, patch

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Helpers.Tests import skip_if_debugger_attached
from PySubtrans.Providers.Clients.CustomClient import CustomClient
from PySubtrans.SettingsType import SettingsType
from PySubtrans.SubtitleError import TranslationImpossibleError
from tests.IntegrationTests.test_CustomClient import (
    _create_test_request,
    _create_test_settings,
    _mock_response,
)


class TestCustomClientBlankSettings(LoggedTestCase):
    """Blank settings must read as unset - httpx2 rejects an empty proxy URL with an obscure error."""

    def _successful_body(self) -> str:
        return '{"choices": [{"message": {"role": "assistant", "content": "Hello"}}]}'

    def _post_with_settings(self, settings : SettingsType) -> dict[str, Any]:
        """Make one non-streaming request and return the kwargs httpx2.Client was constructed with."""
        client = CustomClient(settings)
        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = _mock_response(200, self._successful_body())

        with patch('httpx2.Client', return_value=mock_httpx_client) as mock_client_class:
            client._make_request(_create_test_request(), temperature=0.0)

        return dict(mock_client_class.call_args.kwargs)

    def test_blank_proxy_is_not_passed_to_httpx(self) -> None:
        """An empty proxy setting means no proxy, not a proxy with an empty URL."""
        test_cases = ["", "   "]

        for proxy in test_cases:
            with self.subTest(proxy=proxy):
                settings = _create_test_settings()
                settings['proxy'] = proxy

                kwargs = self._post_with_settings(settings)

                self.assertLoggedIsNone("no proxy passed to httpx2", kwargs.get('proxy'), input_value=proxy)

    def test_configured_proxy_is_passed_to_httpx(self) -> None:
        """A configured proxy still reaches httpx2."""
        settings = _create_test_settings()
        settings['proxy'] = 'http://localhost:8080'

        kwargs = self._post_with_settings(settings)

        self.assertLoggedEqual("proxy passed through", 'http://localhost:8080', kwargs.get('proxy'))

    @skip_if_debugger_attached
    def test_blank_server_address_is_reported_as_a_configuration_error(self) -> None:
        """A blank server address is reported as a configuration error, not an httpx2 failure."""
        settings = _create_test_settings()
        settings['server_address'] = ''

        client = CustomClient(settings)

        with patch('httpx2.Client') as mock_client_class:
            with self.assertRaises(TranslationImpossibleError):
                client._make_request(_create_test_request(), temperature=0.0)

        self.assertLoggedFalse("httpx2 not invoked", mock_client_class.called)


class TestCustomClientServerAddress(LoggedTestCase):
    """A server address that already includes the endpoint's API version must not double it, e.g. /v1/v1/chat/completions."""

    def _successful_body(self) -> str:
        return '{"choices": [{"message": {"role": "assistant", "content": "Hello"}}]}'

    def _base_url_for(self, server_address : str, endpoint : str) -> str:
        """Make one non-streaming request and return the base_url httpx2.Client was constructed with."""
        settings = _create_test_settings()
        settings['server_address'] = server_address
        settings['endpoint'] = endpoint

        client = CustomClient(settings)
        mock_httpx_client = MagicMock()
        mock_httpx_client.post.return_value = _mock_response(200, self._successful_body())

        with patch('httpx2.Client', return_value=mock_httpx_client) as mock_client_class:
            client._make_request(_create_test_request(), temperature=0.0)

        return mock_client_class.call_args.kwargs['base_url']

    def test_version_in_server_address_is_not_doubled(self) -> None:
        """An address ending in the endpoint's first segment has that segment dropped."""
        test_cases = [
            ("http://localhost:8000/v1", "/v1/chat/completions", "http://localhost:8000"),
            ("http://localhost:8000/v1/", "/v1/chat/completions", "http://localhost:8000"),
            ("http://localhost:8000/v1/", "v1/chat/completions", "http://localhost:8000/"),
            ("http://localhost:1234/v1", "v1/completions", "http://localhost:1234/"),
            ("https://example.com/proxy/v1", "/v1/chat/completions", "https://example.com/proxy"),
        ]

        for server_address, endpoint, expected in test_cases:
            with self.subTest(server_address=server_address, endpoint=endpoint):
                base_url = self._base_url_for(server_address, endpoint)

                self.assertLoggedEqual("base url", expected, base_url, input_value=(server_address, endpoint))

    def test_server_address_joins_endpoint_with_one_slash(self) -> None:
        """The address and endpoint are separated by exactly one slash, however they were entered."""
        for server_address in ("http://localhost:1234", "http://localhost:1234/"):
            for endpoint in ("/v1/chat/completions", "v1/chat/completions"):
                with self.subTest(server_address=server_address, endpoint=endpoint):
                    url = self._base_url_for(server_address, endpoint) + endpoint

                    self.assertLoggedEqual("joined url", "http://localhost:1234/v1/chat/completions", url, input_value=(server_address, endpoint))

    def test_other_server_addresses_are_unchanged(self) -> None:
        """Addresses without a duplicated segment are passed through as configured."""
        test_cases = [
            ("http://localhost:1234", "/v1/chat/completions"),
            ("https://openrouter.ai/api/", "v1/chat/completions"),
            ("https://api.example.com/", "v1/chat/completions"),
            ("http://localhost:8000/v1", "/chat/completions"),
            ("http://v1:8000", "/v1/chat/completions"),
        ]

        for server_address, endpoint in test_cases:
            with self.subTest(server_address=server_address, endpoint=endpoint):
                base_url = self._base_url_for(server_address, endpoint)

                self.assertLoggedEqual("base url", server_address, base_url, input_value=(server_address, endpoint))
