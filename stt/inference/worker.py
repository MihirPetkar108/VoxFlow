import asyncio
import logging

from concurrent.futures import ThreadPoolExecutor

from .model import WhisperModel
from streaming.types import TranscriptionResult
from .request import InferenceInput

logger = logging.getLogger(__name__)

class InferenceWorker:
    def __init__(
        self,
        worker_id: str,
    ):
        self.worker_id = worker_id

        self._executor = ThreadPoolExecutor(
            max_workers=1,
            thread_name_prefix=f"stt-{worker_id}",
        )

        self._model = WhisperModel()

        self._lock = asyncio.Lock()

        self._started = False
        self._closed = False

    @property
    def is_ready(self) -> bool:
        return self._started and not self._closed

    async def start(self) -> None:

        async with self._lock:

            if self._closed:
                raise RuntimeError(
                    "Inference worker is closed"
                )

            if self._started:
                return

            logger.info(
                "Starting inference worker: %s",
                self.worker_id,
            )

            loop = asyncio.get_running_loop()

            await loop.run_in_executor(
                self._executor,
                self._model.warmup,
            )

            self._started = True

            logger.info(
                "Inference worker ready: %s",
                self.worker_id,
            )

    async def transcribe(
        self,
        inference_input: InferenceInput,
    ) -> TranscriptionResult:

        async with self._lock:

            if not self.is_ready:
                raise RuntimeError(
                    "Inference worker is not ready"
                )

            loop = asyncio.get_running_loop()

            snapshot = inference_input.snapshot

            result = await loop.run_in_executor(
                self._executor,
                self._model.transcribe,
                snapshot.audio,
                snapshot.offset,
                inference_input.initial_prompt
            )

            return result

    async def close(self) -> None:

        async with self._lock:

            if self._closed:
                return

            self._closed = True
            self._started = False

            await asyncio.to_thread(
                self._executor.shutdown,
                wait=True,
            )

            logger.info(
                "Inference worker closed: %s",
                self.worker_id,
            )