import asyncio
import logging

from unittest.mock import AsyncMock, patch

from config import INPUT_SAMPLE_RATE

from inference.scheduler import InferenceScheduler

from streaming.session import StreamingSession
from streaming.buffer import AudioSnapshot
from streaming.types import Word, TranscriptionResult


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("inference").setLevel(logging.DEBUG)
logging.getLogger("streaming").setLevel(logging.DEBUG)


def generate_audio(duration: float) -> bytes:

    return bytes(
        int(duration * INPUT_SAMPLE_RATE) * 2
    )


async def test_async_session():

    scheduler = InferenceScheduler(
        worker_count=1
    )

    worker = scheduler._workers[0]

    snapshots: list[AudioSnapshot] = []

    inference_started = asyncio.Event()
    release_inference = asyncio.Event()

    async def mock_transcribe(
        snapshot: AudioSnapshot,
    ) -> TranscriptionResult:

        snapshots.append(snapshot)

        if len(snapshots) == 1:

            inference_started.set()

            await release_inference.wait()

        if snapshot.end_time <= 1.5:

            words = [
                Word("Hello", 0.0, 0.5),
            ]

        else:

            words = [
                Word("Hello", 0.0, 0.5),
                Word(" world.", 1.6, 2.2),
            ]

        return TranscriptionResult(
            words=words,
            inference_time_ms=1000,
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

            session = StreamingSession(
                session_id="test-session",
                scheduler=scheduler,
            )

            session.append_audio(
                generate_audio(1.5)
            )

            assert session.should_transcribe()

            task = asyncio.create_task(
                session.transcribe()
            )

            await inference_started.wait()

            assert session.is_processing

            print("\nAppending audio during inference...")

            session.append_audio(
                generate_audio(1.5)
            )

            assert session.buffer.end_time == 3.0

            assert snapshots[0].end_time == 1.5

            assert not session.should_transcribe()

            # An overlapping transcription call must not
            # submit another inference.
            assert await session.transcribe() == []

            release_inference.set()

            await task

            assert not session.is_processing

            assert session.full_text == "Hello"

            assert session.should_transcribe()

            print("\nPASS: Audio reception during inference")

            print("PASS: Duplicate inference prevented")

            print("PASS: Processed audio boundary preserved")

            await session.transcribe()

            assert session.committed_text == "Hello"

            assert session.uncommitted_text == "world."

            assert session.full_text == "Hello world."

            print("\nPASS: LocalAgreement integration")

            # Append audio below the normal inference interval.
            session.append_audio(
                generate_audio(0.5)
            )

            assert not session.should_transcribe()

            final_text = await session.finalize()

            assert final_text == "Hello world."

            assert session.is_finalized

            assert session.buffer.is_empty

            assert len(snapshots) == 3

            assert snapshots[-1].end_time == 3.5

            assert await session.finalize() == final_text

            print("PASS: Final inference on remaining audio")

            print("PASS: Idempotent finalization")

            try:

                session.append_audio(
                    generate_audio(0.5)
                )

            except RuntimeError:

                print("PASS: Finalized session rejects audio")

            else:

                raise AssertionError(
                    "Finalized session accepted audio"
                )

            print("\n" + "=" * 60)
            print("ASYNC SESSION TEST RESULTS")
            print("=" * 60)

            print(f"Final transcript: {final_text}")
            print(f"Actual inferences: {len(snapshots)}")

            print("\nAll async session tests passed!")

        finally:

            release_inference.set()

            await scheduler.close()


if __name__ == "__main__":
    asyncio.run(test_async_session())