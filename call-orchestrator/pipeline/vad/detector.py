import math

from collections import deque

import numpy as np

from pipeline.vad.types import VADEvent, SpeechBoundary

from .config import (
    SAMPLE_RATE,
    WINDOW_SIZE,
    SPEECH_THRESHOLD,
    MIN_SPEECH_DURATION_MS,
    MIN_SILENCE_DURATION_MS,
    SPEECH_PAD_MS,
    MAX_UTTERANCE_MS,
)

from .model import vad_model, VADState


WINDOW_BYTES = WINDOW_SIZE * 2

WINDOW_DURATION_MS = (
    WINDOW_SIZE * 1000 / SAMPLE_RATE
)

PAD_WINDOWS = math.ceil(
    SPEECH_PAD_MS / WINDOW_DURATION_MS
)

PAD_BYTES = PAD_WINDOWS * WINDOW_BYTES

class VADDetector:

    def __init__(self):

        self.state = VADState()

        self.audio_buffer = bytearray()

        self.pre_speech_buffer = deque(
            maxlen=PAD_WINDOWS
        )

        self.pending_silence = bytearray()

        self.speaking = False

        self.speech_duration_ms = 0.0

        self.silence_duration_ms = 0.0

        self.utterance_duration_ms = 0.0

    def process_audio(
        self,
        audio: bytes,
    ) -> list[VADEvent]:

        if len(audio) % 2 != 0:
            raise ValueError(
                "Invalid PCM16 audio length"
            )

        self.audio_buffer.extend(audio)

        events: list[VADEvent] = []

        while len(self.audio_buffer) >= WINDOW_BYTES:

            window = bytes(
                self.audio_buffer[:WINDOW_BYTES]
            )

            del self.audio_buffer[:WINDOW_BYTES]

            samples = np.frombuffer(
                window,
                dtype="<i2",
            ).astype(np.float32)

            samples /= 32768.0

            probability = vad_model.predict(
                samples,
                self.state,
            )

            events.extend(
                self._process_window(
                    window,
                    probability,
                )
            )

        return events

    def _process_window(
        self,
        window: bytes,
        probability: float,
    ) -> list[VADEvent]:

        is_speech = (
            probability >= SPEECH_THRESHOLD
        )

        if not self.speaking:

            if not is_speech:

                self.pre_speech_buffer.append(
                    window
                )

                return []

            return self._start_utterance(window)

        self.utterance_duration_ms += (
            WINDOW_DURATION_MS
        )

        events: list[VADEvent] = []

        if is_speech:

            self.speech_duration_ms += (
                WINDOW_DURATION_MS
            )

            self.silence_duration_ms = 0.0

            audio = (
                bytes(self.pending_silence)
                + window
            )

            self.pending_silence.clear()

            self.total_audio_samples += (
                len(audio) // 2
            )

            self.last_speech_end_sample = (
                self.total_audio_samples
            )

            events.append(
                VADEvent(
                    type="speech_audio",
                    audio=audio,
                )
            )

        else:

            self.silence_duration_ms += (
                WINDOW_DURATION_MS
            )

            self.pending_silence.extend(
                window
            )

        if (
            self.silence_duration_ms
            >= MIN_SILENCE_DURATION_MS
            or self.utterance_duration_ms
            >= MAX_UTTERANCE_MS
        ):

            events.extend(
                self._finish_utterance()
            )

        return events

    def _start_utterance(
        self,
        window: bytes,
    ) -> list[VADEvent]:

        self.speaking = True

        self.speech_duration_ms = (
            WINDOW_DURATION_MS
        )

        self.silence_duration_ms = 0.0

        initial_audio = (
            b"".join(self.pre_speech_buffer)
            + window
        )

        self.total_audio_samples = (
            len(initial_audio) // 2
        )

        self.last_speech_end_sample = (
            self.total_audio_samples
        )

        self.utterance_duration_ms = (
            self.total_audio_samples
            / SAMPLE_RATE
            * 1000
        )

        self.pre_speech_buffer.clear()

        self.pending_silence.clear()

        return [
            VADEvent(
                type="speech_start",
                audio=initial_audio,
            )
        ]

    def _finish_utterance(
        self,
    ) -> list[VADEvent]:

        valid = (
            self.speech_duration_ms
            >= MIN_SPEECH_DURATION_MS
        )

        trailing_audio = bytes(
            self.pending_silence[:PAD_BYTES]
        )

        speech_boundary = SpeechBoundary(
            last_speech_end_sample=(
                self.last_speech_end_sample
            ),
            total_audio_samples=(
                self.total_audio_samples
                + len(trailing_audio) // 2
            ),
        )

        self._reset_utterance()

        if not valid:

            return [
                VADEvent(
                    type="speech_discarded"
                )
            ]

        events: list[VADEvent] = []

        if trailing_audio:

            events.append(
                VADEvent(
                    type="speech_audio",
                    audio=trailing_audio,
                )
            )

        events.append(
            VADEvent(
                type="speech_end",
                speech_boundary=speech_boundary,
            )
        )

        return events

    def _reset_utterance(self) -> None:

        self.speaking = False

        self.speech_duration_ms = 0.0

        self.silence_duration_ms = 0.0

        self.utterance_duration_ms = 0.0

        self.pending_silence.clear()

        self.pre_speech_buffer.clear()

        self.total_audio_samples = 0

        self.last_speech_end_sample = 0

    def reset(self) -> None:

        self.state.reset()

        self.audio_buffer.clear()

        self._reset_utterance()