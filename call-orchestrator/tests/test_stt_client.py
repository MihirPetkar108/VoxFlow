import asyncio
import logging
import sys

from pathlib import Path

import sounddevice as sd


logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
)


sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "generated"
    ),
)


import stt_pb2

from clients.stt.client import STTClient


SAMPLE_RATE = 8000

RECORDING_DURATION = 5

FRAME_DURATION_MS = 32

FRAME_BYTES = int(
    SAMPLE_RATE * FRAME_DURATION_MS / 1000
) * 2


def record_audio() -> bytes:

    recording = sd.rec(
        int(
            RECORDING_DURATION * SAMPLE_RATE
        ),
        samplerate=SAMPLE_RATE,
        channels=1,
        dtype="int16",
    )

    sd.wait()

    return recording.tobytes()


async def main():

    client = STTClient()

    stream = None
    receiver_task = None

    try:
        await client.connect()

        stream = client.create_stream(
            call_sid="test-call-orchestrator"
        )

        await stream.open()

        final_response = (
            asyncio.get_running_loop()
            .create_future()
        )

        async def receive_responses():

            async for response in stream.responses():

                if response.event == (
                    stt_pb2.UTTERANCE_STARTED
                ):
                    print("\nUtterance acknowledged")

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
                        f"\nFinal: {response.full_text}"
                    )

                    if not final_response.done():
                        final_response.set_result(
                            response
                        )

                elif response.event == (
                    stt_pb2.TRANSCRIPTION_ERROR
                ):
                    raise RuntimeError(
                        response.error_message
                    )

        input("\nPress Enter to record...")

        print("Recording for 5 seconds...")

        audio = await asyncio.to_thread(
            record_audio
        )

        receiver_task = asyncio.create_task(
            receive_responses()
        )

        print("\nStreaming audio to STT...")

        utterance_id = await stream.start_utterance(
            audio=audio[:FRAME_BYTES]
        )

        for offset in range(
            FRAME_BYTES,
            len(audio),
            FRAME_BYTES,
        ):
            frame = audio[
                offset:offset + FRAME_BYTES
            ]

            await asyncio.sleep(
                FRAME_DURATION_MS / 1000
            )

            await stream.send_audio(frame)

        await stream.end_utterance()

        done, _ = await asyncio.wait(
            {final_response, receiver_task},
            timeout=30,
            return_when=asyncio.FIRST_COMPLETED,
        )

        if receiver_task in done:
            await receiver_task

        if final_response not in done:
            raise RuntimeError(
                "Final transcript not received"
            )

        response = final_response.result()

        assert response.call_sid == stream.call_sid

        assert response.utterance_id == utterance_id

        assert response.full_text.strip()

        assert not response.uncommitted_text

        await stream.close()

        await asyncio.wait_for(
            receiver_task,
            timeout=10,
        )

        print("\n" + "=" * 60)

        print("PASS: STT client connection")
        print("PASS: Bidirectional RPC stream")
        print("PASS: Utterance initialization")
        print("PASS: Audio forwarding")
        print("PASS: Final transcript reception")
        print("PASS: Stream cleanup")

        print("\nALL STT CLIENT TESTS PASSED")

        print("=" * 60)

    finally:

        if stream is not None:
            stream.abort()

        if receiver_task is not None:

            if not receiver_task.done():
                receiver_task.cancel()

            await asyncio.gather(
                receiver_task,
                return_exceptions=True,
            )

        await client.close()


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nTest stopped.")