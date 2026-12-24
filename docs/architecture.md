# LLM-Subtrans Architecture

~~~mermaid
graph TD
    Scripts[scripts] --> GuiSubtrans[GuiSubtrans]
    Scripts --> PySubtrans[PySubtrans]
    GuiSubtrans --> PySubtrans
~~~

This guide maps the main components, where they live, and how they connect.

## Contents

- [System Overview](#system-overview)
- [Entry Points](#entry-points)
- [Python Library Integration](#python-library-integration)
- [Module Structure](#module-structure)
- [Data Organization](#data-organization)
- [Translation Architecture](#translation-architecture)
- [Transcription Pipeline](#transcription-pipeline)
- [Command-Line Architecture](#command-line-architecture)
- [Settings Management](#settings-management)
- [GUI Architecture](#gui-architecture)
- [Extending the System](#extending-the-system)

## System Overview

Supports translating subtitle files and transcribing subtitles from video/audio. The GUI and command-line tools share the `PySubtrans` core, which also ships as a pip package.

**Subtitle translation:** Pluggable format support via `SubtitleFormatRegistry`. `Subtitles` contains `SubtitleLine` data split into Scenes and Batches. `SubtitleTranslator` prepares each batch then sends requests via a `TranslationClient` from the selected `TranslationProvider`.

**Media transcription:** `AudioExtractor` and `AudioChunker` prepare audio for processing. `TranscriptionCoordinator` calls the selected `TranscriptionClient` for each chunk, then `TranscriptionLineBuilder` assembles the returned text and timing information into subtitle lines.

**The GUI** adds project controls and background command execution around the core. Its view model keeps the scene, batch, and line views in sync as commands complete; see [gui-architecture.md](gui-architecture.md).

**Options and settings** are stored in a `SettingsType` dictionary, with project- and provider-specific values layered on to application-wide settings.

## Entry Points

| Script | Purpose |
|--------|---------|
| `scripts/gui-subtrans.py` | Launches the GUI, loads persistent settings, and initializes providers |
| `scripts/llm-subtrans.py` | Translates a subtitle file using the selected provider and model |
| `scripts/transcribe.py` | Transcribes media through the shared transcription coordinator |

## Python Library Integration

`PySubtrans` is usable as a Python library independently of the GUI. The `llm-subtrans` distribution includes the core package, GUI, and scripts; GUI dependencies are optional. See `pyproject.toml` for packaging and extras.

The `pysubtrans` package on PyPI contains only `PySubtrans`, without the GUI, scripts or locales. `scripts/publish_package.py` generates `PySubtrans/pyproject.toml` from the root `pyproject.toml` and `PySubtrans/version.py` when it publishes, so the version committed there lags until a release. `scripts/verify_package.py` installs the published package into a fresh environment and runs its tests. `PySubtrans/README.md` is the package's description on PyPI.

The package root, `PySubtrans/__init__.py`, exports core classes and integration helpers:

- `init_options`, `init_subtitles`, and `init_project` prepare settings and subtitle data or a project.
- `init_translation_provider` and `init_translator` prepare translation; `init_transcription_provider`, `init_transcription`, and `transcribe_media` prepare and run transcription.
- `preprocess_subtitles` and `batch_subtitles` expose common preparation steps.

Callers can use these helpers or work with the core classes directly. The package-root docstrings contain usage examples. `scripts/transcribe.py` uses the transcription helpers; the GUI and CLI also use the underlying core directly.

## Module Structure

### PySubtrans (Core Engine)

`PySubtrans/` contains subtitle data and project management, translation, transcription, settings, and format handling.

**Key classes:**

- `Subtitles`, `SubtitleScene`, `SubtitleBatch`, `SubtitleLine` - subtitle data and its hierarchy
- `SubtitleProject` - project lifecycle and persistence
- `SubtitleTranslator` - translation orchestration
- `TranslationProvider` - translation service integration
- `SubtitleBuilder` - construction of subtitle structures
- `SubtitleEditor` - subtitle mutations

### Shared Helpers

`PySubtrans/Helpers/` contains reusable utilities. Check here before adding a utility; an existing solution or a natural home for shared functionality may already exist.

- `Text` - general text utilities: whitespace and punctuation normalisation, content comparison, and filename sanitising.
- `Script` - script-aware rules: token joining (`JoinWords` / `NeedsSpace` handle CJK vs Latin spacing), full-width punctuation, and RTL detection.
- `LineBreaks` - break/split sequences and finding the best point to break a long line.
- `Dialog` - dialog markers: splitting dialog onto separate lines, normalising markers, and removing empty rows.
- `FillerWords` - the default filler words and their removal.
- `ResponseText` - xml-like tag extraction from translation responses, and summary cleanup.
- `Time` - `timedelta` parsing and formatting, including SRT timestamps and time span labels.
- `Speech` - how long text takes to say, by script, and where its sentences end.
- `Reading` - how long a subtitle takes to read, from Netflix's reading speed limits and counting rules for each language. See [netflix-timing-guide.md](netflix-timing-guide.md) for the figures and their sources.
- `Parse` - key/value pairs, name lists, numeric coercion, and retry-delay/error-message extraction from provider responses.
- `SubtitleHelpers` - operations that need `SubtitleLine`: insert-or-replace by number, merging lines, and merging translations back onto originals.
- `ContextHelpers` - assembles batch context and history for translation prompts.
- `Localization` - the `_()` and `tr()` gettext wrappers plus locale discovery.
- `Languages` - language name and BCP-47 tag resolution via Babel locales.
- `InstructionsHelpers` - loading and saving instruction files from bundled resources or the user config directory.
- `Resources` - config directory and resource path resolution, handling portable and frozen builds.
- `TestCases` / `Tests` - `LoggedTestCase`, `SubtitleTestCase`, the `assertLogged*` assertions, dummy subtitle/provider builders, and `skip_if_debugger_attached`.
- `Color`, `Version`, `__init__` - smaller utilities for colour serialisation, version comparison, input/output path derivation, and enum value naming.

### Subtitle Format Handling

`PySubtrans/Formats/` contains `SubtitleFileHandler` implementations. `SubtitleFormatRegistry` selects a handler by file extension and priority; `SubtitleProject` uses it to load, save, and convert subtitle files.

## Data Organization

`Subtitles` contains `SubtitleScene`s, which group `SubtitleBatch`es, which contain `SubtitleLine`s. Scenes and batches are the units used to organize subtitle files for translation.

`SubtitleBatcher` divides subtitles into scenes and batches. `SubtitleBuilder` constructs subtitle structures. `SubtitleProject` coordinates loading, saving, and project settings. Use `SubtitleEditor` for subtitle mutations so thread-safety and locking are handled consistently.

## Translation Architecture

`SubtitleTranslator` builds context-rich requests for subtitle batches, coordinates provider clients and response parsing, handles retries and post-processing, and emits `TranslationEvents`.

Translation providers live in `PySubtrans/Providers/`; their clients are in `PySubtrans/Providers/Clients/`. Gateways that route to many model makers are data-driven: each gateway in `PySubtrans/Providers/Gateways/` is a definition that the shared `GatewayProvider` implements. Each provider declares a `ProviderKind`, which the GUI uses to group the provider selector. `TranslationPrompt` prepares requests, and `TranslationParser` maps responses back to subtitle lines.

`PySubtrans/Auth/` handles Sign in with ChatGPT: the browser sign-in, token refresh and sign-out. The OpenAI provider uses it when set to use the ChatGPT plan, passing the access token to its client in place of an API key.

For provider registration, model discovery, streaming, and provider-specific settings, see [translation-provider-integration.md](translation-provider-integration.md).

## Transcription Pipeline

Media transcription lives in `PySubtrans/Transcription/`:

- `AudioExtractor` and `AudioChunker` read media audio and plan chunks.
- `TranscriptionProvider` and `TranscriptionClient` provide pluggable speech-to-text backends in `PySubtrans/Transcription/Providers/`. Each provider declares whether it runs in the cloud or locally, which the GUI uses to group provider selectors.
- Local providers use `WorkerHost` and standalone scripts in `Transcription/Workers/` to run models in separate environments. `WorkerHost` starts each worker with the selected environment's own Python, keeping Torch and model dependencies out of the application process. `Transcription/Torch/` describes and discovers those runtimes; `scripts/install_qwen_runtime.py`, `scripts/install_moss_runtime.py`, and the GUI's `TorchSetupDialog` prepare them.
- `TranscriptionLineBuilder` assembles timed subtitle lines. `TranscriptCutter`, `UtteranceSplitter`, `WordAlignment`, and `LineMerger` support segmentation, timing, and line assembly.
- `TranscriptionCoordinator` plans chunks, calls the selected provider client, handles resume, abort and failure, and reports outcomes and progress. It can also process streamed segments as they arrive.

The package-root helpers `init_transcription` and `transcribe_media`, which `scripts/transcribe.py` uses, and the GUI's `TranscribeMediaCommand` drive the same coordinator. See [transcription-tuning.md](transcription-tuning.md) for replaying captures and the principles behind line assembly, [transcription-providers.md](transcription-providers.md) for choosing a provider and the decisions behind each integration, and [torch-packaging.md](torch-packaging.md) for runtime packaging.

## Command-Line Architecture

The translation CLI processes a source file synchronously:

1. Parses command-line arguments.
2. Merges arguments and environment variables into an `Options` instance.
3. Uses `CreateProject` to load subtitles and prepare a `SubtitleTranslator`, optionally reading or writing a project file.
4. Saves the translation and updates the optional project file.

## Settings Management

Settings use a layered system:

- `SettingsType` is a typed settings container with getters such as `get_str`, `get_int`, and `get_bool`.
- `PySubtrans.Options` provides application defaults, loads `settings.json`, imports environment and command-line values, and supports project- and provider-specific settings.

## GUI Architecture

The PySide6 GUI connects **MainWindow** and **GuiInterface** to project actions, a **CommandQueue**, and the active **ProjectDataModel**. **ModelView** presents the project tree, selected content, and project settings. Queued model updates are applied on the GUI thread before Qt views refresh.

See [gui-architecture.md](gui-architecture.md) for the command queue and view-update path. [translation-flow.md](translation-flow.md) has the translation-specific sequence diagrams.

## Extending the System

| To add... | Start in... |
|-----------|-------------|
| A subtitle format | `PySubtrans/Formats/`; implement `SubtitleFileHandler` and register it |
| A translation provider | `PySubtrans/Providers/`; see [translation-provider-integration.md](translation-provider-integration.md) |
| A transcription provider | `PySubtrans/Transcription/Providers/`; implement `TranscriptionProvider` and `TranscriptionClient` |
| A GUI feature | `GuiSubtrans/Widgets/` for views, `GuiSubtrans/Commands/` for operations |
| A setting | `Options` and `SettingsDialog` |
| A background operation | `GuiSubtrans/Commands/`; use the `Command` pattern |

Project data changes should go through `CommandQueue` in the GUI, and subtitle mutations should use `SubtitleEditor`.
