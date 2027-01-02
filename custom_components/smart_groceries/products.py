"""Recognising which product an item is."""

import re
import unicodedata
from functools import lru_cache
from typing import NamedTuple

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
    # Dutch. Names are written as one word here too.
    *("pond", "ons", "eetlepel", "eetlepels", "theelepel", "theelepels"),
    *("stuk", "stuks", "plak", "plakken", "plakje", "plakjes", "sneetje", "sneetjes"),
    *("pakken", "pakje", "pakjes", "zak", "zakken", "zakje", "zakjes"),
    *("blik", "blikken", "blikje", "blikjes", "fles", "flessen", "flesje", "flesjes"),
    *("doos", "dozen", "doosje", "doosjes", "potje", "potjes", "potten"),
    *("bakje", "bakjes", "kuipje", "kuipjes", "krat", "kratten", "beker", "bekers"),
    *("bos", "bosje", "bosjes", "tros", "trossen", "krop", "kroppen", "netje"),
    *("teentje", "teentjes", "tenen", "rol", "reep", "repen"),
    # French. Units and names are often the same word, as in "sac poubelle" and
    # "filet de poulet", so those are left out.
    *("gramme", "grammes", "kilogramme", "kilogrammes", "pincée", "pincées"),
    *("cuillère à soupe", "cuillères à soupe", "cuillère à café", "cuillères à café"),
    *("pièce", "pièces", "tranche", "tranches", "douzaine", "douzaines"),
    *("bouteille", "bouteilles", "canette", "canettes", "brique", "briques"),
    *("paquet", "paquets", "sachet", "sachets", "barquette", "barquettes"),
    *("bocal", "bocaux", "bouquet", "bouquets", "botte", "bottes"),
    *("gousse", "gousses", "rouleau", "rouleaux"),
    # Italian. "Chili", for kilos, is left out, since "2 chili" is mostly the vegetable.
    *("grammo", "grammi", "chilo", "chilogrammo", "chilogrammi", "etto", "etti"),
    *("litro", "litri", "cucchiaio", "cucchiai", "cucchiaino", "cucchiaini"),
    *("pezzo", "pezzi", "dozzina", "dozzine", "pacco", "pacchi", "pacchetto"),
    *("pacchetti", "confezione", "confezioni", "bottiglia", "bottiglie"),
    *("lattina", "lattine", "scatola", "scatole", "scatoletta", "scatolette"),
    *("barattolo", "barattoli", "vasetto", "vasetti", "vaschetta", "vaschette"),
    *("cassa", "casse", "mazzo", "mazzi", "mazzetto", "mazzetti", "cespo", "cespi"),
    *("spicchio", "spicchi", "rotolo", "rotoli"),
    # Spanish. "Bolsa", "barra" and "rollo" are left out, as in "bolsa de basura".
    *("gramo", "gramos", "kilogramo", "kilogramos", "litros", "pizca"),
    *("cucharada", "cucharadas", "cucharadita", "cucharaditas"),
    *("unidad", "unidades", "ud", "uds", "pieza", "piezas", "docena", "docenas"),
    *("paquete", "paquetes", "botella", "botellas", "lata", "latas", "bote", "botes"),
    *("tarro", "tarros", "brik", "briks", "caja", "cajas", "bandeja", "bandejas"),
    *("sobre", "sobres", "garrafa", "garrafas", "malla", "mallas"),
    *("manojo", "manojos", "diente", "dientes", "loncha", "lonchas"),
    *("rebanada", "rebanadas", "rodaja", "rodajas"),
    # Polish, in the forms used after different numbers. "Plastry", "worki" and "kostki"
    # are left out, since they are also plasters, bin bags and stock cubes.
    *("gramy", "gramów", "kilogramy", "kilogramów", "dag", "deko"),
    *("litr", "litry", "litrów", "tuzin", "szt", "sztuka", "sztuki", "sztuk"),
    *("łyżka", "łyżki", "łyżek", "łyżeczka", "łyżeczki", "łyżeczek"),
    *("opakowanie", "opakowania", "opakowań", "paczka", "paczki", "paczek"),
    *("puszka", "puszki", "puszek", "butelka", "butelki", "butelek"),
    *("słoik", "słoiki", "słoików", "kartony", "kartonów"),
    *("zgrzewka", "zgrzewki", "zgrzewek", "skrzynka", "skrzynki", "skrzynek"),
    *("tubka", "tubki", "tubek", "rolka", "rolki", "rolek"),
    *("tabliczka", "tabliczki", "tabliczek", "bochenek", "bochenki", "bochenków"),
    *("kromka", "kromki", "kromek", "plasterek", "plasterki", "plasterków"),
    *("pęczek", "pęczki", "pęczków", "główka", "główki", "główek"),
    *("ząbek", "ząbki", "ząbków"),
)

