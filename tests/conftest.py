"""Shared fixtures."""

from typing import TYPE_CHECKING

import pytest
from homeassistant.config_entries import ConfigFlow
from homeassistant.loader import async_get_integration
from pytest_homeassistant.common import mock_config_flow, mock_platform

from custom_components.smart_groceries.const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from pathlib import Path

    from homeassistant.core import HomeAssistant


@pytest.fixture
def hass_config_dir(tmp_path: Path) -> str:
    """Keep files written by the to-do list out of the other tests."""
    (tmp_path / ".storage").mkdir()
    return str(tmp_path)


@pytest.fixture(autouse=True)
async def _integration(
    hass: HomeAssistant,
    enable_custom_integrations: None,  # noqa: ARG001
) -> AsyncGenerator[None]:
    """
    Load this integration with a stand-in for the setup screens.

    The stand-in can be removed when the real setup screens exist.
    """

    class Flow(ConfigFlow):
        """Minimal flow so that entries can be loaded."""

    await async_get_integration(hass, DOMAIN)
    mock_platform(hass, f"{DOMAIN}.config_flow")
    with mock_config_flow(DOMAIN, Flow):
        yield
