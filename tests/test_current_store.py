"""Sorting a list without naming a store."""

from typing import TYPE_CHECKING

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.translation import async_get_translations

from custom_components.smart_groceries.const import DOMAIN

from .helpers import add, items, sort

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


async def message(
    hass: HomeAssistant, error: ServiceValidationError, language: str
) -> str:
    """Return an error as it is shown in a language."""
    texts = await async_get_translations(hass, language, "exceptions", [DOMAIN])
    text = texts[f"component.{DOMAIN}.exceptions.{error.translation_key}.message"]
    return text.format(**error.translation_placeholders)


@pytest.mark.usefixtures("stores")
async def test_the_store_last_sorted_for_is_used(hass: HomeAssistant) -> None:
    """Naming a store once is enough, until another one is named."""
    await add(hass, "milk", "bread", "apples", "candles")

    await sort(hass, store="Corner Shop")
    await add(hass, "bananas")
    await sort(hass, store=None)

    assert await items(hass) == ["apples", "bananas", "bread", "milk", "candles"]

    await sort(hass, store="Market")
    await add(hass, "aluminium foil")
    await sort(hass, store=None)

    assert await items(hass) == [
        "aluminium foil",
        "apples",
        "bananas",
        "bread",
        "candles",
        "milk",
    ]


async def test_the_only_store_does_not_have_to_be_named(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """There is nothing to choose between, so it works the first time."""
    hass.config_entries.async_remove_subentry(stores, "market")
    await add(hass, "milk", "bread", "apples")

    await sort(hass, store=None)

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(
    ("language", "expected"),
    [
        (
            "en",
            "Choose which store to sort todo.groceries for: Corner Shop, Market.",
        ),
        (
            "sv",
            "Välj vilken butik todo.groceries ska sorteras för: Corner Shop, Market.",
        ),
    ],
)
async def test_a_store_has_to_be_chosen_the_first_time(
    hass: HomeAssistant, language: str, expected: str
) -> None:
    """With several stores we do not guess. The list is left as it was."""
    await add(hass, "milk", "apples")

    with pytest.raises(ServiceValidationError) as error:
        await sort(hass, store=None)

    assert await message(hass, error.value, language) == expected
    assert await items(hass) == ["milk", "apples"]


async def test_having_no_stores_is_explained(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """There is nothing to choose, so the user is told to add a store."""
    for store_id in ("corner-shop", "market"):
        hass.config_entries.async_remove_subentry(stores, store_id)
    await add(hass, "milk")

    with pytest.raises(ServiceValidationError, match="Add a store"):
        await sort(hass, store=None)
