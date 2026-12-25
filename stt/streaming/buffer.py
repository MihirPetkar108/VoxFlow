from dataclasses import dataclass

from config import (
    INPUT_SAMPLE_RATE,
    MAX_BUFFER_DURATION,
    AUDIO_OVERLAP_DURATION,
)


BYTES_PER_SAMPLE = 2


@dataclass(frozen=True, slots=True)
class AudioSnapshot:
    audio: bytes
    start_sample: int
    sample_rate: int

    @property
    def sample_count(self) -> int:
        return len(self.audio) // BYTES_PER_SAMPLE

    @property
    def end_sample(self) -> int:
        return self.start_sample + self.sample_count

    @property
    def offset(self) -> float:
        return self.start_sample / self.sample_rate

    @property
    def duration(self) -> float:
        return self.sample_count / self.sample_rate

    @property
    def end_time(self) -> float:
        return self.end_sample / self.sample_rate


class AudioBuffer:
    def __init__(
        self,
        sample_rate: int = INPUT_SAMPLE_RATE,
        max_duration: float = MAX_BUFFER_DURATION,
        overlap_duration: float = AUDIO_OVERLAP_DURATION,
    ):
        if sample_rate <= 0:
            raise ValueError("Invalid sample rate")

        if max_duration <= 0:
            raise ValueError("Invalid maximum duration")

        if not 0 <= overlap_duration < max_duration:
            raise ValueError("Invalid overlap duration")

        self.sample_rate = sample_rate
        self.max_duration = max_duration
        self.overlap_duration = overlap_duration

        self._buffer = bytearray()
        self._start_sample = 0

    @property
    def sample_count(self) -> int:
        return len(self._buffer) // BYTES_PER_SAMPLE

    @property
    def start_sample(self) -> int:
        return self._start_sample

    @property
    def end_sample(self) -> int:
        return self._start_sample + self.sample_count

    @property
    def duration(self) -> float:
        return self.sample_count / self.sample_rate

    @property
    def offset(self) -> float:
        return self._start_sample / self.sample_rate

    @property
    def end_time(self) -> float:
        return self.end_sample / self.sample_rate

    @property
    def is_empty(self) -> bool:
        return len(self._buffer) == 0

    @property
    def is_over_limit(self) -> bool:
        return self.duration > self.max_duration

    def append(self, audio: bytes) -> None:
        if not audio:
            return

        if len(audio) % BYTES_PER_SAMPLE != 0:
            raise ValueError("Invalid PCM16 audio length")

        self._buffer.extend(audio)

    def snapshot(self) -> AudioSnapshot:
        return AudioSnapshot(
            audio=bytes(self._buffer),
            start_sample=self._start_sample,
            sample_rate=self.sample_rate,
        )

    def trim_before(self, timestamp: float) -> float:
        target_sample = int(timestamp * self.sample_rate)

        target_sample = max(
            self._start_sample,
            min(target_sample, self.end_sample),
        )

        samples_to_remove = (
            target_sample - self._start_sample
        )

        bytes_to_remove = (
            samples_to_remove * BYTES_PER_SAMPLE
        )

        del self._buffer[:bytes_to_remove]

        self._start_sample = target_sample

        return samples_to_remove / self.sample_rate

    def trim_committed(
        self,
        committed_end: float,
    ) -> float:
        trim_timestamp = max(
            0.0,
            committed_end - self.overlap_duration,
        )

        return self.trim_before(trim_timestamp)

    def reset(self) -> None:
        self._buffer.clear()
        self._start_sample = 0