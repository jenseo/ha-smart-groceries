"""Setup screens."""

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.const import CONF_ID, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    ObjectSelector,
    ObjectSelectorConfig,
    ObjectSelectorField,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)
from homeassistant.util.ulid import ulid_now

from .const import (
    CONF_AI_TASK_ENTITY,
    CONF_COPY_FROM,
    CONF_LANGUAGE,
    CONF_SECTIONS,
    CONF_START_FROM,
    DOMAIN,
    START_FROM_COMMON,
    SUBENTRY_STORE,
)
from .lists import async_sort_lists_with, get_store
from .person import async_language_of_person
from .sections import (
    async_built_in_ids_by_name,
    async_suggested_sections,
    mistake_in_section_names,
)
from .storage import async_forget_removed

if TYPE_CHECKING:
    from collections.abc import Iterable

    from homeassistant.config_entries import ConfigEntry, ConfigSubentry
    from homeassistant.core import HomeAssistant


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


OPTIONS_SCHEMA = probatio.Schema(
    {
        probatio.Optional(CONF_AI_TASK_ENTITY): EntitySelector(
            EntitySelectorConfig(domain="ai_task")
        ),
    }
)


class SmartGroceriesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add Smart Groceries itself. Stores are added to it afterwards."""

    @staticmethod
    @callback
    def async_get_options_flow(_config_entry: ConfigEntry) -> SmartGroceriesOptionsFlow:
        """Return the screen for choosing the AI."""
        return SmartGroceriesOptionsFlow()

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


class SmartGroceriesOptionsFlow(OptionsFlow):
    """Choose the AI that suggests sections, if any."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the choice, with what is chosen now."""
        if user_input is None:
            return self.async_show_form(
                step_id="init",
                data_schema=self.add_suggested_values_to_schema(
                    OPTIONS_SCHEMA, self.config_entry.options
                ),
            )
        return self.async_create_entry(data=user_input)


class StoreFlow(ConfigSubentryFlow):
    """Add or edit a store."""

    _start_from: ConfigSubentry | None = None
    """The store that a new store starts from, if not from common sections."""

    _start_chosen = False
    """Whether it has been chosen what a new store starts from."""

    async def async_step_start_from(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Choose whether a new store starts from common sections or another store."""
        stores = self._stores()
        if user_input is None:
            options = [
                # Its label is translated. No store has it as id, since those are ULIDs.
                SelectOptionDict(value=START_FROM_COMMON, label=START_FROM_COMMON),
                *(
                    SelectOptionDict(value=store.subentry_id, label=store.title)
                    for store in stores
                ),
            ]
            schema = probatio.Schema(
                {
                    probatio.Required(
                        CONF_START_FROM, default=START_FROM_COMMON
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=options, translation_key=CONF_START_FROM
                        )
                    )
                }
            )
            return self.async_show_form(step_id="start_from", data_schema=schema)
        self._start_chosen = True
        self._start_from = next(
            (
                store
                for store in stores
                if store.subentry_id == user_input[CONF_START_FROM]
            ),
            None,
        )
        return await self.async_step_user()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a store, starting with common sections or those of another store."""
        if not self._start_chosen and self._stores():
            return await self.async_step_start_from()
        language = await async_language_of_person(self.hass)
        if user_input is None:
            if self._start_from:
                suggested = list(self._start_from.data[CONF_SECTIONS])
            else:
                names = await async_suggested_sections(self.hass, language)
                suggested = [{CONF_NAME: name} for name in names]
            return self._show_store("user", {CONF_SECTIONS: suggested})
        name, sections = _clean_up(user_input)
        if errors := _find_mistakes(
            name, sections, self._stores(), await async_built_in_ids_by_name(self.hass)
        ):
            return self._show_store("user", user_input, errors)
        with_ids = _with_ids(sections, known=[])
        data: dict[str, Any] = {CONF_LANGUAGE: language, CONF_SECTIONS: with_ids}
        if self._start_from:
            data[CONF_COPY_FROM] = _copy_from(self._start_from, sections, with_ids)
        return self.async_create_entry(title=name, data=data)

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
        name, sections = _clean_up(user_input)
        other_stores = [
            other_store
            for other_store in entry.get_subentries_of_type(SUBENTRY_STORE)
            if other_store.subentry_id != store.subentry_id
        ]
        if errors := _find_mistakes(
            name, sections, other_stores, await async_built_in_ids_by_name(self.hass)
        ):
            return self._show_store("reconfigure", user_input, errors)
        sections_before = store.data[CONF_SECTIONS]
        with_ids = _with_ids(sections, known=sections_before)
        result = self.async_update_and_abort(
            entry, store, title=name, data={**store.data, CONF_SECTIONS: with_ids}
        )
        # Not while Smart Groceries is disabled. Not waited for, as it can be slow.
        if with_ids != sections_before and get_store(self.hass, store.subentry_id):
            self.hass.async_create_task(
                _async_sort_after_editing(self.hass, entry, store.subentry_id)
            )
        return result

    def _stores(self) -> list[ConfigSubentry]:
        """Return the stores that are set up."""
        return self._get_entry().get_subentries_of_type(SUBENTRY_STORE)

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


async def _async_sort_after_editing(
    hass: HomeAssistant, entry: ConfigEntry, store_id: str
) -> None:
    """Sort the lists that follow a store whose sections were changed."""
    # What is known about removed sections would otherwise still count.
    await async_forget_removed(hass, entry)
    await async_sort_lists_with(hass, store_id)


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
    built_in_names: Iterable[str],
) -> dict[str, str]:
    """Return what has to be corrected, by field."""
    errors = {}
    if not name:
        errors[CONF_NAME] = "store_name_empty"
    elif name.casefold() in (store.title.casefold() for store in other_stores):
        errors[CONF_NAME] = "store_name_in_use"
    if mistake := mistake_in_section_names(
        [section[CONF_NAME] for section in sections], built_in_names
    ):
        errors[CONF_SECTIONS] = mistake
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


def _copy_from(
    store: ConfigSubentry,
    sections: list[dict[str, str]],
    with_ids: list[dict[str, str]],
) -> dict[str, Any]:
    """
    Return what to copy to a new store from the store it started from.

    The store's sections by their new ids, so that what is known follows those that
    were renamed. The subentry id of a new store is only known once it is saved, so
    what is known is copied afterwards.
    """
    known_ids = {section[CONF_ID] for section in store.data[CONF_SECTIONS]}
    return {
        "store": store.subentry_id,
        "sections": {
            section[CONF_ID]: new[CONF_ID]
            for section, new in zip(sections, with_ids, strict=True)
            if section.get(CONF_ID) in known_ids
        },
    }
