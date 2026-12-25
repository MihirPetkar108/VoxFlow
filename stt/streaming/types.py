from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Word:
    text: str
    start: float
    end: float
    probability: float | None = None


@dataclass(slots=True)
class TranscriptionResult:
    words: list[Word] = field(default_factory=list)
    inference_time_ms: float = 0.0
    audio_duration: float = 0.0

    @property
    def text(self) -> str:
        return "".join(
            word.text for word in self.words
        ).strip()


@dataclass(slots=True)
class TranscriptState:
    committed_words: list[Word] = field(default_factory=list)
    uncommitted_words: list[Word] = field(default_factory=list)

    @property
    def committed_text(self) -> str:
        return "".join(
            word.text for word in self.committed_words
        ).strip()

    @property
    def uncommitted_text(self) -> str:
        return "".join(
            word.text for word in self.uncommitted_words
        ).strip()

    @property
    def full_text(self) -> str:
        return "".join(
            word.text
            for word in self.committed_words + self.uncommitted_words
        ).strip()

    @property
    def committed_end(self) -> float:
        return max(
            (word.end for word in self.committed_words),
            default=0.0,
        )