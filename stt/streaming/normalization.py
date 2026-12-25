import unicodedata


def normalize_word(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.strip().casefold()

    start = 0
    end = len(text)

    while (
        start < end
        and unicodedata.category(text[start]).startswith("P")
    ):
        start += 1

    while (
        end > start
        and unicodedata.category(text[end - 1]).startswith("P")
    ):
        end -= 1

    return text[start:end]