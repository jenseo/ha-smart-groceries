"""Alphabetical order in the user's language."""

import unicodedata

LETTERS_AFTER_Z = {"sv": "åäö"}
"""Letters that are not just accented forms of other letters, by language."""


def alphabetical_key(text: str, language: str) -> tuple[list[tuple[int, str]], str]:
    """
    Return a key that sorts text as in a dictionary, regardless of capitals.

    Python's own locale support is not used, because it depends on which languages
    are installed on the system.
    """
    text = unicodedata.normalize("NFC", text).casefold()
    after_z = LETTERS_AFTER_Z.get(language, "")
    letters = [(after_z.find(letter) + 1, _without_accent(letter)) for letter in text]
    # The text itself keeps the order the same between "creme" and "crème".
    return letters, text


def _without_accent(letter: str) -> str:
    """Return a letter without its accent."""
    return "".join(
        part
        for part in unicodedata.normalize("NFD", letter)
        if not unicodedata.combining(part)
    )
