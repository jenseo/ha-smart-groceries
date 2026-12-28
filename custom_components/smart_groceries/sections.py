"""Suggested sections, those that every store has, and their names."""

from typing import TYPE_CHECKING

from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Iterable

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
"""For products whose section is not known."""

SECTION_NOT_IN_STORE = "not_in_store"
"""For products that the store does not sell. Only chosen by people, never by the AI."""

BUILT_IN_SECTIONS = (SECTION_OTHER, SECTION_NOT_IN_STORE)
"""
Every store ends with these, so they cannot be added and are not saved with the store.

They are also the section ids in corrections to them. Other sections have a ULID.
"""


async def async_suggested_sections(hass: HomeAssistant, language: str) -> list[str]:
    """Return the names of common sections, in English if not translated."""
    names = await _async_names(hass, language)
    return [names[key] for key in SUGGESTED_SECTIONS]


async def async_built_in_names(hass: HomeAssistant, language: str) -> dict[str, str]:
    """Return the name of each section that every store has, by id."""
    names = await _async_names(hass, language)
    return {section_id: names[section_id] for section_id in BUILT_IN_SECTIONS}


async def async_built_in_ids_by_name(hass: HomeAssistant) -> dict[str, str]:
    """
    Return the id of each section that every store has, by name.

    In all languages, since people can use different.
    """
    return {
        name: section_id
        for language in LANGUAGES
        for section_id, name in (await async_built_in_names(hass, language)).items()
    }


def mistake_in_section_names(
    names: list[str], built_in_names: Iterable[str]
) -> str | None:
    """Return what is wrong with a store's section names, if anything."""
    folded = [name.casefold() for name in names]
    if not all(folded):
        return "section_name_empty"
    if len(set(folded)) < len(folded):
        return "section_name_repeated"
    if {name.casefold() for name in built_in_names} & set(folded):
        return "section_name_built_in"
    return None


async def _async_names(hass: HomeAssistant, language: str) -> dict[str, str]:
    """Return the names of common and built-in sections by key."""
    names = await async_get_translations(hass, language, "selector", [DOMAIN])
    prefix = f"component.{DOMAIN}.selector.section_names.options."
    return {
        key.removeprefix(prefix): name
        for key, name in names.items()
        if key.startswith(prefix)
    }
