from unittest.mock import patch

import httpx2

from PySubtrans.Helpers.Attribution import APP_ATTRIBUTION_HEADERS
from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.ModelList import ModelListState
from PySubtrans.Providers.Clients.CustomClient import CustomClient
from PySubtrans.Providers.Gateways.GatewayProvider import GatewayProvider
from PySubtrans.Providers.Gateways.ModelCatalogue import FamilySource, ModelCatalogue
from PySubtrans.Providers.Gateways.Opper import OPPER, OpperProvider
from PySubtrans.Providers.Gateways.Requesty import REQUESTY, RequestyProvider
from PySubtrans.Providers.Provider_OpenRouter import OpenRouterProvider
from PySubtrans.SettingsType import SettingsType
from PySubtrans.TranslationProvider import ProviderKind, TranslationProvider


def _mock_catalogue(client_class, url : str, payload) -> None:
    """Make the patched httpx2.Client return a catalogue response."""
    client = client_class.return_value.__enter__.return_value
    client.get.return_value = httpx2.Response(200, json=payload, request=httpx2.Request('GET', url))


class TestGatewayRegistration(LoggedTestCase):
    """Gateways are registered from their definitions, the base class is not."""

    def test_gateways_are_registered_by_definition_name(self) -> None:
        providers = TranslationProvider.get_providers()

        self.assertLoggedIs("Requesty registered", RequestyProvider, providers.get(REQUESTY.name))
        self.assertLoggedIs("Opper registered", OpperProvider, providers.get(OPPER.name))
        self.assertLoggedNotIn("base class not registered", GatewayProvider, list(providers.values()))

    def test_gateways_report_gateway_kind(self) -> None:
        for definition in (REQUESTY, OPPER):
            self.assertLoggedEqual(f"{definition.name} kind", ProviderKind.Gateway, TranslationProvider.get_provider_kind(definition.name))


class TestGatewayInformation(LoggedTestCase):
    """Provider links remain accessible before and after entering an API key."""

    def test_gateway_links_are_shown_with_and_without_key(self) -> None:
        gateways = [provider for provider in TranslationProvider.get_providers().values() if issubclass(provider, GatewayProvider)]
        self.assertLoggedGreater("registered gateways", len(gateways), 0)

        for provider_class in gateways:
            definition = provider_class.definition
            for api_key in ('', 'test-key'):
                provider = provider_class(SettingsType({'api_key': api_key}))
                information = provider.GetInformation()
                for url in (definition.homepage_url, definition.models_url, definition.privacy_url, definition.terms_url):
                    if url:
                        self.assertLoggedIn(f"{definition.name} information link", url, information)

    def test_openrouter_links_are_shown_with_and_without_key(self) -> None:
        for api_key in ('', 'test-key'):
            information = OpenRouterProvider(SettingsType({'api_key': api_key})).GetInformation()
            for url in ('https://openrouter.ai/', 'https://openrouter.ai/models', 'https://openrouter.ai/privacy', 'https://openrouter.ai/terms'):
                self.assertLoggedIn("OpenRouter information link", url, information)


