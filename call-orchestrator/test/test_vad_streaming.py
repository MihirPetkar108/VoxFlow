from pipeline.vad.detector import (
    VADDetector,
    WINDOW_BYTES,
    PAD_WINDOWS,
)

from pipeline.vad.config import (
    MIN_SILENCE_DURATION_MS,
    SAMPLE_RATE,
    WINDOW_SIZE,
)

import math


WINDOW_DURATION_MS = (
    WINDOW_SIZE * 1000 / SAMPLE_RATE
)

ENDPOINT_WINDOWS = math.ceil(
    MIN_SILENCE_DURATION_MS
    / WINDOW_DURATION_MS
)


def create_window(value: int) -> bytes:

    return (
        value.to_bytes(
            2,
            byteorder="little",
            signed=True,
        )
        * WINDOW_SIZE
    )


SPEECH = create_window(1000)

SILENCE = create_window(0)


def test_initial_padding():

    detector = VADDetector()

    for _ in range(PAD_WINDOWS):

        assert detector._process_window(
            SILENCE,
            0.0,
        ) == []

    events = detector._process_window(
        SPEECH,
        0.9,
    )

    assert len(events) == 1

    assert events[0].type == "speech_start"

    assert events[0].audio == (
        SILENCE * PAD_WINDOWS + SPEECH
    )

    print("PASS: Initial speech padding")


def test_continuous_speech():

    detector = VADDetector()

    detector._process_window(
        SPEECH,
        0.9,
    )

    events = detector._process_window(
        SPEECH,
        0.9,
    )

    assert len(events) == 1

    assert events[0].type == "speech_audio"

    assert events[0].audio == SPEECH

    print("PASS: Continuous speech forwarding")


def test_short_pause():

    detector = VADDetector()

    detector._process_window(
        SPEECH,
        0.9,
    )

    for _ in range(5):

        events = detector._process_window(
            SILENCE,
            0.0,
        )

        assert events == []

    events = detector._process_window(
        SPEECH,
        0.9,
    )

    assert len(events) == 1

    assert events[0].type == "speech_audio"

    assert events[0].audio == (
        SILENCE * 5 + SPEECH
    )

    print("PASS: Natural pauses preserved")


def test_speech_endpoint():

    detector = VADDetector()

    for _ in range(10):

        detector._process_window(
            SPEECH,
            0.9,
        )

    events = []

    for _ in range(ENDPOINT_WINDOWS):

        events.extend(
            detector._process_window(
                SILENCE,
                0.0,
            )
        )

    assert len(events) == 2

    assert events[0].type == "speech_audio"

    assert len(events[0].audio) == (
        PAD_WINDOWS * WINDOW_BYTES
    )

    assert events[1].type == "speech_end"

    assert not detector.speaking

    assert len(detector.pending_silence) == 0

    print("PASS: Speech endpoint detection")

    print("PASS: Excess trailing silence removed")


def test_false_start():

    detector = VADDetector()

    detector._process_window(
        SPEECH,
        0.9,
    )

    events = []

    for _ in range(ENDPOINT_WINDOWS):

        events.extend(
            detector._process_window(
                SILENCE,
                0.0,
            )
        )

    assert len(events) == 1

    assert events[0].type == "speech_discarded"

    assert not detector.speaking

    print("PASS: Short speech discarded")


def test_multiple_utterances():

    detector = VADDetector()

    for _ in range(2):

        start_events = detector._process_window(
            SPEECH,
            0.9,
        )

        assert start_events[0].type == "speech_start"

        for _ in range(9):

            detector._process_window(
                SPEECH,
                0.9,
            )

        end_events = []

        for _ in range(ENDPOINT_WINDOWS):

            end_events.extend(
                detector._process_window(
                    SILENCE,
                    0.0,
                )
            )

        assert end_events[-1].type == "speech_end"

        assert not detector.speaking

    print("PASS: Multiple utterances per call")


if __name__ == "__main__":

    test_initial_padding()

    test_continuous_speech()

    test_short_pause()

    test_speech_endpoint()

    test_false_start()

    test_multiple_utterances()

    print("\nAll streaming VAD tests passed!")