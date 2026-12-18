import grpc
import media_pb2
import media_pb2_grpc

from sessions.session import CallSession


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
                    audio = session.process_audio(frame.audio)

                    yield media_pb2.MediaFrame(
                        call_sid=session.call_sid,
                        stream_sid=session.stream_sid,
                        event=media_pb2.AUDIO,
                        audio=audio,
                        sequence_number=frame.sequence_number,
                        timestamp_ms=frame.timestamp_ms
                    )

                elif frame.event == media_pb2.STOP:
                    break

        finally:
            if session is not None:
                session.close()