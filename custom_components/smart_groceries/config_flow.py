"""Setup screens."""

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_ID, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    ObjectSelector,
    ObjectSelectorConfig,
    ObjectSelectorField,
    TextSelector,
)
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util.ulid import ulid_now

from .const import CONF_SECTIONS, DOMAIN, SUBENTRY_STORE

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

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
"""Every store ends with this one, so it cannot be added."""

STORE_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_NAME): TextSelector(),
        # Shown as rows that can be dragged, renamed, removed and added to.
        probatio.Required(CONF_SECTIONS): ObjectSelector(
            ObjectSelectorConfig(
                multiple=True,
                label_field=CONF_NAME,
                translation_key=CONF_SECTIONS,
                fields={
                    CONF_NAME: ObjectSelectorField(
                        required=True, selector=TextSelector()
                    )
                },
            )
        ),
    }
)


class SmartGroceriesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add Smart Groceries itself. Stores are added to it afterwards."""

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls,
        config_entry: ConfigEntry,  # noqa: ARG003
    ) -> dict[str, type[ConfigSubentryFlow]]:
        """Return what can be added to Smart Groceries."""
        return {SUBENTRY_STORE: StoreFlow}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for confirmation, since there is nothing to fill in."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Smart Groceries", data={})


class StoreFlow(ConfigSubentryFlow):
    """Add a store."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Ask for a name and the sections in order."""
        errors: dict[str, str] = {}
        section_names = await self._async_section_names()
        if user_input is None:
            filled_in = {
                CONF_SECTIONS: [
                    {CONF_NAME: section_names[key]} for key in SUGGESTED_SECTIONS
                ]
            }
        else:
            filled_in = user_input
            name = user_input[CONF_NAME].strip()
            sections = [
                section[CONF_NAME].strip() for section in user_input[CONF_SECTIONS]
            ]
            errors = self._find_mistakes(name, sections, section_names[SECTION_OTHER])
            if not errors:
                # The ids let sections be renamed without losing corrections.
                data = [
                    {CONF_ID: ulid_now(), CONF_NAME: section} for section in sections
                ]
                return self.async_create_entry(title=name, data={CONF_SECTIONS: data})
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(STORE_SCHEMA, filled_in),
            errors=errors,
        )

    def _find_mistakes(
        self, name: str, sections: list[str], other: str
    ) -> dict[str, str]:
        """Return what has to be corrected, by field."""
        errors = {}
        stores = self._get_entry().get_subentries_of_type(SUBENTRY_STORE)
        if not name:
            errors[CONF_NAME] = "store_name_empty"
        elif name.casefold() in (store.title.casefold() for store in stores):
            errors[CONF_NAME] = "store_name_in_use"
        if not all(sections):
            errors[CONF_SECTIONS] = "section_name_empty"
        elif len({section.casefold() for section in sections}) < len(sections):
            errors[CONF_SECTIONS] = "section_name_repeated"
        elif other.casefold() in (section.casefold() for section in sections):
            errors[CONF_SECTIONS] = "section_name_other"
        return errors

    async def _async_section_names(self) -> dict[str, str]:
        """Return the names of common sections and "Other" in the user's language."""
        names = await async_get_translations(
            self.hass, self.hass.config.language, "selector", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.selector.section_names.options"
        return {
            key: names[f"{prefix}.{key}"]
            for key in (*SUGGESTED_SECTIONS, SECTION_OTHER)
        }
