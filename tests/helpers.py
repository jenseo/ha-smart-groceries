"""What a user does with a real local to-do list."""

from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.components.ai_task.services import STRUCTURE_FIELD_SCHEMA
from homeassistant.core import ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.helpers.translation import async_get_translations
from homeassistant.setup import async_setup_component
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_groceries.const import DOMAIN
from custom_components.smart_groceries.storage import DATA_KNOWLEDGE

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

LIST = "todo.groceries"
OTHER_LIST = "todo.summer_house"


async def set_up_list(hass: HomeAssistant, name: str, key: str) -> None:
    """Set up an empty local to-do list."""
    entry = MockConfigEntry(
        domain="local_todo",
        title=name,
        data={"todo_list_name": name, "storage_key": key},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def add(hass: HomeAssistant, *items: str, entity_id: str = LIST) -> None:
    """Add items to the end of the list."""
    for item in items:
        await hass.services.async_call(
            "todo", "add_item", {"entity_id": entity_id, "item": item}, blocking=True
        )


async def check_off(hass: HomeAssistant, item: str) -> None:
    """Mark an item as bought."""
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": LIST, "item": item, "status": "completed"},
        blocking=True,
    )


async def add_once(
    hass: HomeAssistant, item: str, entity_id: str = LIST
) -> tuple[bool, list[str]]:
    """Add an item with Smart Groceries. Return if it was added, and similar items."""
    response = await hass.services.async_call(
        DOMAIN,
        "add_item",
        {"entity_id": entity_id, "item": item},
        blocking=True,
        return_response=True,
    )
    return response["added"], [similar["summary"] for similar in response["similar"]]


async def items(hass: HomeAssistant, *status: str, entity_id: str = LIST) -> list[str]:
    """Return the items as the user sees them, in order."""
    response = await hass.services.async_call(
        "todo",
        "get_items",
        {"entity_id": entity_id, "status": list(status) or "needs_action"},
        blocking=True,
        return_response=True,
    )
    return [item["summary"] for item in response[entity_id]["items"]]


async def sort(
    hass: HomeAssistant, store: str | None = "Corner Shop", entity_id: str = LIST
) -> None:
    """Sort the list for a store, or for its current store if there is none."""
    data = {"entity_id": entity_id}
    if store is not None:
        data["store"] = store
    await hass.services.async_call(DOMAIN, "sort", data, blocking=True)


async def correct(
    hass: HomeAssistant, product: str, section: str, store: str = "Corner Shop"
) -> None:
    """Choose the section of a product in a store."""
    await hass.services.async_call(
        DOMAIN,
        "correct_section",
        {"product": product, "section": section, "store": store},
        blocking=True,
    )


async def link(hass: HomeAssistant, spelling: str, product: str) -> None:
    """Link a spelling to the product it means."""
    await hass.services.async_call(
        DOMAIN,
        "link_spelling",
        {"spelling": spelling, "product": product},
        blocking=True,
    )


async def unlink(hass: HomeAssistant, spelling: str) -> None:
    """Undo the link of a spelling."""
    await hass.services.async_call(
        DOMAIN, "unlink_spelling", {"spelling": spelling}, blocking=True
    )


async def restart(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Start Smart Groceries again with only what is on disk."""
    await hass.config_entries.async_unload(entry.entry_id)
    hass.config.components.remove(DOMAIN)
    del hass.data[DATA_KNOWLEDGE]
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()


async def message(
    hass: HomeAssistant, error: ServiceValidationError, language: str
) -> str:
    """Return an error as it is shown in a language."""
    texts = await async_get_translations(hass, language, "exceptions", [DOMAIN])
    text = texts[f"component.{DOMAIN}.exceptions.{error.translation_key}.message"]
    return text.format(**(error.translation_placeholders or {}))


class FakeAI:
    """
    An AI Task that answers with a section for each item it knows.

    Each field it is asked to fill is described by the text of the item.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        """Answer instead of a real AI Task."""
        self.sections: dict[str, str] = {}
        """Item text to the section name to answer."""
        self.failure: HomeAssistantError | None = None
        self.response: ServiceResponse = None
        """Answered as it is instead, if given."""
        self.requests: list[dict[str, Any]] = []
        hass.services.async_register(
            "ai_task",
            "generate_data",
            self._async_answer,
            supports_response=SupportsResponse.ONLY,
        )

    async def _async_answer(self, call: ServiceCall) -> ServiceResponse:
        """Answer what it knows, and leave out the rest."""
        # As Home Assistant's own AI Task checks it.
        probatio.Schema({str: STRUCTURE_FIELD_SCHEMA})(call.data["structure"])
        self.requests.append(dict(call.data))
        if self.failure:
            raise self.failure
        if self.response is not None:
            return self.response
        return {
            "conversation_id": "fake",
            "data": {
                field: self.sections[spec["description"]]
                for field, spec in call.data["structure"].items()
                if spec["description"] in self.sections
            },
        }

    @property
    def asked_about(self) -> list[list[str]]:
        """Return the items in each request, as the AI saw them."""
        return [
            [spec["description"] for spec in request["structure"].values()]
            for request in self.requests
        ]


async def choose_ai(hass: HomeAssistant, entry: ConfigEntry) -> FakeAI:
    """Choose a fake AI Task in the options."""
    ai = FakeAI(hass)
    hass.config_entries.async_update_entry(
        entry, options={"ai_task_entity": "ai_task.fake"}
    )
    await hass.async_block_till_done()
    return ai


async def suggest(hass: HomeAssistant, store: str | None = "Corner Shop") -> None:
    """Ask the AI about the products a store does not know, on the list."""
    data = {"entity_id": LIST}
    if store is not None:
        data["store"] = store
    await hass.services.async_call(DOMAIN, "suggest_sections", data, blocking=True)
