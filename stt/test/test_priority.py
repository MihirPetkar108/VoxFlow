import asyncio
import logging

from unittest.mock import AsyncMock, patch

from config import INPUT_SAMPLE_RATE

from inference.scheduler import InferenceScheduler
from inference.request import InferenceInput, InferencePriority

from streaming.buffer import AudioBuffer
from streaming.types import TranscriptionResult


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("inference").setLevel(logging.DEBUG)


def create_buffer(duration: float) -> AudioBuffer:

    buffer = AudioBuffer()

    sample_count = int(
        duration * INPUT_SAMPLE_RATE
    )

    buffer.append(
        bytes(sample_count * 2)
    )

    return buffer


async def test_priority():

    scheduler = InferenceScheduler(
        worker_count=1
    )

    worker = scheduler._workers[0]

    processing_order: list[float] = []

    inference_started = asyncio.Event()
    release_inference = asyncio.Event()

    async def mock_transcribe(
        inference_input: InferenceInput,
    ) -> TranscriptionResult:

        snapshot = inference_input.snapshot

        processing_order.append(
            snapshot.duration
        )

        print(
            f"Processing audio: "
            f"{snapshot.duration:.1f} seconds"
        )

        if len(processing_order) == 1:

            inference_started.set()

            await release_inference.wait()

        await asyncio.sleep(0.1)

        return TranscriptionResult(
            audio_duration=snapshot.duration,
        )

    with (
        patch.object(
            worker,
            "start",
            new=AsyncMock(),
        ),
        patch.object(
            worker,
            "transcribe",
            side_effect=mock_transcribe,
        ),
    ):

        await scheduler.start()

        try:

            buffer1 = create_buffer(1.5)
            buffer2 = create_buffer(3.0)
            buffer3 = create_buffer(4.5)

            task1 = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-1",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer1.snapshot(),
                    ),
                )
            )

            await inference_started.wait()

            task2 = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-2",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer2.snapshot(),
                    ),
                )
            )

            await asyncio.sleep(0)

            task3 = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-3",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer3.snapshot(),
                    ),
                )
            )

            await asyncio.sleep(0)

            print(
                "\nUpgrading Session 3 "
                "to finalization priority"
            )

            final_task = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-3",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer3.snapshot(),
                    ),
                    priority=InferencePriority.FINAL,
                )
            )

            await asyncio.sleep(0)

            assert scheduler.pending_request_count == 2

            release_inference.set()

            responses = await asyncio.gather(
                task1,
                task2,
                task3,
                final_task,
            )

            assert processing_order == [
                1.5,
                4.5,
                3.0,
            ]

            assert responses[2] is responses[3]

            assert scheduler.pending_request_count == 0
            assert scheduler.active_session_count == 0
            assert scheduler.available_worker_count == 1

            print("\nProcessing order:")

            print("1. Session 1 — Incremental")
            print("2. Session 3 — Final")
            print("3. Session 2 — Incremental")

            print("\nAll priority tests passed!")

        finally:

            release_inference.set()

            await scheduler.close()


if __name__ == "__main__":
    asyncio.run(test_priority())