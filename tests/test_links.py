"""Linking two spellings to the same product."""

from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.smart_groceries.const import DOMAIN

from .helpers import add, correct, items, link, message, restart, sort, unlink

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


@pytest.mark.usefixtures("stores")
async def test_a_linked_spelling_is_sorted_as_the_product_in_every_store(
    hass: HomeAssistant,
) -> None:
    """It does not matter how they are written, and the list keeps the user's text."""
    await correct(hass, "tomato", "Fruit and greens", store="Corner Shop")
    await correct(hass, "tomato", "Stalls", store="Market")
    await add(hass, "bread", "candles", "Tomatoes 2 kg", "tomato")

    await link(hass, "tomatoes?", "Tomato 500 g")

    await sort(hass, store="Corner Shop")
    assert await items(hass) == ["Tomatoes 2 kg", "tomato", "bread", "candles"]
    await sort(hass, store="Market")
    assert await items(hass) == ["Tomatoes 2 kg", "tomato", "bread", "candles"]


@pytest.mark.usefixtures("stores")
async def test_linked_spellings_end_up_together(hass: HomeAssistant) -> None:
    """Items are in alphabetical order by product, also when the section is unknown."""
    await add(hass, "aubergine", "candles", "eggplant", "fennel")

    await link(hass, "aubergine", "eggplant")
    await sort(hass)

    assert await items(hass) == ["candles", "aubergine", "eggplant", "fennel"]


