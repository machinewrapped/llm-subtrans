import contextlib
import io
import pathlib
import runpy
import sys
import unittest
from unittest.mock import patch

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Options import Options
from PySubtrans.TranslationProvider import ProviderKind, TranslationProvider

from scripts import subtrans_common
from scripts.subtrans_common import ResolveGatewayProvider


class StubGateway:
    """A gateway-kind stand-in that does not subclass TranslationProvider, so the provider registry is left untouched."""
    name = "Stub Gateway"
    kind = ProviderKind.Gateway


class StubDirect:
    """A direct provider, which --gateway must refuse."""
    name = "Stub Direct"
    kind = ProviderKind.Direct


STUB_PROVIDERS = { StubGateway.name : StubGateway, StubDirect.name : StubDirect }


class LlmSubtransScriptTestCase(LoggedTestCase):
    """Runs scripts/llm-subtrans.py with project creation and translation mocked out."""

    scripts_dir = pathlib.Path(__file__).resolve().parents[2] / 'scripts'
    script_path = str(scripts_dir / 'llm-subtrans.py')

    # Unit tests run against stub providers, since they must not import the concrete providers
    use_stub_providers : bool = True

    def _run_script(self, *cli_args : str) -> Options:
        """Run the script and return the options it would have translated with."""
        argv = ['llm-subtrans', *cli_args, '-l', 'Spanish', 'input.srt']
        captured : list[Options] = []

        def capture(_project, options, **_kwargs):
            captured.append(options)

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(sys, 'argv', argv))
            stack.enter_context(patch.object(sys, 'path', [str(self.scripts_dir), *sys.path]))
            stack.enter_context(patch.object(subtrans_common, 'InitLogger'))
            stack.enter_context(patch.object(subtrans_common, 'CreateProject'))
            stack.enter_context(patch.object(subtrans_common, 'TranslateProject', side_effect=capture))
            if self.use_stub_providers:
                stack.enter_context(patch.object(TranslationProvider, 'get_providers', return_value=STUB_PROVIDERS))

            runpy.run_path(self.script_path)

        self.assertLoggedEqual("translations started", 1, len(captured))
        return captured[0]

    def _run_script_expecting_usage_error(self, *cli_args : str):
        """Run the script, expecting argparse to exit with an error, and silence its usage output."""
        with self.assertRaises(SystemExit) as raised, contextlib.redirect_stderr(io.StringIO()):
            self._run_script(*cli_args)

        self.assertLoggedTrue("exit code is an error", raised.exception.code not in (0, None))


class TestLlmSubtransGateway(LlmSubtransScriptTestCase):
    """Tests for provider selection in the llm-subtrans command line script."""

    def test_resolve_gateway_is_case_insensitive(self):
        """Gateway names resolve to the registered name regardless of case or surrounding space."""
        with patch.object(TranslationProvider, 'get_providers', return_value=STUB_PROVIDERS):
            self.assertLoggedEqual("resolved name", "Stub Gateway", ResolveGatewayProvider(" stub gateway "))

    def test_resolve_gateway_rejects_unknown_and_non_gateway(self):
        """Unknown names and providers that are not gateways are rejected."""
        with patch.object(TranslationProvider, 'get_providers', return_value=STUB_PROVIDERS):
            with self.assertRaises(ValueError):
                ResolveGatewayProvider("Nonexistent")

            with self.assertRaises(ValueError):
                ResolveGatewayProvider(StubDirect.name)

    def test_default_provider_is_openrouter(self):
        """Without --gateway or --server OpenRouter is used."""
        options = self._run_script('--model', 'google/gemini-2.5-flash')
        self.assertLoggedEqual("provider", "OpenRouter", options.provider)

    def test_server_selects_custom_server(self):
        """--server selects the Custom Server provider."""
        options = self._run_script('--server', 'http://localhost:1234', '--endpoint', '/v1/chat/completions', '--chat')
        self.assertLoggedEqual("provider", "Custom Server", options.provider)

    def test_gateway_selects_provider_model_and_key(self):
        """--gateway selects the named provider and passes the model and API key."""
        options = self._run_script('--gateway', 'Stub Gateway', '--model', 'openai/gpt-6-luna', '--apikey', 'test-key')
        self.assertLoggedEqual("provider", "Stub Gateway", options.provider)
        self.assertLoggedEqual("model", "openai/gpt-6-luna", options.get_str('model'))
        self.assertLoggedEqual("api key", "test-key", options.get_str('api_key'))

    def test_conflicting_options_are_rejected(self):
        """Options that do not apply to a gateway cause a usage error."""
        conflicts = [
            ('--server', 'http://localhost:1234'),
            ('--endpoint', '/v1/completions'),
            ('--chat',),
            ('--systemmessages',),
            ('--auto',),
        ]
        for conflict in conflicts:
            with self.subTest(option=conflict[0]):
                self._run_script_expecting_usage_error('--gateway', 'Stub Gateway', *conflict)

    def test_unknown_gateway_is_rejected(self):
        """An unknown gateway name causes a usage error."""
        self._run_script_expecting_usage_error('--gateway', 'Nonexistent')

    def test_non_gateway_provider_is_rejected(self):
        """A provider that is not a gateway cannot be selected with --gateway."""
        self._run_script_expecting_usage_error('--gateway', 'Stub Direct')


if __name__ == '__main__':
    unittest.main()
