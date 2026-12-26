import logging

from dataclasses import dataclass, field
import time

from pipeline.vad.detector import VADDetector, VADEvent


logger = logging.getLogger(__name__)


@dataclass
class CallSession:
    call_sid: str
    stream_sid: str

    created_at: float = field(default_factory=time.time)

    frames_received: int = 0
    bytes_received: int = 0
    utterances_detected: int = 0
    active: bool = True

    vad: VADDetector = field(default_factory=VADDetector)

    def process_audio(self, audio: bytes) -> list[VADEvent]:
        self.frames_received += 1
        self.bytes_received += len(audio)

        events = self.vad.process_audio(audio)

        for event in events:
            if event.type == "speech_end":
                self.utterances_detected += 1

        return events

    def close(self):
        self.active = False
        self.vad.reset()

        logger.info(
            'Session closed:\n'
            '    call_sid: %s\n'
            '    stream_sid: %s\n'
            '    frames_received: %s\n'
            '    bytes_received: %s\n'
            '    utterances_detected: %s\n'
            '    duration: %s',
            self.call_sid,
            self.stream_sid,
            self.frames_received,
            self.bytes_received,
            self.utterances_detected,
            round(time.time() - self.created_at, 2),
        )
