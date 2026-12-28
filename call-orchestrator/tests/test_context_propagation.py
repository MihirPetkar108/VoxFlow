import asyncio
import json
import logging
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import grpc


logging.basicConfig(
    level=logging.WARNING,
    format="%(message)s",
)


ORCHESTRATOR_DIR = (
    Path(__file__).resolve().parents[1]
)

PROJECT_ROOT = ORCHESTRATOR_DIR.parent

STT_DIR = PROJECT_ROOT / "stt"

STT_PYTHON = (
    STT_DIR / ".venv" / "bin" / "python"
)


sys.path.insert(
    0,
    str(ORCHESTRATOR_DIR / "generated"),
)


import media_pb2
import media_pb2_grpc
import stt_pb2

from clients.stt.client import STTClient
from clients.stt.types import TranscriptionContext

from pipeline.stt.handler import STTHandler

from pipeline.vad.detector import (
    VADDetector,
    VADEvent,
)

from services.media_service import (
    CallOrchestratorService,
)

from sessions.config import CallConfig

from sessions.resolver import (
    DefaultCallConfigResolver,
    InMemoryCallConfigResolver,
)


SAMPLE_RATE = 8000

AUDIO_DURATION = 0.5

RPC_TIMEOUT = 15.0

STARTUP_TIMEOUT = 30.0


