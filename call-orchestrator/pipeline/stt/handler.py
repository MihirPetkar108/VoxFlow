# Coordinates VAD events and transcription

import asyncio
import logging

import stt_pb2

from clients.stt.stream import STTStream
from clients.stt.types import TranscriptionContext

from pipeline.vad.types import VADEvent


logger = logging.getLogger(__name__)


class STTHandler:

    def __init__(
        self,
        stream: STTStream,
        transcription_context: TranscriptionContext | None = None,
    ):

        self.stream = stream

        self.transcription_context = (
            transcription_context
        )

        self._receiver_task: asyncio.Task | None = None

        self._closed = False

    async def start(self) -> None:

        if self._closed:
            raise RuntimeError("STT handler is closed")

        if self._receiver_task is not None:
            raise RuntimeError("STT handler already started")

        await self.stream.open()

        self._receiver_task = asyncio.create_task(
            self._receive_responses()
        )

    async def handle_event(
        self,
        event: VADEvent,
    ) -> None:

        if self._closed:
            raise RuntimeError("STT handler is closed")

        if self._receiver_task is None:
            raise RuntimeError("STT handler not started")

        if self._receiver_task.done():

            await self._receiver_task

            raise RuntimeError(
                "STT response stream closed unexpectedly"
            )

        if event.type == "speech_start":

            await self.stream.start_utterance(
                audio=event.audio or b"",
                context=self.transcription_context,
            )

        elif event.type == "speech_audio":

            if event.audio:

                await self.stream.send_audio(
                    event.audio
                )

        elif event.type == "speech_end":

            await self.stream.end_utterance(
                speech_boundary=event.speech_boundary
            )

        elif event.type == "speech_discarded":

            await self.stream.cancel_utterance()

    async def _receive_responses(self) -> None:

        async for response in self.stream.responses():

            if response.event == stt_pb2.UTTERANCE_STARTED:

                logger.debug(
                    "STT utterance acknowledged: %s",
                    response.utterance_id,
                )

            elif response.event == stt_pb2.PARTIAL_TRANSCRIPT:

                logger.info(
                    "Partial transcript:\n"
                    "    call_sid: %s\n"
                    "    utterance_id: %s\n"
                    "    committed: %s\n"
                    "    uncommitted: %s\n"
                    "    inference_latency_ms: %.2f",
                    response.call_sid,
                    response.utterance_id,
                    response.committed_text,
                    response.uncommitted_text,
                    response.inference_latency_ms,
                )

            elif response.event == stt_pb2.FINAL_TRANSCRIPT:

                logger.info(
                    "Final transcript:\n"
                    "    call_sid: %s\n"
                    "    utterance_id: %s\n"
                    "    transcript: %s",
                    response.call_sid,
                    response.utterance_id,
                    response.full_text,
                )

                # LLM integration will go here.

            elif response.event == stt_pb2.UTTERANCE_CANCELLED:

                logger.info(
                    "STT cancellation acknowledged:\n"
                    "    call_sid: %s\n"
                    "    utterance_id: %s",
                    response.call_sid,
                    response.utterance_id,
                )

            elif response.event == stt_pb2.TRANSCRIPTION_ERROR:

                raise RuntimeError(
                    response.error_message
                )

    async def close(
        self,
        graceful: bool = False,
    ) -> None:

        if self._closed:
            return

        self._closed = True

        try:

            if graceful and self.stream.is_open:

                if self.stream.has_active_utterance:

                    await self.stream.cancel_utterance()

                await self.stream.close()

                if self._receiver_task is not None:

                    await asyncio.wait_for(
                        self._receiver_task,
                        timeout=10.0,
                    )

            else:

                self.stream.abort()

        finally:

            self.stream.abort()

            if self._receiver_task is not None:

                if not self._receiver_task.done():

                    self._receiver_task.cancel()

                await asyncio.gather(
                    self._receiver_task,
                    return_exceptions=True,
                )

            logger.info(
                "STT handler closed:\n"
                "    call_sid: %s",
                self.stream.call_sid,
            )