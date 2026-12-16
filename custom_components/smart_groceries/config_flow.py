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
    from homeassistant.config_entries import ConfigEntry, ConfigSubentry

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


class SectionsSelector(ObjectSelector):
    """Rows of sections that keep their ids while they are edited."""

    def __call__(self, data: Any) -> Any:
        """
        Validate the rows without their ids.

        Home Assistant sends back the ids it was given, but refuses anything that is
        not a field. As a field, the id would be shown to the user.
        """
        if isinstance(data, list):
            super().__call__(
                [
                    {key: value for key, value in row.items() if key != CONF_ID}
                    if isinstance(row, dict)
                    else row
                    for row in data
                ]
            )
            return data
        return super().__call__(data)


STORE_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_NAME): TextSelector(),
        # Shown as rows that can be dragged, renamed, removed and added to.
        probatio.Required(CONF_SECTIONS): SectionsSelector(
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
    """Add or edit a store."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a store, starting with common sections."""
        section_names = await self._async_section_names()
        if user_input is None:
            suggested = [{CONF_NAME: section_names[key]} for key in SUGGESTED_SECTIONS]
            return self._show_store("user", {CONF_SECTIONS: suggested})
        name, sections = _clean_up(user_input)
        stores = self._get_entry().get_subentries_of_type(SUBENTRY_STORE)
        if errors := _find_mistakes(
            name, sections, stores, section_names[SECTION_OTHER]
        ):
            return self._show_store("user", user_input, errors)
        return self.async_create_entry(
            title=name, data={CONF_SECTIONS: _with_ids(sections, known=[])}
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Edit a store."""
        entry = self._get_entry()
        store = self._get_reconfigure_subentry()
        if user_input is None:
            return self._show_store(
                "reconfigure",
                {CONF_NAME: store.title, CONF_SECTIONS: store.data[CONF_SECTIONS]},
            )
        section_names = await self._async_section_names()
        name, sections = _clean_up(user_input)
        other_stores = [
            other_store
            for other_store in entry.get_subentries_of_type(SUBENTRY_STORE)
            if other_store.subentry_id != store.subentry_id
        ]
        if errors := _find_mistakes(
            name, sections, other_stores, section_names[SECTION_OTHER]
        ):
            return self._show_store("reconfigure", user_input, errors)
        return self.async_update_and_abort(
            entry,
            store,
            title=name,
            data={CONF_SECTIONS: _with_ids(sections, known=store.data[CONF_SECTIONS])},
        )

    def _show_store(
        self,
        step_id: str,
        filled_in: dict[str, Any],
        errors: dict[str, str] | None = None,
    ) -> SubentryFlowResult:
        """Show the name and the sections in order."""
        return self.async_show_form(
            step_id=step_id,
            data_schema=self.add_suggested_values_to_schema(STORE_SCHEMA, filled_in),
            errors=errors,
        )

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


def _clean_up(user_input: dict[str, Any]) -> tuple[str, list[dict[str, str]]]:
    """Return the name and the sections without spaces around the names."""
    return user_input[CONF_NAME].strip(), [
        section | {CONF_NAME: section[CONF_NAME].strip()}
        for section in user_input[CONF_SECTIONS]
    ]


def _find_mistakes(
    name: str,
    sections: list[dict[str, str]],
    other_stores: list[ConfigSubentry],
    name_of_other: str,
) -> dict[str, str]:
    """Return what has to be corrected, by field."""
    errors = {}
    names = [section[CONF_NAME].casefold() for section in sections]
    if not name:
        errors[CONF_NAME] = "store_name_empty"
    elif name.casefold() in (store.title.casefold() for store in other_stores):
        errors[CONF_NAME] = "store_name_in_use"
    if not all(names):
        errors[CONF_SECTIONS] = "section_name_empty"
    elif len(set(names)) < len(names):
        errors[CONF_SECTIONS] = "section_name_repeated"
    elif name_of_other.casefold() in names:
        errors[CONF_SECTIONS] = "section_name_other"
    return errors


def _with_ids(
    sections: list[dict[str, str]], known: list[dict[str, str]]
) -> list[dict[str, str]]:
    """
    Return the sections with an id each, so that corrections survive renaming.

    Only ids the store already has are kept. A section that was removed and added
    again gets a new one, and so starts without corrections.
    """
    known_ids = {section[CONF_ID] for section in known}
    return [
        {
            CONF_ID: section[CONF_ID]
            if section.get(CONF_ID) in known_ids
            else ulid_now(),
            CONF_NAME: section[CONF_NAME],
        }
        for section in sections
    ]
