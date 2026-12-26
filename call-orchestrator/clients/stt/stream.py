import asyncio
import logging

from uuid import uuid4
from collections.abc import AsyncIterator

import stt_pb2
import stt_pb2_grpc

from .config import STT_CLOSE_TIMEOUT


logger = logging.getLogger(__name__)


class STTStream:
    def __init__(
        self,
        call_sid: str,
        stub: stt_pb2_grpc.SpeechToTextStub,
    ):
        self.call_sid = call_sid

        self._stub = stub

        self._call = None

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
    ) -> None:

        if not self.is_open:
            raise RuntimeError(
                "STT stream is not open"
            )

        if self._utterance_id is None:
            raise RuntimeError(
                "No active utterance"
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

        await self._call.write(request)

        self._sequence_number = (
            next_sequence_number
        )

    async def start_utterance(
        self,
        audio: bytes = b"",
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

    async def end_utterance(self) -> str:

        async with self._write_lock:

            utterance_id = self._utterance_id

            if utterance_id is None:
                raise RuntimeError(
                    "No active utterance"
                )

            await self._send(
                event=stt_pb2.END_UTTERANCE,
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

        if self._call is None:
            raise RuntimeError(
                "STT stream has not been opened"
            )

        async for response in self._call:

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

            if self._call is None:
                return

            if not self._call.done():

                try:
                    await asyncio.wait_for(
                        self._call.done_writing(),
                        timeout=STT_CLOSE_TIMEOUT,
                    )

                except BaseException:
                    self._call.cancel()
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

        if self._call is not None:
            self._call.cancel()