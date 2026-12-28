from dataclasses import dataclass, field

from clients.stt.types import TranscriptionContext


@dataclass(frozen=True, slots=True)
class CallConfig:

    business_id: str = ""

    transcription_context: TranscriptionContext | None = None