# Transcription Providers

How to choose a transcription provider, and what to try when the result is poor. For setup and commands, see [Transcription](../readme.md#transcription) in the readme.

## Choose a provider

Start with **OpenRouter** and its default model, MAI Transcribe 2. It has given the best results in our testing.

| Provider | Speaker labels | Timing | Choose it for | Watch out for |
|---|---|---|---|---|
| OpenRouter, MAI Transcribe 2 | Yes | Accurate | Most media | Occasionally repeats a line in a second script |
| OpenRouter, ElevenLabs Scribe v2 | Yes | Good, but short words are clipped | Dialect, separating speakers, tagging sound effects | Lines can be brief for their text |
| ElevenLabs | Yes | As above | Speaker labels that stay the same for the whole file (**Whole clip**) | Song lyrics may be left out |
| Gemini | Yes | Good | Using an existing Gemini key | Can silently skip minutes of dialogue; strict rate limits |
| Muse | Yes | Approximate | Using an existing Meta key | Long turns, with timings estimated inside them |
| OpenAI | `gpt-4o-transcribe-diarize` only | Not assessed | Using an existing OpenAI key | Not yet tested on real media |
| Qwen Local | No | Can drift under loud noise | Keeping audio on your computer | Slow; no speaker labels |
| MOSS Local | Yes | Accurate, per segment | Keeping audio on your computer, with speaker labels | Takes no language hint |

Other OpenRouter models are available, but have not been assessed.

## Fix a poor result

- **Some lines are in the wrong language or script.** Check the language hint. A wrong hint is worse than none: a `Chinese` hint on a Korean episode put Chinese characters into 56 of 848 lines. Leave it empty if you are not sure.
- **Dialogue is missing.** If you used Gemini, try another provider. It can skip long stretches without reporting an error, and changing the chunk length only changes which stretches are lost.
- **Lines appear seconds late with Qwen Local.** Loud background noise can make it lose its place ([#504](https://github.com/machinewrapped/llm-subtrans/issues/504)). Try MOSS Local or a cloud provider.
- **The same person has different speaker labels.** Labels restart with each chunk. Use ElevenLabs with **Whole clip**, or longer chunks.
- **OpenRouter returns a 404 about available endpoints.** Your account's data retention settings may exclude every provider of that model.

## For maintainers

Decisions that are not obvious from the code:

- **MAI Transcribe 2 is the reference** when checking another provider's text and timing. It is not a reference for speaker labels.
- **MAI segments can be very long**, up to two minutes in one capture, so they still need to be split into lines. It also returns punctuation as separate timed words.
- **Timing correction is off by default for every provider.** MAI does not need it. See [transcription-timing-correction.md](transcription-timing-correction.md).
- **ElevenLabs is called without its SDK.** The SDK adds about 31 MB for a single multipart request. Returning early and collecting the result later needs a webhook configured on the user's account.
- **Gemini accepts language codes outside its published table**, so an unlisted code is not an error.
- **Fish Audio has no special support on OpenRouter.** In a November 2026 test its vendor options gave no structured speaker labels, and over a minute of dialogue was missing. The native Fish API was not tested.

The measurements behind this guide are in the [archived findings](archive/transcription-provider-findings.md). To compare providers yourself, see [transcription-tuning.md](transcription-tuning.md).
