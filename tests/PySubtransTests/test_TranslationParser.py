"""Matching parsed translations to the original lines."""
import json
import unittest
from datetime import timedelta

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Options import Options
from PySubtrans.SubtitleBatch import SubtitleBatch
from PySubtrans.SubtitleLine import SubtitleLine
from PySubtrans.SubtitleSerialisation import SubtitleDecoder, SubtitleEncoder
from PySubtrans.SubtitleValidator import SubtitleValidator
from PySubtrans.Translation import Translation
from PySubtrans.TranslationParser import TranslationParser
from PySubtrans.ValidationError import EmptyLinesError, RepeatedResponseLabelError


def _line(number : int, text : str) -> SubtitleLine:
    return SubtitleLine.Construct(number, timedelta(seconds=number), timedelta(seconds=number + 1), text, {})


class TestSwappedTranslations(LoggedTestCase):
    def _matched_text(self, source : str, echoed_original : str, translation : str) -> str|None:
        """Parse a one-line response and return the translation matched to the source line."""
        parser = TranslationParser("Translation", Options())
        response = Translation({'text': f"#1\nOriginal>\n{echoed_original}\nTranslation>\n{translation}\n"})
        parser.ProcessTranslation(response, validate=False)

        original = _line(1, source)
        parser.MatchTranslations([original])
        return original.translation

    def test_swapped_fields_are_restored(self):
        """A response with the original and translation the wrong way round is swapped back."""
        text = self._matched_text("Hello", echoed_original="Hola", translation="Hello")

        self.assertLoggedEqual("translation", "Hola", text)

    def test_punctuation_change_is_not_a_swap(self):
        """A translation that only changes punctuation is kept, rather than replaced with the original."""
        text = self._matched_text("Okay!", echoed_original="Okay!", translation="¡Okay!")

        self.assertLoggedEqual("translation", "¡Okay!", text)


class TestBlankTranslations(LoggedTestCase):
    """A line marked as blank is translated, but a response with no text for a line is not."""
    def _parse(self, body : str) -> tuple[TranslationParser, SubtitleBatch]:
        """Parse a response where the second of three lines has the given body."""
        parser = TranslationParser("Translation", Options())
        parser.ProcessTranslation(Translation({'text': f"#1\nTranslation>\nHola\n\n#2\nTranslation>{body}\n#3\nTranslation>\nAdiós"}))

        originals = [_line(1, "Hello"), _line(2, "◊◊ %% ◊"), _line(3, "Goodbye")]
        translated, _unmatched = parser.MatchTranslations(originals)
        return parser, SubtitleBatch({'scene': 1, 'number': 1, 'originals': originals, 'translated': translated})

    def test_marked_line_is_translated_as_blank(self) -> None:
        """The marker is removed from the subtitles and needs no retry."""
        for body in ("\n<blank>\n", " <Blank>\n", "\n\n  <blank>  \n\n"):
            with self.subTest(body=body):
                parser, batch = self._parse(body)

                self.assertLoggedEqual("translations", ["Hola", "", "Adiós"], [line.translation for line in batch.originals])
                self.assertLoggedEqual("untranslated lines", [], batch.untranslated)
                self.assertLoggedEqual("validation errors", [], parser.errors)

    def test_line_without_text_still_requires_retry(self) -> None:
        """A missing translation is untranslated, however many newlines follow the label."""
        for body in ("\n", "\n\n", "\n\n\n", " \n \n"):
            with self.subTest(body=body):
                parser, batch = self._parse(body)

                self.assertLoggedEqual("untranslated lines", [2], [line.number for line in batch.untranslated])
                self.assertLoggedEqual("affected line numbers", [[2]], [
                    error.line_numbers for error in parser.errors if isinstance(error, EmptyLinesError)
                ])

    def test_marker_within_text_is_preserved(self) -> None:
        """Only a line consisting entirely of the marker is blank."""
        _parser, batch = self._parse("\nFill in the <blank>\n")

        self.assertLoggedEqual("translation", "Fill in the <blank>", batch.originals[1].translation)

    def test_blank_line_stays_translated_in_saved_project(self) -> None:
        """A blank line is still valid when the batch is saved, loaded and validated again."""
        _parser, batch = self._parse("\n<blank>\n")
        loaded = json.loads(json.dumps(batch, cls=SubtitleEncoder), cls=SubtitleDecoder)
        SubtitleValidator(Options()).ValidateBatch(loaded)

        self.assertLoggedEqual("translated text", ["Hola", "", "Adiós"], [line.text for line in loaded.translated])
        self.assertLoggedEqual("untranslated lines", [], loaded.untranslated)
        self.assertLoggedTrue("batch is complete", loaded.translation_complete)


