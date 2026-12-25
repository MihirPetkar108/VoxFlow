import numpy as np
from scipy.signal import resample_poly

from config import INPUT_SAMPLE_RATE, MODEL_SAMPLE_RATE


def preprocess_audio(audio: bytes) -> np.ndarray:
    if not audio:
        raise ValueError("Empty audio received")

    if len(audio) % 2 != 0:
        raise ValueError("Invalid PCM16 audio length")

    # PCM16 bytes -> Float32 samples
    samples = np.frombuffer(
        audio, dtype="<i2"
    ).astype(np.float32)

    # Normalize to [-1, 1]
    samples /= 32768.0

    # Upsample from 8 kHz to 16 kHz
    samples = resample_poly(
        samples,
        up=MODEL_SAMPLE_RATE // INPUT_SAMPLE_RATE,
        down=1,
    )

    return np.clip(samples, -1.0, 1.0).astype(np.float32)