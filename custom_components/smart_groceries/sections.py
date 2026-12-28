"""Suggested sections, "Other", and their names."""

from typing import TYPE_CHECKING

from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

LANGUAGES = ("en", "de", "es", "fr", "it", "nl", "pl", "sv")
"""Those we have translations for."""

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


async def async_suggested_sections(hass: HomeAssistant, language: str) -> list[str]:
    """Return the names of common sections, in English if not translated."""
    names = await _async_names(hass, language)
    return [names[key] for key in SUGGESTED_SECTIONS]


async def async_name_of_other(hass: HomeAssistant, language: str) -> str:
    """Return the name of "Other", in English if not translated."""
    return (await _async_names(hass, language))[SECTION_OTHER]


async def async_names_of_other(hass: HomeAssistant) -> set[str]:
    """Return the names of "Other" in all languages, since people can use different."""
    return {await async_name_of_other(hass, language) for language in LANGUAGES}


def mistake_in_section_names(names: list[str], names_of_other: set[str]) -> str | None:
    """Return what is wrong with a store's section names, if anything."""
    folded = [name.casefold() for name in names]
    if not all(folded):
        return "section_name_empty"
    if len(set(folded)) < len(folded):
        return "section_name_repeated"
    if {other.casefold() for other in names_of_other} & set(folded):
        return "section_name_other"
    return None


async def _async_names(hass: HomeAssistant, language: str) -> dict[str, str]:
    """Return the names of common sections and "Other" by key."""
    names = await async_get_translations(hass, language, "selector", [DOMAIN])
    prefix = f"component.{DOMAIN}.selector.section_names.options."
    return {
        key.removeprefix(prefix): name
        for key, name in names.items()
        if key.startswith(prefix)
    }