# Before a product these need a linking word, such as "of", since they can also be the
# start of its name: "1 can of tomatoes", but "1 can opener". "Back" is Swedish for
# crate, but starts "back bacon". "EL" is German for tablespoon, but "El Paso" is a
# brand. "Stangen" is German for sticks, but "Stangen Sellerie" is celery, while
# "Sellerie" is mostly celeriac. "Pak" is Dutch for pack, but starts "pak choi", and
# "pot" is one in Dutch and French, but starts "pot noodles". Some start names in their
# own language: "boîte à lunch", "tablettes lave-vaisselle" and "fette biscottate".
UNITS_THAT_START_NAMES = (
    *("back", "bag", "bottle", "box", "can", "carton", "cup", "jar", "loaf"),
    *("pack", "roll", "tin", "tube", "el", "stange", "stangen"),
    *("pak", "pot", "pots", "boîte", "boîtes", "tablette", "tablettes"),
    *("fetta", "fette", "busta", "buste", "sacchetto", "sacchetti"),
    *("tableta", "tabletas"),
)

UNITS_IN_ONE_LANGUAGE = {
    "de": ("box", "el", "pack", "tube"),
    "fr": ("pot", "pots"),
    # Not in "pak choi", which is sold there under that name too.
    "nl": ("el", "pak(?! cho[iï])", "pot", "tube"),
    "sv": ("back",),
}
"""
Those of the above that need no linking word when Home Assistant is in this language,
since they only start names in others: "1 Tube Senf" in German, but "1 tube socks".
"""

LINKING_WORDS = ("of", "de", "di", "d'")
"""
Small words between a unit and a product, as in "2 cans of tomatoes".

They count in all languages at once, like the units. After the last, no space is needed.
"""

_NUMBER = r"(?:(?:\d+ ?)?(?:\d+/\d+|[¼½¾])|\d+(?: 000)+|\d+(?:[.,]\d+)?)"
_TIMES = "[x\N{MULTIPLICATION SIGN}]"


# Mostly in loan words, where people mix them up: "crème", "créme", "creme". Other
# marks make letters of their own, as in "får" and "far", and are kept.
# Only on vowels, since on others they can make letters of their own too, as in "ś".
IGNORED_ACCENTS = re.compile(
    "(?<=[aeiouAEIOU])[\N{COMBINING ACUTE ACCENT}\N{COMBINING GRAVE ACCENT}"
    "\N{COMBINING CIRCUMFLEX ACCENT}]+"
)


def with_usual_characters(text: str) -> str:
    """
    Return text without the accents that people mix up, in its usual encoding.

    Apostrophes are straight, since phones often make them curly.
    """
    text = text.replace("\N{RIGHT SINGLE QUOTATION MARK}", "'")
    text = IGNORED_ACCENTS.sub("", unicodedata.normalize("NFD", text))
    return unicodedata.normalize("NFC", text)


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


class _Patterns(NamedTuple):
    """Where an amount can be in an item."""

    only: re.Pattern[str]
    first: re.Pattern[str]
    last: re.Pattern[str]


def _patterns_with(units_in_language: tuple[str, ...]) -> _Patterns:
    """Return the patterns with the units that only count in one language."""
    # Items are compared without the accents that people mix up.
    units = with_usual_characters("|".join(UNITS + units_in_language))
    unit = rf"(?:{units})\.?"
    name_unit = rf"(?:{with_usual_characters('|'.join(UNITS_THAT_START_NAMES))})"
    linking_word = rf"(?: (?:{'|'.join(LINKING_WORDS)}))"
    unit_first = rf"(?:{unit}{linking_word}?|{name_unit}{linking_word})"
    unit_last = rf"(?:{unit}|{name_unit})"

    first = _one_or_two(rf"(?:{_clear_amount(unit_first)}|{_NUMBER})")
    last = _one_or_two(_clear_amount(unit_last))
    only = _one_or_two(rf"(?:{_clear_amount(unit_last)}|{_NUMBER})")
    return _Patterns(
        only=re.compile(only),
        # In "3 % milk", the number is not an amount.
        first=re.compile(rf"(?P<amount>{first})(?: |(?<= d'))(?!%)(?P<product>.+)"),
        # A number alone can be part of the name here, as in "omega 3".
        last=re.compile(rf"(?P<product>.+?) (?P<amount>{last})"),
    )


