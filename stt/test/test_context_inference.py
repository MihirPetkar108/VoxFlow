import asyncio
import unittest

from unittest.mock import patch

from config import (
    INITIAL_PROMPT,
    INPUT_SAMPLE_RATE,
    MIN_AUDIO_DURATION,
    TRANSCRIPTION_INTERVAL,
)

from context.types import TranscriptionContext

from inference.scheduler import InferenceScheduler
from inference.model import WhisperModel

from streaming.session import StreamingSession
from streaming.types import Word, TranscriptionResult


class TestContextInference(unittest.IsolatedAsyncioTestCase):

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

        self.addAsyncCleanup(self.scheduler.close)

        await self.scheduler.start()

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
                len(audio) / (INPUT_SAMPLE_RATE * 2)
            ),
        )

    def _create_audio(
        self,
        duration: float,
        sample: bytes = b"\x00\x00",
    ) -> bytes:

        sample_count = int(
            duration * INPUT_SAMPLE_RATE
        )

        return sample * sample_count

    def _create_session(
        self,
        session_id: str,
        context: TranscriptionContext | None = None,
    ) -> StreamingSession:

        return StreamingSession(
            session_id=session_id,
            scheduler=self.scheduler,
            context=context,
        )

    def _append_initial_audio(
        self,
        session: StreamingSession,
    ) -> None:

        duration = max(
            MIN_AUDIO_DURATION,
            TRANSCRIPTION_INTERVAL,
        )

        session.append_audio(
            self._create_audio(duration)
        )

    async def test_default_context(self):

        session = self._create_session(
            "default-session"
        )

        self._append_initial_audio(session)

        await session.transcribe()

        self.assertEqual(
            len(self.inference_calls),
            1,
        )

        self.assertEqual(
            self.inference_calls[0]["prompt"],
            INITIAL_PROMPT,
        )

    async def test_business_context(self):

        session = self._create_session(
            "restaurant-session",
            TranscriptionContext(
                business_name="The Italian Kitchen",
                domain_description="Food ordering.",
                vocabulary=(
                    "Margherita Pizza",
                    "Tiramisu",
                ),
            ),
        )

        self._append_initial_audio(session)

        await session.transcribe()

        prompt = self.inference_calls[0]["prompt"]

        self.assertIn(
            "The Italian Kitchen",
            prompt,
        )

        self.assertIn("Margherita Pizza", prompt)
        self.assertIn("Tiramisu", prompt)

    async def test_historical_context(self):

        session = self._create_session(
            "historical-session"
        )

        session.append_audio(
            self._create_audio(6.0)
        )

        session.state.committed_words = [
            Word(" I", 0.0, 0.3),
            Word(" want", 0.3, 0.7),
            Word(" two", 0.7, 1.0),
            Word(" pizzas", 1.0, 2.5),
        ]

        session.buffer.trim_before(2.0)

        await session.transcribe()

        call = self.inference_calls[0]

        self.assertAlmostEqual(
            call["offset"],
            2.0,
        )

        self.assertTrue(
            call["prompt"].endswith("I want two")
        )

        self.assertNotIn(
            "pizzas",
            call["prompt"],
        )

    async def test_deferred_input_generation(self):

        session = self._create_session(
            "deferred-session",
            TranscriptionContext(
                vocabulary=("Margherita Pizza",),
            ),
        )

        session.append_audio(
            self._create_audio(1.5)
        )

        input_provider = (
            session._build_inference_input
        )

        session.append_audio(
            self._create_audio(3.0)
        )

        inference_input = input_provider()

        self.assertAlmostEqual(
            inference_input.snapshot.duration,
            4.5,
        )

        self.assertIn(
            "Margherita Pizza",
            inference_input.initial_prompt,
        )

    async def test_incremental_context(self):

        session = self._create_session(
            "incremental-session",
            TranscriptionContext(
                vocabulary=("Bruschetta",),
            ),
        )

        self._append_initial_audio(session)

        await session.transcribe()

        session.append_audio(
            self._create_audio(
                TRANSCRIPTION_INTERVAL
            )
        )

        await session.transcribe()

        self.assertEqual(
            len(self.inference_calls),
            2,
        )

        for call in self.inference_calls:

            self.assertIn(
                "Bruschetta",
                call["prompt"],
            )

    async def test_final_context(self):

        session = self._create_session(
            "final-session",
            TranscriptionContext(
                vocabulary=("Penne Arrabbiata",),
            ),
        )

        self._append_initial_audio(session)

        await session.transcribe()

        session.append_audio(
            self._create_audio(0.5)
        )

        await session.finalize()

        self.assertTrue(session.is_finalized)

        self.assertEqual(
            len(self.inference_calls),
            2,
        )

        self.assertIn(
            "Penne Arrabbiata",
            self.inference_calls[-1]["prompt"],
        )

    async def test_concurrent_context_isolation(self):

        restaurant = self._create_session(
            "restaurant-session",
            TranscriptionContext(
                business_name="Italian Kitchen",
                vocabulary=("Pizza", "Tiramisu"),
            ),
        )

        bank = self._create_session(
            "bank-session",
            TranscriptionContext(
                business_name="Example Bank",
                vocabulary=(
                    "Overdraft",
                    "Beneficiary",
                ),
            ),
        )

        hotel = self._create_session(
            "hotel-session",
            TranscriptionContext(
                business_name="Grand Hotel",
                vocabulary=(
                    "Concierge",
                    "Deluxe Suite",
                ),
            ),
        )

        duration = max(
            MIN_AUDIO_DURATION,
            TRANSCRIPTION_INTERVAL,
        )

        restaurant_audio = self._create_audio(
            duration,
            b"\x01\x00",
        )

        bank_audio = self._create_audio(
            duration,
            b"\x02\x00",
        )

        hotel_audio = self._create_audio(
            duration,
            b"\x03\x00",
        )

        restaurant.append_audio(restaurant_audio)
        bank.append_audio(bank_audio)
        hotel.append_audio(hotel_audio)

        await asyncio.gather(
            restaurant.transcribe(),
            bank.transcribe(),
            hotel.transcribe(),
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

        self.assertIn("Pizza", restaurant_prompt)
        self.assertIn("Overdraft", bank_prompt)
        self.assertIn("Concierge", hotel_prompt)

        self.assertNotIn(
            "Overdraft",
            restaurant_prompt,
        )

        self.assertNotIn(
            "Concierge",
            restaurant_prompt,
        )

        self.assertNotIn("Pizza", bank_prompt)
        self.assertNotIn("Concierge", bank_prompt)

        self.assertNotIn("Pizza", hotel_prompt)
        self.assertNotIn("Overdraft", hotel_prompt)


if __name__ == "__main__":
    unittest.main(verbosity=2)