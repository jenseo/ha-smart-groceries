"""Tests for who may use the actions on a list."""

from typing import TYPE_CHECKING

import pytest
from homeassistant.core import Context
from homeassistant.exceptions import Unauthorized

from custom_components.smart_groceries.const import DOMAIN

from .helpers import LIST, add, items

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockUser

ON_A_LIST = [
    ("sort", {"store": "Corner Shop"}),
    ("suggest_sections", {"store": "Corner Shop"}),
    # Already there, so that Home Assistant's own action is not used to add it.
    ("add_item", {"item": "milk"}),
]


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize(("action", "data"), ON_A_LIST)
async def test_only_those_who_may_change_the_list_can_use_actions_on_it(
    hass: HomeAssistant, hass_admin_user: MockUser, action: str, data: dict[str, str]
) -> None:
    """Someone who may only see the list can't change it for everyone."""
    await add(hass, "milk", "milk", "apples")
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})

    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            action,
            {"entity_id": LIST, **data},
            blocking=True,
            context=Context(user_id=hass_admin_user.id),
        )

    assert await items(hass) == ["milk", "milk", "apples"]


@pytest.mark.usefixtures("stores")
async def test_those_who_may_change_the_list_can_sort_it(
    hass: HomeAssistant, hass_admin_user: MockUser
) -> None:
    """They do not have to be administrators."""
    await add(hass, "milk", "apples")
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: True}}})

    await hass.services.async_call(
        DOMAIN,
        "sort",
        {"entity_id": LIST, "store": "Market"},
        blocking=True,
        context=Context(user_id=hass_admin_user.id),
    )

    assert await items(hass) == ["apples", "milk"]
