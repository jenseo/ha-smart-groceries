"""Setting up Smart Groceries."""

from typing import TYPE_CHECKING

from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.smart_groceries.const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def test_can_be_added_from_the_integrations_page(hass: HomeAssistant) -> None:
    """There is nothing to fill in. Stores are added afterwards."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Smart Groceries"
    assert result["result"].state is ConfigEntryState.LOADED


async def test_can_only_be_set_up_once(hass: HomeAssistant) -> None:
    """Stores are shared, so a second setup would have nothing to add."""
    MockConfigEntry(domain=DOMAIN).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_ai_is_chosen_in_the_options(hass: HomeAssistant) -> None:
    """Without a choice there is no AI, so nobody pays for it without choosing to."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"ai_task_entity": "ai_task.claude"}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {"ai_task_entity": "ai_task.claude"}


async def test_ai_can_be_turned_off_again(hass: HomeAssistant) -> None:
    """Leaving the choice empty means no AI."""
    entry = MockConfigEntry(domain=DOMAIN, options={"ai_task_entity": "ai_task.claude"})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {}
