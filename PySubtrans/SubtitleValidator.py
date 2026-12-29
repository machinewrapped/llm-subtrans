from datetime import timedelta

import regex

from PySubtrans.Helpers.Localization import _
from PySubtrans.Instructions import DEFAULT_TASK_TYPE
from PySubtrans.Options import Options
from PySubtrans.SubtitleBatch import SubtitleBatch
from PySubtrans.SubtitleError import SubtitleError, TranslationError
from PySubtrans.SubtitleLine import SubtitleLine
from PySubtrans.ValidationError import (
    EmptyLinesError,
    ExcessiveDurationError,
    IsValidationWarning,
    LineTooLongError,
    RepeatedResponseLabelError,
    TooManyNewlinesError,
    TranslationValidationError,
    UnmatchedLinesError,
    UntranslatedLinesError,
)

class SubtitleValidator:
    """
    Checks translated (and optionally transcribed) lines for problems.
    Minor issues are recorded as warnings unless warnings_as_errors is set.
    """
    def __init__(self, options : Options) -> None:
        self.options : Options = options
        self.warnings_as_errors : bool = options.get_bool('warnings_as_errors', False)

    def ValidateBatch(self, batch : SubtitleBatch) -> None:
        """
        Check if the batch seems at least plausible, recording errors and warnings on the batch
        """
        issues : list[TranslationError] = []

        if batch.translated:
            task_type = self.options.get_str('task_type') or DEFAULT_TASK_TYPE
            label_errors = CheckResponseLabels(batch.translated, task_type)
            issues.extend(label_errors or self.ValidateTranslations(batch.translated))

        if batch.any_translated and not batch.all_translated and not self.options.get_int('max_lines'):
            issues.append(UntranslatedLinesError(f"No translation found for {len(batch.originals) - len(batch.translated)} lines", translation=batch.translation))

        if getattr(batch, 'validate_originals', False):
            # A maximum duration of zero means no limit
            max_duration = self.options.get_timedelta('max_line_duration', timedelta(seconds=4.0)).total_seconds() or None
            issues.extend(self.ValidateOriginals(batch.originals, max_duration))

        batch.errors, batch.warnings = self.SortIssues(issues)

    def SortIssues(self, issues : list[TranslationError]) -> tuple[list[str|SubtitleError], list[str|SubtitleError]]:
        """
        Split validation issues into errors and warnings by severity.
        Everything is an error when warnings_as_errors is set.
        """
        errors : list[str|SubtitleError] = []
        warnings : list[str|SubtitleError] = []

        for issue in issues:
            if IsValidationWarning(issue) and not self.warnings_as_errors:
                warnings.append(issue)
            else:
                errors.append(issue)

        return errors, warnings

    def ValidateTranslations(self, translated : list[SubtitleLine]) -> list[TranslationValidationError]:
        """
        Check if the translation seems at least plausible
        """
        if not translated:
            return [ UntranslatedLinesError(f"Failed to extract any translations") ]

        max_characters : int|None = self.options.get_int('max_characters', 1000) or None
        max_newlines : int = self.options.get_int('max_newlines', 10) or 0

        no_number : list[SubtitleLine] = []
        for line in translated:
            if not line.number:
                no_number.append(line)

        no_text, too_long, too_many_newlines = _bucket_text_issues(translated, max_characters, max_newlines)

        # An empty string is a line that was left blank on purpose
        no_text = [line for line in no_text if line.text is None]

        errors = []

        if no_number:
            errors.append(UnmatchedLinesError(f"{len(no_number)} translations could not be matched with a source line", lines=no_number))

        if no_text:
            errors.append(EmptyLinesError(f"{len(no_text)} translations returned a blank line", lines=no_text))

        if too_long:
            errors.append(LineTooLongError(f"One or more lines exceeded {max_characters} characters", lines=too_long))

        if too_many_newlines:
            errors.append(TooManyNewlinesError(f"One or more lines contain more than {max_newlines} newlines", lines=too_many_newlines))

        return errors

    def ValidateOriginals(self, originals : list[SubtitleLine], max_duration_seconds : float|None) -> list[TranslationValidationError]:
        """
        Check transcribed source lines for issues worth a human glance.
        Same buckets as translations, plus over-duration spans that no
        splitter can break up truthfully.
        """
        if not originals:
            return []

        max_characters : int|None = self.options.get_int('max_characters', 1000) or None
        max_newlines : int = self.options.get_int('max_newlines', 10) or 0

        no_text, too_long, too_many_newlines = _bucket_text_issues(originals, max_characters, max_newlines)
        overlong : list[SubtitleLine] = []

        for line in originals:
            duration = line.duration.total_seconds()
            if max_duration_seconds is not None and duration > max_duration_seconds:
                overlong.append(line)

        errors = []

        if no_text:
            errors.append(EmptyLinesError(f"{len(no_text)} transcribed lines are blank", lines=no_text))

        if too_long:
            errors.append(LineTooLongError(f"One or more transcribed lines exceeded {max_characters} characters", lines=too_long))

        if too_many_newlines:
            errors.append(TooManyNewlinesError(f"One or more transcribed lines contain more than {max_newlines} newlines", lines=too_many_newlines))

        if overlong:
            errors.append(ExcessiveDurationError(
                f"{len(overlong)} transcribed lines exceed {max_duration_seconds:g} seconds", lines=overlong))

        return errors


def CheckResponseLabels(translated : list[SubtitleLine], task_type : str) -> list[TranslationError]:
    """Find standalone response labels left in the translated subtitle text."""
    label = regex.compile(rf"^[^\S\r\n]*{regex.escape(task_type)}[>:][^\S\r\n]*\r?$", regex.MULTILINE)
    repeated_labels = [line for line in translated if line.text and label.search(line.text)]
    if not repeated_labels:
        return []

    return [RepeatedResponseLabelError(
        _("Unexpected response label {label} inside translated subtitle text").format(label=task_type),
        lines=repeated_labels,
    )]


def _bucket_text_issues(lines : list[SubtitleLine], max_characters : int|None, max_newlines : int
                        ) -> tuple[list[SubtitleLine], list[SubtitleLine], list[SubtitleLine]]:
    """
    Shared blank / too-long / too-many-newlines buckets for both
    translations and transcribed originals. Number and duration checks
    stay per-side: only parser output can be unnumbered, and only
    source spans can run over-duration.
    A maximum length of None means there is no limit.
    """
    no_text : list[SubtitleLine] = []
    too_long : list[SubtitleLine] = []
    too_many_newlines : list[SubtitleLine] = []

    for line in lines:
        if not line.text:
            no_text.append(line)
            continue

        if max_characters is not None and len(line.text) > max_characters:
            too_long.append(line)

        if line.text.count('\n') > max_newlines:
            too_many_newlines.append(line)

    return no_text, too_long, too_many_newlines
