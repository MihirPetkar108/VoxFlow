from dataclasses import dataclass

from config import (
    INPUT_SAMPLE_RATE,
    SPEECH_AWARE_FINALIZATION_ENABLED,
    FINALIZATION_MAX_UNPROCESSED_SILENCE,
    FINALIZATION_MIN_WORD_PROBABILITY,
)

from .types import TranscriptState


@dataclass(frozen=True, slots=True)
class SpeechBoundary:

    last_speech_end_sample: int
    total_audio_samples: int


@dataclass(frozen=True, slots=True)
class FinalizationDecision:

    requires_inference: bool
    reason: str


class FinalizationPolicy:

    def __init__(self):

        self.max_unprocessed_silence_samples = int(
            FINALIZATION_MAX_UNPROCESSED_SILENCE
            * INPUT_SAMPLE_RATE
        )

    def evaluate(
        self,
        buffer_end_sample: int,
        last_inference_end_sample: int,
        state: TranscriptState,
        speech_boundary: SpeechBoundary | None = None,
    ) -> FinalizationDecision:

        new_samples = (
            buffer_end_sample
            - last_inference_end_sample
        )

        if new_samples <= 0:

            return FinalizationDecision(
                requires_inference=False,
                reason="no_new_audio",
            )

        if last_inference_end_sample == 0:

            return FinalizationDecision(
                requires_inference=True,
                reason="no_previous_inference",
            )

        if not SPEECH_AWARE_FINALIZATION_ENABLED:

            return FinalizationDecision(
                requires_inference=True,
                reason="optimization_disabled",
            )

        if speech_boundary is None:

            return FinalizationDecision(
                requires_inference=True,
                reason="missing_speech_boundary",
            )

        if (
            speech_boundary.total_audio_samples
            != buffer_end_sample
            or not (
                0
                < speech_boundary.last_speech_end_sample
                <= speech_boundary.total_audio_samples
            )
        ):

            return FinalizationDecision(
                requires_inference=True,
                reason="invalid_speech_boundary",
            )

        if (
            speech_boundary.last_speech_end_sample
            > last_inference_end_sample
        ):

            return FinalizationDecision(
                requires_inference=True,
                reason="unprocessed_speech",
            )

        if (
            new_samples
            > self.max_unprocessed_silence_samples
        ):

            return FinalizationDecision(
                requires_inference=True,
                reason="excessive_unprocessed_silence",
            )

        if not (
            state.committed_words
            or state.uncommitted_words
        ):

            return FinalizationDecision(
                requires_inference=True,
                reason="empty_transcript",
            )

        for word in state.uncommitted_words:

            if (
                word.probability is None
                or not (
                    FINALIZATION_MIN_WORD_PROBABILITY
                    <= word.probability
                    <= 1.0
                )
            ):

                return FinalizationDecision(
                    requires_inference=True,
                    reason="uncertain_transcript",
                )

        return FinalizationDecision(
            requires_inference=False,
            reason="only_trailing_silence",
        )