import random
from datetime import timedelta

from PySubtrans.Helpers.TestCases import LoggedTestCase
from PySubtrans.Helpers.Tests import FindBatchingErrors
from PySubtrans.SettingsType import SettingsType
from PySubtrans.SubtitleBatch import SubtitleBatch
from PySubtrans.SubtitleBatcher import SubtitleBatcher
from PySubtrans.SubtitleLine import SubtitleLine
from PySubtrans.SubtitleScene import SubtitleScene


class TestSubtitleBatcher(LoggedTestCase):
    """Batches must be valid whatever the timing of the lines."""

    # Gaps to choose from, in milliseconds
    gap_styles : dict[str, list[int]] = {
        'touching': [0],
        'overlapping': [-500, -100, 0],
        'chained': [83, 84],
        'chained with pauses': [83] * 20 + [1500, 4000],
        'several scenes': [83] * 30 + [2000, 29999, 30000, 30001, 60000],
    }

    batch_sizes : list[tuple[int, int]] = [(1, 10), (5, 10), (10, 100)]

    def test_batches_are_valid(self):
        """Every line is kept in order, and batches and scenes respect the settings."""
        generator = random.Random(1)

        for style, gaps in self.gap_styles.items():
            for min_batch_size, max_batch_size in self.batch_sizes:
                for line_count in (1, max_batch_size, max_batch_size + 1, 350):
                    with self.subTest(style=style, min_batch_size=min_batch_size, max_batch_size=max_batch_size, line_count=line_count):
                        lines = self._create_lines([generator.choice(gaps) for _index in range(line_count)])
                        batcher = self._create_batcher(min_batch_size, max_batch_size)

                        errors = FindBatchingErrors(lines, batcher.BatchSubtitles(lines), batcher)

                        self.assertLoggedEqual("batching errors", [], errors, input_value=(style, min_batch_size, max_batch_size, line_count))

    def test_invalid_batches_are_detected(self):
        """The validity check notices each kind of mistake."""
        # The only scene break is after the tenth line
        lines = self._create_lines([100] * 10 + [40000] + [100] * 9)
        batcher = self._create_batcher(3, 6)

        valid = [[lines[:5], lines[5:10]], [lines[10:15], lines[15:]]]
        self.assertLoggedEqual("errors in valid batches", [], FindBatchingErrors(lines, self._create_scenes(valid), batcher))

        mistakes = {
            'lost line': [[lines[:5], lines[5:10]], [lines[10:15], lines[15:19]]],
            'repeated line': [[lines[:5], lines[4:10]], [lines[10:15], lines[15:]]],
            'batches out of order': [[lines[5:10], lines[:5]], [lines[10:15], lines[15:]]],
            'batch too large': [[lines[:3], lines[3:10]], [lines[10:15], lines[15:]]],
            'batch too small': [[lines[:2], lines[2:6], lines[6:10]], [lines[10:15], lines[15:]]],
            'empty batch': [[lines[:5], lines[5:10], []], [lines[10:15], lines[15:]]],
            'missing scene break': [[lines[:5], lines[5:10], lines[10:15], lines[15:]]],
            'unexpected scene break': [[lines[:5]], [lines[5:10]], [lines[10:15], lines[15:]]],
        }

        for description, groups in mistakes.items():
            errors = FindBatchingErrors(lines, self._create_scenes(groups), batcher)
            self.assertLoggedEqual(f"{description} errors", 1, len(errors))

    def _create_scenes(self, groups : list[list[list[SubtitleLine]]]) -> list[SubtitleScene]:
        """Create scenes directly from groups of lines, whether or not they are valid."""
        return [
            SubtitleScene({'number': number, 'batches': [SubtitleBatch({'originals': lines}) for lines in group]})
            for number, group in enumerate(groups, start=1)
        ]

    def _create_batcher(self, min_batch_size : int, max_batch_size : int) -> SubtitleBatcher:
        """Create a batcher with the given limits."""
        return SubtitleBatcher(SettingsType({
            'min_batch_size': min_batch_size,
            'max_batch_size': max_batch_size,
            'scene_threshold': 30.0,
        }))

    def _create_lines(self, gaps : list[int]) -> list[SubtitleLine]:
        """Create a one second line after each gap, given in milliseconds."""
        lines : list[SubtitleLine] = []
        end = timedelta(seconds=10)
        for number, gap in enumerate(gaps, start=1):
            start = end + timedelta(milliseconds=gap)
            end = start + timedelta(seconds=1)
            lines.append(SubtitleLine.Construct(number, start, end, f"Line {number}", {}))
        return lines
