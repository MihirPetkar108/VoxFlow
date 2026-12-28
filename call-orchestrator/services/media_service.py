import asyncio
import logging

import grpc

import media_pb2
import media_pb2_grpc

from clients.stt.client import STTClient

from pipeline.stt.handler import STTHandler

from sessions.session import CallSession
from sessions.resolver import (
    CallConfigResolver,
    DefaultCallConfigResolver,
    CallConfigNotFoundError,
)


logger = logging.getLogger(__name__)


class CallOrchestratorService(
    media_pb2_grpc.CallOrchestratorServicer
):

    def __init__(
        self,
        stt_client: STTClient,
        config_resolver: CallConfigResolver | None = None,
    ):

        self.stt_client = stt_client

        self.config_resolver = (
            config_resolver
            if config_resolver is not None
            else DefaultCallConfigResolver()
        )

    async def StreamAudio(
        self,
        request_iterator,
        context,
    ):

        session: CallSession | None = None

        graceful_shutdown = False

        try:

            async for frame in request_iterator:

                if frame.event == media_pb2.START:

                    if session is not None:

                        await context.abort(
                            grpc.StatusCode.FAILED_PRECONDITION,
                            "Session already started",
                        )

                    if not frame.call_sid or not frame.stream_sid:

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Missing session identifiers",
                        )

                    try:

                        config = await self.config_resolver.resolve(
                            call_sid=frame.call_sid,
                        )

                    except CallConfigNotFoundError:

                        logger.warning(
                            "Call configuration not found:\n"
                            "    call_sid: %s",
                            frame.call_sid,
                        )

                        await context.abort(
                            grpc.StatusCode.NOT_FOUND,
                            "Call configuration not found",
                        )

                    stt_stream = self.stt_client.create_stream(
                        call_sid=frame.call_sid,
                    )

                    stt_handler = STTHandler(
                        stream=stt_stream,
                    )

                    session = CallSession(
                        call_sid=frame.call_sid,
                        stream_sid=frame.stream_sid,
                        stt=stt_handler,
                        config=config,
                    )

                    await session.start()

                    logger.info(
                        "Session started:\n"
                        "    call_sid: %s\n"
                        "    stream_sid: %s",
                        session.call_sid,
                        session.stream_sid,
                    )

                    continue

                if session is None:

                    await context.abort(
                        grpc.StatusCode.FAILED_PRECONDITION,
                        "Session not started",
                    )

                if (
                    frame.call_sid != session.call_sid
                    or frame.stream_sid != session.stream_sid
                ):

                    await context.abort(
                        grpc.StatusCode.INVALID_ARGUMENT,
                        "Session identifier mismatch",
                    )

                if frame.event == media_pb2.AUDIO:

                    if len(frame.audio) % 2 != 0:

                        await context.abort(
                            grpc.StatusCode.INVALID_ARGUMENT,
                            "Invalid PCM16 audio length",
                        )

                    events = await asyncio.to_thread(
                        session.process_audio,
                        frame.audio,
                    )

                    await session.handle_events(events)

                elif frame.event == media_pb2.STOP:

                    graceful_shutdown = True

                    break

                else:

                    await context.abort(
                        grpc.StatusCode.INVALID_ARGUMENT,
                        "Unsupported media event",
                    )

        finally:

            if session is not None:

                await session.close(
                    graceful=graceful_shutdown,
                )