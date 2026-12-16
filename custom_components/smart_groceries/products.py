"""Recognising which product an item is."""

import re
import unicodedata

HYPHENS = r"\-" "\N{HYPHEN}\N{NON-BREAKING HYPHEN}\N{EN DASH}"


def product_key(item: str) -> str:
    """
    Return a key that is the same for all forms of a product.

    It is only for comparing and sorting, and is never shown. Spellings that merely
    look alike have different keys.
    """
    text = unicodedata.normalize("NFC", item).casefold()
    # An item with nothing but stray characters is left as it is.
    return re.sub(rf"[\s?{HYPHENS}]", "", text) or text
