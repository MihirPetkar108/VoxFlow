import logging

from dataclasses import dataclass, field
from importlib.resources import files

import numpy as np
import onnxruntime as ort

from .config import SAMPLE_RATE, WINDOW_SIZE


logger = logging.getLogger(__name__)


CONTEXT_SIZE = 32 if SAMPLE_RATE == 8000 else 64


@dataclass
class VADState:

    """
    2 dimensions -> Hidden state and cell state of the LSTM
    1 -> Batch size — one audio stream
    128 -> Hidden state dimension
    """

    state: np.ndarray = field(
        default_factory=lambda: np.zeros(
            (2, 1, 128), dtype=np.float32
        )
    )
 
    context: np.ndarray = field(
        default_factory=lambda: np.zeros(
            (1, CONTEXT_SIZE), dtype=np.float32
        )
    )

    def reset(self):
        self.state.fill(0)
        self.context.fill(0)


class SileroVADModel:
    def __init__(self):
        model_path = files("silero_vad").joinpath(
            "data", "silero_vad.onnx"
        )

        options = ort.SessionOptions()
        options.inter_op_num_threads = 1
        options.intra_op_num_threads = 1

        self.session = ort.InferenceSession(
            str(model_path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )

        logger.info("Silero VAD model loaded")

    def predict(
        self,
        samples: np.ndarray,
        vad_state: VADState,
    ) -> float:

        if samples.shape != (WINDOW_SIZE,):
            raise ValueError(
                f"Expected {WINDOW_SIZE} audio samples"
            )

        samples = samples.astype(np.float32).reshape(1, -1)

        model_input = np.concatenate(
            (vad_state.context, samples),
            axis=1,
        )

        probability, next_state = self.session.run(
            None,
            {
                "input": model_input,
                "state": vad_state.state,
                "sr": np.array(SAMPLE_RATE, dtype=np.int64),
            },
        )

        vad_state.state = next_state

        vad_state.context = model_input[
            :, -CONTEXT_SIZE:
        ].copy()

        return float(probability.item())


vad_model = SileroVADModel()
