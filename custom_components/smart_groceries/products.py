"""Recognising which product an item is."""

import re
import unicodedata

HYPHENS = "-\N{HYPHEN}\N{NON-BREAKING HYPHEN}\N{EN DASH}"

UNITS = (
    # Used in both languages
    *("mg", "g", "gr", "gram", "hg", "kg", "kilo"),
    *("ml", "cl", "dl", "l", "ltr", "liter"),
    # English
    *("grams", "kilos", "kilogram", "kilograms", "litre", "litres", "liters"),
    *("oz", "fl oz", "ounce", "ounces", "lb", "lbs", "pound", "pounds"),
    *("pint", "pints", "quart", "quarts", "gallon", "gallons", "cups"),
    *("tsp", "teaspoon", "teaspoons", "tbsp", "tablespoon", "tablespoons"),
    *("pc", "pcs", "piece", "pieces", "slice", "slices", "dozen"),
    *("packs", "packet", "packets", "package", "packages", "pkg"),
    *("bags", "boxes", "bottles", "cans", "cartons", "jars", "tins", "tubes"),
    *("bunch", "bunches", "rolls", "loaves", "clove", "cloves"),
    # Swedish
    *("hekto", "deciliter", "centiliter", "milliliter", "krm", "tsk", "msk"),
    *("st", "styck", "stycken", "bit", "bitar", "skiva", "skivor", "dussin"),
    *("pkt", "paket", "förp", "förpackning", "förpackningar"),
    *("påse", "påsar", "ask", "askar", "låda", "lådor", "flaska", "flaskor"),
    *("burk", "burkar", "kartong", "kartonger", "tub", "tuber", "nät"),
    *("bunt", "buntar", "knippe", "knippen", "rulle", "rullar"),
    *("backar", "säck", "säckar", "klyfta", "klyftor"),
)

# Before a product these need an "of", since they can also be the start of its name:
# "1 can of tomatoes", but "1 can opener". "Back" is Swedish for crate.
UNITS_THAT_START_NAMES = (
    *("back", "bag", "bottle", "box", "can", "carton", "cup", "jar", "loaf"),
    *("pack", "roll", "tin", "tube"),
)

_NUMBER = r"(?:(?:\d+ ?)?(?:\d+/\d+|[¼½¾])|\d+(?:[.,]\d+)?)"
_TIMES = "[x\N{MULTIPLICATION SIGN}]"


def _amount(unit: str) -> str:
    """Return a pattern for one or two amounts, such as "2 x 5 dl" or "2 st 5 dl"."""
    part = rf"{_NUMBER}(?: ?{unit})?"
    amount = rf"(?:{_TIMES} ?)?{part}(?: ?{_TIMES} ?{part})?(?: ?{_TIMES})?"
    return rf"{amount}(?: {amount})?"


_UNIT = rf"(?:{'|'.join(UNITS)})\.?"
_NAME_UNIT = rf"(?:{'|'.join(UNITS_THAT_START_NAMES)})"
_ANY_AMOUNT = _amount(rf"(?:{_UNIT}|{_NAME_UNIT})")

ONLY_AMOUNT = re.compile(_ANY_AMOUNT)
# In "3 % milk", the number is not an amount.
AMOUNT_FIRST = re.compile(
    rf"{_amount(rf'(?:{_UNIT}(?: of)?|{_NAME_UNIT} of)')} (?!%)(?P<product>.+)"
)
AMOUNT_LAST = re.compile(rf"(?P<product>.+?) {_ANY_AMOUNT}")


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
