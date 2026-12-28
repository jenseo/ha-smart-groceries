"""Common products are known in the suggested sections from the start."""

import json
from collections import defaultdict
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from homeassistant.config_entries import ConfigSubentry
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_groceries import common_products
from custom_components.smart_groceries.const import DOMAIN
from custom_components.smart_groceries.products import product_key
from custom_components.smart_groceries.sections import LANGUAGES, SUGGESTED_SECTIONS

from .helpers import add, choose_ai, correct, items, link, sort, suggest

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.usefixtures("todo_list")


async def set_up_store(
    hass: HomeAssistant, *sections: str, language: str = "en"
) -> MockConfigEntry:
    """Set up a new store with these sections."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Smart Groceries",
        subentries_data=[
            {
                "subentry_id": "new-shop",
                "subentry_type": "store",
                "title": "New Shop",
                "unique_id": None,
                "data": {
                    "language": language,
                    "sections": [{"id": name, "name": name} for name in sections],
                },
            }
        ],
    )
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    return entry


async def test_a_new_store_knows_common_products(hass: HomeAssistant) -> None:
    """Without AI or corrections, also with an amount or in plural."""
    await set_up_store(hass, "Fruit and vegetables", "Bread", "Dairy")
    await add(hass, "candles", "Milk 2 l", "bread", "tomatoes", "tomato")

    await sort(hass, None)

    assert await items(hass) == ["tomato", "tomatoes", "bread", "Milk 2 l", "candles"]


async def test_a_correction_counts_before_what_is_common(hass: HomeAssistant) -> None:
    """Also a correction to "Other"."""
    await set_up_store(hass, "Bread", "Dairy", "Frozen")
    await add(hass, "milk", "cheese", "bread")

    await correct(hass, "bread", "Frozen", "New Shop")
    await correct(hass, "milk", "Other", "New Shop")
    await sort(hass, None)

    assert await items(hass) == ["cheese", "bread", "milk"]


async def test_the_ai_is_not_asked_about_common_products(hass: HomeAssistant) -> None:
    """Only about those the store does not know, so that it costs less."""
    ai = await choose_ai(hass, await set_up_store(hass, "Dairy"))
    await add(hass, "milk", "apples", "birthday present")

    await suggest(hass, None)

    # The store has no section for apples, so nothing is known about them.
    assert ai.asked_about == [["apples", "birthday present"]]


async def test_what_the_ai_said_before_counts_before_what_is_common(
    hass: HomeAssistant,
) -> None:
    """So that nothing moves in a store where the AI has already been asked."""
    entry = await set_up_store(hass, "Fridge", "Bread")
    ai = await choose_ai(hass, entry)
    ai.sections = {"milk": "Bread", "cheese": "Fridge"}
    await add(hass, "cheese", "milk")
    await suggest(hass, None)
    store = entry.subentries["new-shop"]
    fridge, bread = store.data["sections"]

    hass.config_entries.async_update_subentry(
        entry,
        store,
        data={**store.data, "sections": [bread, fridge | {"name": "Dairy"}]},
    )
    await hass.async_block_till_done()
    await sort(hass, None)

    assert await items(hass) == ["milk", "cheese"]


@pytest.mark.parametrize("name", ["Dairy and eggs", "Pharmacy", "Mejeri"])
async def test_a_section_with_another_name_gets_no_common_products(
    hass: HomeAssistant, name: str
) -> None:
    """It can have become something else, so its products are under "Other"."""
    await set_up_store(hass, name, "Bread")
    await add(hass, "milk", "bread", "apples")

    await sort(hass, None)

    assert await items(hass) == ["bread", "apples", "milk"]


async def test_capitals_in_the_name_of_a_section_do_not_matter(
    hass: HomeAssistant,
) -> None:
    """As when names are compared in the setup screens."""
    await set_up_store(hass, "DAIRY", "Bread")
    await add(hass, "bread", "milk")

    await sort(hass, None)

    assert await items(hass) == ["milk", "bread"]


@pytest.mark.parametrize(
    ("language", "sections", "expected"),
    [
        ("sv", ("Mejeri", "Bröd"), ["mjölk", "rågbröd", "bread", "milk"]),
        ("de", ("Brot und Backwaren", "Milchprodukte"), ["Roggenbrot", "Milch"]),
        ("nl", ("Brood en gebak", "Zuivel"), ["roggebrood", "melk"]),
        ("fr", ("Pain et viennoiseries", "Produits laitiers"), ["baguette", "lait"]),
        ("it", ("Pane e prodotti da forno", "Latticini"), ["pane", "latte"]),
        ("es", ("Panadería", "Lácteos y huevos"), ["pan", "leche"]),
        ("pl", ("Pieczywo", "Nabiał"), ["bułki", "mleko"]),
        # Words change after an amount.
        ("pl", ("Owoce i warzywa", "Nabiał"), ["1 kg pomidorów", "2 l mleka"]),
        # There is no translation, so the suggested sections are in English too.
        ("cy", ("Dairy", "Bread"), ["milk", "bread", "mjölk", "rågbröd"]),
    ],
)
async def test_common_products_are_in_the_language_of_the_store(
    hass: HomeAssistant, language: str, sections: tuple[str, ...], expected: list[str]
) -> None:
    """The same language as its suggested sections."""
    await set_up_store(hass, *sections, language=language)
    await add(hass, *reversed(expected))

    await sort(hass, None)

    assert await items(hass) == expected


@pytest.mark.parametrize(
    ("language", "expected"),
    [("de", ["1 Tube Senf", "Brot"]), ("en", ["Brot", "1 Tube Senf"])],
)
async def test_units_follow_the_language_of_home_assistant(
    hass: HomeAssistant, language: str, expected: list[str]
) -> None:
    """Not that of the store, since products are shared by all stores."""
    hass.config.language = language
    await set_up_store(hass, "Vorräte", "Brot und Backwaren", language="de")
    await add(hass, "Brot", "1 Tube Senf")

    await sort(hass, None)

    assert await items(hass) == expected


async def test_a_spelling_linked_to_a_common_product_gets_its_section(
    hass: HomeAssistant,
) -> None:
    """As with what is corrected."""
    await set_up_store(hass, "Dairy", "Bread")
    await add(hass, "bread", "moo juice")

    await link(hass, "moo juice", "milk")
    await sort(hass, None)

    assert await items(hass) == ["moo juice", "bread"]


async def test_a_spelling_the_ai_suggested_gets_the_section_of_a_common_product(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Spellings apply in all stores, also where the AI was not asked."""
    ai = await choose_ai(hass, stores)
    ai.spellings = {"yoghrt": "yoghurt"}
    await add(hass, "bread", "yoghrt", "yoghurt")
    await suggest(hass, "Market")
    hass.config_entries.async_add_subentry(
        stores,
        ConfigSubentry(
            data=MappingProxyType(
                {"language": "en", "sections": [{"id": "new", "name": "Dairy"}]}
            ),
            subentry_type="store",
            title="New Shop",
            unique_id=None,
        ),
    )
    await hass.async_block_till_done()

    await sort(hass, "New Shop")

    assert await items(hass) == ["yoghrt", "yoghurt", "bread"]


def names_in(language: str) -> dict[str, list[str]]:
    """Return the names of the common products in a language."""
    return json.loads(Path(common_products.FOLDER, f"{language}.json").read_text())


def products_by_section() -> dict[str, list[str]]:
    """Return the keys of the common products in each suggested section."""
    return json.loads(Path(common_products.FOLDER, "sections.json").read_text())


@pytest.mark.parametrize("language", LANGUAGES)
def test_each_common_product_has_a_section_and_names(language: str) -> None:
    """So that a new language is not missing any, and none is misspelled."""
    sections = products_by_section()
    products = [product for keys in sections.values() for product in keys]

    assert set(sections) == set(SUGGESTED_SECTIONS)
    assert sorted(products) == sorted(names_in(language))
    assert all(names_in(language).values())


@pytest.mark.parametrize("language", LANGUAGES)
def test_each_name_is_only_given_once(language: str) -> None:
    """
    Of two products with the same name, it would be chance which section counts.

    Spellings that cleanup makes the same are not needed either.
    """
    names = defaultdict(list)
    for product_names in names_in(language).values():
        for name in product_names:
            names[product_key(name, language)].append(name)

    assert [same for same in names.values() if len(same) > 1] == []
