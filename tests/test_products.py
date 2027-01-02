"""Recognising the same product in different forms."""

import json
from pathlib import Path

import pytest

from custom_components.smart_groceries import common_products
from custom_components.smart_groceries.products import (
    amount_key,
    product_key,
    times,
)
from custom_components.smart_groceries.sections import LANGUAGES


def names_by_section(language: str) -> list[list[str]]:
    """Return the names of the common products in each section, in a language."""
    sections, names = (
        json.loads(Path(common_products.FOLDER, f"{file}.json").read_text())
        for file in ("sections", language)
    )
    return [
        [name for product in products for name in names[product]]
        for products in sections.values()
    ]


@pytest.mark.parametrize(
    ("item", "product"),
    [
        ("Milk", "milk"),
        ("  oat   milk ", "oat milk"),
        ("oatmilk", "oat milk"),
        ("oat-milk", "oat milk"),
        ("oat\N{EN DASH}milk", "oat milk"),
        ("- milk", "milk"),
        ("milk?", "milk"),
        ("milk ??", "milk"),
        ("? milk", "milk"),
        ("A\N{COMBINING RING ABOVE}l", "ål"),
        ("créme fraiche", "creme fraiche"),
        ("crème fraiche", "creme fraiche"),
        ("Crème Fraîche", "creme fraiche"),
        ("purée", "puree"),
        ("ÀÁÂ ÈÉÊ ÌÍÎ ÒÓÔ ÙÚÛ", "aaa eee iii ooo uuu"),
        ("cre\N{COMBINING GRAVE ACCENT}me", "creme"),
        ("goat\N{RIGHT SINGLE QUOTATION MARK}s cheese", "goat's cheese"),
    ],
)
def test_form_does_not_matter(item: str, product: str) -> None:
    """
    Capitals, spaces, hyphens, stray question marks and some accents are ignored.

    Acute, grave and circumflex accents are mostly in loan words, where people mix
    them up.
    """
    assert product_key(item, "en") == product_key(product, "en")


@pytest.mark.parametrize(
    ("item", "other"),
    [
        ("mjöl", "mjölk"),
        ("tomat", "tomater"),
        ("mal", "mål"),
        ("far", "får"),
        ("far", "fär"),
        ("mjol", "mjöl"),
        ("muller", "müller"),
        ("pina", "piña"),
        ("facade", "façade"),
        ("sol", "śol"),
        ("kon", "koń"),
        ("?", "-"),
    ],
)
def test_similar_spellings_are_different_products(item: str, other: str) -> None:
    """Looking alike is never enough, and letters of their own are not accents."""
    assert product_key(item, "en") != product_key(other, "en")


@pytest.mark.parametrize(
    ("item", "product"),
    [
        ("Milk", "milk"),
        ("milk 2 l", "milk"),
        ("2 milk", "milk"),
        ("cream 2 x 5 dl", "cream"),
        ("7up", "7up"),
        ("nappies 1 - 2", "nappies 1-2"),
        ("3-grain bread", "3-grain bread"),
    ],
)
def test_typical_items(item: str, product: str) -> None:
    """The difference between an amount and a number in a name."""
    assert product_key(item, "en") == product_key(product, "en")


