"""Recognising which product an item is."""

import re
import unicodedata

HYPHENS = "-\N{HYPHEN}\N{NON-BREAKING HYPHEN}\N{EN DASH}"

# Without words that a product can start with, such as "back" (crate) in "back bacon".
UNITS = (
    # Used in both languages
    *("g", "gram", "hg", "kg", "kilo", "ml", "cl", "dl", "l", "liter", "pack"),
    # English
    *("grams", "kilos", "kilogram", "kilograms", "litre", "litres", "liters"),
    *("oz", "fl oz", "ounce", "ounces", "lb", "lbs", "pound", "pounds"),
    *("pint", "pints", "quart", "quarts", "gallon", "gallons"),
    *("cup", "cups", "tsp", "tbsp"),
    *("pc", "pcs", "piece", "pieces", "slice", "slices", "dozen"),
    *("packs", "packet", "packets", "package", "packages", "pkg"),
    *("bag", "bags", "box", "boxes", "bottle", "bottles", "can", "cans"),
    *("carton", "cartons", "jar", "jars", "tin", "tins", "tube", "tubes"),
    *("bunch", "bunches", "roll", "rolls"),
    # Swedish
    *("hekto", "deciliter", "centiliter", "milliliter", "krm", "tsk", "msk"),
    *("st", "styck", "stycken", "bit", "bitar", "skiva", "skivor", "dussin"),
    *("pkt", "paket", "förp", "förpackning", "förpackningar"),
    *("påse", "påsar", "ask", "askar", "låda", "lådor", "flaska", "flaskor"),
    *("burk", "burkar", "kartong", "kartonger", "tub", "tuber", "nät"),
    *("bunt", "buntar", "knippe", "knippen", "rulle", "rullar"),
)

_NUMBER = r"(?:(?:\d+ ?)?(?:\d+/\d+|[¼½¾])|\d+(?:[.,]\d+)?)"
_QUANTITY = rf"{_NUMBER}(?: ?(?:{'|'.join(UNITS)})(?: of)?)?"
_TIMES = "[x\N{MULTIPLICATION SIGN}]"
_AMOUNT = rf"(?:{_TIMES} ?)?{_QUANTITY}(?: ?{_TIMES} ?{_QUANTITY})?(?: ?{_TIMES})?"

ONLY_AMOUNT = re.compile(_AMOUNT)
# In "3 % milk", the number is not an amount.
AMOUNT_FIRST = re.compile(rf"{_AMOUNT} (?!%)(?P<product>.+)")
AMOUNT_LAST = re.compile(rf"(?P<product>.+?) {_AMOUNT}")


def product_key(item: str) -> str:
    """
    Return a key that is the same for all forms of a product.

    It is only for comparing and sorting, and is never shown. Spellings that merely
    look alike have different keys.
    """
    text = unicodedata.normalize("NFC", item).casefold()
    words = text.replace("?", " ").split()
    # A hyphen on its own is stray. Others matter for what is an amount: "3-grain".
    phrase = " ".join(word for word in words if word.strip(HYPHENS))
    product = re.sub(rf"[ {re.escape(HYPHENS)}]", "", _without_amount(phrase))
    # An item with nothing but stray characters is left as it is.
    return product or text


def _without_amount(phrase: str) -> str:
    """Return a phrase without clear amounts, unless there is nothing else in it."""
    for amount in (AMOUNT_FIRST, AMOUNT_LAST):
        if ONLY_AMOUNT.fullmatch(phrase):
            break
        if match := amount.fullmatch(phrase):
            phrase = match["product"]
    return phrase
