"""Recognising which product an item is."""

import re
import unicodedata
from functools import lru_cache

HYPHENS = "-\N{HYPHEN}\N{NON-BREAKING HYPHEN}\N{EN DASH}"

FRACTIONS = {"¼": "1/4", "½": "1/2", "¾": "3/4"}

UNITS = (
    # Used in more than one language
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
    # German. Names are written as one word, as in "Dosenöffner", so few units can
    # start one.
    *("gramm", "kilogramm", "pfund", "deziliter", "zentiliter"),
    *("tl", "teelöffel", "esslöffel", "würfel"),
    *("stk", "stück", "stücke", "scheibe", "scheiben", "dutzend", "prise", "prisen"),
    *("packung", "packungen", "päckchen", "pakete", "pck", "pckg"),
    *("beutel", "tüte", "tüten", "schachtel", "schachteln", "karton", "kartons"),
    *("dose", "dosen", "glas", "gläser", "flasche", "flaschen", "becher", "tuben"),
    *("kiste", "kisten", "kasten", "kästen", "sack", "säcke", "netz", "netze"),
    *("schale", "schalen", "bund", "bünde", "kopf", "köpfe", "knolle", "knollen"),
    *("zehe", "zehen", "laib", "laibe", "rolle", "rollen", "tafel", "tafeln"),
)

# Before a product these need an "of", since they can also be the start of its name:
# "1 can of tomatoes", but "1 can opener". "Back" is Swedish for crate. "EL" is German
# for tablespoon, but "El Paso" is a brand. "Stangen" is German for sticks, but
# "Stangen Sellerie" is celery, while "Sellerie" is mostly celeriac.
UNITS_THAT_START_NAMES = (
    *("back", "bag", "bottle", "box", "can", "carton", "cup", "jar", "loaf"),
    *("pack", "roll", "tin", "tube", "el", "stange", "stangen"),
)

_NUMBER = r"(?:(?:\d+ ?)?(?:\d+/\d+|[¼½¾])|\d+(?: 000)+|\d+(?:[.,]\d+)?)"
_TIMES = "[x\N{MULTIPLICATION SIGN}]"


def _clear_amount(unit: str) -> str:
    """Return a pattern for a number with a unit or an "x", such as "2 x 5 dl"."""
    part = rf"{_NUMBER}(?: ?{unit})?"
    return (
        rf"(?:{part} ?{_TIMES}(?: ?{part})?"
        rf"|{_TIMES} ?{part}(?: ?{_TIMES})?"
        rf"|{_NUMBER} ?{unit})"
    )


def _one_or_two(amount: str) -> str:
    """Return a pattern that also matches two in a row, such as "2 st 5 dl"."""
    return rf"{amount}(?: {amount})?"


_UNIT = rf"(?:{'|'.join(UNITS)})\.?"
_NAME_UNIT = rf"(?:{'|'.join(UNITS_THAT_START_NAMES)})"
_UNIT_FIRST = rf"(?:{_UNIT}(?: of)?|{_NAME_UNIT} of)"
_UNIT_LAST = rf"(?:{_UNIT}|{_NAME_UNIT})"

_FIRST = _one_or_two(rf"(?:{_clear_amount(_UNIT_FIRST)}|{_NUMBER})")
_LAST = _one_or_two(_clear_amount(_UNIT_LAST))
_ONLY = _one_or_two(rf"(?:{_clear_amount(_UNIT_LAST)}|{_NUMBER})")

ONLY_AMOUNT = re.compile(_ONLY)
# In "3 % milk", the number is not an amount.
AMOUNT_FIRST = re.compile(rf"(?P<amount>{_FIRST}) (?!%)(?P<product>.+)")
# A number alone can be part of the name here, as in "omega 3".
AMOUNT_LAST = re.compile(rf"(?P<product>.+?) (?P<amount>{_LAST})")

_SEPARATOR = rf"[ {re.escape(HYPHENS)}]"
SEPARATORS_IN_NUMBERS = re.compile(rf"(?<=\d){_SEPARATOR}+(?=\d)")
OTHER_SEPARATORS = re.compile(rf"(?<!\d){_SEPARATOR}|{_SEPARATOR}(?!\d)")

AMOUNT_PART = re.compile(rf"{_NUMBER}|{_TIMES}|[^\W\d]+")

# Mostly in loan words, where people mix them up: "crème", "créme", "creme". Other
# marks make letters of their own, as in "får" and "far", and are kept.
# Only on vowels, since on others they can make letters of their own too, as in "ś".
IGNORED_ACCENTS = re.compile(
    "(?<=[aeiouAEIOU])[\N{COMBINING ACUTE ACCENT}\N{COMBINING GRAVE ACCENT}"
    "\N{COMBINING CIRCUMFLEX ACCENT}]+"
)


# Lists are read again at each change, mostly with the same items.
@lru_cache(maxsize=4096)
def product_key(item: str) -> str:
    """
    Return a key that is the same for all forms of a product.

    It is only for comparing and sorting, and is never shown. Spellings that merely
    look alike have different keys.
    """
    text = _cleaned(item)
    product, _ = _split(text)
    # Between numbers something has to be left, since "1-2" is not "12".
    product = SEPARATORS_IN_NUMBERS.sub(" ", product)
    # An item with nothing but stray characters is left as it is.
    return OTHER_SEPARATORS.sub("", product) or text


@lru_cache(maxsize=4096)
def amount_key(item: str) -> tuple[str, ...]:
    """
    Return a key that is the same for all forms of an amount, empty if there is none.

    Units are compared as they are written, so "1 l" and "10 dl" are different.
    """
    _, amounts = _split(_cleaned(item))
    key: list[str] = []
    for amount in amounts:
        parts = [
            _cleaned_part(part) for part in AMOUNT_PART.findall(amount) if part != "of"
        ]
        # "x2", "2x" and "2" are the same. In "2 x 5 dl", the "x" matters.
        if parts[0] == "x":
            del parts[0]
        if parts[-1] == "x":
            del parts[-1]
        key += parts
    return tuple(key)


def _cleaned_part(part: str) -> str:
    """Return a number, a unit or an "x" in the form used for comparing."""
    for character, fraction in FRACTIONS.items():
        part = part.replace(character, f" {fraction}")
    part = part.replace(" 000", "000").replace(",", ".")
    return " ".join(part.replace("\N{MULTIPLICATION SIGN}", "x").split())


def _cleaned(item: str) -> str:
    """Return the text of an item, regardless of capitals, encoding and some accents."""
    return without_ignored_accents(item).casefold()


def without_ignored_accents(text: str) -> str:
    """Return text without the accents that people mix up, in its usual encoding."""
    text = IGNORED_ACCENTS.sub("", unicodedata.normalize("NFD", text))
    return unicodedata.normalize("NFC", text)


def _split(text: str) -> tuple[str, list[str]]:
    """Return the product and the clear amounts, unless there is only an amount."""
    words = text.replace("?", " ").split()
    # A hyphen on its own is stray. Others matter for what is an amount: "3-grain".
    product = " ".join(word for word in words if word.strip(HYPHENS))
    amounts = []
    for pattern in (AMOUNT_FIRST, AMOUNT_LAST):
        if ONLY_AMOUNT.fullmatch(product):
            break
        if match := pattern.fullmatch(product):
            product = match["product"]
            amounts.append(match["amount"])
    return product, amounts
