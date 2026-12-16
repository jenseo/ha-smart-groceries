"""Sections that are the same in every store, and their names."""

from typing import TYPE_CHECKING

from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

SUGGESTED_SECTIONS = (
    "produce",
    "bread",
    "meat_fish",
    "dairy",
    "pantry",
    "frozen",
    "snacks_drinks",
    "household_hygiene",
)
"""Common sections in a common order. Their names are in the translations."""

SECTION_OTHER = "other"
"""
Every store ends with this one, so it cannot be added and is not saved with the store.

It is also the section id in corrections to "Other". Other sections have a ULID.
"""


async def async_section_names(hass: HomeAssistant) -> dict[str, str]:
    """Return the names of common sections and "Other" in the user's language."""
    names = await async_get_translations(
        hass, hass.config.language, "selector", [DOMAIN]
    )
    prefix = f"component.{DOMAIN}.selector.section_names.options"
    return {
        key: names[f"{prefix}.{key}"] for key in (*SUGGESTED_SECTIONS, SECTION_OTHER)
    }
