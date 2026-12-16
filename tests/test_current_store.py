"""Sorting a list without naming a store."""

from typing import TYPE_CHECKING

import pytest

from .helpers import add, items, sort

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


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
