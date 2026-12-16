"""Shared fixtures."""

from typing import TYPE_CHECKING

import pytest

from .helpers import set_up_list

if TYPE_CHECKING:
    from pathlib import Path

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
