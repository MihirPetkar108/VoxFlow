# Transports audio, context and events over gRPC

import asyncio
import logging

from uuid import uuid4
from collections.abc import AsyncIterator

import grpc

import stt_pb2
import stt_pb2_grpc

from pipeline.vad.types import SpeechBoundary

from .config import STT_CLOSE_TIMEOUT
from .types import TranscriptionContext


logger = logging.getLogger(__name__)


class STTStream:

    def __init__(
        self,
        call_sid: str,
        stub: stt_pb2_grpc.SpeechToTextStub,
    ):

        self.call_sid = call_sid

        self._stub = stub

        self._call: grpc.aio.StreamStreamCall[
            stt_pb2.STTRequest,
            stt_pb2.STTResponse,
        ] | None = None

        self._utterance_id: str | None = None

        self._sequence_number = 0

        self._write_lock = asyncio.Lock()

        self._closed = False

    @property
    def utterance_id(self) -> str | None:

        return self._utterance_id

    @property
    def has_active_utterance(self) -> bool:

        return self._utterance_id is not None

    @property
    def is_open(self) -> bool:

        return (
            self._call is not None
            and not self._closed
            and not self._call.done()
        )

    async def open(self) -> None:

        if self._closed:

            raise RuntimeError(
                "STT stream is closed"
            )

        if self._call is not None:

            raise RuntimeError(
                "STT stream already opened"
            )

        self._call = (
            self._stub.StreamTranscription()
        )

        logger.info(
            "STT stream opened:\n"
            "    call_sid: %s",
            self.call_sid,
        )

    async def _send(
        self,
        event: int,
        audio: bytes = b"",
        context: TranscriptionContext | None = None,
        speech_boundary: SpeechBoundary | None = None,
    ) -> None:

        call = self._call

        if (
            call is None
            or self._closed
            or call.done()
        ):

            raise RuntimeError(
                "STT stream is not open"
            )

        if self._utterance_id is None:

            raise RuntimeError(
                "No active utterance"
            )

        if (
            context is not None
            and event != stt_pb2.START_UTTERANCE
        ):

            raise ValueError(
                "Transcription context is only allowed "
                "in START_UTTERANCE"
            )

        if (
            speech_boundary is not None
            and event != stt_pb2.END_UTTERANCE
        ):

            raise ValueError(
                "Speech boundary is only allowed "
                "in END_UTTERANCE"
            )

        next_sequence_number = (
            self._sequence_number + 1
        )

        request = stt_pb2.STTRequest(
            call_sid=self.call_sid,
            utterance_id=self._utterance_id,
            event=event,
            audio=audio,
            sequence_number=next_sequence_number,
        )

        if context is not None:

            request.context.CopyFrom(
                stt_pb2.TranscriptionContext(
                    business_name=(
                        context.business_name
                    ),
                    domain_description=(
                        context.domain_description
                    ),
                    vocabulary=(
                        context.vocabulary
                    ),
                )
            )

        if speech_boundary is not None:

            request.speech_boundary.CopyFrom(
                stt_pb2.SpeechBoundary(
                    last_speech_end_sample=(
                        speech_boundary.last_speech_end_sample
                    ),
                    total_audio_samples=(
                        speech_boundary.total_audio_samples
                    ),
                )
            )

        await call.write(request)

        self._sequence_number = (
            next_sequence_number
        )

    async def start_utterance(
        self,
        audio: bytes = b"",
        context: TranscriptionContext | None = None,
    ) -> str:

        async with self._write_lock:

            if self.has_active_utterance:

                raise RuntimeError(
                    "An utterance is already active"
                )

            if len(audio) % 2 != 0:

                raise ValueError(
                    "Invalid PCM16 audio length"
                )

            self._utterance_id = uuid4().hex

            self._sequence_number = 0

            try:

                await self._send(
                    event=stt_pb2.START_UTTERANCE,
                    audio=audio,
                    context=context,
                )

            except BaseException:

                self._utterance_id = None
                self._sequence_number = 0

                raise

            logger.info(
                "STT utterance started:\n"
                "    call_sid: %s\n"
                "    utterance_id: %s",
                self.call_sid,
                self._utterance_id,
            )

            logger.debug(
                "STT transcription context sent:\n"
                "    call_sid: %s\n"
                "    utterance_id: %s\n"
                "    context_provided: %s\n"
                "    vocabulary_count: %s",
                self.call_sid,
                self._utterance_id,
                context is not None,
                len(context.vocabulary)
                if context is not None
                else 0,
            )

            return self._utterance_id

    async def send_audio(
        self,
        audio: bytes,
    ) -> None:

        if not audio:

            return

        if len(audio) % 2 != 0:

            raise ValueError(
                "Invalid PCM16 audio length"
            )

        async with self._write_lock:

            await self._send(
                event=stt_pb2.AUDIO,
                audio=audio,
            )

    async def end_utterance(
        self,
        speech_boundary: SpeechBoundary | None = None,
    ) -> str:

        async with self._write_lock:

            utterance_id = self._utterance_id

            if utterance_id is None:

                raise RuntimeError(
                    "No active utterance"
                )

            await self._send(
                event=stt_pb2.END_UTTERANCE,
                speech_boundary=speech_boundary,
            )

            self._utterance_id = None
            self._sequence_number = 0

            logger.info(
                "STT utterance ended:\n"
                "    call_sid: %s\n"
                "    utterance_id: %s",
                self.call_sid,
                utterance_id,
            )

            return utterance_id
    
    async def cancel_utterance(self) -> str:

        async with self._write_lock:

            utterance_id = self._utterance_id

            if utterance_id is None:

                raise RuntimeError(
                    "No active utterance"
                )

            await self._send(
                event=stt_pb2.CANCEL_UTTERANCE,
            )

            self._utterance_id = None
            self._sequence_number = 0

            logger.info(
                "STT utterance cancelled:\n"
                "    call_sid: %s\n"
                "    utterance_id: %s",
                self.call_sid,
                utterance_id,
            )

            return utterance_id

    async def responses(
        self,
    ) -> AsyncIterator[stt_pb2.STTResponse]:

        call = self._call

        if call is None:

            raise RuntimeError(
                "STT stream has not been opened"
            )

        async for response in call:

            if response.call_sid != self.call_sid:

                raise RuntimeError(
                    "STT response call identifier mismatch"
                )

            yield response

    async def close(self) -> None:

        async with self._write_lock:

            if self._closed:

                return

            self._closed = True

            self._utterance_id = None
            self._sequence_number = 0

            call = self._call

            if call is None:

                return

            if not call.done():

                try:

                    await asyncio.wait_for(
                        call.done_writing(),
                        timeout=STT_CLOSE_TIMEOUT,
                    )

                except BaseException:

                    call.cancel()

                    raise

            logger.info(
                "STT request stream closed:\n"
                "    call_sid: %s",
                self.call_sid,
            )

    def abort(self) -> None:

        self._closed = True

        self._utterance_id = None
        self._sequence_number = 0

        call = self._call

        if call is not None:

            call.cancel()