"""Shared fixtures."""

from typing import TYPE_CHECKING

import pytest
from homeassistant.config_entries import ConfigFlow
from pytest_homeassistant.common import mock_config_flow

from custom_components.smart_groceries.const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path


@pytest.fixture
def hass_config_dir(tmp_path: Path) -> str:
    """Keep files written by the to-do list out of the other tests."""
    (tmp_path / ".storage").mkdir()
    return str(tmp_path)


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant find this integration."""


@pytest.fixture(autouse=True)
def _config_flow() -> Generator[None]:
    """Stand in for the setup screens, which do not exist yet."""

    class Flow(ConfigFlow):
        """Minimal flow so that entries can be loaded."""

    with mock_config_flow(DOMAIN, Flow):
        yield
