# Translation Provider Integration

Translation providers adapt service-specific settings and model discovery to the shared translation flow. Providers live in `PySubtrans/Providers/`; their clients live in `PySubtrans/Providers/Clients/`.

## Provider and Client Roles

A `TranslationProvider` represents a service in the provider registry. It supplies provider options, discovers available models, validates settings, and creates a `TranslationClient`.

A `TranslationClient` makes requests to the service. It builds or sends translation prompts, receives responses, and supplies a `TranslationParser` to extract translated lines. `TranslationPrompt` combines user instructions, subtitle lines, context, and templates. `TranslationParser` matches response text to source lines, extracts metadata, and validates results.

## Model Discovery

Each provider owns a `ModelList` that tracks model lookup state:

- `Unloaded` - no lookup has completed
- `Loading` - an asynchronous lookup is in progress
- `Loaded` - the returned list is authoritative, including when it is empty
- `Failed` - the last lookup failed

The provider settings UI can show known models without starting a new lookup. Model discovery runs in a worker thread. Each lookup has a request token; results from a superseded or cancelled lookup are discarded. A failed lookup leaves the saved model selection usable.

## Streaming

A client exposes whether it supports streaming. Where supported, `stream_responses` enables streaming updates. `TranslationRequest` keeps state for a request while deltas arrive and emits partial batch updates as complete line groups become available.

Provider streaming implementations vary. Check the client implementation for service-specific request and event handling.

## Provider Settings UI

`SettingsDialog` builds global settings from its `SECTIONS` schema. It uses `OptionsWidgets.CreateOptionWidget` to create controls and `VISIBILITY_DEPENDENCIES` to define conditional visibility.

The provider settings tab obtains its options from the selected provider's `GetOptions` method. Model-dependent controls are populated when asynchronous model discovery completes. When the lookup succeeds, the selected model is retained if available or replaced with an available choice; on failure, the saved value is kept. Provider information is displayed through the shared `InformationOptionWidget`.

## Provider Kinds

Each provider sets a `kind` class attribute from `ProviderKind`. The GUI groups the provider selector by kind under headings:

- `Direct` - a model maker's own API (the default)
- `Platform` - a cloud platform hosting models from several makers, such as Azure or Bedrock
- `Gateway` - a router or aggregator in front of other providers
- `Custom` - a server the user configures themselves

## Adding a Gateway

Gateways using an OpenAI-compatible chat API can usually be added with a definition. `GatewayProvider` supplies the settings, model discovery, and client.

Gateways other than OpenRouter are opt-in. The GUI offers a gateway only after the user enables it in **Settings**. `llm-subtrans --gateway` can use any registered gateway.

### What to include in your pull request

Users may translate confidential material, including subtitles for unreleased films. Listing a gateway by name in the application and documentation can be seen as a recommendation. Reviewers therefore need to understand who receives the subtitles and translation context, and what happens to that data.

Please disclose any affiliation with the gateway and link to public documentation covering the following points. If the documentation leaves a question unanswered, say so in the pull request.

- **Operator** — Who operates the service, and in which jurisdiction is the operator registered?
- **Data handling** — Where do the gateway and upstream providers process requests? What do they retain, for how long, and can they use inputs or outputs for training or human review?
- **Model routing** — How does the gateway access upstream models (official APIs, subscription accounts or intermediaries)? Can it substitute another model or provider, and how would the user know?

### Implementation and testing

1. Copy an existing gateway module from `PySubtrans/Providers/Gateways/`. Define its name, API endpoint, default model, environment prefix, description, and `ModelCatalogue`. Set the definition on a `GatewayProvider` subclass.
    ```python
    EXAMPLE = GatewayDefinition(name="Example", ...)

    class ExampleProvider(GatewayProvider):
        definition = EXAMPLE
    ```

2. Provide links to the homepage, model list, privacy policy, and terms in the definition. Reviewers must check that each link works and leads to the stated information.
3. Import the module in `PySubtrans/Providers/Gateways/__init__.py`. Document the gateway in two places:
   - Add a one-line entry to the gateway list in the readme, in alphabetical order. If the gateway's terms or privacy policy say where it is based or where it hosts data, include that.
   - Add a section to [`docs/translation-providers.md`](translation-providers.md) under **Gateways**, following the existing ones: provider name, terms and privacy links, an `llm-subtrans --gateway` example, and a settings table with the environment variables.
4. Test the integration against the live service and report the results in the pull request:
   - The model list loads with an API key and excludes unsuitable models.
   - A short subtitle file translates with the default model and one other, with streaming both on and off.
5. Run a live translation with `llm-subtrans`, with the key supplied through the `<ENV_PREFIX>_API_KEY` environment variable. This is required for every gateway pull request.
    ```sh
    llm-subtrans --gateway "Example" --model "provider/model" -l Spanish input.srt
    ```
    Include the console output in the pull request, showing the server and model used, the batch progress lines and the final translation status.

Never post an API key in a pull request or issue. The shared tests in `tests/IntegrationTests/test_GatewayProvider.py` cover registered gateways; add tests for any catalogue parsing that needs custom code.

### Model catalogues

`ModelCatalogue` describes where to fetch the model list, how to group models, and which entries to include. Use `required_fields` to match exact values, or `required_any_fields` to accept one of several exact values for a field. Both filters apply when specified. See the existing gateway definitions for examples.

If a catalogue cannot be described by a definition, override `GatewayProvider._parse_catalogue`. For a protocol other than chat completions, add a `GatewayProtocol` member and a matching case in `GatewayProvider._create_client`.

## Adding a Provider

1. Add a `TranslationProvider` subclass under `PySubtrans/Providers/` with a `name` and `kind`.
2. Implement provider options, model discovery, validation as needed, and client creation.
3. Implement the service API in a `TranslationClient` subclass under `PySubtrans/Providers/Clients/`.
4. Import the provider module in `PySubtrans/Providers/__init__.py` so it is registered at startup.

Only classes that define their own `name` are registered, so an intermediate base class such as `GatewayProvider` leaves it undefined.

## Renaming a Provider

Settings and project files refer to providers by name. When a provider's name changes, add the old and new names to `PROVIDER_RENAMES` in `PySubtrans/ProviderRenames.py`, under the first version to use the new name. Saved settings are updated when the user upgrades to that version or any later one.
