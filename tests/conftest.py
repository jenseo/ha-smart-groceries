"""Shared fixtures."""

from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_groceries.const import DOMAIN

from .helpers import set_up_list

if TYPE_CHECKING:
    from pathlib import Path

    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


@pytest.fixture
def hass_config_dir(tmp_path: Path) -> str:
    """Keep files written by the to-do list out of the other tests."""
    (tmp_path / ".storage").mkdir()
    return str(tmp_path)


@pytest.fixture(autouse=True)
def _integration(enable_custom_integrations: None) -> None:
    """Let Home Assistant load this integration."""


@pytest.fixture
async def todo_list(hass: HomeAssistant) -> None:
    """Set up the list that most tests use."""
    await set_up_list(hass, "Groceries", "groceries")


@pytest.fixture
async def other_list(hass: HomeAssistant) -> None:
    """Set up a second list."""
    await set_up_list(hass, "Summer house", "summer_house")


@pytest.fixture
async def stores(
    hass: HomeAssistant,
    hass_storage: dict[str, Any],
    todo_list: None,  # noqa: ARG001
) -> ConfigEntry:
    """Set up a store with some known products, and a new one without."""
    hass_storage[DOMAIN] = {
        "version": 1,
        "key": DOMAIN,
        "data": {
            "stores": {
                "corner-shop": {
                    "corrections": {
                        "apples": "produce",
                        "bananas": "produce",
                        "bread": "bakery",
                        "cheese": "a-section-since-removed",
                        "milk": "dairy",
                    }
                }
            }
        },
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Smart Groceries",
        subentries_data=[
            {
                "subentry_id": "corner-shop",
                "subentry_type": "store",
                "title": "Corner Shop",
                "unique_id": None,
                "data": {
                    "sections": [
                        {"id": "produce", "name": "Fruit and vegetables"},
                        {"id": "bakery", "name": "Bakery"},
                        {"id": "dairy", "name": "Dairy"},
                    ]
                },
            },
            {
                "subentry_id": "market",
                "subentry_type": "store",
                "title": "Market",
                "unique_id": None,
                "data": {"sections": [{"id": "stalls", "name": "Stalls"}]},
            },
        ],
    )
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    return entry