class TestGatewayCatalogue(LoggedTestCase):
    """Catalogue definitions group and filter models without gateway-specific code."""

    def test_id_prefix_groups_by_maker(self) -> None:
        provider = RequestyProvider(SettingsType({'api_key': 'test-key', 'model_family': 'openai'}))

        with patch('httpx2.Client') as client_class:
            _mock_catalogue(client_class, 'https://router.requesty.ai/v1/models', {'data': [
                {'id': 'openai/gpt-4o-mini'},
                {'id': 'anthropic/claude-sonnet-4-5'},
                {'id': 'standalone-model'},
            ]})
            models = provider.GetAvailableModels()
            client = client_class.return_value.__enter__.return_value
            kwargs = client.get.call_args.kwargs

        self.assertLoggedEqual("openai family models", ['gpt-4o-mini'], models)
        self.assertLoggedEqual("families", ['Generic', 'anthropic', 'openai'], provider.available_model_families)
        self.assertLoggedEqual("display name resolves to ID", 'anthropic/claude-sonnet-4-5', provider._get_model_id('claude-sonnet-4-5'))
        self.assertLoggedEqual("catalogue authenticated", 'Bearer test-key', kwargs['headers'].get('Authorization'))

    def test_same_model_name_resolves_in_selected_family(self) -> None:
        """Families can offer the same model, the request has to go to the selected one."""
        catalogue = {'data': [
            {'id': 'anthropic/claude-opus-5-6'},
            {'id': 'bedrock/claude-opus-5-6'},
            {'id': 'openai/gpt-6-luna'},
        ]}
        cases = [
            ('bedrock', 'claude-opus-5-6', 'bedrock/claude-opus-5-6'),
            ('anthropic', 'claude-opus-5-6', 'anthropic/claude-opus-5-6'),
            # A name the selected family lacks is still found in the others
            ('bedrock', 'gpt-6-luna', 'openai/gpt-6-luna'),
            ('bedrock', 'anthropic/claude-opus-5-6', 'anthropic/claude-opus-5-6'),
        ]
        for family, model, expected in cases:
            provider = RequestyProvider(SettingsType({'api_key': 'test-key', 'model_family': family, 'model': model}))
            with patch('httpx2.Client') as client_class:
                _mock_catalogue(client_class, 'https://router.requesty.ai/v1/models', catalogue)
                client = provider.GetTranslationClient(SettingsType({'instructions': 'Translate the subtitles.'}))
            self.assertLoggedEqual(f"{family}: {model}", expected, client.settings.get_str('model'))

    def test_field_family_with_required_fields(self) -> None:
        provider = OpperProvider(SettingsType({'api_key': 'test-key', 'model_family': 'google'}))

        with patch('httpx2.Client') as client_class:
            _mock_catalogue(client_class, 'https://api.opper.ai/v3/models', {'models': [
                {'model': 'gemini-3.8-flash', 'pooled': True, 'type': 'llm', 'maker': {'slug': 'google'}},
                {'model': 'gemini-3.8-flash', 'pooled': True, 'type': 'llm', 'maker': {'slug': 'google'}},
                {'model': 'gemini-route-eu', 'pooled': False, 'type': 'llm', 'maker': {'slug': 'google'}},
                {'model': 'imagen-5', 'pooled': True, 'type': 'image', 'maker': {'slug': 'google'}},
                {'model': 'claude-sonnet-4-6', 'pooled': True, 'type': 'llm', 'maker': {'slug': 'anthropic'}},
            ]})
            models = provider.GetAvailableModels()
            client = client_class.return_value.__enter__.return_value
            kwargs = client.get.call_args.kwargs

        self.assertLoggedEqual("google pooled chat models", ['gemini-3.8-flash'], models)
        self.assertLoggedEqual("all models listed once", ['claude-sonnet-4-6', 'gemini-3.8-flash'], provider.all_available_models)
        self.assertLoggedEqual("catalogue query", {'limit': 2000}, kwargs['params'])
        self.assertLoggedEqual("public catalogue sends no key", {}, kwargs['headers'])

    def test_single_family_with_excluded_prefixes(self) -> None:
        catalogue = ModelCatalogue(path='v1/models', family_source=FamilySource.Single, excluded_prefixes=('gpt-image', 'veo'))

        models_by_family, all_models = catalogue.Parse({'data': [
            {'id': 'gpt-6.1-sol'},
            {'id': 'GPT-Image-2'},
            {'id': 'veo-3'},
            {'id': ''},
            None,
        ]}, "Example Gateway")

        self.assertLoggedEqual("one family named after the gateway", ["Example Gateway"], list(models_by_family.keys()))
        self.assertLoggedEqual("excluded models removed", ['gpt-6.1-sol'], all_models)

    def test_required_any_fields_accepts_alternative_values(self) -> None:
        catalogue = ModelCatalogue(
            path='v1/models',
            required_fields={'available': True},
            required_any_fields={'supported_endpoints': (['/v1/chat/completions'], ['/v1/chat/completions', '/v1/responses'])},
        )

        _models_by_family, all_models = catalogue.Parse({'data': [
            {'id': 'maker/chat', 'available': True, 'supported_endpoints': ['/v1/chat/completions']},
            {'id': 'maker/both', 'available': True, 'supported_endpoints': ['/v1/chat/completions', '/v1/responses']},
            {'id': 'maker/responses', 'available': True, 'supported_endpoints': ['/v1/responses']},
            {'id': 'maker/missing', 'available': True},
            {'id': 'maker/unavailable', 'available': False, 'supported_endpoints': ['/v1/chat/completions']},
        ]}, "Example Gateway")

        self.assertLoggedEqual("only available models with either endpoint list", ['maker/both', 'maker/chat'], all_models)

    def test_excluded_patterns_match_anywhere_in_name(self) -> None:
        catalogue = ModelCatalogue(path='v1/models', family_source=FamilySource.IdPrefix, excluded_patterns=(r'\bimage\b',))

        _models_by_family, all_models = catalogue.Parse({'data': [
            {'id': 'openai/gpt-6-luna'},
            {'id': 'openai/gpt-image-2'},
            {'id': 'google/gemini-3-pro-image'},
            {'id': 'google/gemini-3.1-flash-lite'},
        ]}, "Example Gateway")

        self.assertLoggedEqual("image models removed", ['google/gemini-3.1-flash-lite', 'openai/gpt-6-luna'], all_models)


