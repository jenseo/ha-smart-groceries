"""Getting the card to the browser."""

from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.components.onboarding.const import STEPS
from homeassistant.config_entries import ConfigEntryState
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_groceries import card_files
from custom_components.smart_groceries.const import DOMAIN

if TYPE_CHECKING:
    from pathlib import Path

    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.typing import ClientSessionGenerator


@pytest.fixture(autouse=True)
def _onboarded(hass_storage: dict[str, Any]) -> None:
    """Skip the screens for a new Home Assistant, which do not load cards."""
    hass_storage["onboarding"] = {"version": 4, "data": {"done": list(STEPS)}}


@pytest.fixture
def card_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Use a card that does not have to be built first."""
    path = tmp_path / "card.js"
    path.write_text("// The card")
    monkeypatch.setattr(card_files, "CARD_FILE", path)
    return path


async def set_up(hass: HomeAssistant) -> MockConfigEntry:
    """Set up Smart Groceries together with Home Assistant's own frontend."""
    entry = MockConfigEntry(domain=DOMAIN, title="Smart Groceries")
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, "frontend", {})
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    return entry


@pytest.mark.usefixtures("card_file")
async def test_the_card_is_loaded_without_extra_steps(
    hass: HomeAssistant, hass_client: ClientSessionGenerator
) -> None:
    """Every page loads it, so that it is in the card picker."""
    await set_up(hass)
    client = await hass_client()

    page = await (await client.get("/")).text()
    (url,) = {part for part in page.split('"') if part.startswith("/smart_groceries/")}

    assert await (await client.get(url)).text() == "// The card"


@pytest.mark.parametrize("content", ["// Old", "// New"])
async def test_a_new_version_of_the_card_has_a_new_address(
    hass: HomeAssistant, card_file: Path, content: str
) -> None:
    """Otherwise browsers would keep showing the one they have saved."""
    before = await card_files.async_card_url(hass)

    card_file.write_text(content)  # noqa: ASYNC240

    assert await card_files.async_card_url(hass) != before


async def test_everything_else_works_if_the_card_is_not_built(
    hass: HomeAssistant,
    card_file: Path,
    hass_client: ClientSessionGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The source code does not have the built card in it."""
    card_file.unlink()  # noqa: ASYNC240

    entry = await set_up(hass)
    client = await hass_client()
    page = await (await client.get("/")).text()

    assert entry.state is ConfigEntryState.LOADED
    assert "The card is missing" in caplog.text
    assert "/smart_groceries/" not in page
