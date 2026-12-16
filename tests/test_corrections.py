"""Choosing which section a product belongs to in a store."""

from typing import TYPE_CHECKING, Any

import pytest

from custom_components.smart_groceries.const import DOMAIN

from .helpers import add, correct, items, restart, sort

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize("product", ["oat milk", "2 x Oat-milk?"])
async def test_a_product_is_sorted_into_the_chosen_section(
    hass: HomeAssistant, product: str
) -> None:
    """It does not matter how the product is written, here or on the list."""
    await add(hass, "candles", "Oatmilk 1 l", "oat milk", "bread")

    await correct(hass, product, "Dairy")
    await sort(hass)

    assert await items(hass) == ["bread", "Oatmilk 1 l", "oat milk", "candles"]


@pytest.mark.usefixtures("stores")
async def test_a_correction_only_applies_to_its_store(hass: HomeAssistant) -> None:
    """Stores keep the same product in different places."""
    await add(hass, "apples", "candles")

    await correct(hass, "candles", "Stalls", store="Market")

    await sort(hass, store="Market")
    assert await items(hass) == ["candles", "apples"]
    await sort(hass, store="Corner Shop")
    assert await items(hass) == ["apples", "candles"]


@pytest.mark.usefixtures("stores")
async def test_a_new_correction_replaces_the_earlier_one(hass: HomeAssistant) -> None:
    """The user can change their mind, also by writing the product differently."""
    await add(hass, "apples", "bread", "oat milk")
    await correct(hass, "oat milk", "Dairy")

    await correct(hass, "Oat-milk 1 l", "Fruit and vegetables")
    await sort(hass)

    assert await items(hass) == ["apples", "oat milk", "bread"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(("language", "other"), [("en", "Other"), ("sv", "Övrigt")])
async def test_other_can_be_chosen(
    hass: HomeAssistant, language: str, other: str
) -> None:
    """It is in no store's own sections, but every store ends with it."""
    hass.config.language = language
    await add(hass, "apples", "oat milk", "bread")
    await correct(hass, "oat milk", "Fruit and vegetables")

    await correct(hass, "oat milk", other)
    await sort(hass)

    assert await items(hass) == ["apples", "bread", "oat milk"]


async def test_corrections_survive_a_restart(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """They are saved right away."""
    await add(hass, "candles", "oat milk", "bread")
    await correct(hass, "oat milk", "Dairy")

    await restart(hass, stores)
    await sort(hass)

    assert await items(hass) == ["bread", "oat milk", "candles"]


async def test_a_correction_to_other_is_remembered(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """
    It is still there after a restart, and after the store is renamed.

    Looks at what is saved, since unknown products are sorted the same way.
    """

    def saved_section() -> str | None:
        """Return the section id saved for the product."""
        knowledge = hass_storage[DOMAIN]["data"]["stores"]["corner-shop"]
        return knowledge["corrections"].get("candles")

    await correct(hass, "candles", "Other")
    await restart(hass, stores)
    await correct(hass, "oat milk", "Dairy")
    assert saved_section() == "other"

    hass.config_entries.async_update_subentry(
        stores, stores.subentries["corner-shop"], title="Village Shop"
    )
    await hass.async_block_till_done()
    await correct(hass, "soap", "Dairy", store="Village Shop")
    assert saved_section() == "other"