_SHARED_PATTERNS = _patterns_with(())
_PATTERNS = {
    language: _patterns_with(units) for language, units in UNITS_IN_ONE_LANGUAGE.items()
}

_SEPARATOR = rf"[ {re.escape(HYPHENS)}]"
SEPARATORS_IN_NUMBERS = re.compile(rf"(?<=\d){_SEPARATOR}+(?=\d)")
OTHER_SEPARATORS = re.compile(rf"(?<!\d){_SEPARATOR}|{_SEPARATOR}(?!\d)")

AMOUNT_PART = re.compile(rf"{_NUMBER}|{_TIMES}|[^\W\d]+'?")


# Lists are read again at each change, mostly with the same items.
@lru_cache(maxsize=4096)
def product_key(item: str, language: str) -> str:
    """
    Return a key that is the same for all forms of a product.

    It is only for comparing and sorting, and is never shown. Spellings that merely
    look alike have different keys. The language is that of Home Assistant, since
    products are shared by all lists, stores and people.
    """
    text = _cleaned(item)
    product, _ = _split(text, language)
    # Between numbers something has to be left, since "1-2" is not "12".
    product = SEPARATORS_IN_NUMBERS.sub(" ", product)
    # An item with nothing but stray characters is left as it is.
    return OTHER_SEPARATORS.sub("", product) or text


@lru_cache(maxsize=4096)
def amount_key(item: str, language: str) -> tuple[str, ...]:
    """
    Return a key that is the same for all forms of an amount, empty if there is none.

    Units are compared as they are written, so "1 l" and "10 dl" are different.
    """
    _, amounts = _split(_cleaned(item), language)
    key: list[str] = []
    for amount in amounts:
        parts = [
            _cleaned_part(part)
            for part in AMOUNT_PART.findall(amount)
            if part not in LINKING_WORDS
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
    return with_usual_characters(item).casefold()


def _split(text: str, language: str) -> tuple[str, list[str]]:
    """Return the product and the clear amounts, unless there is only an amount."""
    words = text.replace("?", " ").split()
    # A hyphen on its own is stray. Others matter for what is an amount: "3-grain".
    product = " ".join(word for word in words if word.strip(HYPHENS))
    amounts = []
    patterns = _PATTERNS.get(language, _SHARED_PATTERNS)
    for pattern in (patterns.first, patterns.last):
        if patterns.only.fullmatch(product):
            break
        if match := pattern.fullmatch(product):
            product = match["product"]
            amounts.append(match["amount"])
    return product, amounts


def times(item: str, count: int, language: str) -> str:
    """
    Return an item with its amount bought several times, otherwise as it is written.

    A number alone, or of packs, is counted up, so that "2 avocados" twice is
    "4 avocados". Others get a number before them, as in "2 x 500 g minced meat".
    """
    product, amount = product_key(item, language), amount_key(item, language)
    number = amount[0] if amount else ""
    if number.isdecimal() and amount[1:2] in ((), ("x",)):
        wanted = (str(int(number) * count), *amount[1:])
        candidates = [
            f"{item[: match.start()]}{wanted[0]}{item[match.end() :]}"
            for match in re.finditer(r"\d+", item)
        ]
    else:
        wanted = (str(count), "x", *amount)
        candidates = [
            f"{item[: match.start()]}{count} x {item[match.start() :]}"
            for match in re.finditer(r"(?<!\S)\S", item)
        ]
    # The one that is recognised, since an item can have other numbers in its name.
    return next(
        (
            candidate
            for candidate in candidates
            if product_key(candidate, language) == product
            and amount_key(candidate, language) == wanted
        ),
        f"{count} x {item}",
    )
