import asyncio
import grpc

import media_pb2
import media_pb2_grpc

from sessions.session import CallSession
from pipeline.vad.config import SAMPLE_RATE

class CallOrchestratorService(
    media_pb2_grpc.CallOrchestratorServicer
):
    async def StreamAudio(self, request_iterator, context):
        session: CallSession | None = None

        try:
            async for frame in request_iterator:
                if frame.event == media_pb2.START:
                    if session is not None:
                        await context.abort(
                            grpc.StatusCode.FAILED_PRECONDITION,
                            "Session already started"
                        )

                    session = CallSession(
                        call_sid=frame.call_sid,
                        stream_sid=frame.stream_sid,
                    )

                    print("Session started:", {
                        "call_sid": session.call_sid,
                        "stream_sid": session.stream_sid,
                    })

                    continue

                if session is None:
                    await context.abort(
                        grpc.StatusCode.FAILED_PRECONDITION,
                        "Session not started"
                    )

                if (
                    frame.call_sid != session.call_sid
                    or frame.stream_sid != session.stream_sid
                ):
                    await context.abort(
                        grpc.StatusCode.INVALID_ARGUMENT,
                        "Session identifier mismatch"
                    )

                if frame.event == media_pb2.AUDIO:
                    events = await asyncio.to_thread(
                        session.process_audio,
                        frame.audio,
                    )

                    for event in events:
                        if event.type == "speech_start":
                            print("Speech started:", {
                                "call_sid": session.call_sid,
                            })

                        elif event.type == "speech_end":
                            if event.audio is None:
                                continue

                            duration = (
                                len(event.audio)
                                / (SAMPLE_RATE * 2)
                            )

                            print("Speech ended:", {
                                "call_sid": session.call_sid,
                                "audio_bytes": len(event.audio),
                                "duration": round(duration, 2),
                            })

                            # STT integration will go here.

                        elif event.type == "speech_discarded":
                            print("Speech discarded:", {
                                "call_sid": session.call_sid,
                            })

                elif frame.event == media_pb2.STOP:
                    break

        finally:
            if session is not None:
                session.close()