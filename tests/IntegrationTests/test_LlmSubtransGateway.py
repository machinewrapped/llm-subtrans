import importlib
import os
import unittest
from unittest.mock import patch

from PySubtrans.TranslationProvider import ProviderKind, TranslationProvider
from scripts.subtrans_common import ResolveGatewayProvider

from tests.ScriptTests import test_LlmSubtrans


class TestLlmSubtransRegisteredGateways(test_LlmSubtrans.LlmSubtransScriptTestCase):
    """Checks --gateway against the real provider registry."""

    use_stub_providers = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        # get_providers() skips its own import if any TranslationProvider subclass is already loaded, e.g. a test double.
        importlib.import_module('PySubtrans.Providers')

    def test_every_gateway_resolves_by_name(self):
        """Every registered gateway can be selected by name, including names with spaces."""
        gateways = [name for name, provider in TranslationProvider.get_providers().items() if provider.kind == ProviderKind.Gateway]
        self.assertLoggedGreater("gateway count", len(gateways), 0)
        self.assertLoggedIn("gateway with spaces", "Atlas Cloud", gateways)

        for name in gateways:
            self.assertLoggedEqual(f"resolve {name}", name, ResolveGatewayProvider(name.upper()))

    def test_renamed_gateway_resolves_by_old_name(self):
        """UberLLM was renamed to MartLLM; the old name still selects it."""
        self.assertLoggedEqual("old name", "MartLLM", ResolveGatewayProvider("UberLLM"))

    def test_direct_provider_is_not_a_gateway(self):
        """Direct providers are rejected by --gateway."""
        self.assertLoggedIsNone("direct provider", ResolveGatewayProvider("OpenAI"))

    def test_gateway_uses_environment_api_key(self):
        """The gateway's own API key environment variable is used when --apikey is absent."""
        with patch.dict(os.environ, {'REQUESTY_API_KEY': 'env-key'}):
            options = self._run_script('--gateway', 'Requesty')
            provider = TranslationProvider.get_provider(options)

        self.assertLoggedEqual("provider", "Requesty", options.provider)
        self.assertLoggedEqual("api key from environment", "env-key", provider.settings.get_str('api_key'))

    def test_openrouter_is_accepted_as_gateway_with_auto(self):
        """OpenRouter is a gateway, so --gateway OpenRouter --auto is valid."""
        options = self._run_script('--gateway', 'openrouter', '--auto')
        self.assertLoggedEqual("provider", "OpenRouter", options.provider)
        self.assertLoggedTrue("use default model", options.get_bool('use_default_model'))


if __name__ == '__main__':
    unittest.main()