@pytest.mark.parametrize(
    ("item", "product"),
    [
        # Ways to write a number
        ("milk 1.5 l", "milk"),
        ("mjölk 1,5 l", "mjölk"),
        ("½ cucumber", "cucumber"),
        ("1 1/2 cucumber", "cucumber"),
        ("milk x2", "milk"),
        ("2x milk", "milk"),
        ("2 x 500g flour", "flour"),
        ("milk 2x", "milk"),
        ("milk 6 x 2", "milk"),
        ("2 omega 3", "omega 3"),
        ("omega 3 500 mg", "omega 3"),
        # Together with other stray characters
        ("milk 2 l?", "milk"),
        ("Milk - 2 L", "milk"),
        ("2 7up", "7up"),
        ("2 milk 5 dl", "milk"),
        # Words that only look like units. "Glass" is Swedish for ice cream.
        ("2 large eggs", "large eggs"),
        ("2 glass", "glass"),
        ("1 can opener", "can opener"),
        ("1 bottle opener", "bottle opener"),
        ("2 pack choi", "pack choi"),
        ("2 cup noodles", "cup noodles"),
        ("1 can of tomatoes", "tomatoes"),
        ("tomatoes 1 can", "tomatoes"),
        # Two amounts next to each other
        ("2 cans 400 g tomatoes", "tomatoes"),
        ("grädde 2 st 5 dl", "grädde"),
        ("flour 1 000 g", "flour"),
        # English units
        ("500g flour", "flour"),
        ("flour 2 kg", "flour"),
        ("2 lbs potatoes", "potatoes"),
        ("orange juice 64 fl oz", "orange juice"),
        ("2 cans of tomatoes", "tomatoes"),
        ("1 dozen eggs", "eggs"),
        ("gum 3 packs", "gum"),
        ("2 lb. beef", "beef"),
        ("sugar 2 tablespoons", "sugar"),
        ("2 cloves garlic", "garlic"),
        ("2 loaves of bread", "bread"),
        # Swedish units
        ("2 st. gurka", "gurka"),
        ("2 ltr mjölk", "mjölk"),
        ("500 gr mjöl", "mjöl"),
        ("jord 2 säckar", "jord"),
        ("3 backar läsk", "läsk"),
        ("ost 3 hg", "ost"),
        ("ägg 12 st", "ägg"),
        ("2 förp smör", "smör"),
        ("1 påse chips", "chips"),
        ("krossade tomater 2 burkar", "krossade tomater"),
        ("3 flaskor vatten", "vatten"),
        # German units
        ("2 Dosen Tomaten", "Tomaten"),
        ("1 Dose Tomaten", "Tomaten"),
        ("Tomaten 2 Dosen", "Tomaten"),
        ("1 Glas Gurken", "Gurken"),
        ("2 Gläser Honig", "Honig"),
        ("500 Gramm Mehl", "Mehl"),
        ("1 Pfund Kaffee", "Kaffee"),
        ("6 Flaschen Wasser", "Wasser"),
        ("1 Kasten Bier", "Bier"),
        ("3 Stück Butter", "Butter"),
        ("10 Stk. Eier", "Eier"),
        ("2 Pck. Vanillezucker", "Vanillezucker"),
        ("1 Päckchen Backpulver", "Backpulver"),
        ("2 Becher Sahne", "Sahne"),
        ("1 Bund Petersilie", "Petersilie"),
        ("2 Zehen Knoblauch", "Knoblauch"),
        ("1 Kopf Salat", "Salat"),
        ("1 Würfel Hefe", "Hefe"),
        ("2 Tüten Chips", "Chips"),
        ("1 Netz Orangen", "Orangen"),
        ("4 Scheiben Käse", "Käse"),
        ("2 TL Zimt", "Zimt"),
        ("Zucker 2 EL", "Zucker"),
        ("Senf 1 Tube", "Senf"),
        ("2 Tuben Senf", "Senf"),
        ("4 Zentiliter Rum", "Rum"),
        ("Lauch 2 Stangen", "Lauch"),
        # Words that only look like German units
        ("1 Dosenöffner", "Dosenöffner"),
        ("2 Glasreiniger", "Glasreiniger"),
        ("1 Kopfsalat", "Kopfsalat"),
        ("2 Stangen Sellerie", "Stangensellerie"),
        ("2 El Paso Tortillas", "El Paso Tortillas"),
        # Dutch units
        ("2 pakken melk", "melk"),
        ("1 blik tomaten", "tomaten"),
        ("3 flessen wijn", "wijn"),
        ("2 zakjes gist", "gist"),
        ("1 krop sla", "sla"),
        ("2 teentjes knoflook", "knoflook"),
        ("kaas 5 plakken", "kaas"),
        ("1 pond gehakt", "gehakt"),
        # French units
        ("2 bouteilles de lait", "lait"),
        ("1 boîte de thon", "thon"),
        ("1 pot de miel", "miel"),
        ("6 tranches de jambon", "jambon"),
        ("2 gousses d'ail", "ail"),
        ("1 douzaine d'œufs", "œufs"),
        ("farine 2 paquets", "farine"),
        ("2 cuillères à soupe d'huile", "huile"),
        ("1 tablette de chocolat", "chocolat"),
        # Italian units
        ("2 bottiglie di vino", "vino"),
        ("3 etti di prosciutto", "prosciutto"),
        ("1 chilo di patate", "patate"),
        ("1 pacco di pasta", "pasta"),
        ("2 lattine di birra", "birra"),
        ("uova 1 dozzina", "uova"),
        ("1 spicchio d'aglio", "aglio"),
        # Spanish units
        ("2 latas de atún", "atún"),
        ("1 docena de huevos", "huevos"),
        ("3 botes de garbanzos", "garbanzos"),
        ("leche 6 briks", "leche"),
        ("1 manojo de perejil", "perejil"),
        ("2 litros de leche", "leche"),
        ("tomates 4 unidades", "tomates"),
        # Polish units
        ("3 puszki pomidorów", "pomidorów"),
        ("2 opakowania makaronu", "makaronu"),
        ("6 butelek wody", "wody"),
        ("1 słoik miodu", "miodu"),
        ("5 słoików dżemu", "dżemu"),
        ("jajka 10 szt.", "jajka"),
        ("2 ząbki czosnku", "czosnku"),
        ("20 dag szynki", "szynki"),
        # Words that only look like such units
        ("2 plastry", "plastry"),
        ("2 worki na śmieci", "worki na śmieci"),
        ("2 kostki rosołowe", "kostki rosołowe"),
        ("2 pot noodles", "pot noodles"),
        ("1 pak choi", "pak choi"),
        ("2 chili", "chili"),
        ("1 boîte à lunch", "boîte à lunch"),
        ("2 tablettes lave-vaisselle", "tablettes lave-vaisselle"),
        ("2 sacs poubelle", "sacs poubelle"),
        ("2 fette biscottate", "fette biscottate"),
        ("2 bolsas de basura", "bolsas de basura"),
        # Small words between the unit and the product
        ("2 kg de tomates", "tomates"),
        ("500 g di farina", "farina"),
        ("1 l d'eau", "eau"),
        ("1 l d' eau", "eau"),
        ("1 l d\N{RIGHT SINGLE QUOTATION MARK}eau", "eau"),
        ("1 can de tomates", "tomates"),
        ("2 cans of 400 g de tomates", "tomates"),
        # The same words in names
        ("pommes de terre 1 kg", "pommes de terre"),
        ("2 pommes de terre", "pommes de terre"),
        ("1 l huile d'olive", "huile d'olive"),
        ("2 dl dill", "dill"),
        ("2 De Cecco", "De Cecco"),
        ("2 di", "di"),
    ],
)
def test_clear_amounts_are_ignored(item: str, product: str) -> None:
    """A separate number is an amount first, and last if it has a unit or an "x"."""
    assert product_key(item, "en") == product_key(product, "en")