class TestGatewayRefresh(LoggedTestCase):
    """Exercise catalogue and filtered list lifetimes together."""

    def test_connection_and_selection_changes(self) -> None:
        provider = RequestyProvider(SettingsType({'api_key': 'a', 'model_family': 'one'}))
        with patch('httpx2.Client') as client:
            _mock_catalogue(client, 'https://example.org/models', {'data': [{'id': 'one/x'}, {'id': 'two/y'}]})
            self.assertLoggedEqual("initial family", ['x'], provider.available_models)
            provider.UpdateSettings(SettingsType({'model_family': 'two', 'model': 'y'}))
            self.assertLoggedEqual("new family", ['y'], provider.available_models)
            self.assertLoggedEqual("reused catalogue", 1, client.call_count)

            for key, value in [('api_key', 'b'), ('server_address', 'https://example.org'), ('proxy', 'http://localhost:9000')]:
                provider.UpdateSettings(SettingsType({key: value}))
                self.assertLoggedEqual("discarded selection", [], provider.model_list.known, input_value=key)
                _mock_catalogue(client, 'https://example.org/models', {'data': [{'id': f'two/{key}'}]})
                self.assertLoggedEqual("refreshed catalogue", [key], provider.available_models)

            provider.UpdateSettings(SettingsType({'api_key': ''}))
            self.assertLoggedEqual("cleared catalogue", [], provider.all_available_models)
            self.assertLoggedEqual("no unauthenticated fetch", 4, client.call_count)

    def test_superseded_response_finishes_last(self) -> None:
        for asynchronous in (False, True):
            provider = RequestyProvider(SettingsType({'api_key': 'a', 'model_family': 'one'}))
            with patch('httpx2.Client') as client:
                get = client.return_value.__enter__.return_value.get

                def FinishOldRequest(*args : object, **kwargs : object) -> httpx2.Response:
                    """Complete a newer lookup before returning the original response."""
                    get.side_effect = None
                    provider.UpdateSettings(SettingsType({'api_key': 'b'}))
                    provider.UpdateSettings(SettingsType({'api_key': 'a'}))
                    _mock_catalogue(client, 'https://example.org/models', {'data': [{'id': 'one/new'}]})
                    provider.model_list.Resolve(provider.model_list.BeginLoad())
                    return httpx2.Response(200, json={'data': [{'id': 'one/old'}]})

                get.side_effect = FinishOldRequest
                token = provider.model_list.BeginLoad() if asynchronous else None
                recorded = provider.model_list.Resolve(token)
                self.assertLoggedEqual("stale lookup discarded", False, recorded)
                self.assertLoggedEqual("latest selection", ['new'], provider.model_list.known)
                self.assertLoggedEqual("latest catalogue", ['one/new'], provider.all_available_models)
                self.assertLoggedEqual("no recovery fetch", 2, get.call_count)

    def test_error_envelope_is_retryable(self) -> None:
        provider = RequestyProvider(SettingsType({'api_key': 'a', 'model_family': 'one', 'model': 'saved'}))
        with patch('httpx2.Client') as client:
            for payload in ({'error': {'message': 'denied'}}, {'data': [], 'error': 'denied'}):
                _mock_catalogue(client, 'https://example.org/models', payload)
                with self.assertLogs(level='ERROR'):
                    provider.model_list.Resolve()
                self.assertLoggedEqual("failed discovery", ModelListState.Failed, provider.model_list.state)
                self.assertLoggedEqual("saved model retained", 'saved', provider.settings.get_str('model'))

            _mock_catalogue(client, 'https://example.org/models', {'data': []})
            with self.assertLogs(level='WARNING'):
                self.assertLoggedEqual("empty retry", [], provider.available_models)
            self.assertLoggedEqual("authoritative empty list", ModelListState.Loaded, provider.model_list.state)


