import asyncio
import sys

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


RECORDING_DURATION = 5

FRAME_DURATION_MS = 20

FRAME_SAMPLES = int(
    INPUT_SAMPLE_RATE * FRAME_DURATION_MS / 1000
)

FRAME_BYTES = FRAME_SAMPLES * 2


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


async def test_multiple_utterances():

    call_sid = f"test-call-{uuid4().hex[:8]}"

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

        call = stub.StreamTranscription(
            timeout=180
        )

        print(f"Connected to STT service")
        print(f"Call SID: {call_sid}")

        pending_utterances: dict[
            str, asyncio.Future
        ] = {}

        async def receive_responses():

            async for response in call:

                if response.call_sid != call_sid:
                    raise RuntimeError(
                        "Call identifier mismatch"
                    )

                future = pending_utterances.get(
                    response.utterance_id
                )

                if future is None:
                    raise RuntimeError(
                        "Unexpected utterance identifier"
                    )

                if response.event == (
                    stt_pb2.UTTERANCE_STARTED
                ):

                    print(
                        "\nUtterance started: "
                        f"{response.utterance_id}"
                    )

                elif response.event == (
                    stt_pb2.PARTIAL_TRANSCRIPT
                ):

                    print(
                        f"Partial: {response.full_text}"
                    )

                elif response.event == (
                    stt_pb2.FINAL_TRANSCRIPT
                ):

                    print(
                        f"Final: {response.full_text}"
                    )

                    if not future.done():
                        future.set_result(response)

                elif response.event == (
                    stt_pb2.UTTERANCE_CANCELLED
                ):

                    print("Utterance cancelled")

                    if not future.done():
                        future.set_result(response)

                elif response.event == (
                    stt_pb2.TRANSCRIPTION_ERROR
                ):

                    if not future.done():
                        future.set_exception(
                            RuntimeError(
                                response.error_message
                            )
                        )

        receiver_task = asyncio.create_task(
            receive_responses()
        )

        async def send_utterance(
            audio: bytes,
            cancel: bool = False,
        ):

            utterance_id = uuid4().hex

            future = (
                asyncio.get_running_loop()
                .create_future()
            )

            pending_utterances[
                utterance_id
            ] = future

            sequence_number = 1

            await call.write(
                stt_pb2.STTRequest(
                    call_sid=call_sid,
                    utterance_id=utterance_id,
                    event=stt_pb2.START_UTTERANCE,
                    sequence_number=sequence_number,
                )
            )

            for offset in range(
                0,
                len(audio),
                FRAME_BYTES,
            ):

                sequence_number += 1

                frame = audio[
                    offset:offset + FRAME_BYTES
                ]

                await call.write(
                    stt_pb2.STTRequest(
                        call_sid=call_sid,
                        utterance_id=utterance_id,
                        event=stt_pb2.AUDIO,
                        audio=frame,
                        sequence_number=sequence_number,
                    )
                )

                # Simulate real-time audio delivery.
                await asyncio.sleep(
                    FRAME_DURATION_MS / 1000
                )

            sequence_number += 1

            event = (
                stt_pb2.CANCEL_UTTERANCE
                if cancel
                else stt_pb2.END_UTTERANCE
            )

            await call.write(
                stt_pb2.STTRequest(
                    call_sid=call_sid,
                    utterance_id=utterance_id,
                    event=event,
                    sequence_number=sequence_number,
                )
            )

            try:

                done, _ = await asyncio.wait(
                    {future, receiver_task},
                    timeout=30,
                    return_when=asyncio.FIRST_COMPLETED,
                )

                if receiver_task in done:
                    await receiver_task
                    raise RuntimeError(
                        "STT stream closed unexpectedly"
                    )

                if future not in done:
                    raise TimeoutError(
                        "Utterance response timed out"
                    )

                return future.result()

            finally:

                pending_utterances.pop(
                    utterance_id,
                    None,
                )

                if not future.done():
                    future.cancel()

        try:

            for index in range(1, 4):

                print("\n" + "=" * 60)

                print(f"UTTERANCE {index}")

                print("=" * 60)

                input(
                    "Press Enter to record..."
                )

                print("Recording for 5 seconds...")

                audio = await asyncio.to_thread(
                    record_audio
                )

                print("Streaming audio...")

                should_cancel = index == 2

                response = await send_utterance(
                    audio,
                    cancel=should_cancel,
                )

                if should_cancel:

                    assert response.event == (
                        stt_pb2.UTTERANCE_CANCELLED
                    )

                    print(
                        "PASS: Utterance cancellation"
                    )

                else:

                    assert response.event == (
                        stt_pb2.FINAL_TRANSCRIPT
                    )

                    assert response.full_text.strip()

                    assert not response.uncommitted_text

                    print(
                        "PASS: Utterance finalization"
                    )

            await call.done_writing()

            await receiver_task

            print("\n" + "=" * 60)

            print("ALL MULTIPLE UTTERANCE TESTS PASSED")

            print("=" * 60)

        finally:

            if not call.done():
                call.cancel()

            if not receiver_task.done():
                receiver_task.cancel()

            await asyncio.gather(
                receiver_task,
                return_exceptions=True,
            )


if __name__ == "__main__":

    try:

        asyncio.run(
            test_multiple_utterances()
        )

    except KeyboardInterrupt:

        print("\nTest stopped.")