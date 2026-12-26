import asyncio
import sys
import time

from pathlib import Path
from dataclasses import dataclass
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


CALL_COUNT = 3

RECORDING_DURATION = 8

FRAME_DURATION_MS = 20

FRAME_SAMPLES = int(
    INPUT_SAMPLE_RATE * FRAME_DURATION_MS / 1000
)

FRAME_BYTES = FRAME_SAMPLES * 2

RPC_TIMEOUT_SECONDS = 120


@dataclass
class CallResult:

    call_sid: str

    transcript: str

    audio_duration: float

    partial_count: int

    first_partial_latency: float | None

    first_committed_latency: float | None

    stop_to_final_latency: float

    total_latency: float


def record_audio() -> bytes:

    recording = sd.rec(
        int(
            RECORDING_DURATION
            * INPUT_SAMPLE_RATE
        ),
        samplerate=INPUT_SAMPLE_RATE,
        channels=1,
        dtype="int16",
    )

    sd.wait()

    return recording.tobytes()


async def simulate_call(
    stub: stt_pb2_grpc.SpeechToTextStub,
    call_index: int,
    audio: bytes,
    start_event: asyncio.Event,
) -> CallResult:

    call_sid = (
        f"call-{call_index}-"
        f"{uuid4().hex[:8]}"
    )

    utterance_id = uuid4().hex

    partial_count = 0

    first_partial_time = None

    first_committed_time = None

    final_received_time = None

    audio_finished_time = None

    final_transcript = None

    await start_event.wait()

    start_time = time.perf_counter()

    async def request_generator():

        nonlocal audio_finished_time

        sequence_number = 1

        yield stt_pb2.STTRequest(
            call_sid=call_sid,
            utterance_id=utterance_id,
            event=stt_pb2.START_UTTERANCE,
            sequence_number=sequence_number,
        )

        replay_start = time.perf_counter()

        for offset in range(
            0,
            len(audio),
            FRAME_BYTES,
        ):

            sequence_number += 1

            frame = audio[
                offset:offset + FRAME_BYTES
            ]

            yield stt_pb2.STTRequest(
                call_sid=call_sid,
                utterance_id=utterance_id,
                event=stt_pb2.AUDIO,
                audio=frame,
                sequence_number=sequence_number,
            )

            sent_duration = (
                (offset + len(frame))
                / (INPUT_SAMPLE_RATE * 2)
            )

            target_time = (
                replay_start + sent_duration
            )

            delay = (
                target_time
                - time.perf_counter()
            )

            if delay > 0:

                await asyncio.sleep(delay)

        audio_finished_time = (
            time.perf_counter()
        )

        sequence_number += 1

        yield stt_pb2.STTRequest(
            call_sid=call_sid,
            utterance_id=utterance_id,
            event=stt_pb2.END_UTTERANCE,
            sequence_number=sequence_number,
        )

    call = stub.StreamTranscription(
        request_generator(),
        timeout=RPC_TIMEOUT_SECONDS,
    )

    print(f"[Call {call_index}] Started")

    try:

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

                print(
                    f"[Call {call_index}] "
                    "Utterance initialized"
                )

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

                print(
                    f"[Call {call_index}] "
                    f"Partial #{partial_count} "
                    f"({now - start_time:.2f}s): "
                    f"{response.full_text}"
                )

            elif response.event == (
                stt_pb2.FINAL_TRANSCRIPT
            ):

                final_received_time = now

                final_transcript = (
                    response.full_text
                )

                assert not response.uncommitted_text

                print(
                    f"[Call {call_index}] "
                    f"Final: {final_transcript}"
                )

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
                    "Unexpected utterance cancellation"
                )

    finally:

        if not call.done():

            call.cancel()

    if (
        final_transcript is None
        or final_received_time is None
        or audio_finished_time is None
    ):

        raise RuntimeError(
            f"Call {call_index} did not finalize"
        )

    assert final_transcript.strip()

    return CallResult(
        call_sid=call_sid,
        transcript=final_transcript,
        audio_duration=(
            len(audio)
            / (INPUT_SAMPLE_RATE * 2)
        ),
        partial_count=partial_count,
        first_partial_latency=(
            first_partial_time - start_time
            if first_partial_time is not None
            else None
        ),
        first_committed_latency=(
            first_committed_time - start_time
            if first_committed_time is not None
            else None
        ),
        stop_to_final_latency=(
            final_received_time
            - audio_finished_time
        ),
        total_latency=(
            final_received_time - start_time
        ),
    )


