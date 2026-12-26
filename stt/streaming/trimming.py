import logging

from config import (
    FALLBACK_TRIM_DURATION,
    SENTENCE_ENDINGS,
)

from .buffer import AudioBuffer
from .types import TranscriptState


logger = logging.getLogger(__name__)


class BufferTrimmingPolicy:
    def __init__(
        self,
        fallback_duration: float = FALLBACK_TRIM_DURATION,
    ):
        if fallback_duration <= 0:
            raise ValueError(
                "Invalid fallback trimming duration"
            )

        self.fallback_duration = fallback_duration

    def find_sentence_boundary(
        self,
        state: TranscriptState,
    ) -> float | None:

        for word in reversed(state.committed_words):

            if word.text.rstrip().endswith(SENTENCE_ENDINGS):
                return word.end

        return None

    def trim(
        self,
        buffer: AudioBuffer,
        state: TranscriptState,
    ) -> float:

        if not state.committed_words:
            return 0.0

        sentence_boundary = self.find_sentence_boundary(
            state
        )

        if sentence_boundary is not None:

            removed_duration = buffer.trim_committed(
                sentence_boundary
            )

            if removed_duration > 0:

                logger.debug(
                    "Sentence-based trimming:\n"
                    "    boundary: %.3f seconds\n"
                    "    removed_audio: %.3f seconds",
                    sentence_boundary,
                    removed_duration,
                )

                return removed_duration

        if buffer.duration >= self.fallback_duration:

            removed_duration = buffer.trim_committed(
                state.committed_end
            )

            if removed_duration > 0:

                logger.debug(
                    "Fallback trimming:\n"
                    "    boundary: %.3f seconds\n"
                    "    removed_audio: %.3f seconds",
                    state.committed_end,
                    removed_duration,
                )

            return removed_duration

        return 0.0