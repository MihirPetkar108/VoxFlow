import asyncio
import logging

from collections.abc import Callable

from config import INFERENCE_WORKER_COUNT

from .worker import InferenceWorker

from .request import (
    InferenceInput,
    InferenceRequest,
    InferenceResponse,
    InferencePriority,
)

from streaming.buffer import AudioSnapshot
from streaming.types import TranscriptionResult


logger = logging.getLogger(__name__)


class InferenceScheduler:
    def __init__(
        self,
        worker_count: int = INFERENCE_WORKER_COUNT,
    ):
        if worker_count <= 0:
            raise ValueError("Invalid worker count")

        self.worker_count = worker_count

        self._workers = [
            InferenceWorker(
                worker_id=f"worker-{index + 1}",
            )
            for index in range(worker_count)
        ]

        self._available_workers: asyncio.Queue[
            InferenceWorker
        ] = asyncio.Queue(maxsize=worker_count)

        self._pending_requests: dict[
            str, InferenceRequest
        ] = {}

        self._active_sessions: set[str] = set()

        self._request_tasks: set[
            asyncio.Task
        ] = set()

        self._dispatch_event = asyncio.Event()

        self._dispatcher_task: asyncio.Task | None = None

        self._started = False
        self._closed = False

    @property
    def is_ready(self) -> bool:
        return self._started and not self._closed

    @property
    def available_worker_count(self) -> int:
        return self._available_workers.qsize()

    @property
    def busy_worker_count(self) -> int:
        if not self.is_ready:
            return 0

        return (
            self.worker_count
            - self.available_worker_count
        )

    @property
    def pending_request_count(self) -> int:
        return len(self._pending_requests)

    @property
    def active_session_count(self) -> int:
        return len(self._active_sessions)

    async def start(self) -> None:

        if self._closed:
            raise RuntimeError("Scheduler is closed")

        if self._started:
            return

        logger.info(
            "Starting inference scheduler:\n"
            "    worker_count: %s",
            self.worker_count,
        )

        try:

            for worker in self._workers:

                await worker.start()

                self._available_workers.put_nowait(
                    worker
                )

        except BaseException:
            await self.close()
            raise

        self._started = True

        self._dispatcher_task = asyncio.create_task(
            self._dispatch_loop()
        )

        logger.info(
            "Inference scheduler ready:\n"
            "    available_workers: %s",
            self.available_worker_count,
        )

    async def transcribe(
        self,
        snapshot: AudioSnapshot,
        initial_prompt: str | None = None
    ) -> TranscriptionResult:

        # Compatibility interface for existing tests.
        from uuid import uuid4

        response = await self.transcribe_latest(
            session_id=f"direct-{uuid4()}",
            input_provider=lambda: InferenceInput(
                snapshot=snapshot,
                initial_prompt=initial_prompt,
            ),
    )

        return response.transcription

    async def transcribe_latest(
        self,
        session_id: str,
        input_provider: Callable[[], InferenceInput],
        priority: InferencePriority = (
            InferencePriority.INCREMENTAL
        ),
    ) -> InferenceResponse:

        if not self.is_ready:
            raise RuntimeError(
                "Inference scheduler is not ready"
            )

        existing_request = self._pending_requests.get(
            session_id
        )

        if existing_request is not None:

            existing_request.input_provider = (
                input_provider
            )

            existing_request.priority = min(
                existing_request.priority,
                priority,
            )

            logger.debug(
                "Inference request coalesced:\n"
                "    session_id: %s\n"
                "    priority: %s\n"
                "    pending_requests: %s",
                session_id,
                existing_request.priority.name,
                self.pending_request_count,
            )

            self._dispatch_event.set()

            return await asyncio.shield(
                existing_request.future
            )

        loop = asyncio.get_running_loop()

        future: asyncio.Future[InferenceResponse] = (
            loop.create_future()
        )

        request = InferenceRequest(
            session_id=session_id,
            input_provider=input_provider,
            future=future,
            priority=priority,
        )

        self._pending_requests[session_id] = request

        logger.debug(
            "Inference request registered:\n"
            "    session_id: %s\n"
            "    priority: %s\n"
            "    pending_requests: %s",
            session_id,
            priority.name,
            self.pending_request_count,
        )

        self._dispatch_event.set()

        return await asyncio.shield(future)

    def _select_next_request(
        self,
    ) -> InferenceRequest | None:

        eligible_requests = (
            request
            for request in self._pending_requests.values()
            if request.session_id not in self._active_sessions
        )

        return min(
            eligible_requests,
            key=lambda request: request.priority,
            default=None,
        )

    async def _dispatch_loop(self) -> None:

        while self.is_ready:

            await self._dispatch_event.wait()

            self._dispatch_event.clear()

            while (
                self.is_ready
                and not self._available_workers.empty()
            ):

                request = self._select_next_request()

                if request is None:
                    break

                worker = self._available_workers.get_nowait()

                self._pending_requests.pop(
                    request.session_id
                )

                self._active_sessions.add(
                    request.session_id
                )

                task = asyncio.create_task(
                    self._process_request(
                        request,
                        worker,
                    )
                )

                self._request_tasks.add(task)

                task.add_done_callback(
                    self._request_tasks.discard
                )

    async def _process_request(
        self,
        request: InferenceRequest,
        worker: InferenceWorker,
    ) -> None:

        try:

            inference_input = request.input_provider()
            snapshot = inference_input.snapshot

            logger.debug(
                "Processing inference request:\n"
                "    session_id: %s\n"
                "    worker_id: %s\n"
                "    priority: %s\n"
                "    snapshot_duration: %.3f seconds\n"
                "    snapshot_end: %.3f seconds",
                request.session_id,
                worker.worker_id,
                request.priority.name,
                snapshot.duration,
                snapshot.end_time,
            )

            transcription = await worker.transcribe(
                inference_input
            )

            response = InferenceResponse(
                snapshot=snapshot,
                transcription=transcription,
            )

            if not request.future.done():
                request.future.set_result(response)

        except asyncio.CancelledError:

            if not request.future.done():
                request.future.cancel()

            raise

        except Exception as error:

            if not request.future.done():
                request.future.set_exception(error)

        finally:

            self._active_sessions.discard(
                request.session_id
            )

            self._available_workers.put_nowait(
                worker
            )

            self._dispatch_event.set()

    async def close(self) -> None:

        if self._closed:
            return

        self._closed = True
        self._started = False

        if self._dispatcher_task is not None:

            self._dispatcher_task.cancel()

            await asyncio.gather(
                self._dispatcher_task,
                return_exceptions=True,
            )

        for request in self._pending_requests.values():

            if not request.future.done():
                request.future.cancel()

        self._pending_requests.clear()

        # Allow already-dispatched inferences to finish.
        tasks = tuple(self._request_tasks)

        if tasks:
            await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

        await asyncio.gather(
            *(
                worker.close()
                for worker in self._workers
            )
        )

        self._active_sessions.clear()

        logger.info("Inference scheduler closed")