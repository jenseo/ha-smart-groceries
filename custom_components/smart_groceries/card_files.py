"""Getting the card to the browser, without any extra steps for the user."""

import hashlib
import logging
from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

CARD_FILE = Path(__file__).parent / "www" / "smart-groceries-card.js"
"""Built from the card directory for each release, and not part of the source code."""

CARD_PATH = f"/{DOMAIN}/smart-groceries-card.js"


async def async_setup_card_files(hass: HomeAssistant) -> None:
    """Make every page load the card, which puts it in the card picker."""
    if frontend.DOMAIN not in hass.config.components:
        return
    try:
        url = await async_card_url(hass)
    except FileNotFoundError:
        _LOGGER.warning("The card is missing. Install a release, or build the card")
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_PATH, str(CARD_FILE), cache_headers=True)]
    )
    frontend.add_extra_js_url(hass, url)


async def async_card_url(hass: HomeAssistant) -> str:
    """Return an address that changes with the card, since browsers save it."""
    content = await hass.async_add_executor_job(CARD_FILE.read_bytes)
    return f"{CARD_PATH}?v={hashlib.sha256(content).hexdigest()[:8]}"
