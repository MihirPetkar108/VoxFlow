import asyncio
import logging
import time

import sounddevice as sd

from config import INPUT_SAMPLE_RATE

from inference.worker import InferenceWorker
from streaming.buffer import AudioSnapshot


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)

logging.getLogger("numba").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub").setLevel(logging.WARNING)


DURATION = 5


async def heartbeat():

    start = time.perf_counter()

    while True:

        elapsed = time.perf_counter() - start

        print(
            f"Event loop active: {elapsed:.2f}s"
        )

        await asyncio.sleep(0.2)


async def main():

    worker = InferenceWorker(
        worker_id="worker-1"
    )

    try:

        await worker.start()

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

        heartbeat_task = asyncio.create_task(
            heartbeat()
        )

        try:

            print("\nStarting asynchronous inference...\n")

            result = await worker.transcribe(
                snapshot
            )

        finally:

            heartbeat_task.cancel()

            try:
                await heartbeat_task

            except asyncio.CancelledError:
                pass

        print("\nInference completed")
        print(f"Transcript: {result.text}")
        print(
            f"Latency: "
            f"{result.inference_time_ms:.2f} ms"
        )

    finally:

        await worker.close()


if __name__ == "__main__":
    asyncio.run(main())