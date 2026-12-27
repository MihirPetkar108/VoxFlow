# Constructs inference prompts

from config import (
    INITIAL_PROMPT,
    MAX_CONTEXT_VOCABULARY,
    MAX_CONTEXT_HISTORY_WORDS,
    MAX_CONTEXT_PROMPT_CHARS,
)

from streaming.types import Word

from .types import TranscriptionContext


class ContextBuilder:

    def build(
        self,
        context: TranscriptionContext,
        committed_words: list[Word],
        audio_offset: float,
    ) -> str:

        sections: list[str] = []

        if context.business_name.strip():
            sections.append(
                f"{context.business_name.strip()}."
            )

        if context.domain_description.strip():
            sections.append(
                context.domain_description.strip()
            )

        vocabulary = self._build_vocabulary(
            context.vocabulary
        )

        if vocabulary:
            sections.append(vocabulary)

        if not sections and INITIAL_PROMPT:
            sections.append(INITIAL_PROMPT)

        history = self._build_history(
            committed_words,
            audio_offset,
        )

        base_prompt = " ".join(sections)

        if history:
            history = history[-MAX_CONTEXT_PROMPT_CHARS:]

            remaining_chars = (
                MAX_CONTEXT_PROMPT_CHARS
                - len(history)
                - 1
            )

            if remaining_chars > 0:
                return (
                    base_prompt[:remaining_chars].strip()
                    + " "
                    + history
                ).strip()

            return history

        return base_prompt[:MAX_CONTEXT_PROMPT_CHARS]

    def _build_vocabulary(
        self,
        vocabulary: tuple[str, ...],
    ) -> str:

        unique_terms: list[str] = []
        seen: set[str] = set()

        for term in vocabulary:

            term = term.strip()

            if not term:
                continue

            normalized = term.casefold()

            if normalized in seen:
                continue

            seen.add(normalized)
            unique_terms.append(term)

            if len(unique_terms) >= MAX_CONTEXT_VOCABULARY:
                break

        return ", ".join(unique_terms)

    def _build_history(
        self,
        committed_words: list[Word],
        audio_offset: float,
    ) -> str:

        historical_words = [
            word
            for word in committed_words
            if word.end <= audio_offset
        ]

        recent_words = historical_words[
            -MAX_CONTEXT_HISTORY_WORDS:
        ]

        return "".join(
            word.text for word in recent_words
        ).strip()