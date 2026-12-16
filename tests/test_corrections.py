"""Choosing which section a product belongs to in a store."""

from typing import TYPE_CHECKING

import pytest

from .helpers import add, correct, items, sort

if TYPE_CHECKING:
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
