from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TranscriptionContext:

    business_name: str = ""

    domain_description: str = ""

    vocabulary: tuple[str, ...] = ()