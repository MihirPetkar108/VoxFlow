# Owns call-specific configuration and lifecycle

import logging
import time

from dataclasses import dataclass, field

from pipeline.vad.detector import VADDetector, VADEvent
from pipeline.stt.handler import STTHandler

from .config import CallConfig


logger = logging.getLogger(__name__)


@dataclass
class CallSession:

    call_sid: str
    stream_sid: str

    stt: STTHandler

    config: CallConfig = field(
        default_factory=CallConfig
    )

    created_at: float = field(default_factory=time.time)

    frames_received: int = 0
    bytes_received: int = 0
    utterances_detected: int = 0
    active: bool = True

    vad: VADDetector = field(default_factory=VADDetector)

    async def start(self) -> None:

        self.stt.transcription_context = (
            self.config.transcription_context
        )

        await self.stt.start()

        logger.info(
            "Call session initialized:\n"
            "    call_sid: %s\n"
            "    stream_sid: %s\n"
            "    business_id: %s\n"
            "    vocabulary_count: %s",
            self.call_sid,
            self.stream_sid,
            self.config.business_id or "default",
            len(self.config.transcription_context.vocabulary)
            if self.config.transcription_context is not None
            else 0,
        )

    def process_audio(
        self,
        audio: bytes,
    ) -> list[VADEvent]:

        self.frames_received += 1

        self.bytes_received += len(audio)

        events = self.vad.process_audio(audio)

        for event in events:

            if event.type == "speech_end":

                self.utterances_detected += 1

        return events

    async def handle_events(
        self,
        events: list[VADEvent],
    ) -> None:

        for event in events:

            await self.stt.handle_event(event)

    async def close(
        self,
        graceful: bool = False,
    ) -> None:

        if not self.active:
            return

        self.active = False

        try:

            await self.stt.close(
                graceful=graceful
            )

        finally:

            self.vad.reset()

            logger.info(
                "Session closed:\n"
                "    call_sid: %s\n"
                "    stream_sid: %s\n"
                "    business_id: %s\n"
                "    frames_received: %s\n"
                "    bytes_received: %s\n"
                "    utterances_detected: %s\n"
                "    duration: %.2f",
                self.call_sid,
                self.stream_sid,
                self.config.business_id or "default",
                self.frames_received,
                self.bytes_received,
                self.utterances_detected,
                time.time() - self.created_at,
            )