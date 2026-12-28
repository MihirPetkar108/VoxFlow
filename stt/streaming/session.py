import asyncio
import logging
from .trimming import BufferTrimmingPolicy

from config import (
    INPUT_SAMPLE_RATE,
    MIN_AUDIO_DURATION,
    TRANSCRIPTION_INTERVAL,
)

from .finalization import (
    FinalizationPolicy,
    SpeechBoundary,
)

from inference.scheduler import InferenceScheduler

from context.builder import ContextBuilder
from context.types import TranscriptionContext

from inference.request import (
    InferenceInput,
    InferenceResponse,
    InferencePriority,
)

from .buffer import AudioBuffer
from .agreement import LocalAgreement
from .deduplication import TranscriptDeduplicator
from .types import Word, TranscriptState


logger = logging.getLogger(__name__)


class StreamingSession:
    def __init__(
        self,
        session_id: str,
        scheduler: InferenceScheduler,
        context: TranscriptionContext | None = None,
    ):
        self.session_id = session_id
        self.scheduler = scheduler

        self.buffer = AudioBuffer()
        self.state = TranscriptState()

        self.agreement = LocalAgreement()
        self.deduplicator = TranscriptDeduplicator()
        self.trimming_policy = BufferTrimmingPolicy()

        self.finalization_policy = FinalizationPolicy()

        self.context = (
            context
            if context is not None
            else TranscriptionContext()
        )

        self.context_builder = ContextBuilder()

        self._last_inference_end_sample = 0

        self._min_audio_samples = int(
            MIN_AUDIO_DURATION * INPUT_SAMPLE_RATE
        )

        self._interval_samples = int(
            TRANSCRIPTION_INTERVAL * INPUT_SAMPLE_RATE
        )

        self._inference_lock = asyncio.Lock()

        self._last_inference_latency_ms = 0.0
        self._last_inference_audio_duration = 0.0

        self._finalizing = False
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
    def last_inference_latency_ms(self) -> float:
        return self._last_inference_latency_ms


    @property
    def last_inference_audio_duration(self) -> float:
        return self._last_inference_audio_duration

    @property
    def is_finalized(self) -> bool:
        return self._finalized

    @property
    def is_finalizing(self) -> bool:
        return self._finalizing

    @property
    def is_processing(self) -> bool:
        return self._inference_lock.locked()

    def append_audio(self, audio: bytes) -> None:

        if self._finalizing or self._finalized:
            raise RuntimeError(
                "Cannot append audio to a closing session"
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

        if self._finalizing or self._finalized:
            return False

        if self.is_processing:
            return False

        if self.buffer.sample_count < self._min_audio_samples:
            return False

        new_samples = (
            self.buffer.end_sample
            - self._last_inference_end_sample
        )

        return new_samples >= self._interval_samples

    def _log_words(
        self,
        label: str,
        words: list[Word],
    ) -> None:

        if not logger.isEnabledFor(logging.DEBUG):
            return

        logger.debug(
            "\n%s (%s words):",
            label,
            len(words),
        )

        for word in words:

            probability = (
                f"{word.probability:.4f}"
                if word.probability is not None
                else "N/A"
            )

            logger.debug(
                "    %-20s start=%6.3f end=%6.3f probability=%s",
                repr(word.text),
                word.start,
                word.end,
                probability,
            )

    def _apply_response(
        self,
        response: InferenceResponse,
        final: bool = False,
    ) -> list[Word]:

        snapshot = response.snapshot
        result = response.transcription

        self._last_inference_latency_ms = (
            result.inference_time_ms
        )

        self._last_inference_audio_duration = (
            snapshot.duration
        )

        logger.debug(
            "\n========== Inference diagnostics ==========\n"
            "    session_id: %s\n"
            "    final: %s\n"
            "    snapshot_start: %.3f seconds\n"
            "    snapshot_end: %.3f seconds\n"
            "    snapshot_duration: %.3f seconds\n"
            "    committed_end: %.3f seconds",
            self.session_id,
            final,
            snapshot.offset,
            snapshot.end_time,
            snapshot.duration,
            self.state.committed_end,
        )

        self._log_words(
            "Previously committed words",
            self.state.committed_words,
        )

        self._log_words(
            "Previous uncommitted words",
            self.state.uncommitted_words,
        )

        self._log_words(
            "Raw Whisper hypothesis",
            result.words,
        )

        new_words = self.deduplicator.remove_committed(
            self.state,
            result.words,
        )

        self._log_words(
            "Words after deduplication",
            new_words,
        )

        if final:

            self.state.uncommitted_words = new_words

            newly_committed = self.agreement.finalize(
                self.state
            )

        else:

            newly_committed = self.agreement.update(
                self.state,
                new_words,
                audio_end=snapshot.end_time,
            )

        self._log_words(
            "Newly committed words",
            newly_committed,
        )

        self._log_words(
            "Remaining uncommitted words",
            self.state.uncommitted_words,
        )

        self._last_inference_end_sample = (
            snapshot.end_sample
        )

        previous_buffer_offset = self.buffer.offset

        removed_duration = (
            self.trimming_policy.trim(
                self.buffer,
                self.state,
            )
            if not final
            else 0.0
        )

        logger.debug(
            "\nBuffer trimming:\n"
            "    committed_end: %.3f seconds\n"
            "    previous_offset: %.3f seconds\n"
            "    new_offset: %.3f seconds\n"
            "    trimmed_audio: %.3f seconds\n"
            "    remaining_audio: %.3f seconds",
            self.state.committed_end,
            previous_buffer_offset,
            self.buffer.offset,
            removed_duration,
            self.buffer.duration,
        )

        logger.debug(
            "\nTranscript state:\n"
            "    committed: %s\n"
            "    uncommitted: %s\n"
            "    full_text: %s\n"
            "==========================================\n",
            self.committed_text,
            self.uncommitted_text,
            self.full_text,
        )

        return newly_committed

    def _build_inference_input(self) -> InferenceInput:
        snapshot = self.buffer.snapshot()

        initial_prompt = self.context_builder.build(
            context=self.context,
            committed_words=self.state.committed_words,
            audio_offset=snapshot.offset,
        )

        logger.debug(
            "Inference input prepared:\n"
            "    session_id: %s\n"
            "    audio_offset: %.3f seconds\n"
            "    audio_duration: %.3f seconds\n"
            "    prompt_length: %s characters",
            self.session_id,
            snapshot.offset,
            snapshot.duration,
            len(initial_prompt),
        )

        return InferenceInput(
            snapshot=snapshot,
            initial_prompt=initial_prompt,
        )

    async def transcribe(self) -> list[Word]:

        if not self.should_transcribe():
            return []

        async with self._inference_lock:

            if self._finalizing or self._finalized:
                return []

            logger.debug(
                "\nRequesting streaming inference:\n"
                "    session_id: %s\n"
                "    buffer_duration: %.3f seconds",
                self.session_id,
                self.buffer.duration,
            )

            response = await self.scheduler.transcribe_latest(
                session_id=self.session_id,
                input_provider=self._build_inference_input,
                priority=InferencePriority.INCREMENTAL,
            )

            return self._apply_response(response)

    async def finalize(
        self,
        speech_boundary: SpeechBoundary | None = None,
    ) -> str:

        if self._finalized:
            return self.full_text

        self._finalizing = True

        async with self._inference_lock:

            if self._finalized:
                return self.full_text

            logger.info(
                "\nFinalizing session: %s",
                self.session_id,
            )

            decision = self.finalization_policy.evaluate(
                buffer_end_sample=self.buffer.end_sample,
                last_inference_end_sample=(
                    self._last_inference_end_sample
                ),
                state=self.state,
                speech_boundary=speech_boundary,
            )

            logger.info(
                "Finalization decision:\n"
                "    session_id: %s\n"
                "    requires_inference: %s\n"
                "    reason: %s\n"
                "    buffer_end_sample: %s\n"
                "    last_inference_end_sample: %s",
                self.session_id,
                decision.requires_inference,
                decision.reason,
                self.buffer.end_sample,
                self._last_inference_end_sample,
            )

            if (
                not self.buffer.is_empty
                and decision.requires_inference
            ):

                response = (
                    await self.scheduler.transcribe_latest(
                        session_id=self.session_id,
                        input_provider=self._build_inference_input,
                        priority=InferencePriority.FINAL,
                    )
                )

                self._apply_response(
                    response,
                    final=True,
                )

            else:

                self.agreement.finalize(
                    self.state
                )

            self._finalized = True
            self._finalizing = False

            self.buffer.reset()

            logger.info(
                "Session finalized:\n"
                "    session_id: %s\n"
                "    total_words: %s",
                self.session_id,
                len(self.state.committed_words),
            )

            return self.full_text