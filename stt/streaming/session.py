import logging

from config import (
    INPUT_SAMPLE_RATE,
    MIN_AUDIO_DURATION,
    TRANSCRIPTION_INTERVAL,
)

from inference.model import WhisperModel

from .buffer import AudioBuffer
from .agreement import LocalAgreement
from .deduplication import TranscriptDeduplicator
from .types import Word, TranscriptState


logger = logging.getLogger(__name__)


class StreamingSession:
    def __init__(
        self,
        session_id: str,
        model: WhisperModel,
    ):
        self.session_id = session_id
        self.model = model

        self.buffer = AudioBuffer()
        self.state = TranscriptState()

        self.agreement = LocalAgreement()
        self.deduplicator = TranscriptDeduplicator()

        self._last_inference_end_sample = 0

        self._min_audio_samples = int(
            MIN_AUDIO_DURATION * INPUT_SAMPLE_RATE
        )

        self._interval_samples = int(
            TRANSCRIPTION_INTERVAL * INPUT_SAMPLE_RATE
        )

        self._finalized = False

        logger.info(
            "Streaming session initialized: %s",
            self.session_id,
        )

    @property
    def committed_text(self) -> str:
        return self.state.committed_text

    @property
    def uncommitted_text(self) -> str:
        return self.state.uncommitted_text

    @property
    def full_text(self) -> str:
        return self.state.full_text

    @property
    def is_finalized(self) -> bool:
        return self._finalized

    def append_audio(self, audio: bytes) -> None:
        if self._finalized:
            raise RuntimeError(
                "Cannot append audio to a finalized session"
            )

        self.buffer.append(audio)

        if self.buffer.is_over_limit:
            logger.warning(
                "Audio buffer exceeded limit:\n"
                "    session_id: %s\n"
                "    duration: %.2f seconds",
                self.session_id,
                self.buffer.duration,
            )

    def should_transcribe(self) -> bool:
        if self._finalized:
            return False

        if self.buffer.sample_count < self._min_audio_samples:
            return False

        new_samples = (
            self.buffer.end_sample
            - self._last_inference_end_sample
        )

        return new_samples >= self._interval_samples

    def transcribe(self) -> list[Word]:
        if not self.should_transcribe():
            return []

        snapshot = self.buffer.snapshot()

        logger.debug(
            "\nStarting streaming inference:\n"
            "    session_id: %s\n"
            "    buffer_offset: %.3f seconds\n"
            "    audio_duration: %.3f seconds\n"
            "    buffer_end: %.3f seconds",
            self.session_id,
            snapshot.offset,
            snapshot.duration,
            snapshot.end_time,
        )

        result = self.model.transcribe(
            audio=snapshot.audio,
            buffer_offset=snapshot.offset,
        )

        new_words = self.deduplicator.remove_committed(
            self.state,
            result.words,
        )

        newly_committed = self.agreement.update(
            self.state,
            new_words,
            audio_end=snapshot.end_time,
        )

        self._last_inference_end_sample = (
            snapshot.end_sample
        )

        removed_duration = self.buffer.trim_committed(
            self.state.committed_end,
        )

        logger.debug(
            "Streaming inference completed:\n"
            "    inference_latency: %.2f ms\n"
            "    newly_committed_words: %s\n"
            "    total_committed_words: %s\n"
            "    uncommitted_words: %s\n"
            "    trimmed_audio: %.3f seconds\n"
            "    remaining_audio: %.3f seconds",
            result.inference_time_ms,
            len(newly_committed),
            len(self.state.committed_words),
            len(self.state.uncommitted_words),
            removed_duration,
            self.buffer.duration,
        )

        return newly_committed

    def finalize(self) -> str:
        if self._finalized:
            return self.full_text

        logger.info(
            "\nFinalizing session: %s",
            self.session_id,
        )

        has_new_audio = (
            self.buffer.end_sample
            > self._last_inference_end_sample
        )

        if not self.buffer.is_empty and has_new_audio:
            snapshot = self.buffer.snapshot()

            result = self.model.transcribe(
                audio=snapshot.audio,
                buffer_offset=snapshot.offset,
            )

            new_words = self.deduplicator.remove_committed(
                self.state,
                result.words,
            )

            self.state.uncommitted_words = new_words

            self._last_inference_end_sample = (
                snapshot.end_sample
            )

        self.agreement.finalize(self.state)

        self._finalized = True

        self.buffer.reset()

        logger.info(
            "Session finalized:\n"
            "    session_id: %s\n"
            "    total_words: %s",
            self.session_id,
            len(self.state.committed_words),
        )

        return self.full_text