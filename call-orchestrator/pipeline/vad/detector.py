from collections import deque
from dataclasses import dataclass
from typing import Literal
import math

import numpy as np

from .config import (
    SAMPLE_RATE,
    WINDOW_SIZE,
    SPEECH_THRESHOLD,
    MIN_SPEECH_DURATION_MS,
    MIN_SILENCE_DURATION_MS,
    SPEECH_PAD_MS,
)

from .model import vad_model, VADState


WINDOW_BYTES = WINDOW_SIZE * 2
WINDOW_DURATION_MS = WINDOW_SIZE * 1000 / SAMPLE_RATE

PAD_WINDOWS = math.ceil(
    SPEECH_PAD_MS / WINDOW_DURATION_MS
)

MAX_UTTERANCE_MS = 30_000

"""
audio_buffer -> Reconstructs fixed-size VAD inference windows.

pre_speech_buffer -> Prevents clipping the beginning of words.

utterance_buffer -> Accumulates speech for the STT model.
"""

@dataclass
class VADEvent:
    type: Literal["speech_start", "speech_end", "speech_discarded"]
    audio: bytes | None = None


class VADDetector:
    def __init__(self):
        self.state = VADState()

        self.audio_buffer = bytearray()

        self.pre_speech_buffer = deque(
            maxlen=PAD_WINDOWS
        )

        self.utterance_buffer = bytearray()

        self.speaking = False

        self.speech_duration_ms = 0.0
        self.silence_duration_ms = 0.0

    def process_audio(self, audio: bytes) -> list[VADEvent]:
        self.audio_buffer.extend(audio)

        events: list[VADEvent] = []

        while len(self.audio_buffer) >= WINDOW_BYTES:
            window = bytes(
                self.audio_buffer[:WINDOW_BYTES]
            )

            del self.audio_buffer[:WINDOW_BYTES]

            samples = np.frombuffer(
                window, dtype="<i2"
            ).astype(np.float32)

            samples /= 32768.0

            probability = vad_model.predict(
                samples, self.state
            )

            event = self._process_window(
                window, probability
            )

            if event is not None:
                events.append(event)

        return events

    def _process_window(
        self,
        window: bytes,
        probability: float,
    ) -> VADEvent | None:

        is_speech = probability >= SPEECH_THRESHOLD

        if not self.speaking:
            if not is_speech:
                self.pre_speech_buffer.append(window)
                return None

            self.speaking = True

            self.speech_duration_ms = WINDOW_DURATION_MS
            self.silence_duration_ms = 0.0

            self.utterance_buffer.extend(
                b"".join(self.pre_speech_buffer)
            )

            self.pre_speech_buffer.clear()
            self.utterance_buffer.extend(window)

            return VADEvent(type="speech_start")

        self.utterance_buffer.extend(window)

        if is_speech:
            self.speech_duration_ms += WINDOW_DURATION_MS
            self.silence_duration_ms = 0.0
        else:
            self.silence_duration_ms += WINDOW_DURATION_MS

        if (
            self.silence_duration_ms
            >= MIN_SILENCE_DURATION_MS
        ):
            return self._finish_utterance()

        utterance_duration_ms = (
            len(self.utterance_buffer)
            / (SAMPLE_RATE * 2)
            * 1000
        )

        if utterance_duration_ms >= MAX_UTTERANCE_MS:
            return self._finish_utterance()

        return None

    def _finish_utterance(self) -> VADEvent:
        utterance = bytes(self.utterance_buffer)

        # Remove excess trailing silence while retaining padding.
        silence_windows = int(
            self.silence_duration_ms / WINDOW_DURATION_MS
        )

        trim_windows = max(
            0, silence_windows - PAD_WINDOWS
        )

        trim_bytes = trim_windows * WINDOW_BYTES

        if trim_bytes > 0:
            utterance = utterance[:-trim_bytes]

        valid = (
            self.speech_duration_ms
            >= MIN_SPEECH_DURATION_MS
        )

        self.speaking = False
        self.speech_duration_ms = 0.0
        self.silence_duration_ms = 0.0

        self.utterance_buffer.clear()
        self.pre_speech_buffer.clear()

        if not valid:
            return VADEvent(type="speech_discarded")

        return VADEvent(
            type="speech_end",
            audio=utterance,
        )

    def reset(self):
        self.state.reset()

        self.audio_buffer.clear()
        self.pre_speech_buffer.clear()
        self.utterance_buffer.clear()

        self.speaking = False
        self.speech_duration_ms = 0.0
        self.silence_duration_ms = 0.0