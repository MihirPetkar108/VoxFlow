import re
import unicodedata

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypeVar


T = TypeVar("T")


def normalize_text(text: str) -> str:

    text = unicodedata.normalize(
        "NFKC",
        text,
    ).casefold()

    text = re.sub(
        r"[^\w\s]",
        " ",
        text,
    )

    return " ".join(text.split())


def edit_distance(
    reference: Sequence[T],
    hypothesis: Sequence[T],
) -> int:

    previous = list(
        range(len(hypothesis) + 1)
    )

    for i, reference_item in enumerate(
        reference,
        start=1,
    ):

        current = [i]

        for j, hypothesis_item in enumerate(
            hypothesis,
            start=1,
        ):

            substitution_cost = (
                0
                if reference_item == hypothesis_item
                else 1
            )

            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1]
                    + substitution_cost,
                )
            )

        previous = current

    return previous[-1]


def contains_term(
    text: str,
    term: str,
) -> bool:

    text_words = normalize_text(text).split()

    term_words = normalize_text(term).split()

    if not term_words:
        return False

    length = len(term_words)

    return any(
        text_words[i:i + length] == term_words
        for i in range(
            len(text_words) - length + 1
        )
    )


@dataclass(frozen=True, slots=True)
class AccuracyMetrics:

    word_errors: int

    reference_words: int

    character_errors: int

    reference_characters: int

    expected_terms: int

    recognized_terms: int

    unexpected_terms: int

    @property
    def wer(self) -> float:

        return (
            self.word_errors
            / self.reference_words
            if self.reference_words
            else 0.0
        )

    @property
    def cer(self) -> float:

        return (
            self.character_errors
            / self.reference_characters
            if self.reference_characters
            else 0.0
        )

    @property
    def vocabulary_recall(self) -> float | None:

        if not self.expected_terms:
            return None

        return (
            self.recognized_terms
            / self.expected_terms
        )


def evaluate(
    reference: str,
    hypothesis: str,
    vocabulary: tuple[str, ...],
) -> AccuracyMetrics:

    reference_normalized = normalize_text(
        reference
    )

    hypothesis_normalized = normalize_text(
        hypothesis
    )

    reference_words = (
        reference_normalized.split()
    )

    hypothesis_words = (
        hypothesis_normalized.split()
    )

    expected_terms = {
        normalize_text(term)
        for term in vocabulary
        if contains_term(reference, term)
    }

    predicted_terms = {
        normalize_text(term)
        for term in vocabulary
        if contains_term(hypothesis, term)
    }

    return AccuracyMetrics(
        word_errors=edit_distance(
            reference_words,
            hypothesis_words,
        ),
        reference_words=len(reference_words),
        character_errors=edit_distance(
            reference_normalized,
            hypothesis_normalized,
        ),
        reference_characters=len(
            reference_normalized
        ),
        expected_terms=len(expected_terms),
        recognized_terms=len(
            expected_terms & predicted_terms
        ),
        unexpected_terms=len(
            predicted_terms - expected_terms
        ),
    )