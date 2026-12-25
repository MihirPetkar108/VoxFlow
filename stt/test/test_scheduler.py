import asyncio
import logging
import time

import sounddevice as sd

from config import INPUT_SAMPLE_RATE
from inference.scheduler import InferenceScheduler
from streaming.buffer import AudioSnapshot


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("inference").setLevel(logging.DEBUG)

logging.getLogger("numba").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)


DURATION = 5
SESSION_COUNT = 3


async def simulate_session(
    session_id: str,
    scheduler: InferenceScheduler,
    snapshot: AudioSnapshot,
):

    start = time.perf_counter()

    print(f"\n{session_id}: Requesting inference")

    result = await scheduler.transcribe(snapshot)

    total_latency = (
        time.perf_counter() - start
    ) * 1000

    overhead = (
        total_latency - result.inference_time_ms
    )

    print(
        f"\n{session_id}: Inference completed\n"
        f"    transcript: {result.text}\n"
        f"    inference_latency: "
        f"{result.inference_time_ms:.2f} ms\n"
        f"    waiting_and_overhead: "
        f"{overhead:.2f} ms\n"
        f"    total_latency: "
        f"{total_latency:.2f} ms"
    )


async def main():

    scheduler = InferenceScheduler(
        worker_count=1,
    )

    try:

        await scheduler.start()

        await asyncio.to_thread(
            input,
            "\nPress Enter to start recording...",
        )

        print(f"Recording for {DURATION} seconds...")

        recording = sd.rec(
            DURATION * INPUT_SAMPLE_RATE,
            samplerate=INPUT_SAMPLE_RATE,
            channels=1,
            dtype="int16",
        )

        await asyncio.to_thread(sd.wait)

        snapshot = AudioSnapshot(
            audio=recording.tobytes(),
            start_sample=0,
            sample_rate=INPUT_SAMPLE_RATE,
        )

        print("\nStarting concurrent session requests...")

        start = time.perf_counter()

        await asyncio.gather(
            *(
                simulate_session(
                    session_id=f"session-{index + 1}",
                    scheduler=scheduler,
                    snapshot=snapshot,
                )
                for index in range(SESSION_COUNT)
            )
        )

        elapsed = (
            time.perf_counter() - start
        ) * 1000

        print(
            "\nScheduler test completed:\n"
            f"    sessions: {SESSION_COUNT}\n"
            f"    workers: {scheduler.worker_count}\n"
            f"    available_workers: "
            f"{scheduler.available_worker_count}\n"
            f"    total_processing_time: "
            f"{elapsed:.2f} ms"
        )

    finally:

        await scheduler.close()


if __name__ == "__main__":
    asyncio.run(main())