@pytest.mark.parametrize(
    ("item", "other"),
    [
        ("7up", "up"),
        ("3-grain bread", "grain bread"),
        ("milk 3%", "milk"),
        ("3 % milk", "milk"),
        ("omega3", "omega"),
        # A last number without a unit can be part of the name
        ("omega 3", "omega 6"),
        ("2 omega 3", "omega"),
        ("omega 3 500 mg", "omega 6 500 mg"),
        ("vitamin B 12", "vitamin B 6"),
        ("milk 2", "milk"),
        ("2", "3"),
        ("2", "2 l"),
        ("2 l", "l"),
        ("2 cans", "cans"),
        ("2 x 5 dl", "x"),
        ("2 l 5 dl", "5 dl"),
        # These would look the same without spaces and hyphens
        ("nappies 1-2", "nappies 12"),
        ("eggs 1 2", "eggs 12"),
    ],
)
def test_other_numbers_are_kept(item: str, other: str) -> None:
    """Numbers inside names, and items that are only an amount, are left alone."""
    assert product_key(item, "en") != product_key(other, "en")


@pytest.mark.parametrize(
    ("item", "other"),
    [
        ("milk", "Milk?"),
        ("milk 2 l", "2 L milk"),
        ("milk 2 l", "Milk - 2l"),
        ("mjölk 1,5 l", "mjölk 1.5 l"),
        ("flour 1 000 g", "flour 1000 g"),
        ("2 milk", "milk x2"),
        ("2x milk", "milk x 2"),
        ("cream 2 x 5 dl", "2\N{MULTIPLICATION SIGN}5dl cream"),
        ("2 cans of tomatoes", "tomatoes 2 cans"),
        ("2 kg de tomates", "tomates 2 kg"),
        ("1 l d'eau", "eau 1 l"),
        ("2 lb. beef", "beef 2 lb"),
        ("2 milk 5 dl", "2 5 dl milk"),
        ("\N{VULGAR FRACTION ONE HALF} cucumber", "1/2 cucumber"),
        ("milk 1\N{VULGAR FRACTION ONE HALF} l", "milk 1 1/2 l"),
        ("milk 1 \N{VULGAR FRACTION ONE HALF} l", "milk 1 1/2 l"),
        # Neither has an amount
        ("omega 3", "omega 6"),
        ("milk 3%", "milk"),
        ("2", "milk"),
    ],
)
def test_form_of_an_amount_does_not_matter(item: str, other: str) -> None:
    """The same amount can be first or last, and written in different ways."""
    assert amount_key(item, "en") == amount_key(other, "en")


