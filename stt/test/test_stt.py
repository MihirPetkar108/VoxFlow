import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logger = logging.getLogger(__name__)

import sounddevice as sd

from config import INPUT_SAMPLE_RATE
from inference.model import WhisperModel


DURATION = 5

model = WhisperModel()

try:
    while True:
        input("\nPress Enter to start recording...")

        logger.info("Recording...")

        recording = sd.rec(
            int(DURATION * INPUT_SAMPLE_RATE),
            samplerate=INPUT_SAMPLE_RATE,
            channels=1,
            dtype="int16",
        )

        sd.wait()

        logger.info("Transcribing...")

        result = model.transcribe(recording.tobytes())

        logger.info('\nTranscript: %s', result.text)

        logger.info("\nWord-level timestamps")
        logger.info("-" * 60)

        logger.info(f"{'Word':<20}"
            f"{'Start (s)':<12}"
            f"{'End (s)':<12}"
            f"{'Probability':<12}")

        logger.info("-" * 60)

        for word in result.words:
            probability = (
                f"{word.probability:.4f}"
                if word.probability is not None
                else "N/A"
            )

            logger.info(f"{word.text.strip():<20}"
                f"{word.start:<12.3f}"
                f"{word.end:<12.3f}"
                f"{probability:<12}")

        logger.info("-" * 60)

        logger.info("\nPerformance metrics")

        logger.info(f"Audio duration: "
            f"{result.audio_duration:.2f} seconds")

        logger.info(f"Inference latency: "
            f"{result.inference_time_ms:.2f} ms")

        rtf = (
            result.inference_time_ms / 1000
        ) / result.audio_duration

        logger.info(f"Real-time factor: {rtf:.4f}")

except KeyboardInterrupt:
    logger.info("\nQuitting...")

finally:
    sd.stop()
