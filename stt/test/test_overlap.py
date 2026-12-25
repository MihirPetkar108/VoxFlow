import logging

from streaming.types import Word, TranscriptState
from streaming.deduplication import TranscriptDeduplicator


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("streaming").setLevel(logging.DEBUG)


def test_timestamp_drift():

    deduplicator = TranscriptDeduplicator()

    state = TranscriptState(
        committed_words=[
            Word(" VoxFlow,", 3.40, 4.10),
        ]
    )

    current = [
        Word(" VoxFlow", 3.65, 4.20),
        Word(" is", 4.20, 4.40),
        Word(" amazing", 4.40, 5.00),
    ]

    remaining = deduplicator.remove_committed(
        state,
        current,
    )

    assert len(remaining) == 2
    assert remaining[0].text.strip() == "is"

    print("PASS: Timestamp drift")


def test_repeated_words_preserved():

    deduplicator = TranscriptDeduplicator()

    state = TranscriptState(
        committed_words=[
            Word(" very", 2.00, 2.30),
        ]
    )

    current = [
        Word(" very", 2.35, 2.65),
        Word(" important", 2.65, 3.10),
    ]

    remaining = deduplicator.remove_committed(
        state,
        current,
    )

    assert len(remaining) == 2
    assert remaining[0].text.strip() == "very"

    print("PASS: Genuine repeated words preserved")


def test_changed_committed_hypothesis():

    deduplicator = TranscriptDeduplicator()

    state = TranscriptState(
        committed_words=[
            Word(" Hello", 0.00, 0.40),
            Word(" Tresking.", 0.40, 1.36),
        ]
    )

    current = [
        Word(" Hello", 0.00, 0.40),
        Word(" testing.", 0.40, 1.22),
    ]

    remaining = deduplicator.remove_committed(
        state,
        current,
    )

    assert len(remaining) == 0

    print("PASS: Changed committed hypothesis removed")


def test_new_word_crossing_boundary():

    deduplicator = TranscriptDeduplicator()

    state = TranscriptState(
        committed_words=[
            Word(" Hello", 0.00, 0.50),
        ]
    )

    current = [
        Word(" Hello", 0.00, 0.50),
        Word(" world", 0.48, 0.90),
    ]

    remaining = deduplicator.remove_committed(
        state,
        current,
    )

    assert len(remaining) == 1
    assert remaining[0].text.strip() == "world"

    print("PASS: New word crossing boundary preserved")


def test_multiple_overlapping_words():

    deduplicator = TranscriptDeduplicator()

    state = TranscriptState(
        committed_words=[
            Word(" building", 2.80, 3.40),
            Word(" VoxFlow", 3.40, 4.10),
        ]
    )

    current = [
        Word(" building", 3.00, 3.60),
        Word(" VoxFlow", 3.65, 4.20),
        Word(" today", 4.20, 4.80),
    ]

    remaining = deduplicator.remove_committed(
        state,
        current,
    )

    assert len(remaining) == 1
    assert remaining[0].text.strip() == "today"

    print("PASS: Multiple overlapping words")


if __name__ == "__main__":

    test_timestamp_drift()
    test_repeated_words_preserved()
    test_changed_committed_hypothesis()
    test_new_word_crossing_boundary()
    test_multiple_overlapping_words()

    print("\nAll overlap tests passed.")