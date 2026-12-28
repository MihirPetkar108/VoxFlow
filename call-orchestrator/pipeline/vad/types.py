from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class SpeechBoundary:

    last_speech_end_sample: int
    total_audio_samples: int


@dataclass
class VADEvent:

    type: Literal[
        "speech_start",
        "speech_audio",
        "speech_end",
        "speech_discarded",
    ]

    audio: bytes | None = None

    speech_boundary: SpeechBoundary | None = None