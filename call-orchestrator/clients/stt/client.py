import asyncio
import logging

import grpc

import stt_pb2_grpc

from .config import (
    STT_ADDRESS,
    STT_CONNECTION_TIMEOUT,
)
from .stream import STTStream


logger = logging.getLogger(__name__)


class STTClient:
    def __init__(
        self,
        address: str = STT_ADDRESS,
    ):
        self.address = address

        self._channel: grpc.aio.Channel | None = None

        self._stub: (
            stt_pb2_grpc.SpeechToTextStub | None
        ) = None

    @property
    def is_connected(self) -> bool:
        return (
            self._channel is not None
            and self._stub is not None
        )

    async def connect(self) -> None:
        if self.is_connected:
            return

        logger.info(
            "Connecting to STT service: %s",
            self.address,
        )

        channel = grpc.aio.insecure_channel(
            self.address
        )

        try:
            await asyncio.wait_for(
                channel.channel_ready(),
                timeout=STT_CONNECTION_TIMEOUT,
            )

        except BaseException:
            await channel.close()
            raise

        self._channel = channel

        self._stub = (
            stt_pb2_grpc.SpeechToTextStub(
                channel
            )
        )

        logger.info(
            "Connected to STT service: %s",
            self.address,
        )

    def create_stream(
        self,
        call_sid: str,
    ) -> STTStream:

        if self._stub is None:
            raise RuntimeError(
                "STT client is not connected"
            )

        return STTStream(
            call_sid=call_sid,
            stub=self._stub,
        )

    async def close(self) -> None:
        if self._channel is None:
            return

        channel = self._channel

        self._channel = None
        self._stub = None

        await channel.close()

        logger.info("STT client closed")