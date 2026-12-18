from dataclasses import dataclass, field
import time

@dataclass
class CallSession:
  call_sid: str
  stream_sid: str

  created_at: float = field(default_factory=time.time)

  frames_received: int = 0
  bytes_received: int = 0
  active: bool = True

  def process_audio(self, audio: bytes) -> bytes:
    self.frames_received += 1
    self.bytes_received += len(audio)

    # Temporary echo. Later, integrate VAD and AI pipeline.
    return audio

  def close(self):
    self.active = False

    print("Session closed:", {
      "call_sid": self.call_sid,
      "stream_sid": self.stream_sid,
      "frames_received": self.frames_received,
      "bytes_received": self.bytes_received,
      "duration": time.time() - self.created_at
    })