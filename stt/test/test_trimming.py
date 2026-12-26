import unittest

from streaming.buffer import AudioBuffer
from streaming.trimming import BufferTrimmingPolicy
from streaming.types import Word, TranscriptState


class TestBufferTrimmingPolicy(unittest.TestCase):

    def setUp(self):
        self.buffer = AudioBuffer(
            sample_rate=8000,
            max_duration=30.0,
            overlap_duration=1.0,
        )

        self.policy = BufferTrimmingPolicy(
            fallback_duration=15.0,
        )

        self.state = TranscriptState()

    def append_audio(self, duration: float):
        sample_count = int(
            duration * self.buffer.sample_rate
        )

        self.buffer.append(
            b"\x00\x00" * sample_count
        )

    def test_no_committed_words(self):
        self.append_audio(5.0)

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertEqual(removed, 0.0)
        self.assertEqual(self.buffer.offset, 0.0)
        self.assertEqual(self.buffer.duration, 5.0)

    def test_incomplete_sentence_preserves_audio(self):
        self.append_audio(5.0)

        self.state.committed_words = [
            Word(" I", 0.0, 0.3),
            Word(" would", 0.3, 0.7),
            Word(" like", 0.7, 1.0),
            Word(" pizza", 1.0, 2.5),
        ]

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertEqual(removed, 0.0)
        self.assertEqual(self.buffer.duration, 5.0)

    def test_committed_sentence_boundary(self):
        self.append_audio(6.0)

        self.state.committed_words = [
            Word(" I", 0.0, 0.5),
            Word(" want", 0.5, 1.0),
            Word(" pizza.", 1.0, 3.0),
        ]

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertAlmostEqual(removed, 2.0)
        self.assertAlmostEqual(self.buffer.offset, 2.0)
        self.assertAlmostEqual(self.buffer.duration, 4.0)

    def test_uncommitted_sentence_boundary_is_ignored(self):
        self.append_audio(6.0)

        self.state.committed_words = [
            Word(" I", 0.0, 0.5),
            Word(" want", 0.5, 1.5),
        ]

        self.state.uncommitted_words = [
            Word(" pizza.", 1.5, 3.0),
        ]

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertEqual(removed, 0.0)
        self.assertEqual(self.buffer.duration, 6.0)

    def test_latest_sentence_boundary_is_selected(self):
        self.append_audio(10.0)

        self.state.committed_words = [
            Word(" Pizza.", 0.0, 2.0),
            Word(" Garlic", 2.0, 3.0),
            Word(" bread.", 3.0, 5.0),
            Word(" And", 5.0, 5.5),
            Word(" one", 5.5, 6.0),
        ]

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertAlmostEqual(removed, 4.0)
        self.assertAlmostEqual(self.buffer.offset, 4.0)
        self.assertAlmostEqual(self.buffer.duration, 6.0)

    def test_fallback_trimming(self):
        self.append_audio(16.0)

        self.state.committed_words = [
            Word(" I", 0.0, 0.5),
            Word(" would", 0.5, 1.0),
            Word(" like", 1.0, 2.0),
            Word(" pizza", 11.0, 12.0),
        ]

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertAlmostEqual(removed, 11.0)
        self.assertAlmostEqual(self.buffer.offset, 11.0)
        self.assertAlmostEqual(self.buffer.duration, 5.0)

    def test_repeated_trimming_is_safe(self):
        self.append_audio(8.0)

        self.state.committed_words = [
            Word(" Pizza.", 0.0, 4.0),
        ]

        first_removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        second_removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertAlmostEqual(first_removed, 3.0)
        self.assertAlmostEqual(second_removed, 0.0)
        self.assertAlmostEqual(self.buffer.offset, 3.0)
        self.assertAlmostEqual(self.buffer.duration, 5.0)

    def test_absolute_audio_end_is_preserved(self):
        self.append_audio(10.0)

        original_end = self.buffer.end_time

        self.state.committed_words = [
            Word(" Pizza.", 0.0, 5.0),
        ]

        self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertAlmostEqual(
            self.buffer.end_time,
            original_end,
        )

        self.append_audio(2.0)

        self.assertAlmostEqual(
            self.buffer.end_time,
            original_end + 2.0,
        )

    def test_fallback_without_committed_words(self):
        self.append_audio(16.0)

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertEqual(removed, 0.0)
        self.assertEqual(self.buffer.duration, 16.0)

    def test_sentence_boundary_inside_overlap(self):
        self.append_audio(5.0)

        self.state.committed_words = [
            Word(" Yes.", 0.0, 0.8),
        ]

        removed = self.policy.trim(
            self.buffer,
            self.state,
        )

        self.assertEqual(removed, 0.0)
        self.assertEqual(self.buffer.offset, 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)