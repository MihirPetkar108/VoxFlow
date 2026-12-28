import argparse
import wave

from pathlib import Path

import sounddevice as sd

from config import INPUT_SAMPLE_RATE

from .dataset import BENCHMARK_CASES


RECORDINGS_DIR = (
    Path(__file__).resolve().parent
    / "recordings"
)

RECORDING_DURATION = 10

BYTES_PER_SAMPLE = 2


def record_audio() -> bytes:

    recording = sd.rec(
        int(
            RECORDING_DURATION
            * INPUT_SAMPLE_RATE
        ),
        samplerate=INPUT_SAMPLE_RATE,
        channels=1,
        dtype="int16",
    )

    sd.wait()

    return recording.astype(
        "<i2",
        copy=False,
    ).tobytes()


def save_recording(
    path: Path,
    audio: bytes,
) -> None:

    with wave.open(
        str(path),
        "wb",
    ) as file:

        file.setnchannels(1)

        file.setsampwidth(
            BYTES_PER_SAMPLE
        )

        file.setframerate(
            INPUT_SAMPLE_RATE
        )

        file.writeframes(audio)


def load_recording(
    path: Path,
) -> bytes:

    with wave.open(
        str(path),
        "rb",
    ) as file:

        if (
            file.getnchannels() != 1
            or file.getsampwidth() != 2
            or file.getframerate()
            != INPUT_SAMPLE_RATE
        ):

            raise ValueError(
                f"Invalid audio format: {path}"
            )

        return file.readframes(
            file.getnframes()
        )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--overwrite",
        action="store_true",
    )

    parser.add_argument(
        "--case",
        type=str,
        default=None,
    )

    args = parser.parse_args()

    RECORDINGS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    cases = [
        case
        for case in BENCHMARK_CASES
        if (
            args.case is None
            or case.case_id == args.case
        )
    ]

    if not cases:

        parser.error("Unknown benchmark case")

    for index, case in enumerate(
        cases,
        start=1,
    ):

        path = (
            RECORDINGS_DIR
            / f"{case.case_id}.wav"
        )

        if (
            path.exists()
            and not args.overwrite
        ):

            print(
                f"Skipping existing recording: "
                f"{case.case_id}"
            )

            continue

        while True:

            print("\n" + "=" * 60)

            print(
                f"Recording {index}/{len(cases)}"
            )

            print(
                f"Case: {case.case_id}"
            )

            print(
                f"Domain: {case.domain}"
            )

            print("\nRead the following sentence:")

            print(f"\n{case.reference}\n")

            input(
                "Press Enter when ready..."
            )

            print(
                f"Recording for "
                f"{RECORDING_DURATION} seconds..."
            )

            audio = record_audio()

            print("Recording completed.")

            choice = input(
                "[Enter] Save | [r] Retry: "
            ).strip().lower()

            if choice == "r":
                continue

            save_recording(
                path,
                audio,
            )

            print(
                f"Saved: {path.name}"
            )

            break

    print("\nRecording session completed.")


if __name__ == "__main__":

    main()