class TestRepeatedResponseLabels(LoggedTestCase):
    def test_repeated_translation_label_requires_retry(self) -> None:
        """A trailing label invalidates its cue with or without text after it."""
        for suffix in ("", "\nHello.", "\nDifferent text."):
            with self.subTest(suffix=suffix):
                options = Options()
                options.add('max_characters', 6)
                parser = TranslationParser("Translation", options)
                response = Translation({'text': f"#21\nTranslation>\nHello.\nTranslation>{suffix}"})
                parser.ProcessTranslation(response)

                self.assertLoggedEqual("only the label error is reported", 1, len(parser.errors))
                self.assertLoggedEqual("affected cue numbers", [[21]], [
                    error.line_numbers for error in parser.errors if isinstance(error, RepeatedResponseLabelError)
                ])

    def test_repeated_custom_label_in_fallback_requires_retry(self) -> None:
        """Colon-delimited responses keep adjacent cues and validate the active task label."""
        parser = TranslationParser("Rewrite", Options())
        response = Translation({'text': "#21\r\nRewrite:\r\nHello.\r\n  Rewrite: \r\nHello.\n\n#22\nRewrite:\nNext."})
        parser.ProcessTranslation(response)

        self.assertLoggedEqual("parsed cue numbers", [21, 22], [line.number for line in parser.translated])
        self.assertLoggedEqual("adjacent cue text", "Next.", parser.translations[22].text)
        self.assertLoggedEqual("affected cue numbers", [[21]], [
            error.line_numbers for error in parser.errors if isinstance(error, RepeatedResponseLabelError)
        ])

    def test_label_check_runs_again_after_tag_repair(self) -> None:
        """A label inside a discarded metadata fragment does not leave a stale error."""
        parser = TranslationParser("Translation", Options())
        response = Translation({'text': "#21\nTranslation>\nHello.\n<terminology>\nTranslation>"})
        parser.ProcessTranslation(response)

        self.assertLoggedEqual("repaired cue text", "Hello.", parser.translations[21].text)
        self.assertLoggedEqual("validation errors", [], parser.errors)

    def test_inline_label_text_is_preserved(self) -> None:
        """A label mentioned within dialogue remains ordinary subtitle text."""
        parser = TranslationParser("Translation", Options())
        body = "Type Translation> here."
        parser.ProcessTranslation(Translation({'text': f"#21\nTranslation>\n{body}"}))

        self.assertLoggedEqual("translation text", body, parser.translations[21].text)
        self.assertLoggedEqual("validation errors", [], parser.errors)

    def test_label_free_fallback_is_preserved(self) -> None:
        """Numbered responses without labels still use the final fallback."""
        parser = TranslationParser("Translation", Options())
        parser.ProcessTranslation(Translation({'text': "#21\nHello.\n\n#22\nNext."}))

        self.assertLoggedEqual("parsed cues", [(21, "Hello."), (22, "Next.")], [
            (line.number, line.text) for line in parser.translated
        ])
        self.assertLoggedEqual("validation errors", [], parser.errors)


if __name__ == '__main__':
    unittest.main()