class TestContextPropagation(
    unittest.IsolatedAsyncioTestCase
):

    async def asyncSetUp(self):

        self.responses = []

        self.closed_sessions = []

        self.temp_directory = (
            tempfile.TemporaryDirectory()
        )

        self.addCleanup(
            self.temp_directory.cleanup
        )

        self.temp_path = Path(
            self.temp_directory.name
        )

        self.records_path = (
            self.temp_path / "inference.jsonl"
        )

        self.ready_path = (
            self.temp_path / "ready"
        )

        self.log_path = (
            self.temp_path / "stt.log"
        )

        self.restaurant_config = CallConfig(
            business_id="restaurant_001",
            transcription_context=TranscriptionContext(
                business_name="The Italian Kitchen",
                domain_description=(
                    "Restaurant food ordering."
                ),
                vocabulary=(
                    "Margherita Pizza",
                    "Tiramisu",
                    "Bruschetta",
                ),
            ),
        )

        self.healthcare_config = CallConfig(
            business_id="healthcare_001",
            transcription_context=TranscriptionContext(
                business_name="Apollo Clinic",
                domain_description=(
                    "Medical appointment booking."
                ),
                vocabulary=(
                    "Dr. Mehta",
                    "Cardiology",
                    "Dermatology",
                ),
            ),
        )

        self.banking_config = CallConfig(
            business_id="banking_001",
            transcription_context=TranscriptionContext(
                business_name="Vox Bank",
                domain_description=(
                    "Banking customer support."
                ),
                vocabulary=(
                    "Beneficiary",
                    "NEFT",
                    "Account Balance",
                ),
            ),
        )

        self.resolver = InMemoryCallConfigResolver(
            configurations={
                "restaurant-call": (
                    self.restaurant_config
                ),
                "healthcare-call": (
                    self.healthcare_config
                ),
                "banking-call": (
                    self.banking_config
                ),
                "default-call": CallConfig(),
            },
        )

        self._install_patches()

        await self._start_stt_server()

        await self._start_orchestrator()

    def _install_patches(self):

        original_receive = STTHandler._receive_responses

        original_close = STTHandler.close

        responses = self.responses

        closed_sessions = self.closed_sessions

        async def capture_responses(handler):

            # Capture responses while preserving
            # the original response handler.
            original_responses = (
                handler.stream.responses
            )

            async def recorded_responses():

                async for response in original_responses():

                    responses.append(response)

                    yield response

            handler.stream.responses = (
                recorded_responses
            )

            try:

                await original_receive(handler)

            finally:

                handler.stream.responses = (
                    original_responses
                )

        async def capture_close(
            handler,
            graceful=False,
        ):

            await original_close(
                handler,
                graceful=graceful,
            )

            closed_sessions.append(
                (
                    handler.stream.call_sid,
                    graceful,
                    handler.stream.is_open,
                )
            )

        def mock_process_audio(
            detector,
            audio: bytes,
        ):

            marker = int.from_bytes(
                audio[:2],
                byteorder="little",
                signed=True,
            )

            # Negative markers simulate discarded
            # speech. Positive markers simulate a
            # complete utterance.
            terminal_event = (
                "speech_discarded"
                if marker < 0
                else "speech_end"
            )

            midpoint = (
                len(audio) // 4
            ) * 2

            return [
                VADEvent(
                    type="speech_start",
                    audio=audio[:midpoint],
                ),
                VADEvent(
                    type="speech_audio",
                    audio=audio[midpoint:],
                ),
                VADEvent(
                    type=terminal_event,
                ),
            ]

        patches = [
            patch.object(
                VADDetector,
                "process_audio",
                new=mock_process_audio,
            ),
            patch.object(
                STTHandler,
                "_receive_responses",
                new=capture_responses,
            ),
            patch.object(
                STTHandler,
                "close",
                new=capture_close,
            ),
        ]

        for patcher in patches:

            patcher.start()

            self.addCleanup(
                patcher.stop
            )

    async def _start_stt_server(self):

        if not STT_PYTHON.exists():

            raise RuntimeError(
                f"STT Python not found: {STT_PYTHON}"
            )

        with self.log_path.open("wb") as log_file:

            self.stt_process = (
                await asyncio.create_subprocess_exec(
                    str(STT_PYTHON),
                    "-m",
                    "test.context_test_server",
                    "--records",
                    str(self.records_path),
                    "--ready",
                    str(self.ready_path),
                    cwd=str(STT_DIR),
                    stdout=log_file,
                    stderr=log_file,
                )
            )

        self.addAsyncCleanup(
            self._stop_stt_server
        )

        deadline = (
            asyncio.get_running_loop().time()
            + STARTUP_TIMEOUT
        )

        while not self.ready_path.exists():

            if self.stt_process.returncode is not None:

                self.fail(
                    "STT test server exited:\n"
                    + self.log_path.read_text(
                        encoding="utf-8",
                        errors="replace",
                    )
                )

            if (
                asyncio.get_running_loop().time()
                >= deadline
            ):

                self.fail(
                    "STT test server startup timed out:\n"
                    + self.log_path.read_text(
                        encoding="utf-8",
                        errors="replace",
                    )
                )

            await asyncio.sleep(0.05)

        port = int(
            self.ready_path.read_text(
                encoding="utf-8"
            ).strip()
        )

        self.stt_client = STTClient(
            address=f"127.0.0.1:{port}",
        )

        self.addAsyncCleanup(
            self.stt_client.close
        )

        await self.stt_client.connect()

    async def _stop_stt_server(self):

        if self.stt_process.returncode is not None:

            return

        self.stt_process.terminate()

        try:

            await asyncio.wait_for(
                self.stt_process.wait(),
                timeout=5,
            )

        except asyncio.TimeoutError:

            self.stt_process.kill()

            await self.stt_process.wait()

    async def _start_orchestrator(self):

        self.orchestrator_service = (
            CallOrchestratorService(
                stt_client=self.stt_client,
                config_resolver=self.resolver,
            )
        )

        self.server = grpc.aio.server()

        self.addAsyncCleanup(
            self.server.stop,
            0,
        )

        media_pb2_grpc.add_CallOrchestratorServicer_to_server(
            self.orchestrator_service,
            self.server,
        )

        port = self.server.add_insecure_port(
            "127.0.0.1:0"
        )

        self.assertGreater(port, 0)

        await self.server.start()

        self.channel = grpc.aio.insecure_channel(
            f"127.0.0.1:{port}"
        )

        self.addAsyncCleanup(
            self.channel.close
        )

        await asyncio.wait_for(
            self.channel.channel_ready(),
            timeout=5,
        )

        self.stub = (
            media_pb2_grpc.CallOrchestratorStub(
                self.channel
            )
        )

    def _create_audio(
        self,
        marker: int,
    ) -> bytes:

        sample = marker.to_bytes(
            2,
            byteorder="little",
            signed=True,
        )

        return sample * int(
            SAMPLE_RATE * AUDIO_DURATION
        )

    async def _send_call(
        self,
        call_sid: str,
        markers: list[int],
    ):

        stream_sid = f"stream-{call_sid}"

        async def requests():

            yield media_pb2.MediaFrame(
                call_sid=call_sid,
                stream_sid=stream_sid,
                event=media_pb2.START,
                sequence_number=1,
            )

            sequence_number = 1

            for marker in markers:

                sequence_number += 1

                yield media_pb2.MediaFrame(
                    call_sid=call_sid,
                    stream_sid=stream_sid,
                    event=media_pb2.AUDIO,
                    audio=self._create_audio(
                        marker
                    ),
                    sequence_number=sequence_number,
                )

            yield media_pb2.MediaFrame(
                call_sid=call_sid,
                stream_sid=stream_sid,
                event=media_pb2.STOP,
                sequence_number=(
                    sequence_number + 1
                ),
            )

        call = self.stub.StreamAudio(
            requests(),
            timeout=RPC_TIMEOUT,
        )

        try:

            async for _ in call:

                pass

            self.assertEqual(
                await call.code(),
                grpc.StatusCode.OK,
            )

        finally:

            call.cancel()

    def _read_inference_records(self):

        if not self.records_path.exists():

            return []

        return [
            json.loads(line)
            for line in self.records_path.read_text(
                encoding="utf-8"
            ).splitlines()
            if line.strip()
        ]

    def _final_responses(
        self,
        call_sid: str,
    ):

        return [
            response
            for response in self.responses
            if (
                response.call_sid == call_sid
                and response.event
                == stt_pb2.FINAL_TRANSCRIPT
            )
        ]

    async def test_business_context_propagation(self):

        await self._send_call(
            "restaurant-call",
            [1],
        )

        records = self._read_inference_records()

        self.assertEqual(len(records), 1)

        prompt = records[0]["initial_prompt"]

        self.assertEqual(
            records[0]["audio_marker"],
            1,
        )

        self.assertIn(
            "The Italian Kitchen",
            prompt,
        )

        self.assertIn(
            "Restaurant food ordering.",
            prompt,
        )

        self.assertIn(
            "Margherita Pizza",
            prompt,
        )

        self.assertIn("Tiramisu", prompt)

        self.assertIn("Bruschetta", prompt)

        self.assertEqual(
            len(
                self._final_responses(
                    "restaurant-call"
                )
            ),
            1,
        )

    async def test_default_configuration(self):

        self.orchestrator_service.config_resolver = (
            DefaultCallConfigResolver()
        )

        await self._send_call(
            "default-call",
            [2],
        )

        records = self._read_inference_records()

        self.assertEqual(len(records), 1)

        self.assertEqual(
            records[0]["initial_prompt"],
            "VoxFlow is a real-time AI voice assistant platform.",
        )

        self.assertEqual(
            len(
                self._final_responses(
                    "default-call"
                )
            ),
            1,
        )

    async def test_concurrent_call_isolation(self):

        await asyncio.gather(
            self._send_call(
                "restaurant-call",
                [11],
            ),
            self._send_call(
                "healthcare-call",
                [22],
            ),
            self._send_call(
                "banking-call",
                [33],
            ),
        )

        records = self._read_inference_records()

        self.assertEqual(len(records), 3)

        prompts = {
            record["audio_marker"]:
            record["initial_prompt"]
            for record in records
        }

        self.assertEqual(
            set(prompts),
            {11, 22, 33},
        )

        self.assertIn(
            "Margherita Pizza",
            prompts[11],
        )

        self.assertNotIn(
            "Dr. Mehta",
            prompts[11],
        )

        self.assertNotIn(
            "Beneficiary",
            prompts[11],
        )

        self.assertIn(
            "Dr. Mehta",
            prompts[22],
        )

        self.assertNotIn(
            "Margherita Pizza",
            prompts[22],
        )

        self.assertNotIn(
            "Beneficiary",
            prompts[22],
        )

        self.assertIn(
            "Beneficiary",
            prompts[33],
        )

        self.assertNotIn(
            "Margherita Pizza",
            prompts[33],
        )

        self.assertNotIn(
            "Dr. Mehta",
            prompts[33],
        )

        for call_sid in (
            "restaurant-call",
            "healthcare-call",
            "banking-call",
        ):

            self.assertEqual(
                len(
                    self._final_responses(
                        call_sid
                    )
                ),
                1,
            )

    async def test_multiple_utterances(self):

        await self._send_call(
            "restaurant-call",
            [1, 2, 3],
        )

        records = self._read_inference_records()

        self.assertEqual(len(records), 3)

        self.assertEqual(
            [
                record["audio_marker"]
                for record in records
            ],
            [1, 2, 3],
        )

        for record in records:

            self.assertIn(
                "Margherita Pizza",
                record["initial_prompt"],
            )

            self.assertIn(
                "Tiramisu",
                record["initial_prompt"],
            )

        responses = self._final_responses(
            "restaurant-call"
        )

        self.assertEqual(len(responses), 3)

        self.assertEqual(
            len({
                response.utterance_id
                for response in responses
            }),
            3,
        )

    async def test_unknown_call_rejection(self):

        with self.assertRaises(
            grpc.aio.AioRpcError
        ) as raised:

            await self._send_call(
                "unknown-call",
                [1],
            )

        self.assertEqual(
            raised.exception.code(),
            grpc.StatusCode.NOT_FOUND,
        )

        self.assertEqual(
            self._read_inference_records(),
            [],
        )

        self.assertEqual(
            self.responses,
            [],
        )

    async def test_cancelled_utterance(self):

        await self._send_call(
            "restaurant-call",
            [-1, 2],
        )

        records = self._read_inference_records()

        self.assertEqual(len(records), 1)

        self.assertEqual(
            records[0]["audio_marker"],
            2,
        )

        cancelled = [
            response
            for response in self.responses
            if (
                response.event
                == stt_pb2.UTTERANCE_CANCELLED
            )
        ]

        self.assertEqual(
            len(cancelled),
            1,
        )

        finals = self._final_responses(
            "restaurant-call"
        )

        self.assertEqual(len(finals), 1)

        self.assertNotEqual(
            cancelled[0].utterance_id,
            finals[0].utterance_id,
        )

    async def test_session_cleanup(self):

        await self._send_call(
            "restaurant-call",
            [1],
        )

        self.assertEqual(
            self.closed_sessions,
            [
                (
                    "restaurant-call",
                    True,
                    False,
                )
            ],
        )

        self.assertEqual(
            len(
                self._final_responses(
                    "restaurant-call"
                )
            ),
            1,
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)