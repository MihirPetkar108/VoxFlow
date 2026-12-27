import asyncio
import sys
import unittest

from pathlib import Path
from unittest.mock import patch

import grpc


GENERATED_DIR = (
    Path(__file__).resolve().parents[1]
    / "generated"
)

sys.path.insert(0, str(GENERATED_DIR))


import stt_pb2
import stt_pb2_grpc

from config import (
    INITIAL_PROMPT,
    INPUT_SAMPLE_RATE,
)

from inference.model import WhisperModel
from inference.scheduler import InferenceScheduler

from services.stt_service import SpeechToTextService

from streaming.types import TranscriptionResult


class TestGRPCContext(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):

        self.inference_calls = []

        self.warmup_patch = patch.object(
            WhisperModel,
            "warmup",
            return_value=None,
        )

        self.transcribe_patch = patch.object(
            WhisperModel,
            "transcribe",
            side_effect=self._mock_transcribe,
        )

        self.warmup_patch.start()
        self.transcribe_patch.start()

        self.addCleanup(self.warmup_patch.stop)
        self.addCleanup(self.transcribe_patch.stop)

        self.scheduler = InferenceScheduler(
            worker_count=1,
        )

        self.addAsyncCleanup(
            self.scheduler.close
        )

        await self.scheduler.start()

        self.server = grpc.aio.server()

        stt_pb2_grpc.add_SpeechToTextServicer_to_server(
            SpeechToTextService(
                scheduler=self.scheduler,
            ),
            self.server,
        )

        port = self.server.add_insecure_port(
            "127.0.0.1:0"
        )

        self.assertGreater(port, 0)

        self.addAsyncCleanup(
            self.server.stop,
            0,
        )

        await self.server.start()

        self.channel = grpc.aio.insecure_channel(
            f"127.0.0.1:{port}"
        )

        self.addAsyncCleanup(
            self.channel.close
        )

        await asyncio.wait_for(
            self.channel.channel_ready(),
            timeout=5.0,
        )

        self.stub = (
            stt_pb2_grpc.SpeechToTextStub(
                self.channel
            )
        )

    def _mock_transcribe(
        self,
        audio: bytes,
        buffer_offset: float = 0.0,
        initial_prompt: str | None = None,
    ) -> TranscriptionResult:

        self.inference_calls.append({
            "audio": audio,
            "offset": buffer_offset,
            "prompt": initial_prompt,
        })

        return TranscriptionResult(
            words=[],
            inference_time_ms=10.0,
            audio_duration=(
                len(audio)
                / (INPUT_SAMPLE_RATE * 2)
            ),
        )

    def _create_audio(
        self,
        sample: bytes = b"\x00\x00",
        duration: float = 0.5,
    ) -> bytes:

        sample_count = int(
            duration * INPUT_SAMPLE_RATE
        )

        return sample * sample_count

    async def _read_response(
        self,
        call,
        expected_event: int,
        call_sid: str,
        utterance_id: str,
    ):

        response = await asyncio.wait_for(
            call.read(),
            timeout=5.0,
        )

        self.assertIsNot(
            response,
            grpc.aio.EOF,
        )

        self.assertEqual(
            response.event,
            expected_event,
        )

        self.assertEqual(
            response.call_sid,
            call_sid,
        )

        self.assertEqual(
            response.utterance_id,
            utterance_id,
        )

        return response

    async def _send_utterance(
        self,
        call,
        call_sid: str,
        utterance_id: str,
        audio: bytes,
        transcription_context=None,
    ):

        request = stt_pb2.STTRequest(
            call_sid=call_sid,
            utterance_id=utterance_id,
            event=stt_pb2.START_UTTERANCE,
            sequence_number=1,
            audio=audio,
        )

        if transcription_context is not None:

            request.context.CopyFrom(
                transcription_context
            )

        await call.write(request)

        await self._read_response(
            call,
            stt_pb2.UTTERANCE_STARTED,
            call_sid,
            utterance_id,
        )

        await call.write(
            stt_pb2.STTRequest(
                call_sid=call_sid,
                utterance_id=utterance_id,
                event=stt_pb2.END_UTTERANCE,
                sequence_number=2,
            )
        )

        return await self._read_response(
            call,
            stt_pb2.FINAL_TRANSCRIPT,
            call_sid,
            utterance_id,
        )

    async def _close_stream(self, call):

        await call.done_writing()

        response = await asyncio.wait_for(
            call.read(),
            timeout=5.0,
        )

        self.assertIs(
            response,
            grpc.aio.EOF,
        )

        self.assertEqual(
            await call.code(),
            grpc.StatusCode.OK,
        )

    async def test_business_context_propagation(self):

        call = self.stub.StreamTranscription(
            timeout=10.0,
        )

        try:

            await self._send_utterance(
                call=call,
                call_sid="restaurant-call",
                utterance_id="utterance-1",
                audio=self._create_audio(),
                transcription_context=(
                    stt_pb2.TranscriptionContext(
                        business_name=(
                            "The Italian Kitchen"
                        ),
                        domain_description=(
                            "Restaurant food ordering."
                        ),
                        vocabulary=[
                            "Margherita Pizza",
                            "Tiramisu",
                            "Bruschetta",
                        ],
                    )
                ),
            )

            self.assertEqual(
                len(self.inference_calls),
                1,
            )

            prompt = (
                self.inference_calls[0]["prompt"]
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

            await self._close_stream(call)

        finally:

            call.cancel()

    async def test_default_context(self):

        call = self.stub.StreamTranscription(
            timeout=10.0,
        )

        try:

            await self._send_utterance(
                call=call,
                call_sid="default-call",
                utterance_id="utterance-1",
                audio=self._create_audio(),
            )

            self.assertEqual(
                len(self.inference_calls),
                1,
            )

            self.assertEqual(
                self.inference_calls[0]["prompt"],
                INITIAL_PROMPT,
            )

            await self._close_stream(call)

        finally:

            call.cancel()

    async def test_invalid_context_placement(self):

        call = self.stub.StreamTranscription(
            timeout=10.0,
        )

        try:

            await call.write(
                stt_pb2.STTRequest(
                    call_sid="invalid-call",
                    utterance_id="utterance-1",
                    event=stt_pb2.START_UTTERANCE,
                    sequence_number=1,
                )
            )

            await self._read_response(
                call,
                stt_pb2.UTTERANCE_STARTED,
                "invalid-call",
                "utterance-1",
            )

            await call.write(
                stt_pb2.STTRequest(
                    call_sid="invalid-call",
                    utterance_id="utterance-1",
                    event=stt_pb2.AUDIO,
                    sequence_number=2,
                    audio=self._create_audio(),
                    context=(
                        stt_pb2.TranscriptionContext(
                            vocabulary=["Invalid Context"],
                        )
                    ),
                )
            )

            with self.assertRaises(
                grpc.aio.AioRpcError
            ) as error:

                await call.read()

            self.assertEqual(
                error.exception.code(),
                grpc.StatusCode.INVALID_ARGUMENT,
            )

            self.assertIn(
                "Transcription context is only allowed",
                error.exception.details(),
            )

            self.assertEqual(
                len(self.inference_calls),
                0,
            )

        finally:

            call.cancel()

    async def test_multiple_utterance_context_isolation(self):

        call = self.stub.StreamTranscription(
            timeout=10.0,
        )

        try:

            await self._send_utterance(
                call=call,
                call_sid="shared-call",
                utterance_id="utterance-1",
                audio=self._create_audio(),
                transcription_context=(
                    stt_pb2.TranscriptionContext(
                        vocabulary=["Margherita Pizza"],
                    )
                ),
            )

            await self._send_utterance(
                call=call,
                call_sid="shared-call",
                utterance_id="utterance-2",
                audio=self._create_audio(),
                transcription_context=(
                    stt_pb2.TranscriptionContext(
                        vocabulary=["Beneficiary"],
                    )
                ),
            )

            await self._send_utterance(
                call=call,
                call_sid="shared-call",
                utterance_id="utterance-3",
                audio=self._create_audio(),
            )

            self.assertEqual(
                len(self.inference_calls),
                3,
            )

            first_prompt = (
                self.inference_calls[0]["prompt"]
            )

            second_prompt = (
                self.inference_calls[1]["prompt"]
            )

            third_prompt = (
                self.inference_calls[2]["prompt"]
            )

            self.assertIn(
                "Margherita Pizza",
                first_prompt,
            )

            self.assertNotIn(
                "Beneficiary",
                first_prompt,
            )

            self.assertIn(
                "Beneficiary",
                second_prompt,
            )

            self.assertNotIn(
                "Margherita Pizza",
                second_prompt,
            )

            self.assertEqual(
                third_prompt,
                INITIAL_PROMPT,
            )

            await self._close_stream(call)

        finally:

            call.cancel()

    async def test_concurrent_call_context_isolation(self):

        restaurant_audio = self._create_audio(
            b"\x01\x00"
        )

        bank_audio = self._create_audio(
            b"\x02\x00"
        )

        hotel_audio = self._create_audio(
            b"\x03\x00"
        )

        async def run_call(
            call_sid,
            audio,
            vocabulary,
        ):

            call = self.stub.StreamTranscription(
                timeout=10.0,
            )

            try:

                await self._send_utterance(
                    call=call,
                    call_sid=call_sid,
                    utterance_id="utterance-1",
                    audio=audio,
                    transcription_context=(
                        stt_pb2.TranscriptionContext(
                            vocabulary=vocabulary,
                        )
                    ),
                )

                await self._close_stream(call)

            finally:

                call.cancel()

        await asyncio.gather(
            run_call(
                "restaurant-call",
                restaurant_audio,
                ["Margherita Pizza"],
            ),
            run_call(
                "bank-call",
                bank_audio,
                ["Beneficiary"],
            ),
            run_call(
                "hotel-call",
                hotel_audio,
                ["Concierge"],
            ),
        )

        self.assertEqual(
            len(self.inference_calls),
            3,
        )

        prompts_by_audio = {
            call["audio"]: call["prompt"]
            for call in self.inference_calls
        }

        restaurant_prompt = prompts_by_audio[
            restaurant_audio
        ]

        bank_prompt = prompts_by_audio[
            bank_audio
        ]

        hotel_prompt = prompts_by_audio[
            hotel_audio
        ]

        self.assertIn(
            "Margherita Pizza",
            restaurant_prompt,
        )

        self.assertIn(
            "Beneficiary",
            bank_prompt,
        )

        self.assertIn(
            "Concierge",
            hotel_prompt,
        )

        self.assertNotIn(
            "Beneficiary",
            restaurant_prompt,
        )

        self.assertNotIn(
            "Concierge",
            restaurant_prompt,
        )

        self.assertNotIn(
            "Margherita Pizza",
            bank_prompt,
        )

        self.assertNotIn(
            "Concierge",
            bank_prompt,
        )

        self.assertNotIn(
            "Margherita Pizza",
            hotel_prompt,
        )

        self.assertNotIn(
            "Beneficiary",
            hotel_prompt,
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)