@pytest.mark.usefixtures("stores")
async def test_the_section_of_the_product_linked_to_counts(
    hass: HomeAssistant,
) -> None:
    """Also when the other spelling was given its section later."""
    await correct(hass, "tomato", "Fruit and greens")
    await correct(hass, "tomatoes", "Dairy and eggs")
    await add(hass, "bread", "tomatoes", "tomato")

    await link(hass, "tomatoes", "tomato")
    await sort(hass)

    assert await items(hass) == ["tomatoes", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
async def test_a_section_only_the_linked_spelling_had_is_used_for_both(
    hass: HomeAssistant,
) -> None:
    """What was learned is not lost by linking."""
    await correct(hass, "tomatoes", "Fruit and greens")
    await add(hass, "bread", "tomatoes", "tomato")

    await link(hass, "tomatoes", "tomato")
    await sort(hass)

    assert await items(hass) == ["tomatoes", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    "links",
    [
        # The section comes from further away than the new link
        [("tomatos", "tomatoes"), ("tomatoes", "tomato")],
        # The new link replaces one that is older than the others
        [("love apple", "pomodoro"), ("tomatos", "tomato")],
    ],
)
async def test_a_new_link_does_not_move_the_product_linked_to(
    hass: HomeAssistant, links: list[tuple[str, str]]
) -> None:
    """Also when the product only has a section through an earlier link."""
    await correct(hass, "tomatos", "Fruit and greens")
    await correct(hass, "love apple", "Dairy and eggs")
    await add(hass, "bread", "love apple", "tomatos", "tomato")
    for spelling, product in links:
        await link(hass, spelling, product)

    await link(hass, "love apple", "tomato")
    await sort(hass)

    assert await items(hass) == ["love apple", "tomatos", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize("corrected", ["tomatoes", "tomato"])
async def test_a_correction_with_either_spelling_applies_to_both(
    hass: HomeAssistant, corrected: str
) -> None:
    """It replaces what either of them had before."""
    await correct(hass, "tomatoes", "Dairy and eggs")
    await correct(hass, "tomato", "Dairy and eggs")
    await link(hass, "tomatoes", "tomato")
    await add(hass, "bread", "tomatoes", "tomato")

    await correct(hass, corrected, "Fruit and greens")
    await sort(hass)

    assert await items(hass) == ["tomatoes", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    "links",
    [
        [("tomatoes", "tomato"), ("tomatos", "tomatoes")],
        [("tomatos", "tomatoes"), ("tomatoes", "tomato")],
    ],
)
async def test_a_spelling_can_be_linked_to_a_linked_spelling(
    hass: HomeAssistant, links: list[tuple[str, str]]
) -> None:
    """All of them are the same product, whichever link was made first."""
    await correct(hass, "tomato", "Fruit and greens")
    await correct(hass, "tomatoes", "Dairy and eggs")
    await add(hass, "bread", "tomatos", "tomatoes", "tomato")

    for spelling, product in links:
        await link(hass, spelling, product)
    await sort(hass)

    assert await items(hass) == ["tomatos", "tomatoes", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
async def test_a_new_link_replaces_the_earlier_one(hass: HomeAssistant) -> None:
    """The user can change their mind."""
    await add(hass, "oat drink", "bread", "apples")
    await link(hass, "oat drink", "bread")

    await link(hass, "oat drink", "milk")
    await sort(hass)

    assert await items(hass) == ["apples", "bread", "oat drink"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "spelling", "product", "expected"),
    [
        ("en", "tomato", "tomatos", "tomato and tomatos are already the same product."),
        ("en", "tomatoes", "tomatos", "tomatoes and tomatos are already the same"),
        ("en", "Tomato", "tomato 2 kg", "Tomato and tomato 2 kg are already the same"),
        ("sv", "tomato", "tomatos", "tomato och tomatos är redan samma produkt."),
    ],
)
async def test_links_cannot_go_in_a_circle(
    hass: HomeAssistant, language: str, spelling: str, product: str, expected: str
) -> None:
    """The mistake is explained, and the links that were there still work."""
    await link(hass, "tomatos", "tomatoes")
    await link(hass, "tomatoes", "tomato")
    await add(hass, "bread", "tomatos", "tomato")
    await correct(hass, "tomato", "Fruit and greens")

    with pytest.raises(ServiceValidationError) as error:
        await link(hass, spelling, product)

    assert (await message(hass, error.value, language)).startswith(expected)
    await sort(hass)
    assert await items(hass) == ["tomatos", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
async def test_undoing_a_link_makes_two_products_again(hass: HomeAssistant) -> None:
    """Each gets back the section it had, also if the link hid it."""
    await correct(hass, "cream", "Dairy and eggs")
    await correct(hass, "ice cream", "Fruit and greens")
    await add(hass, "cream", "bread", "ice cream")
    await link(hass, "ice cream", "cream")

    await unlink(hass, "Ice-cream 1 l")
    await sort(hass)
    assert await items(hass) == ["ice cream", "bread", "cream"]

    await correct(hass, "ice cream", "Other")
    await sort(hass)
    assert await items(hass) == ["bread", "cream", "ice cream"]


@pytest.mark.usefixtures("stores")
async def test_undoing_a_link_takes_back_a_shared_section(hass: HomeAssistant) -> None:
    """A product without a section of its own only had one through the link."""
    await correct(hass, "tomatoes", "Fruit and greens")
    await add(hass, "tomato", "bread", "tomatoes")
    await link(hass, "tomatoes", "tomato")

    await unlink(hass, "tomatoes")
    await sort(hass)

    assert await items(hass) == ["tomatoes", "bread", "tomato"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize("corrected", ["tomatoes", "tomato"])
async def test_both_keep_a_correction_made_while_linked(
    hass: HomeAssistant, corrected: str
) -> None:
    """It applied to both when it was made."""
    await add(hass, "bread", "tomato", "tomatoes")
    await link(hass, "tomatoes", "tomato")
    await correct(hass, corrected, "Fruit and greens")

    await unlink(hass, "tomatoes")
    await sort(hass)

    assert await items(hass) == ["tomato", "tomatoes", "bread"]


@pytest.mark.usefixtures("stores")
async def test_only_the_link_of_the_spelling_is_undone(hass: HomeAssistant) -> None:
    """Spellings linked to it stay with it."""
    await correct(hass, "tomato", "Fruit and greens")
    await link(hass, "tomatos", "tomatoes")
    await link(hass, "tomatoes", "tomato")
    await add(hass, "tomatos", "tomatoes", "bread", "tomato")

    await unlink(hass, "tomatoes")
    await correct(hass, "tomatoes", "Dairy and eggs")
    await sort(hass)

    assert await items(hass) == ["tomato", "bread", "tomatos", "tomatoes"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", "tomato is not linked to another product."),
        ("sv", "tomato är inte länkad till någon annan produkt."),
    ],
)
async def test_undoing_a_link_that_does_not_exist_is_explained(
    hass: HomeAssistant, language: str, expected: str
) -> None:
    """The link belongs to the other spelling here."""
    await link(hass, "tomatoes", "tomato")

    with pytest.raises(ServiceValidationError) as error:
        await unlink(hass, "tomato")

    assert await message(hass, error.value, language) == expected


async def test_links_and_undone_links_survive_a_restart(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """They are saved right away."""
    await link(hass, "oat drink", "milk")
    await link(hass, "ice cream", "milk")
    await unlink(hass, "ice cream")
    await add(hass, "candles", "ice cream", "oat drink")

    await restart(hass, stores)
    await sort(hass)

    assert await items(hass) == ["oat drink", "candles", "ice cream"]


async def test_files_without_links_can_be_loaded(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """They were saved before spellings could be linked."""
    del hass_storage[DOMAIN]["data"]["links"]
    await restart(hass, stores)
    await add(hass, "candles", "oat drink")

    await link(hass, "oat drink", "milk")
    await sort(hass)

    assert await items(hass) == ["oat drink", "candles"]


async def test_linked_products_in_a_removed_section_go_to_other(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """A section that the link hid does not suddenly count."""
    await correct(hass, "tomato", "Dairy and eggs")
    await correct(hass, "tomatoes", "Fruit and greens")
    await link(hass, "tomatoes", "tomato")
    await add(hass, "tomatoes", "tomato", "bread")
    store = stores.subentries["corner-shop"]
    remaining = [
        section
        for section in store.data["sections"]
        if section["name"] != "Dairy and eggs"
    ]

    hass.config_entries.async_update_subentry(
        stores, store, data={"sections": remaining}
    )
    await hass.async_block_till_done()
    await sort(hass)

    assert await items(hass) == ["bread", "tomatoes", "tomato"]


async def test_links_saved_with_accents_are_still_found(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """They were saved before some accents were ignored, on either side."""
    saved = hass_storage[DOMAIN]
    saved["minor_version"] = 1
    saved["data"]["links"] |= {"pâté": "liverpaste", "sourcream": "crèmefraiche"}
    saved["data"]["stores"]["corner-shop"]["corrections"] |= {
        "liverpaste": "dairy",
        "crèmefraiche": "bakery",
    }
    await restart(hass, stores)
    await add(hass, "candles", "pate", "sour cream", "milk")

    await sort(hass)

    assert await items(hass) == ["sour cream", "pate", "milk", "candles"]


async def test_links_between_spellings_that_are_now_the_same_are_dropped(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """A spelling cannot be linked to itself."""
    saved = hass_storage[DOMAIN]
    saved["minor_version"] = 1
    saved["data"]["links"] |= {"crème": "creme"}
    await restart(hass, stores)
    await add(hass, "candles", "crème", "milk")

    await correct(hass, "creme", "Dairy and eggs")
    await sort(hass)

    assert await items(hass) == ["crème", "milk", "candles"]
