# Tuning Transcription Line Assembly

Transcription captures let developers replay provider output through the current line builder without transcribing the media again. The capture stores raw provider segments before line assembly.

Use the project virtual environment Python: `.\envsubtrans\Scripts\python.exe` on Windows or `./envsubtrans/bin/python` on Linux and macOS.

## Capture a Transcription

~~~text
.\envsubtrans\Scripts\python.exe scripts/transcribe.py media.mkv --capture capture.json
~~~

You can also set the capture destination with the `TRANSCRIPTION_CAPTURE_PATH` environment variable.

A destination ending in `.json` is written as given. Any other destination is treated as a folder, created if necessary, and each capture is named after the media file and provider, e.g. `episode01_qwen-local.json`. Setting the environment variable to a folder captures every transcription without overwriting runs from other media or providers.

A capture also records the line settings the run assembled lines with, including the provider's merge gaps and timing correction. Replay uses them unless they are overridden on the command line. Older captures did not record them, so they replay with the current options and the provider's defaults.

## Replay and Compare

Replay a capture with the current line-building code:

~~~text
.\envsubtrans\Scripts\python.exe scripts/replay_transcription.py capture.json
~~~

The replay report includes line counts, short lines, lines shorter than their speech estimate, lines at the newline limit, word/transcript similarity, and timing-order statistics. Use `--quiet` to show summary output only.

Override builder settings to compare behavior without another transcription run:

~~~text
.\envsubtrans\Scripts\python.exe scripts/replay_transcription.py capture.json --min-line-duration 1.2
.\envsubtrans\Scripts\python.exe scripts/replay_transcription.py capture.json --quiet --compare min_line_seconds 0.6 0.8 1.0
~~~

`--source parts` and `--source words` force the builder to use provider parts or word timings when both are available. `--word-coverage` can override the provider's word coverage setting, and `--timing-correction-factor` its timing correction. Use `--help` for the available line-assembly settings.

Write the replayed lines as a subtitle file by specifying an output path; the extension selects the format:

~~~text
.\envsubtrans\Scripts\python.exe scripts/replay_transcription.py capture.json --quiet --output replayed.vtt
~~~

The output applies transcription post-processing by default. Use `--no-postprocess` to write the raw assembled lines.

## Line Assembly Components

`TranscriptionLineBuilder` turns provider segments into timed subtitle lines. Provider parts are used when available; otherwise parts are derived from the transcript. `WordAlignment` aligns word timings to transcript text, which remains the source for subtitle text. `TranscriptCutter` and `UtteranceSplitter` divide segments, while `LineMerger` combines or adjusts the resulting lines.

The line assembly code is independent of provider and audio dependencies, so captures can be replayed against it directly.

## Principles

- **Transcribed lines are a source for translation.** Each line becomes one translated line with the same timing, so reading limits for the source language do not apply.
- **Every sentence starts a new line**, full stops included. In a blind comparison judged by a model, this was preferred in 395 of the 488 places where it changed the lines.
- **Judge a line by speaking time**, using `EstimateSpeechSeconds`, not characters per second. The estimate allows for the script.
- **Prefer extending a brief line into the pause after it to merging it.** `LineMerger` still merges fragments that belong together or have no room to extend. Extending for reading time is left to `extend_short_subtitles` when the translation is saved, because it depends on the target language.
- **Correct a provider's timing only where it has shown a need.** `timing_correction_factor` is 0 for every provider. In replays, 0.6 to 0.7 removed the most squeezed Gemini lines, but whether the result reads better has not been assessed.

## Ideas Already Tried

| Idea | Why it was not adopted |
|---|---|
| Rejoin short sentences while they fit | Lines drift towards the length limit, and about two good breaks are lost for each bad one removed |
| Limit lines by estimated speaking time | Shortens long lines, but cuts inside sentences, which reads worse |
| Scale the character limit by script | No effect: the duration limit is reached first |
| Lower `max_line_duration` to 4 s for Korean | Fewer long lines, but the cuts read unnaturally |
| Merge lines too short for their text | Changes almost nothing at a low threshold, and undoes sentence breaks at a high one |
| Extend brief lines to 1.5 s in the transcription | Duplicates `extend_short_subtitles`, in the wrong language |

Long single sentences are still a weak point, and brief lines can be stacked into dialogue lines of three turns.

## Comparing Two Versions

- Test on more than one provider and language. MAI is the best case, so a change tuned on it must also hold up on the others.
- Compare each place where the versions differ, in random order and without saying which is which. That shows which changes win and lose, which judging long stretches as a whole does not.
- If a model is judging, ask only which version makes better subtitles for someone watching. Prompts that added reading limits, or described the pipeline wrongly, skewed the verdicts.
- Watch the result as well. A model's preference is weak evidence.

The full investigations are archived: [line segmentation](archive/transcription-line-segmentation.md) and [timing correction](archive/transcription-timing-correction.md).