@pytest.mark.parametrize(
    ("item", "other"),
    [
        ("milk", "1 milk"),
        ("milk 1 l", "milk 2 l"),
        ("milk 2 l", "milk 2 dl"),
        ("milk 2 l", "2 milk"),
        ("cream 2 x 5 dl", "cream 5 dl"),
        # These would look the same without spaces
        ("2 500 g flour", "2500 g flour"),
        ("1 1/2 cucumber", "11/2 cucumber"),
        # Units are not converted or translated
        ("milk 10 dl", "milk 1 l"),
        ("milk 2 l", "milk 2 litres"),
    ],
)
def test_different_amounts(item: str, other: str) -> None:
    """When in doubt amounts are different, so that nothing is left out."""
    assert amount_key(item, "en") != amount_key(other, "en")


@pytest.mark.parametrize(
    ("language", "item", "product"),
    [
        ("de", "1 Tube Senf", "Senf"),
        ("de", "1 Pack Butter", "Butter"),
        ("de", "2 Box Erdbeeren", "Erdbeeren"),
        ("de", "2 EL Zucker", "Zucker"),
        ("de", "2 Dosen Tomaten", "Tomaten"),
        ("de", "1 can opener", "can opener"),
        ("nl", "1 pak melk", "melk"),
        ("nl", "1 pot jam", "jam"),
        ("nl", "1 tube tandpasta", "tandpasta"),
        ("nl", "2 el olie", "olie"),
        ("fr", "1 pot miel", "miel"),
        ("en", "1 pot noodle", "pot noodle"),
        ("sv", "1 back läsk", "läsk"),
        ("sv", "1 can opener", "can opener"),
        ("sv", "1 tube socks", "tube socks"),
        ("en", "1 tube socks", "tube socks"),
        ("en", "2 pack choi", "pack choi"),
        ("en", "2 back bacon", "back bacon"),
        # There is no translation, so only what all languages share counts.
        ("cy", "1 tube socks", "tube socks"),
        ("cy", "2 cans of tomatoes", "tomatoes"),
    ],
)
def test_some_units_only_count_in_one_language(
    language: str, item: str, product: str
) -> None:
    """In others they can be the start of a product's name."""
    assert product_key(item, language) == product_key(product, language)


def test_an_amount_with_a_unit_of_one_language() -> None:
    """The amount is not lost, so that nothing with another amount is removed."""
    assert amount_key("1 Tube Senf", "de") == amount_key("Senf 1 Tube", "de")
    assert amount_key("1 Tube Senf", "de") != amount_key("Senf", "de")


@pytest.mark.parametrize("language", LANGUAGES)
def test_an_amount_does_not_move_a_common_product(language: str) -> None:
    """
    Whatever language Home Assistant is in, a unit is not taken from its name.

    What is left can be a product in the same section, as "atún" is for "latas de
    atún". "Rolls" is both a product and a unit, so "2 rolls" is only an amount.
    """
    moved = {
        (system, name)
        for system in LANGUAGES
        for names in names_by_section(language)
        for known in [{product_key(name, system) for name in names}]
        for name in names
        if product_key(f"2 {name}", system) not in known
    }

    assert moved - {(system, "rolls") for system in LANGUAGES} == set()


@pytest.mark.parametrize(
    ("item", "count", "combined"),
    [
        ("500 g minced meat", 2, "2 x 500 g minced meat"),
        ("Minced meat 500 g", 3, "Minced meat 3 x 500 g"),
        ("2 cans of tomatoes", 2, "2 x 2 cans of tomatoes"),
        ("1,5 l milk", 2, "2 x 1,5 l milk"),
        ("½ lemon", 2, "2 x ½ lemon"),
        # A number alone, or of packs, is counted up instead.
        ("2 avocados", 2, "4 avocados"),
        ("milk x2", 2, "milk x4"),
        ("2 x 5 dl cream", 2, "4 x 5 dl cream"),
        # Not the number in the name.
        ("omega 3 2 x 60 g", 2, "omega 3 4 x 60 g"),
        ("7up 1 l", 2, "7up 2 x 1 l"),
    ],
)
def test_an_amount_can_be_bought_several_times(
    item: str, count: int, combined: str
) -> None:
    """The rest is as it was written, and it is still the same product."""
    assert times(item, count, "en") == combined
    assert product_key(combined, "en") == product_key(item, "en")
