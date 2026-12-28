# Starts an isolated STT server for integration testing.

import asyncio
import argparse
import json
import logging
import sys

from pathlib import Path
from unittest.mock import patch

import grpc


logging.basicConfig(
    level=logging.WARNING,
    format="%(message)s",
)


sys.path.insert(
    0,
    str(
        Path(__file__).resolve().parents[1]
        / "generated"
    ),
)


import stt_pb2_grpc

from config import INPUT_SAMPLE_RATE

from inference.model import WhisperModel
from inference.scheduler import InferenceScheduler

from services.stt_service import SpeechToTextService

from streaming.types import (
    Word,
    TranscriptionResult,
)


async def main(
    records_path: Path,
    ready_path: Path,
):

    def mock_transcribe(
        audio: bytes,
        buffer_offset: float = 0.0,
        initial_prompt: str | None = None,
    ) -> TranscriptionResult:

        duration = (
            len(audio)
            / (INPUT_SAMPLE_RATE * 2)
        )

        record = {
            "audio_marker": int.from_bytes(
                audio[:2],
                byteorder="little",
                signed=True,
            ),
            "audio_duration": duration,
            "audio_offset": buffer_offset,
            "initial_prompt": initial_prompt,
        }

        with records_path.open(
            "a",
            encoding="utf-8",
        ) as file:

            file.write(
                json.dumps(record) + "\n"
            )

        return TranscriptionResult(
            words=[
                Word(
                    text=" Test",
                    start=buffer_offset,
                    end=buffer_offset + duration,
                    probability=0.99,
                ),
            ],
            inference_time_ms=10.0,
            audio_duration=duration,
        )

    with (
        patch.object(
            WhisperModel,
            "warmup",
            return_value=None,
        ),
        patch.object(
            WhisperModel,
            "transcribe",
            side_effect=mock_transcribe,
        ),
    ):

        scheduler = InferenceScheduler(
            worker_count=1,
        )

        server = grpc.aio.server()

        try:

            await scheduler.start()

            stt_pb2_grpc.add_SpeechToTextServicer_to_server(
                SpeechToTextService(
                    scheduler=scheduler,
                ),
                server,
            )

            port = server.add_insecure_port(
                "127.0.0.1:0"
            )

            if port == 0:

                raise RuntimeError(
                    "Failed to bind STT test server"
                )

            await server.start()

            temporary_path = ready_path.with_suffix(
                ".tmp"
            )

            temporary_path.write_text(
                str(port),
                encoding="utf-8",
            )

            temporary_path.replace(ready_path)

            await server.wait_for_termination()

        finally:

            try:

                await server.stop(grace=0)

            finally:

                await scheduler.close()


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--records",
        type=Path,
        required=True,
    )

    parser.add_argument(
        "--ready",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    try:

        asyncio.run(
            main(
                records_path=args.records,
                ready_path=args.ready,
            )
        )

    except KeyboardInterrupt:

        pass