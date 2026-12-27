import asyncio
import logging

from unittest.mock import AsyncMock, patch

from config import INPUT_SAMPLE_RATE

from inference.scheduler import InferenceScheduler
from inference.request import InferenceInput

from streaming.buffer import AudioBuffer, AudioSnapshot
from streaming.types import TranscriptionResult


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("inference").setLevel(logging.DEBUG)


def generate_audio(duration: float) -> bytes:

    sample_count = int(
        duration * INPUT_SAMPLE_RATE
    )

    return bytes(sample_count * 2)


async def test_coalescing():

    scheduler = InferenceScheduler(
        worker_count=1
    )

    worker = scheduler._workers[0]

    inference_calls: list[AudioSnapshot] = []

    inference_started = asyncio.Event()
    release_inference = asyncio.Event()

    async def mock_transcribe(
        inference_input: InferenceInput,
    ) -> TranscriptionResult:

        snapshot = inference_input.snapshot

        inference_calls.append(snapshot)

        print(
            f"\nMock inference started:"
            f"\n    audio_duration: "
            f"{snapshot.duration:.2f} seconds"
        )

        if len(inference_calls) == 1:
            inference_started.set()
            await release_inference.wait()

        await asyncio.sleep(1)

        return TranscriptionResult(
            audio_duration=snapshot.duration,
            inference_time_ms=1000,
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

            buffer1 = AudioBuffer()
            buffer2 = AudioBuffer()

            buffer1.append(
                generate_audio(1.5)
            )

            buffer2.append(
                generate_audio(1.5)
            )

            print("\nSubmitting Session 1")

            task1 = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-1",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer1.snapshot(),
                    ),
                )
            )

            await inference_started.wait()

            print("\nSubmitting Session 2")

            task2 = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-2",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer2.snapshot(),
                    ),
                )
            )

            await asyncio.sleep(0)

            buffer2.append(
                generate_audio(1.5)
            )

            print("\nSession 2 now contains 3 seconds")

            task3 = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-2",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer2.snapshot(),
                    ),
                )
            )

            await asyncio.sleep(0)

            buffer2.append(
                generate_audio(1.5)
            )

            print("\nSession 2 now contains 4.5 seconds")

            task4 = asyncio.create_task(
                scheduler.transcribe_latest(
                    session_id="session-2",
                    input_provider=lambda: InferenceInput(
                        snapshot=buffer2.snapshot(),
                    ),
                )
            )

            await asyncio.sleep(0)

            assert scheduler.pending_request_count == 1

            release_inference.set()

            responses = await asyncio.gather(
                task1,
                task2,
                task3,
                task4,
            )

            assert len(inference_calls) == 2

            assert responses[0].snapshot.duration == 1.5

            for response in responses[1:]:
                assert response.snapshot.duration == 4.5

            assert responses[1] is responses[2]
            assert responses[2] is responses[3]

            assert scheduler.pending_request_count == 0
            assert scheduler.active_session_count == 0
            assert scheduler.available_worker_count == 1

            print("\n" + "=" * 60)
            print("COALESCING TEST RESULTS")
            print("=" * 60)

            print("Submitted requests: 4")
            print(
                f"Actual inferences: "
                f"{len(inference_calls)}"
            )
            print("Redundant requests eliminated: 2")
            print("Session 1 snapshot: 1.5 seconds")
            print("Session 2 snapshot: 4.5 seconds")

            print("\nAll coalescing tests passed!")

        finally:
            await scheduler.close()


if __name__ == "__main__":
    asyncio.run(test_coalescing())