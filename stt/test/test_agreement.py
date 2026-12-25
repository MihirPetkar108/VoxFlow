from streaming.agreement import LocalAgreement
from streaming.types import Word, TranscriptState


def generate_words(
    text: str,
    offset: float = 0.0,
) -> list[Word]:

    words = []

    for i, word in enumerate(text.split()):
        words.append(
            Word(
                text=" " + word,
                start=offset + i * 0.5,
                end=offset + (i + 1) * 0.5,
                probability=0.95,
            )
        )

    return words


def print_state(state: TranscriptState) -> None:
    print("Committed:  ", state.committed_text)
    print("Uncommitted:", state.uncommitted_text)
    print("Full text:  ", state.full_text)
    print("Committed end:", state.committed_end)


def test_agreement():

    agreement = LocalAgreement()
    state = TranscriptState()

    print("\n1. First inference")

    agreement.update(
        state,
        generate_words("I want to buy"),
    )

    print_state(state)

    assert state.committed_text == ""
    assert state.uncommitted_text == "I want to buy"

    print("\n2. Second inference with correction")

    agreement.update(
        state,
        generate_words("I want to book a flight"),
    )

    print_state(state)

    assert state.committed_text == "I want to"
    assert state.uncommitted_text == "book a flight"

    print("\n3. Third inference")

    agreement.update(
        state,
        generate_words(
            "book a flight to Mumbai",
            offset=1.5,
        ),
    )

    print_state(state)

    assert state.committed_text == (
        "I want to book a flight"
    )

    assert state.uncommitted_text == "to Mumbai"

    print("\n4. Fourth inference")

    agreement.update(
        state,
        generate_words(
            "to Mumbai tomorrow",
            offset=3.0,
        ),
    )

    print_state(state)

    assert state.committed_text == (
        "I want to book a flight to Mumbai"
    )

    assert state.uncommitted_text == "tomorrow"

    print("\n5. Finalize transcript")

    agreement.finalize(state)

    print_state(state)

    assert state.committed_text == (
        "I want to book a flight to Mumbai tomorrow"
    )

    assert state.uncommitted_text == ""

    print("\n6. Verify repeated finalization is safe")

    agreement.finalize(state)

    assert state.committed_text == (
        "I want to book a flight to Mumbai tomorrow"
    )

    print("\n7. Verify case-insensitive agreement")

    state = TranscriptState()

    agreement.update(
        state,
        generate_words("Hello World"),
    )

    agreement.update(
        state,
        generate_words("hello world"),
    )

    assert state.committed_text == "hello world"

    print("\nAll LocalAgreement tests passed!")


if __name__ == "__main__":
    test_agreement()