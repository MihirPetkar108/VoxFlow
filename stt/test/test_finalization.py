import unittest

from streaming.finalization import (
    FinalizationPolicy,
    SpeechBoundary,
)

from streaming.types import (
    Word,
    TranscriptState,
)


class TestFinalizationPolicy(unittest.TestCase):

    def setUp(self):

        self.policy = FinalizationPolicy()

        self.state = TranscriptState()

        self.state.uncommitted_words = [
            Word(
                text="Hello",
                start=0.5,
                end=1.0,
                probability=0.95,
            )
        ]

    def test_no_new_audio(self):

        decision = self.policy.evaluate(
            buffer_end_sample=24000,
            last_inference_end_sample=24000,
            state=self.state,
        )

        self.assertFalse(
            decision.requires_inference
        )

    def test_no_previous_inference(self):

        decision = self.policy.evaluate(
            buffer_end_sample=8000,
            last_inference_end_sample=0,
            state=self.state,
        )

        self.assertTrue(
            decision.requires_inference
        )

    def test_only_trailing_silence(self):

        decision = self.policy.evaluate(
            buffer_end_sample=25024,
            last_inference_end_sample=24000,
            state=self.state,
            speech_boundary=SpeechBoundary(
                last_speech_end_sample=24000,
                total_audio_samples=25024,
            ),
        )

        self.assertFalse(
            decision.requires_inference
        )

        self.assertEqual(
            decision.reason,
            "only_trailing_silence",
        )

    def test_unprocessed_speech(self):

        decision = self.policy.evaluate(
            buffer_end_sample=26024,
            last_inference_end_sample=24000,
            state=self.state,
            speech_boundary=SpeechBoundary(
                last_speech_end_sample=25000,
                total_audio_samples=26024,
            ),
        )

        self.assertTrue(
            decision.requires_inference
        )

    def test_missing_metadata(self):

        decision = self.policy.evaluate(
            buffer_end_sample=25024,
            last_inference_end_sample=24000,
            state=self.state,
        )

        self.assertTrue(
            decision.requires_inference
        )

    def test_invalid_metadata(self):

        decision = self.policy.evaluate(
            buffer_end_sample=25024,
            last_inference_end_sample=24000,
            state=self.state,
            speech_boundary=SpeechBoundary(
                last_speech_end_sample=24000,
                total_audio_samples=26000,
            ),
        )

        self.assertTrue(
            decision.requires_inference
        )

    def test_low_confidence(self):

        self.state.uncommitted_words = [
            Word(
                text="Hello",
                start=0.5,
                end=1.0,
                probability=0.4,
            )
        ]

        decision = self.policy.evaluate(
            buffer_end_sample=25024,
            last_inference_end_sample=24000,
            state=self.state,
            speech_boundary=SpeechBoundary(
                last_speech_end_sample=24000,
                total_audio_samples=25024,
            ),
        )

        self.assertTrue(
            decision.requires_inference
        )

    def test_excessive_silence(self):

        decision = self.policy.evaluate(
            buffer_end_sample=28000,
            last_inference_end_sample=24000,
            state=self.state,
            speech_boundary=SpeechBoundary(
                last_speech_end_sample=24000,
                total_audio_samples=28000,
            ),
        )

        self.assertTrue(
            decision.requires_inference
        )

    def test_empty_transcript(self):

        decision = self.policy.evaluate(
            buffer_end_sample=25024,
            last_inference_end_sample=24000,
            state=TranscriptState(),
            speech_boundary=SpeechBoundary(
                last_speech_end_sample=24000,
                total_audio_samples=25024,
            ),
        )

        self.assertTrue(
            decision.requires_inference
        )


if __name__ == "__main__":

    unittest.main()