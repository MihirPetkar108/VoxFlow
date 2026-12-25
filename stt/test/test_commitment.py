import logging

from streaming.types import Word, TranscriptState
from streaming.agreement import LocalAgreement


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("streaming").setLevel(logging.DEBUG)


def test_monotonic_committed_end():

    state = TranscriptState(
        committed_words=[
            Word(" Hello", 0.0, 0.4),
            Word(" testing", 0.4, 1.36),
        ]
    )

    assert state.committed_end == 1.36

    state.committed_words.append(
        Word(" King", 1.0, 1.22)
    )

    assert state.committed_end == 1.36

    print("PASS: Monotonic committed boundary")


def test_commitment_safety_margin():

    agreement = LocalAgreement(
        safety_margin=0.5
    )

    words = [
        Word(" Hello", 0.0, 0.5),
        Word(" my", 0.5, 0.8),
        Word(" name", 0.8, 1.1),
        Word(" is", 1.1, 1.4),
    ]

    state = TranscriptState(
        uncommitted_words=words.copy()
    )

    committed = agreement.update(
        state,
        words,
        audio_end=1.5,
    )

    assert len(committed) == 2
    assert state.committed_text == "Hello my"
    assert state.uncommitted_text == "name is"

    print("PASS: Commitment safety margin")


def test_deferred_words_commit_later():

    agreement = LocalAgreement(
        safety_margin=0.5
    )

    words = [
        Word(" Hello", 0.0, 0.5),
        Word(" testing", 0.5, 1.4),
    ]

    state = TranscriptState(
        uncommitted_words=words.copy()
    )

    agreement.update(
        state,
        words,
        audio_end=1.5,
    )

    assert state.committed_text == "Hello"
    assert state.uncommitted_text == "testing"

    agreement.update(
        state,
        [
            Word(" testing", 0.5, 1.4),
        ],
        audio_end=3.0,
    )

    assert state.committed_text == "Hello testing"
    assert state.uncommitted_text == ""

    print("PASS: Deferred words committed later")


def test_finalization_bypasses_margin():

    agreement = LocalAgreement(
        safety_margin=0.5
    )

    state = TranscriptState(
        uncommitted_words=[
            Word(" Hello", 0.0, 0.5),
            Word(" testing", 0.5, 1.4),
        ]
    )

    agreement.finalize(state)

    assert state.committed_text == "Hello testing"
    assert state.uncommitted_text == ""

    print("PASS: Finalization bypasses safety margin")


if __name__ == "__main__":

    test_monotonic_committed_end()
    test_commitment_safety_margin()
    test_deferred_words_commit_later()
    test_finalization_bypasses_margin()

    print("\nAll commitment tests passed.")