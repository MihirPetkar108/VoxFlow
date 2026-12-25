import logging

from streaming.types import Word, TranscriptState
from streaming.deduplication import TranscriptDeduplicator


logging.basicConfig(
    level=logging.DEBUG,
    format="%(message)s\n",
)

logger = logging.getLogger(__name__)


def make_word(
    text: str,
    start: float,
    end: float,
) -> Word:

    return Word(
        text=" " + text,
        start=start,
        end=end,
        probability=0.95,
    )


def get_text(words: list[Word]) -> str:
    return "".join(
        word.text for word in words
    ).strip()


def test_deduplication():

    deduplicator = TranscriptDeduplicator()

    logger.info("1. Remove committed words")

    state = TranscriptState(
        committed_words=[
            make_word("I", 0.0, 0.2),
            make_word("want", 0.2, 0.6),
            make_word("to", 0.6, 0.9),
            make_word("book", 0.9, 1.4),
            make_word("a", 1.4, 1.6),
            make_word("flight", 1.6, 2.2),
        ]
    )

    current_words = [
        make_word("book", 1.0, 1.4),
        make_word("a", 1.4, 1.6),
        make_word("flight", 1.65, 2.28),
        make_word("to", 2.28, 2.5),
        make_word("Mumbai", 2.5, 3.2),
        make_word("tomorrow", 3.2, 3.8),
    ]

    result = deduplicator.remove_committed(
        state,
        current_words,
    )

    logger.info(
        "Result: %s",
        get_text(result),
    )

    assert get_text(result) == "to Mumbai tomorrow"

    logger.info("2. Preserve genuine repeated words")

    state = TranscriptState(
        committed_words=[
            make_word("very", 0.8, 1.2),
        ]
    )

    current_words = [
        make_word("very", 0.82, 1.22),
        make_word("very", 1.3, 1.7),
        make_word("good", 1.7, 2.1),
    ]

    result = deduplicator.remove_committed(
        state,
        current_words,
    )

    assert get_text(result) == "very good"

    logger.info(
        "Result: %s",
        get_text(result),
    )

    logger.info("3. No committed words")

    state = TranscriptState()

    current_words = [
        make_word("Hello", 0.0, 0.5),
        make_word("world", 0.5, 1.0),
    ]

    result = deduplicator.remove_committed(
        state,
        current_words,
    )

    assert get_text(result) == "Hello world"

    logger.info("4. Empty hypothesis")

    result = deduplicator.remove_committed(
        state,
        [],
    )

    assert result == []

    logger.info("5. Multiple overlapping words")

    state = TranscriptState(
        committed_words=[
            make_word("a", 1.7, 1.9),
            make_word("flight", 1.9, 2.1),
        ]
    )

    current_words = [
        make_word("a", 1.75, 1.96),
        make_word("flight", 1.96, 2.18),
        make_word("tomorrow", 2.18, 2.8),
    ]

    result = deduplicator.remove_committed(
        state,
        current_words,
    )

    assert get_text(result) == "tomorrow"

    logger.info("6. Preserve non-overlapping repetition")

    state = TranscriptState(
        committed_words=[
            make_word("go", 1.0, 1.15),
        ]
    )

    current_words = [
        make_word("go", 1.16, 1.31),
        make_word("now", 1.31, 1.6),
    ]

    result = deduplicator.remove_committed(
        state,
        current_words,
    )

    assert get_text(result) == "go now"

    logger.info("7. All words already committed")

    state = TranscriptState(
        committed_words=[
            make_word("Hello", 0.0, 0.5),
            make_word("world", 0.5, 1.0),
        ]
    )

    current_words = [
        make_word("Hello", 0.0, 0.5),
        make_word("world", 0.5, 1.0),
    ]

    result = deduplicator.remove_committed(
        state,
        current_words,
    )

    assert result == []

    logger.info("8. Case-insensitive matching")

    state = TranscriptState(
        committed_words=[
            make_word("Hello", 0.0, 0.5),
        ]
    )

    current_words = [
        make_word("hello", 0.02, 0.52),
        make_word("world", 0.52, 1.0),
    ]

    result = deduplicator.remove_committed(
        state,
        current_words,
    )

    assert get_text(result) == "world"

    logger.info("All deduplication tests passed!")


if __name__ == "__main__":
    test_deduplication()