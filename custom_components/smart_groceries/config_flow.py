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
        if user_input is None:
            suggested = {CONF_SECTIONS: await self._async_suggested_sections()}
            return self.async_show_form(
                step_id="user",
                data_schema=self.add_suggested_values_to_schema(
                    STORE_SCHEMA, suggested
                ),
            )
        sections = [
            {CONF_ID: ulid_now(), CONF_NAME: section[CONF_NAME]}
            for section in user_input[CONF_SECTIONS]
        ]
        return self.async_create_entry(
            title=user_input[CONF_NAME], data={CONF_SECTIONS: sections}
        )

    async def _async_suggested_sections(self) -> list[dict[str, str]]:
        """Return common sections in the user's language."""
        names = await async_get_translations(
            self.hass, self.hass.config.language, "selector", [DOMAIN]
        )
        prefix = f"component.{DOMAIN}.selector.suggested_sections.options"
        return [{CONF_NAME: names[f"{prefix}.{key}"]} for key in SUGGESTED_SECTIONS]
