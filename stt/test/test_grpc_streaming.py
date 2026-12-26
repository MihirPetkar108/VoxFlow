# I am building a real-time voice assistant that can communicate
#  with users over telephone calls. The system processes incoming
#  audio continuously and generates transcripts while the user is 
#  still speaking. Multiple users can share the same inference infrastructure.
import asyncio
import sys
import time

from pathlib import Path
from uuid import uuid4

import grpc
import sounddevice as sd


sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "generated"
    ),
)


import stt_pb2
import stt_pb2_grpc

from config import HOST, PORT, INPUT_SAMPLE_RATE


FRAME_DURATION_MS = 20

BYTES_PER_SAMPLE = 2

FRAME_SAMPLES = int(
    INPUT_SAMPLE_RATE * FRAME_DURATION_MS / 1000
)

MAX_QUEUE_SIZE = 250

RPC_TIMEOUT_SECONDS = 180


async def wait_for_enter(prompt: str) -> None:

    print(prompt, flush=True)

    loop = asyncio.get_running_loop()

    future = loop.create_future()

    def on_input():

        sys.stdin.readline()

        if not future.done():
            future.set_result(None)

    loop.add_reader(
        sys.stdin.fileno(),
        on_input,
    )

    try:
        await future

    finally:
        loop.remove_reader(
            sys.stdin.fileno()
        )


