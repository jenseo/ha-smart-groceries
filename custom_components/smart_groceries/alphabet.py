"""Alphabetical order in the user's language."""

import unicodedata

LETTERS_AFTER = {
    "es": {"n": "ñ"},
    "pl": {
        "a": "ą",
        "c": "ć",
        "e": "ę",
        "l": "ł",
        "n": "ń",
        "s": "ś",
        "z": "źż",
    },
    "sv": {"z": "åäö"},
}
"""
Letters that are not just accented forms of other letters, by language.

Each is after the letter that it follows in the alphabet. The Polish ó is not here,
since product keys have o instead.
"""

_PLACES = {
    language: {
        letter: (before, place)
        for before, letters_after in after.items()
        for place, letter in enumerate(letters_after, start=1)
    }
    for language, after in LETTERS_AFTER.items()
}
"""The letter that each of those comes after, and its place among them."""


def alphabetical_key(text: str, language: str) -> tuple[list[tuple[str, int]], str]:
    """
    Return a key that sorts text as in a dictionary, regardless of capitals.

    Python's own locale support is not used, because it depends on which languages
    are installed on the system.
    """
    text = unicodedata.normalize("NFC", text).casefold()
    places = _PLACES.get(language, {})
    letters = [places.get(letter) or (_without_accent(letter), 0) for letter in text]
    # The text itself keeps the order the same between "creme" and "crème".
    return letters, text


def _without_accent(letter: str) -> str:
    """Return a letter without its accent."""
    return "".join(
        part
        for part in unicodedata.normalize("NFD", letter)
        if not unicodedata.combining(part)
    )
