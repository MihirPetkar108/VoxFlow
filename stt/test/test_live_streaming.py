import asyncio
import logging
import time

import sounddevice as sd

from config import INPUT_SAMPLE_RATE

from inference.scheduler import InferenceScheduler
from streaming.session import StreamingSession


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("numba").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)


logger = logging.getLogger(__name__)


FRAME_DURATION_MS = 20

FRAME_SAMPLES = int(
    INPUT_SAMPLE_RATE * FRAME_DURATION_MS / 1000
)

BYTES_PER_SAMPLE = 2

FRAME_BYTES = FRAME_SAMPLES * BYTES_PER_SAMPLE

MAX_QUEUE_SIZE = 250


async def test_live_streaming(
    scheduler: InferenceScheduler,
):

    session = StreamingSession(
        session_id="live-session",
        scheduler=scheduler,
    )

    loop = asyncio.get_running_loop()

    audio_queue: asyncio.Queue[bytes] = (
        asyncio.Queue(maxsize=MAX_QUEUE_SIZE)
    )

    inference_task: asyncio.Task | None = None

    recording_start = 0.0

    total_audio_bytes = 0
    dropped_frames = 0
    input_status_count = 0
    inference_count = 0

    accepting_audio = True

    def enqueue_audio(audio: bytes):

        nonlocal dropped_frames

        if not accepting_audio:
            return

        try:

            audio_queue.put_nowait(audio)

        except asyncio.QueueFull:

            dropped_frames += 1

    def report_input_status(status):

        nonlocal input_status_count

        input_status_count += 1

        logger.warning(
            "Microphone status: %s",
            status,
        )

    def audio_callback(
        indata,
        frames,
        time_info,
        status,
    ):

        if status:

            loop.call_soon_threadsafe(
                report_input_status,
                str(status),
            )

        audio = bytes(indata)

        loop.call_soon_threadsafe(
            enqueue_audio,
            audio,
        )

    async def run_inference():

        nonlocal inference_count

        start = time.perf_counter()

        await session.transcribe()

        inference_count += 1

        elapsed_ms = (
            time.perf_counter() - start
        ) * 1000

        wall_time = (
            time.perf_counter() - recording_start
        )

        print(
            "\n" + "-" * 60
        )

        print(
            f"Inference #{inference_count}"
            f" | Wall time: {wall_time:.2f}s"
        )

        print(
            f"Committed:   {session.committed_text}"
        )

        print(
            f"Uncommitted: {session.uncommitted_text}"
        )

        print(
            f"Full:        {session.full_text}"
        )

        print(
            f"Request latency: {elapsed_ms:.2f} ms"
        )

        print(
            f"Buffer duration: "
            f"{session.buffer.duration:.2f}s"
        )

        print("-" * 60)

    await asyncio.to_thread(
        input,
        "\nPress Enter to start speaking...",
    )

    print("\nLive microphone streaming started.")
    print("Speak naturally.")
    print("Press Enter again to stop recording.\n")

    recording_start = time.perf_counter()

    stop_task = asyncio.create_task(
        asyncio.to_thread(input)
    )

    try:

        with sd.RawInputStream(
            samplerate=INPUT_SAMPLE_RATE,
            channels=1,
            dtype="int16",
            blocksize=FRAME_SAMPLES,
            callback=audio_callback,
        ):

            while not stop_task.done():

                if (
                    inference_task is not None
                    and inference_task.done()
                ):

                    await inference_task

                    inference_task = None

                try:

                    audio = await asyncio.wait_for(
                        audio_queue.get(),
                        timeout=0.1,
                    )

                except asyncio.TimeoutError:

                    continue

                session.append_audio(audio)

                total_audio_bytes += len(audio)

                if (
                    inference_task is None
                    and session.should_transcribe()
                ):

                    inference_task = asyncio.create_task(
                        run_inference()
                    )

        # Surface any error from the stop-input task.
        await stop_task

        # Allow callbacks already submitted to the
        # event loop to enqueue their remaining frames.
        await asyncio.sleep(0)

        accepting_audio = False

        recording_end = time.perf_counter()

        # Drain remaining audio after stopping capture.
        while not audio_queue.empty():

            audio = audio_queue.get_nowait()

            session.append_audio(audio)

            total_audio_bytes += len(audio)

        print("\nMicrophone recording stopped.")

        # Wait for any outstanding incremental inference.
        if inference_task is not None:

            await inference_task

            inference_task = None

        finalization_start = time.perf_counter()

        final_text = await session.finalize()

        finalization_latency = (
            time.perf_counter() - finalization_start
        ) * 1000

        stop_to_final_latency = (
            time.perf_counter() - recording_end
        ) * 1000

        audio_duration = (
            total_audio_bytes
            / (INPUT_SAMPLE_RATE * BYTES_PER_SAMPLE)
        )

        recording_duration = (
            recording_end - recording_start
        )

        print("\n" + "=" * 60)
        print("LIVE STREAMING RESULTS")
        print("=" * 60)

        print(f"\nFinal transcript:\n{final_text}\n")

        print(
            f"Audio duration:          "
            f"{audio_duration:.2f}s"
        )

        print(
            f"Recording duration:      "
            f"{recording_duration:.2f}s"
        )

        print(
            f"Incremental inferences:  "
            f"{inference_count}"
        )

        print(
            f"Finalization latency:    "
            f"{finalization_latency:.2f} ms"
        )

        print(
            f"Stop-to-final latency:   "
            f"{stop_to_final_latency:.2f} ms"
        )

        print(
            f"Dropped audio frames:    "
            f"{dropped_frames}"
        )

        print(
            f"Microphone status events: "
            f"{input_status_count}"
        )

        print("=" * 60)

    finally:

        accepting_audio = False

        if inference_task is not None:
            await inference_task

        if not stop_task.done():
            stop_task.cancel()


async def main():

    scheduler = InferenceScheduler()

    try:

        await scheduler.start()

        await test_live_streaming(scheduler)

    finally:

        await scheduler.close()


if __name__ == "__main__":

    asyncio.run(main())