async def test_grpc_streaming():

    call_sid = f"test-call-{uuid4().hex[:8]}"

    utterance_id = uuid4().hex

    loop = asyncio.get_running_loop()

    audio_queue: asyncio.Queue[bytes] = (
        asyncio.Queue(maxsize=MAX_QUEUE_SIZE)
    )

    recording_finished = asyncio.Event()

    accepting_audio = False

    dropped_frames = 0
    input_status_count = 0
    total_audio_bytes = 0

    sequence_number = 0

    partial_count = 0

    recording_start = 0.0
    recording_end = 0.0

    first_partial_time = None
    first_committed_time = None
    final_received_time = None

    final_transcript = None

    def enqueue_audio(audio: bytes):

        nonlocal dropped_frames

        if not accepting_audio:
            return

        try:

            audio_queue.put_nowait(audio)

        except asyncio.QueueFull:

            dropped_frames += 1

    def report_input_status(status: str):

        nonlocal input_status_count

        input_status_count += 1

        print(f"Microphone status: {status}")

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

        loop.call_soon_threadsafe(
            enqueue_audio,
            bytes(indata),
        )

    async def request_generator():

        nonlocal sequence_number
        nonlocal total_audio_bytes

        sequence_number += 1

        yield stt_pb2.STTRequest(
            call_sid=call_sid,
            utterance_id=utterance_id,
            event=stt_pb2.START_UTTERANCE,
            sequence_number=sequence_number,
        )

        while (
            not recording_finished.is_set()
            or not audio_queue.empty()
        ):

            try:

                audio = await asyncio.wait_for(
                    audio_queue.get(),
                    timeout=0.1,
                )

            except asyncio.TimeoutError:

                continue

            total_audio_bytes += len(audio)

            sequence_number += 1

            yield stt_pb2.STTRequest(
                call_sid=call_sid,
                utterance_id=utterance_id,
                event=stt_pb2.AUDIO,
                audio=audio,
                sequence_number=sequence_number,
            )

        sequence_number += 1

        yield stt_pb2.STTRequest(
            call_sid=call_sid,
            utterance_id=utterance_id,
            event=stt_pb2.END_UTTERANCE,
            sequence_number=sequence_number,
        )

    async def receive_responses(call):

        nonlocal partial_count
        nonlocal first_partial_time
        nonlocal first_committed_time
        nonlocal final_received_time
        nonlocal final_transcript

        async for response in call:

            now = time.perf_counter()

            if (
                response.call_sid != call_sid
                or response.utterance_id != utterance_id
            ):

                raise RuntimeError(
                    "Response identifier mismatch"
                )

            if response.event == (
                stt_pb2.UTTERANCE_STARTED
            ):

                print("\nSTT utterance started")

            elif response.event == (
                stt_pb2.PARTIAL_TRANSCRIPT
            ):

                partial_count += 1

                if first_partial_time is None:

                    first_partial_time = now

                if (
                    first_committed_time is None
                    and response.committed_text
                ):

                    first_committed_time = now

                wall_time = now - recording_start

                print("\n" + "-" * 60)

                print(
                    f"Partial #{partial_count} "
                    f"| Wall time: {wall_time:.2f}s"
                )

                print(
                    f"Committed:   "
                    f"{response.committed_text}"
                )

                print(
                    f"Uncommitted: "
                    f"{response.uncommitted_text}"
                )

                print(
                    f"Full:        "
                    f"{response.full_text}"
                )

                print(
                    f"Inference latency: "
                    f"{response.inference_latency_ms:.2f} ms"
                )

                print(
                    f"Snapshot duration: "
                    f"{response.audio_duration:.2f}s"
                )

                print("-" * 60)

            elif response.event == (
                stt_pb2.FINAL_TRANSCRIPT
            ):

                final_received_time = now

                final_transcript = response.full_text

                print("\nFinal transcript received")

            elif response.event == (
                stt_pb2.TRANSCRIPTION_ERROR
            ):

                raise RuntimeError(
                    response.error_message
                )

            elif response.event == (
                stt_pb2.UTTERANCE_CANCELLED
            ):

                raise RuntimeError(
                    "Utterance unexpectedly cancelled"
                )

    async with grpc.aio.insecure_channel(
        f"{HOST}:{PORT}"
    ) as channel:

        await asyncio.wait_for(
            channel.channel_ready(),
            timeout=5,
        )

        print(
            f"Connected to STT service "
            f"at {HOST}:{PORT}"
        )

        stub = stt_pb2_grpc.SpeechToTextStub(
            channel
        )

        await wait_for_enter(
            "\nPress Enter to start speaking..."
        )

        print("\nLive gRPC streaming started.")

        recording_start = time.perf_counter()

        call = stub.StreamTranscription(
            request_generator(),
            timeout=RPC_TIMEOUT_SECONDS,
        )

        receiver_task = asyncio.create_task(
            receive_responses(call)
        )

        accepting_audio = True

        try:

            with sd.RawInputStream(
                samplerate=INPUT_SAMPLE_RATE,
                channels=1,
                dtype="int16",
                blocksize=FRAME_SAMPLES,
                callback=audio_callback,
            ):

                stop_task = asyncio.create_task(
                    wait_for_enter(
                        "Press Enter again to stop recording."
                    )
                )

                try:

                    done, _ = await asyncio.wait(
                        {stop_task, receiver_task},
                        return_when=asyncio.FIRST_COMPLETED,
                    )

                    if receiver_task in done:

                        await receiver_task

                        raise RuntimeError(
                            "STT stream closed during recording"
                        )

                    await stop_task

                finally:

                    if not stop_task.done():

                        stop_task.cancel()

                    await asyncio.gather(
                        stop_task,
                        return_exceptions=True,
                    )

            await asyncio.sleep(0)

            accepting_audio = False

            recording_end = time.perf_counter()

            recording_finished.set()

            print("\nMicrophone recording stopped.")

            await receiver_task

        finally:

            accepting_audio = False

            recording_finished.set()

            if not receiver_task.done():

                call.cancel()

                await asyncio.gather(
                    receiver_task,
                    return_exceptions=True,
                )

    if final_transcript is None:

        raise RuntimeError(
            "No final transcript received"
        )

    audio_duration = (
        total_audio_bytes
        / (INPUT_SAMPLE_RATE * BYTES_PER_SAMPLE)
    )

    print("\n" + "=" * 60)

    print("GRPC STREAMING RESULTS")

    print("=" * 60)

    print(
        f"\nFinal transcript:\n"
        f"{final_transcript}\n"
    )

    print(
        f"Audio duration:          "
        f"{audio_duration:.2f}s"
    )

    print(
        f"Recording duration:      "
        f"{recording_end - recording_start:.2f}s"
    )

    print(
        f"Partial responses:       "
        f"{partial_count}"
    )

    if first_partial_time is not None:

        print(
            f"Time to first partial:   "
            f"{first_partial_time - recording_start:.2f}s"
        )

    if first_committed_time is not None:

        print(
            f"Time to first committed: "
            f"{first_committed_time - recording_start:.2f}s"
        )

    if final_received_time is not None:

        stop_to_final_ms = (
            final_received_time - recording_end
        ) * 1000

        print(
            f"Stop-to-final latency:   "
            f"{stop_to_final_ms:.2f} ms"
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


if __name__ == "__main__":

    try:

        asyncio.run(
            test_grpc_streaming()
        )

    except KeyboardInterrupt:

        print("\nTest stopped.")

    except grpc.aio.AioRpcError as error:

        print(
            f"\ngRPC error: {error.code()}"
        )

        print(
            f"Details: {error.details()}"
        )

        raise SystemExit(1)