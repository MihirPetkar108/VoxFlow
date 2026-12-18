import numpy as np

SAMPLE_RATE = 8000
CHANNELS = 1
CHUNK_DURATION_MS = 20
CHUNK_SIZE = SAMPLE_RATE * CHUNK_DURATION_MS // 1000

MU = 255
BIAS = 0x84
CLIP = 32635


def pcm_to_mulaw(pcm: bytes) -> bytes:
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.int32)

    sign = np.where(samples < 0, 0x80, 0)
    magnitude = np.minimum(np.abs(samples), CLIP) + BIAS

    exponent = np.floor(np.log2(magnitude)).astype(np.int32) - 7
    exponent = np.clip(exponent, 0, 7)

    mantissa = (magnitude >> (exponent + 3)) & 0x0F

    encoded = ~(sign | (exponent << 4) | mantissa) & 0xFF

    return encoded.astype(np.uint8).tobytes()


def mulaw_to_pcm(mulaw: bytes) -> bytes:
    samples = np.frombuffer(mulaw, dtype=np.uint8).astype(np.int32)
    samples = (~samples) & 0xFF

    sign = samples & 0x80
    exponent = (samples >> 4) & 0x07
    mantissa = samples & 0x0F

    magnitude = ((mantissa << 3) + BIAS) << exponent
    magnitude -= BIAS

    decoded = np.where(sign != 0, -magnitude, magnitude)

    return decoded.astype(np.int16).tobytes()