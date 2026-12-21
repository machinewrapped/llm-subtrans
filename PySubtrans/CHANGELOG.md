# Changelog

All notable changes to PySubtrans will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.9.0]
Changed: Python 3.11 or later is now required.

Changed: HTTP requests now use `httpx2`, the `httpx` fork the provider SDKs depend on, in place of `httpx`. Certificates are verified against the operating system's certificate store instead of certifi's bundle. `SSL_CERT_FILE` still takes priority.

Added MartLLM (formerly UberLLM), Impact Relay and Hopscotch as translation gateways. Gateway information now links to each provider's homepage, model catalogue, privacy policy and terms.

Renamed providers are migrated automatically in saved settings and project files, even when releases are skipped.

Added `--gateway` to `llm-subtrans` to translate through any registered gateway.

Improved rate limit handling for OpenAI-compatible and Azure clients. Compound reset times such as `1m30s` and HTTP-date `Retry-After` values are understood. A requested wait over five minutes stops the run instead of blocking it. A 429 without a reset time retries with backoff, and `insufficient_quota` stops immediately.

Reduced peak memory when splitting long scenes into batches.

## [1.8.0]
Added MOSS Local transcription with speaker labels and streamed segments.

Changed: Qwen Local and MOSS Local now run in separate worker processes. Existing Qwen installations may need `qwen-asr` reinstalled.

Changed: the source install scripts now offer Qwen Local, MOSS Local, or both, with separate runtime environments.

Improved transcription speed for long chunks and utterances, and improved feedback for streamed segments and duration limits.

Fixed short final audio chunks exceeding the maximum chunk length.

Flag repeated response labels in translated subtitles for retry.

Added Runcrate as a translation gateway and controls to hide gateway and cloud providers in the GUI.

Fixed compatibility with `anthropic` 2.x and `mistralai` 3.x.

## [1.7.4]
Added translation with a ChatGPT plan through the OpenAI provider (`use_chatgpt_plan`). Applications must identify themselves with `ConfigureChatGPTApp` before signing in, and each application keeps its own sign-in.

Gateway providers are now data-driven, with new API Route, DemonRoute, Atlas Cloud and Opper gateways.

Added ElevenLabs as a transcription provider, and ElevenLabs Scribe v2 through OpenRouter.

Added a `warnings_as_errors` option. Minor validation issues are now recorded as warnings.

Changed: the default config directory is now a `PySubtrans` folder. Settings and sign-ins saved by earlier versions are not carried over. Call `ConfigureConfigDir` to give your application a folder of its own.

Changed: the Gemini provider uses `thinking_level` instead of a thinking budget, and no longer sends a temperature.

Changed: configured zero values are kept instead of being replaced by defaults.

Fixed: translation completion checks take errors into account.

## [1.7.3]
Added the `original_text_placement` option and `OriginalTextPlacement`, to place the translation above or below the original text.

Changed: the transcription `progress` event no longer has a `total` argument, since the number of chunks is not known in advance.

Improved transcription word timings, sentence breaks and multi-line VTT voice tags. OpenRouter diarization is only offered for models that support it.

## [1.7.2]
Added `init_transcription` and `transcribe_media` helper functions, to transcribe audio/video into subtitles that are ready for translation.

## [1.7.0] - 2026-09-14
Added transcription from audio/video files using cloud or local transcription services. Requires external `ffmpeg` install, and `torch` for local transcription.

## [1.6.0] - 2026-04-26
Added opt-in terminology map: accumulates `original::translation` pairs across batches and injects them into subsequent prompt contexts for consistent translations throughout a file.

## [1.5.7] - 2025-11-23
Added support for 'none' reasoning effort for OpenAI models (gpt-5.1 only) and improved error reporting for incompatible model/reasoning values.

## [1.5.6] - 2025-10-11
Extended error handling and reporting for OpenAI reasoning model client to provide better diagnostic information.

## [1.5.5] - 2025-10-09
License fix

## [1.5.4] - 2025-10-09
Updated OpenAIReasoningClient to use properly typed parameters for compatability.

## [1.5.3] - 2025-10-03
Fixed connection of standard logger to TranslationEvents

## [1.5.2] - 2025-10-01
- Streaming response support for real-time translation updates

## [1.5.1] - 2025-09-25
- Updated documentation

## [1.5.0] - 2025-09-25
- Initial release of PySubtrans, the Subtitle translation engine powering LLM-Subtrans and GUI-Subtrans
- Integration with major LLM providers (OpenAI, Gemini, Claude, OpenRouter, DeepSeek)
- Support for multiple subtitle formats (SRT, ASS, SSA, VTT)
- Subtitle preprocessing and batching capabilities
- Persistent project support

