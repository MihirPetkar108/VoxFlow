from dataclasses import dataclass, field
import time

from pipeline.vad.detector import VADDetector, VADEvent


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

        print("Session closed:", {
            "call_sid": self.call_sid,
            "stream_sid": self.stream_sid,
            "frames_received": self.frames_received,
            "bytes_received": self.bytes_received,
            "utterances_detected": self.utterances_detected,
            "duration": round(time.time() - self.created_at, 2),
        })