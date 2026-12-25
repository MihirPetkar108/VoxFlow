import logging

from config import (
    DEDUP_TIMESTAMP_TOLERANCE,
    DEDUP_MAX_MATCH_WORDS,
    DEDUP_MIN_OVERLAP_RATIO,
)

from .normalization import normalize_word
from .types import Word, TranscriptState


logger = logging.getLogger(__name__)


class TranscriptDeduplicator:
    def __init__(
        self,
        timestamp_tolerance: float = DEDUP_TIMESTAMP_TOLERANCE,
        max_match_words: int = DEDUP_MAX_MATCH_WORDS,
        min_overlap_ratio: float = DEDUP_MIN_OVERLAP_RATIO,
    ):
        if timestamp_tolerance < 0:
            raise ValueError("Invalid timestamp tolerance")

        if max_match_words <= 0:
            raise ValueError("Invalid maximum match words")

        if not 0 < min_overlap_ratio <= 1:
            raise ValueError("Invalid minimum overlap ratio")

        self.timestamp_tolerance = timestamp_tolerance
        self.max_match_words = max_match_words
        self.min_overlap_ratio = min_overlap_ratio

    def overlap_ratio(
        self,
        first: Word,
        second: Word,
    ) -> float:

        overlap_start = max(first.start, second.start)
        overlap_end = min(first.end, second.end)

        overlap_duration = max(
            0.0,
            overlap_end - overlap_start,
        )

        first_duration = first.end - first.start
        second_duration = second.end - second.start

        shortest_duration = min(
            first_duration,
            second_duration,
        )

        if shortest_duration <= 0:
            return 0.0

        return overlap_duration / shortest_duration

    def words_match(
        self,
        committed: Word,
        current: Word,
    ) -> bool:

        committed_text = normalize_word(committed.text)
        current_text = normalize_word(current.text)

        if not committed_text:
            return False

        if committed_text != current_text:
            return False

        overlap = self.overlap_ratio(
            committed,
            current,
        )

        if overlap <= 0:
            return False

        start_matches = (
            abs(committed.start - current.start)
            <= self.timestamp_tolerance
        )

        end_matches = (
            abs(committed.end - current.end)
            <= self.timestamp_tolerance
        )

        return (
            (start_matches and end_matches)
            or overlap >= self.min_overlap_ratio
        )

    def remove_committed(
        self,
        state: TranscriptState,
        current_words: list[Word],
    ) -> list[Word]:

        if not current_words:
            return []

        if not state.committed_words:
            return current_words.copy()

        committed_end = state.committed_end

        # Step 1: Remove words entirely inside
        # the committed audio region.
        start_index = 0

        while start_index < len(current_words):

            word = current_words[start_index]

            if word.end <= committed_end:
                start_index += 1
            else:
                break

        remaining_words = current_words[start_index:]

        # Step 2: Match the committed suffix
        # against the remaining hypothesis prefix.
        max_match = min(
            len(state.committed_words),
            len(remaining_words),
            self.max_match_words,
        )

        matched_count = 0

        for count in range(max_match, 0, -1):

            committed_suffix = (
                state.committed_words[-count:]
            )

            current_prefix = remaining_words[:count]

            if all(
                self.words_match(committed, current)
                for committed, current in zip(
                    committed_suffix,
                    current_prefix,
                )
            ):
                matched_count = count
                break

        new_words = remaining_words[matched_count:]

        logger.debug(
            "Deduplication state:\n"
            "    committed_end: %.3f\n"
            "    input_word_count: %s\n"
            "    timestamp_removed: %s\n"
            "    suffix_prefix_removed: %s\n"
            "    remaining_word_count: %s",
            committed_end,
            len(current_words),
            start_index,
            matched_count,
            len(new_words),
        )

        return new_words