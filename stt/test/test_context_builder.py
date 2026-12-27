import unittest

from config import (
    INITIAL_PROMPT,
    MAX_CONTEXT_VOCABULARY,
    MAX_CONTEXT_HISTORY_WORDS,
    MAX_CONTEXT_PROMPT_CHARS,
)

from context.builder import ContextBuilder
from context.types import TranscriptionContext
from streaming.types import Word


class TestContextBuilder(unittest.TestCase):

    def setUp(self):
        self.builder = ContextBuilder()

    def test_empty_context(self):
        prompt = self.builder.build(
            context=TranscriptionContext(),
            committed_words=[],
            audio_offset=0.0,
        )

        self.assertEqual(prompt, INITIAL_PROMPT)

    def test_business_context(self):
        context = TranscriptionContext(
            business_name="The Italian Kitchen",
            domain_description="Restaurant ordering conversation.",
            vocabulary=("Pizza", "Tiramisu"),
        )

        prompt = self.builder.build(context, [], 0.0)

        self.assertIn("The Italian Kitchen", prompt)
        self.assertIn("Restaurant ordering conversation.", prompt)
        self.assertIn("Pizza", prompt)
        self.assertIn("Tiramisu", prompt)

    def test_duplicate_vocabulary(self):
        context = TranscriptionContext(
            vocabulary=(
                "Pizza",
                "pizza",
                " Pizza ",
                "Tiramisu",
                "",
            ),
        )

        prompt = self.builder.build(context, [], 0.0)

        self.assertEqual(prompt, "Pizza, Tiramisu")

    def test_vocabulary_limit(self):
        vocabulary = tuple(
            f"Term{i}"
            for i in range(MAX_CONTEXT_VOCABULARY + 10)
        )

        context = TranscriptionContext(
            vocabulary=vocabulary,
        )

        prompt = self.builder.build(context, [], 0.0)

        self.assertEqual(
            len(prompt.split(", ")),
            MAX_CONTEXT_VOCABULARY,
        )

    def test_historical_context(self):
        words = [
            Word(" I", 0.0, 0.2),
            Word(" want", 0.2, 0.5),
            Word(" two", 0.5, 1.0),
            Word(" pizzas", 1.0, 1.5),
        ]

        prompt = self.builder.build(
            TranscriptionContext(),
            words,
            audio_offset=1.0,
        )

        self.assertTrue(prompt.endswith("I want two"))
        self.assertNotIn("pizzas", prompt)

    def test_overlapping_words_are_excluded(self):
        words = [
            Word(" Hello", 0.0, 0.5),
            Word(" world", 0.5, 1.5),
        ]

        prompt = self.builder.build(
            TranscriptionContext(),
            words,
            audio_offset=1.0,
        )

        self.assertTrue(prompt.endswith("Hello"))
        self.assertNotIn("world", prompt)

    def test_zero_audio_offset(self):
        words = [
            Word(" Hello", 0.0, 0.5),
            Word(" world", 0.5, 1.0),
        ]

        prompt = self.builder.build(
            TranscriptionContext(),
            words,
            audio_offset=0.0,
        )

        self.assertEqual(prompt, INITIAL_PROMPT)

    def test_history_word_limit(self):
        words = [
            Word(f" w{i}", float(i), float(i + 1))
            for i in range(MAX_CONTEXT_HISTORY_WORDS + 10)
        ]

        prompt = self.builder.build(
            TranscriptionContext(),
            words,
            audio_offset=float(len(words)),
        )

        expected_history = "".join(
            word.text
            for word in words[-MAX_CONTEXT_HISTORY_WORDS:]
        ).strip()

        self.assertTrue(prompt.endswith(expected_history))

    def test_prompt_character_limit(self):
        context = TranscriptionContext(
            business_name="Example Business",
            domain_description="A" * 2000,
        )

        prompt = self.builder.build(context, [], 0.0)

        self.assertLessEqual(
            len(prompt),
            MAX_CONTEXT_PROMPT_CHARS,
        )

    def test_context_isolation(self):
        restaurant = TranscriptionContext(
            business_name="Italian Kitchen",
            vocabulary=("Pizza", "Tiramisu"),
        )

        bank = TranscriptionContext(
            business_name="Example Bank",
            vocabulary=("Overdraft", "Beneficiary"),
        )

        restaurant_prompt = self.builder.build(
            restaurant, [], 0.0
        )

        bank_prompt = self.builder.build(
            bank, [], 0.0
        )

        self.assertIn("Pizza", restaurant_prompt)
        self.assertNotIn("Overdraft", restaurant_prompt)

        self.assertIn("Overdraft", bank_prompt)
        self.assertNotIn("Pizza", bank_prompt)

        self.assertEqual(
            restaurant_prompt,
            self.builder.build(restaurant, [], 0.0),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)