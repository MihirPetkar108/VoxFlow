import logging

from config import (
    AGREEMENT_COUNT,
    COMMIT_SAFETY_MARGIN,
)

from .types import Word, TranscriptState
from .normalization import normalize_word


logger = logging.getLogger(__name__)


class LocalAgreement:
    def __init__(
        self,
        agreement_count: int = AGREEMENT_COUNT,
        safety_margin: float = COMMIT_SAFETY_MARGIN,
    ):
        if agreement_count != 2:
            raise ValueError(
                "Only LocalAgreement-2 is currently supported"
            )

        if safety_margin < 0:
            raise ValueError(
                "Safety margin cannot be negative"
            )

        self.agreement_count = agreement_count
        self.safety_margin = safety_margin

    def longest_common_prefix(
        self,
        previous: list[Word],
        current: list[Word],
    ) -> int:

        count = 0

        for prev_word, curr_word in zip(previous, current):

            previous_text = normalize_word(prev_word.text)
            current_text = normalize_word(curr_word.text)

            if not previous_text:
                break

            if previous_text != current_text:
                break

            count += 1

        return count

    def update(
        self,
        state: TranscriptState,
        current_words: list[Word],
        audio_end: float,
    ) -> list[Word]:

        previous_words = state.uncommitted_words

        agreement_length = self.longest_common_prefix(
            previous_words,
            current_words,
        )

        commit_boundary = (
            audio_end - self.safety_margin
        )

        commit_count = 0

        for word in current_words[:agreement_length]:

            if word.end > commit_boundary:
                break

            commit_count += 1

        newly_committed = current_words[:commit_count]

        state.committed_words.extend(newly_committed)

        state.uncommitted_words = (
            current_words[commit_count:]
        )

        logger.debug(
            "LocalAgreement state:\n"
            "    agreement_length: %s\n"
            "    audio_end: %.3f seconds\n"
            "    commit_boundary: %.3f seconds\n"
            "    committed_words: %s\n"
            "    deferred_words: %s",
            agreement_length,
            audio_end,
            commit_boundary,
            commit_count,
            agreement_length - commit_count,
        )

        return newly_committed

    def finalize(
        self,
        state: TranscriptState,
    ) -> list[Word]:

        remaining_words = state.uncommitted_words.copy()

        state.committed_words.extend(remaining_words)

        state.uncommitted_words.clear()

        return remaining_words