class TestGatewayFamilySelector(LoggedTestCase):
    """The family selector is hidden only when there is nothing else to choose."""

    def test_selector_shown_when_saved_family_is_missing(self) -> None:
        provider = RequestyProvider(SettingsType({'api_key': 'test-key', 'model_family': 'openai'}))
        provider._cached_models = {'anthropic': {'claude-sonnet-4-5': 'anthropic/claude-sonnet-4-5'}}

        options = provider.GetOptions(provider.settings)

        self.assertLoggedIn("family selector offered", 'model_family', options)

    def test_selector_hidden_for_single_matching_family(self) -> None:
        provider = RequestyProvider(SettingsType({'api_key': 'test-key', 'model_family': 'anthropic'}))
        provider._cached_models = {'anthropic': {'claude-sonnet-4-5': 'anthropic/claude-sonnet-4-5'}}

        options = provider.GetOptions(provider.settings)

        self.assertLoggedNotIn("no family selector", 'model_family', options)
        self.assertLoggedIn("model selector offered", 'model', options)


class TestGatewayClient(LoggedTestCase):
    """The client is configured from the gateway definition."""

    def test_client_uses_definition_endpoint_and_headers(self) -> None:
        provider = RequestyProvider(SettingsType({'api_key': 'test-key', 'use_default_model': True}))
        client = provider.GetTranslationClient(SettingsType({'instructions': 'Translate the subtitles.'}))

        self.assertLoggedIsInstance("client type", client, CustomClient)
        assert isinstance(client, CustomClient)
        self.assertLoggedEqual("default model", REQUESTY.default_model, client.settings.get_str('model'))
        self.assertLoggedEqual("server address", REQUESTY.server_address, client.server_address)
        self.assertLoggedEqual("endpoint", REQUESTY.endpoint, client.endpoint)
        self.assertLoggedEqual("bearer key", 'Bearer test-key', client.headers.get('Authorization'))
        self.assertLoggedEqual("attribution header", APP_ATTRIBUTION_HEADERS['X-Title'], client.headers.get('X-Title'))
        self.assertLoggedTrue("streaming supported", client.supports_streaming)

    def test_client_creation_survives_a_failed_model_lookup(self) -> None:
        """A lookup failure leaves a saved model ID usable instead of aborting translation."""
        gateways = [provider for provider in TranslationProvider.get_providers().values() if issubclass(provider, GatewayProvider)]
        self.assertLoggedGreater("registered gateways", len(gateways), 0)

        for provider_class in gateways:
            provider = provider_class(SettingsType({'api_key': 'test-key', 'model': 'test-model-id'}))

            with patch.object(provider_class, '_populate_model_cache', side_effect=RuntimeError("offline")):
                client = provider.GetTranslationClient(SettingsType({'instructions': 'Translate the subtitles.'}))

            self.assertLoggedEqual(f"{provider_class.name} saved model passed through", 'test-model-id', client.settings.get_str('model'))

    def test_environment_prefix_supplies_defaults(self) -> None:
        with patch.dict('os.environ', {'OPPER_API_KEY': 'environment-key', 'OPPER_MODEL': 'environment-model'}):
            provider = OpperProvider(SettingsType())
            explicit = OpperProvider(SettingsType({'api_key': 'explicit-key'}))

        self.assertLoggedEqual("environment key", 'environment-key', provider.api_key)
        self.assertLoggedEqual("environment model", 'environment-model', provider.selected_model)
        self.assertLoggedEqual("explicit setting wins", 'explicit-key', explicit.api_key)
