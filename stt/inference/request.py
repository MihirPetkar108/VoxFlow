import asyncio

from enum import IntEnum
from dataclasses import dataclass
from collections.abc import Callable

from streaming.buffer import AudioSnapshot
from streaming.types import TranscriptionResult


class InferencePriority(IntEnum):
    FINAL = 0
    INCREMENTAL = 1


@dataclass(frozen=True, slots=True)
class InferenceInput:
    snapshot: AudioSnapshot
    initial_prompt: str | None = None


@dataclass(frozen=True, slots=True)
class InferenceResponse:
    snapshot: AudioSnapshot
    transcription: TranscriptionResult


@dataclass(slots=True)
class InferenceRequest:
    session_id: str

    input_provider: Callable[[], InferenceInput]

    future: asyncio.Future[InferenceResponse]

    priority: InferencePriority = (
        InferencePriority.INCREMENTAL
    )