async def test_concurrent_calls():

    recordings: list[bytes] = []

    for index in range(1, CALL_COUNT + 1):

        print("\n" + "=" * 60)

        print(f"RECORD AUDIO FOR CALL {index}")

        print("=" * 60)

        input("Press Enter to record...")

        print(
            f"Recording for "
            f"{RECORDING_DURATION} seconds..."
        )

        audio = await asyncio.to_thread(
            record_audio
        )

        recordings.append(audio)

        print("Recording completed")

    async with grpc.aio.insecure_channel(
        f"{HOST}:{PORT}"
    ) as channel:

        await asyncio.wait_for(
            channel.channel_ready(),
            timeout=5,
        )

        stub = stt_pb2_grpc.SpeechToTextStub(
            channel
        )

        start_event = asyncio.Event()

        tasks = [
            asyncio.create_task(
                simulate_call(
                    stub=stub,
                    call_index=index,
                    audio=audio,
                    start_event=start_event,
                )
            )
            for index, audio in enumerate(
                recordings,
                start=1,
            )
        ]

        print("\n" + "=" * 60)

        print(
            f"STARTING {CALL_COUNT} CONCURRENT CALLS"
        )

        print("=" * 60 + "\n")

        benchmark_start = time.perf_counter()

        start_event.set()

        try:

            results = await asyncio.gather(
                *tasks
            )

        finally:

            for task in tasks:

                if not task.done():

                    task.cancel()

            await asyncio.gather(
                *tasks,
                return_exceptions=True,
            )

        benchmark_duration = (
            time.perf_counter()
            - benchmark_start
        )

    print("\n" + "=" * 60)

    print("CONCURRENT CALL RESULTS")

    print("=" * 60)

    for index, result in enumerate(
        results,
        start=1,
    ):

        print(f"\nCall {index}")

        print(f"Call SID: {result.call_sid}")

        print(
            f"Transcript: {result.transcript}"
        )

        print(
            f"Audio duration: "
            f"{result.audio_duration:.2f}s"
        )

        print(
            f"Partial responses: "
            f"{result.partial_count}"
        )

        if result.first_partial_latency is not None:

            print(
                f"Time to first partial: "
                f"{result.first_partial_latency:.2f}s"
            )

        if result.first_committed_latency is not None:

            print(
                f"Time to first committed: "
                f"{result.first_committed_latency:.2f}s"
            )

        print(
            f"Stop-to-final latency: "
            f"{result.stop_to_final_latency:.2f}s"
        )

        print(
            f"Total latency: "
            f"{result.total_latency:.2f}s"
        )

    total_audio_duration = sum(
        result.audio_duration
        for result in results
    )

    effective_rtf = (
        benchmark_duration
        / total_audio_duration
    )

    print("\n" + "-" * 60)

    print(
        f"Concurrent calls:       {CALL_COUNT}"
    )

    print(
        f"Successful calls:       {len(results)}"
    )

    print(
        f"Total audio duration:   "
        f"{total_audio_duration:.2f}s"
    )

    print(
        f"Benchmark duration:     "
        f"{benchmark_duration:.2f}s"
    )

    print(
        f"Aggregate effective RTF: "
        f"{effective_rtf:.3f}"
    )

    print("\nALL CONCURRENT CALL TESTS PASSED")

    print("=" * 60)


if __name__ == "__main__":

    try:

        asyncio.run(
            test_concurrent_calls()
        )

    except KeyboardInterrupt:

        print("\nTest stopped.")