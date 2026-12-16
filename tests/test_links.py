"""Linking two spellings to the same product."""

from typing import TYPE_CHECKING

import pytest

from .helpers import add, correct, items, link, sort

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


@pytest.mark.usefixtures("stores")
async def test_a_linked_spelling_is_sorted_as_the_product_in_every_store(
    hass: HomeAssistant,
) -> None:
    """It does not matter how they are written, and the list keeps the user's text."""
    await correct(hass, "tomato", "Fruit and vegetables", store="Corner Shop")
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
    await correct(hass, "tomato", "Fruit and vegetables")
    await correct(hass, "tomatoes", "Dairy")
    await add(hass, "bread", "tomatoes", "tomato")

    await link(hass, "tomatoes", "tomato")
    await sort(hass)

    assert await items(hass) == ["tomatoes", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
async def test_a_section_only_the_linked_spelling_had_is_used_for_both(
    hass: HomeAssistant,
) -> None:
    """What was learned is not lost by linking."""
    await correct(hass, "tomatoes", "Fruit and vegetables")
    await add(hass, "bread", "tomatoes", "tomato")

    await link(hass, "tomatoes", "tomato")
    await sort(hass)

    assert await items(hass) == ["tomatoes", "tomato", "bread"]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize("corrected", ["tomatoes", "tomato"])
async def test_a_correction_with_either_spelling_applies_to_both(
    hass: HomeAssistant, corrected: str
) -> None:
    """It replaces what either of them had before."""
    await correct(hass, "tomatoes", "Dairy")
    await correct(hass, "tomato", "Dairy")
    await link(hass, "tomatoes", "tomato")
    await add(hass, "bread", "tomatoes", "tomato")

    await correct(hass, corrected, "Fruit and vegetables")
    await sort(hass)

    assert await items(hass) == ["tomatoes", "tomato", "bread"]
