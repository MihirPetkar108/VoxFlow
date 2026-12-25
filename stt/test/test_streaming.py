import logging
import time

import sounddevice as sd

from config import INPUT_SAMPLE_RATE
from inference.model import WhisperModel
from streaming.session import StreamingSession

# Hello, my name is Mihir. I am currently building VoxFlow, a 
# real-time artificial intelligence voice assistant 
# that uses streaming speech recognition, language models 
# and text-to-speech to communicate with users over telephone calls.

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

# Enable debugging only for our own modules
logging.getLogger("streaming").setLevel(logging.DEBUG)
logging.getLogger("inference").setLevel(logging.DEBUG)

# Suppress unnecessary third-party logs
logging.getLogger("numba").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


DURATION = 15

FRAME_DURATION_MS = 20

BYTES_PER_SAMPLE = 2

FRAME_SAMPLES = int(
    INPUT_SAMPLE_RATE * FRAME_DURATION_MS / 1000
)

FRAME_BYTES = FRAME_SAMPLES * BYTES_PER_SAMPLE


def test_streaming(model: WhisperModel):

    session = StreamingSession(
        session_id="test-session",
        model=model,
    )

    input("\nPress Enter to start recording...")

    print(
        f"Recording for {DURATION} seconds..."
    )

    recording = sd.rec(
        int(DURATION * INPUT_SAMPLE_RATE),
        samplerate=INPUT_SAMPLE_RATE,
        channels=1,
        dtype="int16",
    )

    sd.wait()

    audio = recording.tobytes()

    logger.info("\nStarting streaming audio replay")

    start = time.perf_counter()

    inference_count = 0

    for offset in range(
        0,
        len(audio),
        FRAME_BYTES,
    ):
        frame = audio[
            offset:offset + FRAME_BYTES
        ]

        session.append_audio(frame)

        if session.should_transcribe():

            session.transcribe()

            inference_count += 1

            print("\nCurrent transcript:")
            print(
                "    Committed:  ",
                session.committed_text,
            )
            print(
                "    Uncommitted:",
                session.uncommitted_text,
            )
            print(
                "    Full text:  ",
                session.full_text,
            )

    finalization_start = time.perf_counter()

    final_text = session.finalize()

    finalization_latency = (
        time.perf_counter()
        - finalization_start
    ) * 1000

    total_processing_time = (
        time.perf_counter() - start
    ) * 1000

    print("\n" + "=" * 60)
    print("FINAL TRANSCRIPT")
    print("=" * 60)

    print(final_text)

    print("\nPerformance metrics:")

    print(
        f"    Audio duration: "
        f"{DURATION} seconds"
    )

    print(
        f"    Incremental inferences: "
        f"{inference_count}"
    )

    print(
        f"    Total replay processing time: "
        f"{total_processing_time:.2f} ms"
    )

    print(
        f"    Finalization latency: "
        f"{finalization_latency:.2f} ms"
    )


if __name__ == "__main__":
    model = WhisperModel()
    model.warmup()

    try:
        while True:
            test_streaming(model)

    except KeyboardInterrupt:
        print("\nQuitting...")