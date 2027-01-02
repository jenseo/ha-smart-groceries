"""What the card is told about a list, and what it can ask for."""

import asyncio
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.components.local_todo.todo import LocalTodoListEntity
from homeassistant.components.todo import TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError

from custom_components.smart_groceries.storage import DATA_KNOWLEDGE

from .helpers import (
    LIST,
    OTHER_LIST,
    add,
    add_once,
    add_with_note,
    check_off,
    choose_ai,
    correct,
    items,
    link,
    notes,
    restart,
    set_up_list,
    sort,
    unlink,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockUser
    from pytest_homeassistant.typing import (
        MockHAClientWebSocket,
        WebSocketGenerator,
    )


BUILT_IN = {"other": "Other", "not_in_store": "Not in this store"}
"""Sections without a name, since the card has it in the language of each person."""


class Card:
    """A card that shows a list."""

    def __init__(self, client: MockHAClientWebSocket) -> None:
        """Use a connection of its own."""
        self._client = client
        self.updates: list[dict[str, Any]] = []

    async def ask(self, message: dict[str, Any]) -> dict[str, Any]:
        """Send something and return the answer, keeping updates that come before."""
        await self._client.send_json_auto_id(message)
        while (answer := await self._client.receive_json())["type"] == "event":
            self.updates.append(answer["event"])
        return answer

    async def view(self) -> dict[str, Any]:
        """Return what the card shows after everything that has happened."""
        await self.ask({"type": "ping"})
        return self.updates[-1]

    async def use_store(self, store_id: str, entity_id: str = LIST) -> dict[str, Any]:
        """Choose a store in the menu."""
        return await self.ask(
            {
                "type": "smart_groceries/list/use_store",
                "entity_id": entity_id,
                "store": store_id,
            }
        )

    async def move(
        self, item: str, section_id: str, entity_id: str = LIST
    ) -> dict[str, Any]:
        """Move an item to another section of the store that is shown."""
        return await self.ask(
            {
                "type": "smart_groceries/list/move_item",
                "entity_id": entity_id,
                "store": (await self.view())["store"],
                "item": item,
                "section": section_id,
            }
        )

    async def undo_move(
        self, moved: dict[str, Any], store_id: str = "corner-shop"
    ) -> dict[str, Any]:
        """Undo a move, with what the card was told when it was made."""
        return await self.ask(
            {
                "type": "smart_groceries/list/undo_move",
                "entity_id": LIST,
                "store": store_id,
                "before": moved["result"]["before"],
            }
        )

    async def add_section(
        self, item: str | None, name: str, entity_id: str = LIST
    ) -> dict[str, Any]:
        """
        Add a section to the store that is shown.

        With an item from "New section…" in its Move to, without from Edit sections.
        """
        return await self.ask(
            {
                "type": "smart_groceries/list/add_section",
                "entity_id": entity_id,
                "store": (await self.view())["store"],
                **({"item": item} if item else {}),
                "name": name,
            }
        )

    async def move_section(self, section_id: str, before: str) -> dict[str, Any]:
        """Drag a heading in Edit sections, to before another section or "Other"."""
        return await self.ask(
            {
                "type": "smart_groceries/list/move_section",
                "entity_id": LIST,
                "store": (await self.view())["store"],
                "section": section_id,
                "before": before,
            }
        )

    async def undo_add_section(
        self, added: dict[str, Any], store_id: str = "corner-shop"
    ) -> dict[str, Any]:
        """Undo a new section, with what the card was told when it was added."""
        return await self.ask(
            {
                "type": "smart_groceries/list/undo_add_section",
                "entity_id": LIST,
                "store": store_id,
                **added["result"],
            }
        )

    async def add(
        self, item: str, store_id: str | None = "corner-shop", **choice: Any
    ) -> dict[str, Any]:
        """Add an item, sorted for the store that is shown, if there is one."""
        return await self.ask(
            {
                "type": "smart_groceries/list/add_item",
                "entity_id": LIST,
                "item": item,
                **({"store": store_id} if store_id else {}),
                **choice,
            }
        )

    async def add_all(
        self, *items: str | dict[str, str], store_id: str | None = "corner-shop"
    ) -> dict[str, Any]:
        """Add several items at once, as after pasting them."""
        return await self.ask(
            {
                "type": "smart_groceries/list/add_items",
                "entity_id": LIST,
                "items": list(items),
                **({"store": store_id} if store_id else {}),
            }
        )

    async def check(self, *items: str) -> list[dict[str, Any]]:
        """Ask what is on the list already of several items, before adding them."""
        answer = await self.ask(
            {
                "type": "smart_groceries/list/check_items",
                "entity_id": LIST,
                "items": list(items),
            }
        )
        assert answer["success"], answer
        return answer["result"]["items"]

    async def undo_add_all(self, added: dict[str, Any]) -> dict[str, Any]:
        """Undo adding several items, with what the card was told when they were."""
        return await self.ask(
            {
                "type": "smart_groceries/list/undo_add_items",
                "entity_id": LIST,
                "undo": added["result"]["undo"],
            }
        )

    async def meals(self) -> list[dict[str, Any]]:
        """Open the Meals view."""
        answer = await self.ask({"type": "smart_groceries/meal/list"})
        assert answer["success"], answer
        return answer["result"]["meals"]

    async def delete_meal(self, meal_id: str) -> dict[str, Any]:
        """Delete a meal in the Meals view."""
        return await self.ask(
            {"type": "smart_groceries/meal/delete", "entity_id": LIST, "meal": meal_id}
        )

    async def save_meal(
        self, name: str, *items: str, meal_id: str | None = None
    ) -> dict[str, Any]:
        """Save a new meal, or change one."""
        return await self.ask(
            {
                "type": "smart_groceries/meal/save",
                "entity_id": LIST,
                **({"meal": meal_id} if meal_id else {}),
                "name": name,
                "items": list(items),
            }
        )

    async def offered_meals(self, text: str) -> list[dict[str, Any]]:
        """Type in the field for adding, and return the meals offered."""
        answer = await self.ask(
            {
                "type": "smart_groceries/list/find_checked_off",
                "entity_id": LIST,
                "text": text,
            }
        )
        assert answer["success"], answer
        return answer["result"]["meals"]

    async def combine(self, *sources: list[str]) -> list[dict[str, Any]]:
        """Ask about the items of several meals, before adding them."""
        answer = await self.ask(
            {
                "type": "smart_groceries/list/combine_items",
                "entity_id": LIST,
                "sources": list(sources),
            }
        )
        assert answer["success"], answer
        return answer["result"]["items"]

    async def link(self, item: str, same_as: str) -> dict[str, Any]:
        """Choose "Same as" in the menu of an item, and another item."""
        return await self.ask(
            {
                "type": "smart_groceries/list/link_item",
                "entity_id": LIST,
                "store": (await self.view())["store"],
                "item": item,
                "same_as": same_as,
            }
        )

    async def unlink(self, item: str) -> dict[str, Any]:
        """Choose "Not the same as" in the menu of an item."""
        return await self.ask(
            {
                "type": "smart_groceries/list/unlink_item",
                "entity_id": LIST,
                "store": (await self.view())["store"],
                "item": item,
            }
        )

    async def type_in_field(self, text: str) -> list[str]:
        """Type in the field for adding, and return the texts of what is offered."""
        return [item["summary"] for item in await self.offered(text)]

    async def offered(self, text: str) -> list[dict[str, Any]]:
        """Type in the field for adding, and return the checked-off items offered."""
        answer = await self.ask(
            {
                "type": "smart_groceries/list/find_checked_off",
                "entity_id": LIST,
                "text": text,
            }
        )
        assert answer["success"], answer
        return answer["result"]["items"]

    async def item(self, summary: str) -> dict[str, Any]:
        """Return what the card is told about an item."""
        view = await self.view()
        return next(item for item in view["items"] if item["summary"] == summary)

    async def suggest(self, entity_id: str = LIST) -> dict[str, Any]:
        """Ask the AI about the unknown products, for the store that is shown."""
        return await self.ask(
            {
                "type": "smart_groceries/list/suggest_sections",
                "entity_id": entity_id,
                "store": (await self.view())["store"],
            }
        )

    async def section_names(self, store_id: str = "corner-shop") -> list[str]:
        """Return the names of a store's sections."""
        view = await self.view()
        (store,) = (store for store in view["stores"] if store["id"] == store_id)
        return [
            section.get("name") or BUILT_IN[section["id"]]
            for section in store["sections"]
        ]

    async def sections(self) -> dict[str, list[str]]:
        """Return the items under each section that has any."""
        view = await self.view()
        store = next(store for store in view["stores"] if store["id"] == view["store"])
        shown = {
            section.get("name") or BUILT_IN[section["id"]]: [
                item["summary"]
                for item in view["items"]
                if item["section"] == section["id"] and not item["completed"]
            ]
            for section in store["sections"]
        }
        return {name: items for name, items in shown.items() if items}


async def show(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    entity_id: str = LIST,
    **options: Any,
) -> Card:
    """Show a list in a card, with the checked-off items collapsed unless asked."""
    card = Card(await hass_ws_client(hass))
    answer = await card.ask(
        {"type": "smart_groceries/list/subscribe", "entity_id": entity_id, **options}
    )
    assert answer["success"], answer
    return card


@pytest.mark.usefixtures("stores")
async def test_items_are_shown_by_section_whatever_order_the_list_is_in(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The first store is shown if none is current. Unknown items are last."""
    await add(hass, "soap", "milk 2 l", "candles", "bananas", "bread", "Apples")

    card = await show(hass, hass_ws_client)

    sections = await card.sections()
    assert list(sections.items()) == [
        ("Fruit and greens", ["Apples", "bananas"]),
        ("Bakery", ["bread"]),
        ("Dairy and eggs", ["milk 2 l"]),
        ("Other", ["candles", "soap"]),
    ]


@pytest.mark.usefixtures("stores")
async def test_the_card_follows_the_list(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Someone else can add items and check them off."""
    card = await show(hass, hass_ws_client)

    await add(hass, "milk", "apples")

    assert await card.sections() == {
        "Fruit and greens": ["apples"],
        "Dairy and eggs": ["milk"],
    }

    await check_off(hass, "milk")

    assert await card.sections() == {"Fruit and greens": ["apples"]}


@pytest.mark.usefixtures("stores")
async def test_checked_off_items_are_only_counted_while_collapsed(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """They can be hundreds, and nobody looks at them until they are opened."""
    await add(hass, "milk", "bread", "apples")
    await check_off(hass, "bread")
    await check_off(hass, "apples")

    view = await (await show(hass, hass_ws_client)).view()

    assert [item["summary"] for item in view["items"]] == ["milk"]
    assert view["checked_off"] == len(["bread", "apples"])


@pytest.mark.usefixtures("stores")
async def test_checked_off_items_are_sent_when_open(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """And they are kept up to date, in the order to show them."""
    await add(hass, "milk", "bread", "apples")
    await check_off(hass, "bread")
    card = await show(hass, hass_ws_client, with_checked_off=True)

    await check_off(hass, "apples")

    view = await card.view()
    assert [
        (item["summary"], item["section"], item["completed"]) for item in view["items"]
    ] == [
        ("apples", "produce", True),
        ("bread", "bakery", True),
        ("milk", "dairy", False),
    ]
    assert view["checked_off"] == len(["apples", "bread"])


@pytest.mark.usefixtures("stores")
async def test_a_collapsed_group_is_not_told_when_only_checked_off_items_change(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Such as when one is renamed. The count is all it shows of them."""
    await add(hass, "milk", "bread")
    await check_off(hass, "bread")
    card = await show(hass, hass_ws_client)
    await card.view()
    before = len(card.updates)

    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": LIST, "item": "bread", "rename": "rye bread"},
        blocking=True,
    )
    await card.view()

    assert len(card.updates) == before


@pytest.mark.usefixtures("stores")
async def test_the_card_follows_what_is_learned(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Sections and links can be changed with actions, without changing the list."""
    await add(hass, "yoghurt")
    card = await show(hass, hass_ws_client)
    assert await card.sections() == {"Other": ["yoghurt"]}

    await link(hass, "yoghurt", "milk")
    assert await card.sections() == {"Dairy and eggs": ["yoghurt"]}

    await unlink(hass, "yoghurt")
    assert await card.sections() == {"Other": ["yoghurt"]}

    await correct(hass, "yoghurt", "Bakery")
    assert await card.sections() == {"Bakery": ["yoghurt"]}


async def test_the_card_follows_the_stores(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """Stores can be edited in the setup screens while the card is shown."""
    await add(hass, "milk", "bread")
    card = await show(hass, hass_ws_client)

    hass.config_entries.async_update_subentry(
        stores,
        stores.subentries["corner-shop"],
        title="Village Shop",
        data={"sections": [{"id": "dairy", "name": "Cold things"}]},
    )
    await hass.async_block_till_done()

    assert (await card.view())["stores"][0]["name"] == "Village Shop"
    assert await card.sections() == {"Cold things": ["milk"], "Other": ["bread"]}


@pytest.mark.usefixtures("stores")
async def test_the_card_follows_the_current_store(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The list can be sorted for another store with the action."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    assert (await card.view())["store"] == "corner-shop"

    await sort(hass, store="Market")

    assert (await card.view())["store"] == "market"


@pytest.mark.usefixtures("stores")
async def test_the_card_follows_a_list_that_is_reloaded(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The list is not available for a moment, and then works as before."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    (entry,) = hass.config_entries.async_entries("local_todo")

    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert (await card.view())["items"] is None

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await add(hass, "bread")

    assert await card.sections() == {"Bakery": ["bread"], "Dairy and eggs": ["milk"]}


@pytest.mark.usefixtures("stores")
async def test_the_card_is_not_told_about_each_move_while_sorting(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Sorting moves one item at a time, but the card looks the same all along."""
    await sort(hass, store="Corner Shop")
    await add(hass, "soap", "milk", "bread", "bananas", "apples")
    card = await show(hass, hass_ws_client)
    await card.view()
    before = len(card.updates)

    await sort(hass)
    await card.view()

    assert len(card.updates) == before


@pytest.mark.usefixtures("stores")
async def test_a_card_that_is_closed_is_not_told_anything(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Cards are opened and closed all the time."""
    card = await show(hass, hass_ws_client)
    await card.view()
    before = len(card.updates)

    await card.ask({"type": "unsubscribe_events", "subscription": 1})
    await add(hass, "milk")
    await card.view()

    assert len(card.updates) == before


async def test_without_stores_the_items_are_in_the_order_of_the_list(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """There are no sections to show them under."""
    await add(hass, "milk", "bread", "apples")
    card = await show(hass, hass_ws_client)

    for store_id in ("corner-shop", "market"):
        hass.config_entries.async_remove_subentry(stores, store_id)
    await hass.async_block_till_done()

    view = await card.view()
    assert view["stores"] == []
    assert view["store"] is None
    assert [(item["summary"], item["section"]) for item in view["items"]] == [
        ("milk", None),
        ("bread", None),
        ("apples", None),
    ]


@pytest.mark.usefixtures("stores")
async def test_a_list_that_does_not_exist_yet_is_shown_when_it_does(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """While Home Assistant starts, the card can be there before the list."""
    card = await show(hass, hass_ws_client, entity_id=OTHER_LIST)
    assert (await card.view())["items"] is None

    await set_up_list(hass, "Summer house", "summer_house")
    await add(hass, "milk", entity_id=OTHER_LIST)

    assert await card.sections() == {"Dairy and eggs": ["milk"]}


@pytest.fixture
def fixed_order(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make lists that cannot be reordered, like those of some other integrations."""
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(lambda _: TodoListEntityFeature.CREATE_TODO_ITEM),
    )


@pytest.mark.usefixtures("fixed_order", "stores")
async def test_a_list_that_cannot_be_reordered_is_shown_by_section(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Though the list itself keeps its order."""
    await add(hass, "milk", "apples")

    card = await show(hass, hass_ws_client)

    assert list(await card.sections()) == ["Fruit and greens", "Dairy and eggs"]


@pytest.mark.usefixtures("stores")
async def test_choosing_a_store_sorts_the_list(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The store becomes the current one, also for actions."""
    await add(hass, "milk", "apples", "bread")
    card = await show(hass, hass_ws_client)

    assert (await card.use_store("market"))["success"]

    assert (await card.view())["store"] == "market"
    assert await items(hass) == ["apples", "bread", "milk"]

    assert (await card.use_store("corner-shop"))["success"]
    await add(hass, "bananas")
    await sort(hass, store=None)

    assert await items(hass) == ["apples", "bananas", "bread", "milk"]


@pytest.mark.usefixtures("fixed_order", "stores")
async def test_a_store_can_be_chosen_for_a_list_that_cannot_be_reordered(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Only how the card shows it changes."""
    await add(hass, "milk", "apples")
    card = await show(hass, hass_ws_client)

    assert (await card.use_store("market"))["success"]

    assert (await card.view())["store"] == "market"
    assert await items(hass) == ["milk", "apples"]


@pytest.mark.usefixtures("stores")
async def test_choosing_a_store_makes_a_list_that_cannot_be_reordered_shopping(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Its duplicates are removed from then on, as for lists that are sorted."""
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(
            lambda _: (
                TodoListEntityFeature.CREATE_TODO_ITEM
                | TodoListEntityFeature.UPDATE_TODO_ITEM
                | TodoListEntityFeature.DELETE_TODO_ITEM
            )
        ),
    )
    card = await show(hass, hass_ws_client)
    await card.use_store("market")

    await add(hass, "milk", "milk")
    await hass.async_block_till_done()

    assert await items(hass) == ["milk"]


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_choose_a_store(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """Someone who may only see the list can't sort it for everyone."""
    await add(hass, "milk", "apples")
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: True}}})
    assert (await card.use_store("market"))["success"]
    assert await items(hass) == ["apples", "milk"]

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})
    assert (await card.use_store("corner-shop"))["error"]["code"] == "unauthorized"

    assert (await card.view())["store"] == "market"
    assert await items(hass) == ["apples", "milk"]


@pytest.mark.usefixtures("stores")
async def test_choosing_a_store_that_was_just_removed_is_explained(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The menu can be open while someone else removes the store."""
    card = await show(hass, hass_ws_client)

    answer = await card.use_store("gone")

    assert answer["error"]["message"] == "That store no longer exists"


@pytest.mark.usefixtures("stores")
async def test_the_store_chosen_last_is_used_when_sorting_is_slow(
    hass: HomeAssistant, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Another store can be chosen, here or by someone else, before it is done."""
    for product in ("candles", "milk", "bread"):
        await correct(hass, product, "Stalls", store="Market")
    await add(hass, "apples", "candles", "bananas", "milk", "bread")
    move = LocalTodoListEntity.async_move_todo_item

    async def move_slowly(*args: Any) -> None:
        """Move an item like a list on the internet does."""
        await asyncio.sleep(0.001)
        await move(*args)

    monkeypatch.setattr(LocalTodoListEntity, "async_move_todo_item", move_slowly)

    await asyncio.gather(sort(hass, store="Market"), sort(hass, store="Corner Shop"))

    assert await items(hass) == ["apples", "bananas", "bread", "milk", "candles"]


@pytest.mark.usefixtures("stores")
async def test_moving_an_item_is_remembered_and_sorts_the_list(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """It is the product that is moved, whatever the amount."""
    await add(hass, "apples", "milk", "yoghurt 2 l")
    card = await show(hass, hass_ws_client)

    assert (await card.move("yoghurt 2 l", "bakery"))["success"]

    assert await items(hass) == ["apples", "yoghurt 2 l", "milk"]
    await add(hass, "Yoghurt")
    assert (await card.sections())["Bakery"] == ["yoghurt 2 l", "Yoghurt"]


@pytest.mark.usefixtures("stores")
async def test_undoing_a_move_restores_the_section_it_had(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The list is sorted again too."""
    await add(hass, "apples", "bread", "milk")
    card = await show(hass, hass_ws_client)
    moved = await card.move("milk", "produce")
    assert await items(hass) == ["apples", "milk", "bread"]

    assert (await card.undo_move(moved))["success"]

    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.usefixtures("stores")
async def test_undoing_a_move_forgets_what_was_not_known(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Otherwise "Other" would win over the section of what it is linked to later."""
    await add(hass, "yoghurt")
    card = await show(hass, hass_ws_client)

    await card.undo_move(await card.move("yoghurt", "bakery"))
    assert await card.sections() == {"Other": ["yoghurt"]}

    await link(hass, "milk", "yoghurt")
    assert await card.sections() == {"Dairy and eggs": ["yoghurt"]}


@pytest.mark.usefixtures("stores")
async def test_undoing_a_move_restores_each_linked_spelling(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """
    They can have different sections, which shows when the link is undone.

    With different amounts, since the same product is otherwise kept once.
    """
    await link(hass, "bread", "milk")
    await add(hass, "bread", "milk 1 l")
    card = await show(hass, hass_ws_client)

    moved = await card.move("bread", "produce")
    assert await card.sections() == {"Fruit and greens": ["bread", "milk 1 l"]}
    await card.undo_move(moved)
    assert await card.sections() == {"Dairy and eggs": ["bread", "milk 1 l"]}

    await unlink(hass, "bread")
    assert await card.sections() == {
        "Bakery": ["bread"],
        "Dairy and eggs": ["milk 1 l"],
    }


async def test_a_section_that_is_removed_before_undo_stays_forgotten(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """Its products go to "Other", and not to the section of a linked spelling."""
    await link(hass, "bread", "milk")
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    moved = await card.move("milk", "produce")
    shop = stores.subentries["corner-shop"]
    hass.config_entries.async_update_subentry(
        stores, shop, data={"sections": shop.data["sections"][:2]}
    )
    await hass.async_block_till_done()

    assert (await card.undo_move(moved))["success"]

    assert await card.sections() == {"Other": ["milk"]}


@pytest.mark.usefixtures("stores")
async def test_moving_to_a_section_that_was_just_removed_is_explained(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The menu can be open while someone else edits the store."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)

    answer = await card.move("milk", "gone")

    assert answer["error"]["message"] == "That section no longer exists"
    assert await card.sections() == {"Dairy and eggs": ["milk"]}


@pytest.mark.usefixtures("stores")
async def test_an_item_can_be_moved_to_other(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """It is in every store, without being saved with it."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)

    assert (await card.move("milk", "other"))["success"]

    assert await card.sections() == {"Other": ["milk"]}


@pytest.mark.usefixtures("stores")
async def test_an_item_can_be_moved_to_not_in_this_store_and_back(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """It is the last section, after "Other", and the move is undone like any other."""
    await add(hass, "milk", "soap")
    card = await show(hass, hass_ws_client)

    moved = await card.move("milk", "not_in_store")

    assert moved["success"]
    assert list((await card.sections()).items()) == [
        ("Other", ["soap"]),
        ("Not in this store", ["milk"]),
    ]
    assert await items(hass) == ["soap", "milk"]

    await card.undo_move(moved)
    assert await card.sections() == {"Dairy and eggs": ["milk"], "Other": ["soap"]}


@pytest.mark.usefixtures("stores")
async def test_moving_an_item_does_not_switch_back_to_another_store(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Someone else can switch while an item is being moved."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    await card.view()
    await sort(hass, store="Market")

    moved = await card.ask(
        {
            "type": "smart_groceries/list/move_item",
            "entity_id": LIST,
            "store": "corner-shop",
            "item": "milk",
            "section": "bakery",
        }
    )
    assert (await card.view())["store"] == "market"
    await card.undo_move(moved)
    assert (await card.view())["store"] == "market"


@pytest.mark.usefixtures("fixed_order", "stores")
async def test_items_can_be_moved_in_a_list_that_cannot_be_reordered(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Only where the card shows them changes."""
    await add(hass, "milk", "apples")
    card = await show(hass, hass_ws_client)

    moved = await card.move("milk", "bakery")

    assert (await card.sections())["Bakery"] == ["milk"]
    assert await items(hass) == ["milk", "apples"]
    assert (await card.undo_move(moved))["success"]
    assert (await card.sections())["Dairy and eggs"] == ["milk"]


@pytest.mark.usefixtures("stores")
async def test_a_move_can_be_undone_also_if_the_list_could_not_be_sorted(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The section has been remembered, so the answer has to say what it was before."""
    await add(hass, "bread", "milk")
    card = await show(hass, hass_ws_client)

    async def no_connection(*_: Any) -> None:
        """Fail like a list on the internet can do."""
        msg = "No connection"
        raise HomeAssistantError(msg)

    monkeypatch.setattr(LocalTodoListEntity, "async_move_todo_item", no_connection)
    moved = await card.move("milk", "produce")

    assert await items(hass) == ["bread", "milk"]
    await card.undo_move(moved)
    assert await card.sections() == {"Bakery": ["bread"], "Dairy and eggs": ["milk"]}


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_move_items(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """They do not have to be administrators."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: True}}})
    moved = await card.move("milk", "bakery")
    assert moved["success"]

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})
    assert (await card.move("milk", "produce"))["error"]["code"] == "unauthorized"
    assert (await card.undo_move(moved))["error"]["code"] == "unauthorized"
    assert await card.sections() == {"Bakery": ["milk"]}


@pytest.mark.usefixtures("stores")
async def test_a_new_section_is_added_last_and_gets_the_item(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Before "Other", in the store that is shown. The list is sorted for it."""
    await add(hass, "soap", "apples", "milk")
    card = await show(hass, hass_ws_client)

    assert (await card.add_section("soap", " Household "))["success"]

    assert await card.section_names() == [
        "Fruit and greens",
        "Bakery",
        "Dairy and eggs",
        "Household",
        "Other",
        "Not in this store",
    ]
    assert await items(hass) == ["apples", "milk", "soap"]
    assert (await card.sections())["Household"] == ["soap"]


@pytest.mark.usefixtures("stores")
async def test_undoing_a_new_section_moves_the_item_back_and_removes_it(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The store is as it was, and the list is sorted again."""
    await add(hass, "apples", "milk", "bread")
    card = await show(hass, hass_ws_client)
    added = await card.add_section("milk", "Fridge")

    assert (await card.undo_add_section(added))["success"]

    assert "Fridge" not in await card.section_names()
    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.parametrize(
    ("name", "message"),
    [
        (" ", "Every section needs a name. Name or remove the empty ones"),
        (
            "dairy and eggs",
            "Two sections have the same name. Rename or remove one of them",
        ),
        (
            "Övrigt",
            (
                'Every store already has "Other" and "Not in this store". '
                "Remove the section or choose another name"
            ),
        ),
        (
            "inte i denna butik",
            (
                'Every store already has "Other" and "Not in this store". '
                "Remove the section or choose another name"
            ),
        ),
    ],
)
@pytest.mark.usefixtures("stores")
async def test_a_new_section_follows_the_rules_of_the_setup_screens(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, name: str, message: str
) -> None:
    """Nothing changes, and the card is told why, as in the setup screens."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)

    answer = await card.add_section("milk", name)

    assert answer["error"]["message"] == message
    assert await card.section_names() == [
        "Fruit and greens",
        "Bakery",
        "Dairy and eggs",
        "Other",
        "Not in this store",
    ]
    assert await card.sections() == {"Dairy and eggs": ["milk"]}


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_add_sections(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """The same rule as for moving an item. They do not have to be administrators."""
    await add(hass, "soap")
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: True}}})
    added = await card.add_section("soap", "Household")
    assert added["success"]

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})
    assert (await card.add_section("soap", "Cleaning"))["error"]["code"] == (
        "unauthorized"
    )
    assert (await card.undo_add_section(added))["error"]["code"] == "unauthorized"
    assert await card.sections() == {"Household": ["soap"]}


@pytest.mark.usefixtures("stores")
async def test_a_section_can_be_added_without_an_item(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """From Edit sections. It is empty, and Undo removes it again."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)

    added = await card.add_section(None, "Fridge")

    assert added["success"]
    assert (await card.section_names())[-3:] == [
        "Fridge",
        "Other",
        "Not in this store",
    ]
    assert await card.sections() == {"Dairy and eggs": ["milk"]}
    assert (await card.undo_add_section(added))["success"]
    assert "Fridge" not in await card.section_names()


@pytest.mark.usefixtures("stores")
async def test_moving_a_section_changes_the_order_and_sorts_the_list(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Before another section, or last before "Other"."""
    await add(hass, "apples", "bread", "milk")
    card = await show(hass, hass_ws_client)

    assert (await card.move_section("dairy", "produce"))["success"]
    assert await card.section_names() == [
        "Dairy and eggs",
        "Fruit and greens",
        "Bakery",
        "Other",
        "Not in this store",
    ]
    assert await items(hass) == ["milk", "apples", "bread"]

    assert (await card.move_section("dairy", "other"))["success"]
    assert await card.section_names() == [
        "Fruit and greens",
        "Bakery",
        "Dairy and eggs",
        "Other",
        "Not in this store",
    ]
    assert await items(hass) == ["apples", "bread", "milk"]


@pytest.mark.parametrize(
    ("section_id", "before"), [("gone", "dairy"), ("dairy", "gone")]
)
@pytest.mark.usefixtures("stores")
async def test_moving_a_section_that_was_just_removed_is_explained(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    section_id: str,
    before: str,
) -> None:
    """Edit sections can be open while someone else edits the store in the setup."""
    card = await show(hass, hass_ws_client)
    names = await card.section_names()

    answer = await card.move_section(section_id, before)

    assert answer["error"]["message"] == "That section no longer exists"
    assert await card.section_names() == names


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_move_sections(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """The same rule as for moving an item. They do not have to be administrators."""
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: True}}})
    assert (await card.move_section("dairy", "produce"))["success"]

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})
    answer = await card.move_section("dairy", "other")
    assert answer["error"]["code"] == "unauthorized"
    assert (await card.section_names())[0] == "Dairy and eggs"


@pytest.mark.usefixtures("stores")
async def test_adding_an_item_sorts_the_list_for_the_store_that_is_shown(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Also when no store has been used for the list, and the first one is shown."""
    await add(hass, "milk", "apples")
    card = await show(hass, hass_ws_client)

    added = await card.add("bread")

    assert added["result"] == {"result": "added", "similar": []}
    assert await items(hass) == ["apples", "bread", "milk"]
    assert (await card.view())["store"] == "corner-shop"


@pytest.mark.usefixtures("stores")
async def test_the_same_amount_is_not_added_in_the_card(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The card says that it is already there."""
    await add(hass, "milk 2 l", "milk x3")
    card = await show(hass, hass_ws_client)

    answer = (await card.add("2L Milk"))["result"]

    assert answer["result"] == "already_there"
    assert [item["summary"] for item in answer["similar"]] == ["milk 2 l", "milk x3"]
    assert await items(hass) == ["milk 2 l", "milk x3"]


@pytest.mark.usefixtures("stores")
async def test_another_amount_is_not_added_before_the_user_chose(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The card asks first, unlike the action."""
    await add(hass, "milk 2 l")
    card = await show(hass, hass_ws_client)

    answer = (await card.add("milk 1 l"))["result"]

    assert answer["result"] == "similar"
    assert [item["summary"] for item in answer["similar"]] == ["milk 2 l"]
    assert await items(hass) == ["milk 2 l"]


@pytest.mark.usefixtures("stores")
async def test_another_amount_can_be_added_too(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The list is then sorted, so the two are together."""
    await add(hass, "milk 2 l", "apples")
    card = await show(hass, hass_ws_client)

    answer = (await card.add("milk 1 l", add_too=True))["result"]

    assert answer["result"] == "added"
    assert await items(hass) == ["apples", "milk 2 l", "milk 1 l"]


@pytest.mark.usefixtures("stores")
async def test_only_the_chosen_item_is_replaced(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """It keeps its place in the history of the list, with the new text."""
    await add(hass, "milk 2 l", "bread", "Milk x3")
    card = await show(hass, hass_ws_client)
    similar = (await card.add("milk 1 l"))["result"]["similar"]

    answer = await card.add("milk 1 l", replace=similar[1]["uid"])

    assert answer["result"]["result"] == "replaced"
    assert await items(hass) == ["bread", "milk 2 l", "milk 1 l"]


@pytest.mark.usefixtures("stores")
async def test_an_item_that_is_gone_is_not_replaced(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """If it was checked off meanwhile, the user is asked again about what is left."""
    await add(hass, "milk 2 l", "milk x3")
    card = await show(hass, hass_ws_client)
    similar = (await card.add("milk 1 l"))["result"]["similar"]
    await check_off(hass, "milk 2 l")

    answer = (await card.add("milk 1 l", replace=similar[0]["uid"]))["result"]

    assert answer["result"] == "similar"
    assert [item["summary"] for item in answer["similar"]] == ["milk x3"]
    assert await items(hass) == ["milk x3"]
    # Not kept as checked off either, since the product is left to buy.
    assert await items(hass, "completed") == []


@pytest.mark.usefixtures("stores")
async def test_undoing_a_check_off_beside_another_amount_brings_it_back(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The item checked off is gone at once, as a duplicate, so Undo adds it again."""
    await sort(hass)
    await add(hass, "milk 1 l", "milk 2 l")
    card = await show(hass, hass_ws_client)
    tapped = next(
        item for item in (await card.view())["items"] if item["summary"] == "milk 2 l"
    )
    await check_off(hass, "milk 2 l")
    await hass.async_block_till_done()
    assert await items(hass, "completed") == []

    answer = await card.add("milk 2 l", uncheck=tapped["uid"], add_too=True)

    assert answer["result"]["result"] == "added"
    assert sorted(await items(hass)) == ["milk 1 l", "milk 2 l"]


@pytest.mark.usefixtures("stores")
async def test_a_note_that_is_edited_or_removed_is_told(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """As the card does it, with Home Assistant's own action."""
    await add_with_note(hass, "Milk", "lactose-free")
    card = await show(hass, hass_ws_client)

    async def edit(note: str | None) -> dict[str, Any]:
        """Save a note and return the item as the card then shows it."""
        [item] = (await card.view())["items"]
        await hass.services.async_call(
            "todo",
            "update_item",
            {"entity_id": LIST, "item": item["uid"], "description": note},
            blocking=True,
        )
        [item] = (await card.view())["items"]
        return item

    assert (await edit("for Saturday\n2 l"))["note"] == "for Saturday\n2 l"
    assert "note" not in await edit(None)


@pytest.mark.usefixtures("stores")
async def test_another_note_asks_first_and_is_told(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """So that the user can tell the items apart. Replacing clears the note."""
    await add_with_note(hass, "Milk", "lactose-free")
    card = await show(hass, hass_ws_client)

    asked = (await card.add("Milk"))["result"]

    assert asked["result"] == "similar"
    [similar] = asked["similar"]
    assert (similar["summary"], similar["note"]) == ("Milk", "lactose-free")
    assert await notes(hass) == [("Milk", "lactose-free")]

    answer = await card.add("Milk", replace=similar["uid"])

    assert answer["result"]["result"] == "replaced"
    assert await notes(hass) == [("Milk", "")]


@pytest.mark.usefixtures("stores")
async def test_an_item_that_is_picked_is_brought_back_with_its_note(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Whether unchecked, or offered while typing, which tells the note."""
    await add_with_note(hass, "Milk", "lactose-free")
    await check_off(hass, "Milk")
    card = await show(hass, hass_ws_client)
    [offered] = await card.offered("mi")
    assert (offered["summary"], offered["note"]) == ("Milk", "lactose-free")

    answer = await card.add("Milk", uncheck=offered["uid"])

    assert answer["result"]["result"] == "added"
    assert await notes(hass) == [("Milk", "lactose-free")]


@pytest.mark.usefixtures("stores")
async def test_undoing_a_check_off_beside_another_note_brings_it_back(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The item checked off is gone at once, so the card tells what its note was."""
    await sort(hass)
    await add_with_note(hass, "Milk", "lactose-free")
    await add(hass, "Milk")
    card = await show(hass, hass_ws_client)
    tapped = next(item for item in (await card.view())["items"] if "note" in item)
    await check_off(hass, tapped["uid"])
    await hass.async_block_till_done()
    assert await notes(hass) == [("Milk", "")]
    assert await notes(hass, "completed") == []

    answer = await card.add(
        "Milk", uncheck=tapped["uid"], note=tapped["note"], add_too=True
    )

    assert answer["result"]["result"] == "added"
    assert sorted(await notes(hass)) == [("Milk", ""), ("Milk", "lactose-free")]


@pytest.mark.usefixtures("stores")
async def test_an_item_can_be_replaced_if_the_list_cannot_change_notes(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The note then stays, since only the app of the list can change it."""
    await add_with_note(hass, "Milk", "lactose-free")
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(
            lambda _: (
                TodoListEntityFeature.CREATE_TODO_ITEM
                | TodoListEntityFeature.UPDATE_TODO_ITEM
            )
        ),
    )
    card = await show(hass, hass_ws_client)
    [similar] = (await card.add("milk 2 l"))["result"]["similar"]

    answer = await card.add("milk 2 l", replace=similar["uid"])

    assert answer["result"]["result"] == "replaced"
    assert await notes(hass) == [("milk 2 l", "lactose-free")]


@pytest.mark.usefixtures("stores")
async def test_the_item_that_is_brought_back_is_the_one_tapped(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Lists that cannot remove items can have more than one checked off."""
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(
            lambda _: (
                TodoListEntityFeature.CREATE_TODO_ITEM
                | TodoListEntityFeature.UPDATE_TODO_ITEM
            )
        ),
    )
    await add(hass, "milk", "milk 2 l")
    await check_off(hass, "milk")
    await check_off(hass, "milk 2 l")
    card = await show(hass, hass_ws_client, with_checked_off=True)
    tapped = next(
        item for item in (await card.view())["items"] if item["summary"] == "milk 2 l"
    )

    answer = await card.add("milk 2 l", uncheck=tapped["uid"])

    assert answer["result"]["result"] == "added"
    assert await items(hass) == ["milk 2 l"]
    assert await items(hass, "completed") == ["milk"]


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_add_in_the_card(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """They do not have to be administrators."""
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: True}}})
    assert (await card.add("milk"))["success"]

    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})
    assert (await card.add("bread"))["error"]["code"] == "unauthorized"
    assert await items(hass) == ["milk"]


async def test_without_stores_items_are_just_added_in_the_card(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """There is no store to sort for, but duplicates are still found."""
    for store_id in ("corner-shop", "market"):
        hass.config_entries.async_remove_subentry(stores, store_id)
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)

    assert (await card.add("bread", None))["result"]["result"] == "added"
    assert (await card.add("Milk", None))["result"]["result"] == "already_there"
    assert await items(hass) == ["milk", "bread"]


@pytest.mark.usefixtures("stores")
async def test_several_items_are_added_at_once_and_then_sorted_once(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sorting after each would be slow on lists that are kept somewhere else."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    done = []
    for name in ("async_create_todo_item", "async_move_todo_item"):
        original = getattr(LocalTodoListEntity, name)

        async def noted(
            *args: Any, name: str = name, original: Any = original, **kwargs: Any
        ) -> None:
            done.append(name)
            await original(*args, **kwargs)

        monkeypatch.setattr(LocalTodoListEntity, name, noted)

    answer = await card.add_all("bread", "2 apples", "cheese")

    assert (answer["result"]["done"], answer["result"]["error"]) == (3, None)
    assert await items(hass) == ["2 apples", "bread", "milk", "cheese"]
    assert done[:3] == ["async_create_todo_item"] * 3
    assert set(done[3:]) == {"async_move_todo_item"}


@pytest.mark.usefixtures("stores")
async def test_of_several_items_the_same_thing_is_not_added_again(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Neither if it is on the list nor if it is there twice. Other amounts are."""
    await add(hass, "milk 2 l", "bread")
    await check_off(hass, "bread")
    card = await show(hass, hass_ws_client)

    answer = await card.add_all("2L Milk", "milk 1 l", "Bread", "salt", "Salt")

    assert (answer["result"]["done"], answer["result"]["error"]) == (5, None)
    assert sorted(await items(hass)) == ["Bread", "milk 1 l", "milk 2 l", "salt"]
    assert await items(hass, "completed") == []


@pytest.mark.usefixtures("stores")
@pytest.mark.parametrize("error", [HomeAssistantError("It is full"), OSError("Gone")])
async def test_adding_several_items_stops_at_the_first_that_fails(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
) -> None:
    """The card is told how many were done. Those are sorted, and the rest can wait."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    create = LocalTodoListEntity.async_create_todo_item

    async def create_all_but_cheese(entity: LocalTodoListEntity, item: Any) -> None:
        if item.summary == "cheese":
            raise error
        await create(entity, item)

    monkeypatch.setattr(
        LocalTodoListEntity, "async_create_todo_item", create_all_but_cheese
    )

    answer = (await card.add_all("bread", "cheese", "apples"))["result"]

    assert answer["done"] == 1
    assert answer["error"]["message"] == str(error)
    assert await items(hass) == ["bread", "milk"]


@pytest.mark.usefixtures("stores")
async def test_only_so_many_items_can_be_added_at_once(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Such as when a whole document is pasted by mistake."""
    card = await show(hass, hass_ws_client)

    answer = await card.add_all(*(f"thing {index}" for index in range(101)))

    assert answer["error"]["code"] == "invalid_format"
    assert await items(hass) == []


async def test_without_stores_several_items_are_just_added(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """In the order they were given."""
    for store_id in ("corner-shop", "market"):
        hass.config_entries.async_remove_subentry(stores, store_id)
    card = await show(hass, hass_ws_client)

    await card.add_all("milk", "bread", store_id=None)

    assert await items(hass) == ["milk", "bread"]


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_add_several_items(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """As with one item."""
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})

    answer = await card.add_all("bread", "milk")

    assert answer["error"]["code"] == "unauthorized"
    assert await items(hass) == []


@pytest.mark.usefixtures("stores")
async def test_the_same_amount_in_several_meals_is_bought_for_each(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Without an amount, one is enough. Other amounts are kept apart."""
    await link(hass, "mince", "minced meat")
    card = await show(hass, hass_ws_client)

    combined = await card.combine(
        ["500 g minced meat", "salt", "tortillas"],
        ["pasta", "Salt", "mince 500 g"],
        ["minced meat 400 g", "500g minced meat", "pasta 1 kg"],
    )

    assert [(item["text"], item["result"]) for item in combined] == [
        ("3 x 500 g minced meat", "added"),
        ("salt", "added"),
        ("tortillas", "added"),
        ("pasta", "added"),
        ("minced meat 400 g", "added"),
        ("pasta 1 kg", "added"),
    ]


@pytest.mark.usefixtures("stores")
async def test_what_is_there_twice_in_one_source_is_not_bought_twice(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Such as in pasted lines, where it is told that it is the same."""
    card = await show(hass, hass_ws_client)

    combined = await card.combine(["milk 2 l", "bread", "Milk 2 l"], ["salt"])

    assert [(item["text"], item["same_as"]) for item in combined] == [
        ("milk 2 l", 0),
        ("bread", 1),
        ("Milk 2 l", 0),
        ("salt", 3),
    ]


@pytest.mark.usefixtures("stores")
async def test_more_can_be_bought_of_what_is_on_the_list_already(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """If it has an amount. The item is changed, and Undo changes it back."""
    await add(hass, "Minced meat 500 g", "salt")
    card = await show(hass, hass_ws_client)
    meat, salt = await card.check("500 g minced meat", "salt")
    assert meat["more"]["item"] == "Minced meat 2 x 500 g"
    assert "more" not in salt

    added = await card.add_all(meat["more"], "bread")
    assert sorted(await items(hass)) == ["Minced meat 2 x 500 g", "bread", "salt"]

    assert (await card.undo_add_all(added))["success"]
    assert sorted(await items(hass)) == ["Minced meat 500 g", "salt"]


@pytest.mark.usefixtures("stores")
async def test_more_of_an_item_that_was_checked_off_meanwhile_is_not_added(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Only the amount of the meal is then left to buy."""
    await add(hass, "minced meat 500 g")
    card = await show(hass, hass_ws_client)
    (meat,) = await card.check("500 g minced meat")
    await check_off(hass, "minced meat 500 g")

    await card.add_all(meat["more"])

    assert await items(hass) == ["500 g minced meat"]


@pytest.mark.usefixtures("stores")
async def test_adding_several_items_can_be_undone(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """New ones are removed, and checked-off ones are as before. Others are left."""
    await add(hass, "milk 2 l", "cheese")
    await add_with_note(hass, "Bread", "for Saturday")
    await check_off(hass, "Bread")
    card = await show(hass, hass_ws_client)

    added = await card.add_all("bread 2 st", "apples", "milk 1 l", "Cheese")
    assert sorted(await items(hass)) == [
        "apples",
        "bread 2 st",
        "cheese",
        "milk 1 l",
        "milk 2 l",
    ]
    answer = await card.undo_add_all(added)

    assert answer["success"], answer
    await hass.async_block_till_done()
    assert sorted(await items(hass)) == ["cheese", "milk 2 l"]
    assert await notes(hass, "completed") == [("Bread", "for Saturday")]


@pytest.mark.usefixtures("stores")
async def test_undoing_leaves_what_was_checked_off_or_removed_meanwhile(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Someone else can already be in the store."""
    card = await show(hass, hass_ws_client)
    added = await card.add_all("bread", "apples", "milk")
    await check_off(hass, "bread")
    await hass.services.async_call(
        "todo", "remove_item", {"entity_id": LIST, "item": "apples"}, blocking=True
    )

    answer = await card.undo_add_all(added)

    assert answer["success"], answer
    assert await items(hass) == []
    assert await items(hass, "completed") == ["bread"]


@pytest.mark.usefixtures("stores")
async def test_adding_cannot_be_undone_on_lists_that_cannot_delete(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The card then does not offer it, unless items were only unchecked."""
    await add(hass, "bread")
    await check_off(hass, "bread")
    monkeypatch.setattr(
        LocalTodoListEntity,
        "supported_features",
        property(
            lambda _: (
                TodoListEntityFeature.CREATE_TODO_ITEM
                | TodoListEntityFeature.UPDATE_TODO_ITEM
            )
        ),
    )
    card = await show(hass, hass_ws_client)

    assert (await card.add_all("apples"))["result"]["undo"] is None
    assert len((await card.add_all("bread"))["result"]["undo"]) == 1


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_undo_or_save_meals(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """As with adding."""
    card = await show(hass, hass_ws_client)
    added = await card.add_all("bread", "milk")
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})

    assert (await card.undo_add_all(added))["error"]["code"] == "unauthorized"
    answer = await card.save_meal("Taco night", "tortillas")
    assert answer["error"]["code"] == "unauthorized"
    answer = await card.delete_meal("some-meal")
    assert answer["error"]["code"] == "unauthorized"
    assert await items(hass) == ["bread", "milk"]
    assert await card.offered_meals("taco") == []


async def test_a_saved_meal_is_offered_while_typing_also_after_a_restart(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """With its items as they were written."""
    card = await show(hass, hass_ws_client)
    answer = await card.save_meal(" Taco night ", "tortillas", "Minced meat 500 g")
    assert answer["success"], answer

    await restart(hass, stores)

    card = await show(hass, hass_ws_client)
    (meal,) = await card.offered_meals("tac")
    assert meal["name"] == "Taco night"
    assert meal["items"] == ["tortillas", "Minced meat 500 g"]
    assert await items(hass) == []


@pytest.mark.usefixtures("stores")
async def test_only_two_meals_are_offered_those_that_start_with_the_text_first(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Then alphabetically, regardless of capitals. Nothing typed offers nothing."""
    card = await show(hass, hass_ws_client)
    for name in ("Fish tacos", "Tacos with beans", "tacos", "Crème soup"):
        await card.save_meal(name, "salt")

    async def names(text: str) -> list[str]:
        return [meal["name"] for meal in await card.offered_meals(text)]

    assert await names("TACO") == ["tacos", "Tacos with beans"]
    assert await names("fish") == ["Fish tacos"]
    assert await names("creme") == ["Crème soup"]
    assert await names("pizza") == []
    assert await names(" ") == []


@pytest.mark.usefixtures("stores")
async def test_meals_are_listed_alphabetically_and_can_be_changed(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A meal keeps its own name when only its items change."""
    card = await show(hass, hass_ws_client)
    assert await card.meals() == []
    await card.save_meal("tacos", "tortillas")
    await card.save_meal("Carbonara", "pasta")

    carbonara, tacos = await card.meals()
    assert (carbonara["name"], tacos["name"]) == ("Carbonara", "tacos")

    assert (await card.save_meal("Tacos", "salsa", "beans", meal_id=tacos["id"]))[
        "success"
    ]
    answer = await card.save_meal("carbonara", "salsa", meal_id=tacos["id"])
    assert answer["error"]["translation_key"] == "meal_exists"
    assert await card.meals() == [
        carbonara,
        {"id": tacos["id"], "name": "Tacos", "items": ["salsa", "beans"]},
    ]


@pytest.mark.usefixtures("stores")
async def test_a_deleted_meal_is_gone_until_it_is_undone(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Undo saves it again, as the same meal. Deleting it twice does no harm."""
    card = await show(hass, hass_ws_client)
    await card.save_meal("Tacos", "tortillas")
    (tacos,) = await card.meals()

    assert (await card.delete_meal(tacos["id"]))["success"]
    assert (await card.delete_meal(tacos["id"]))["success"]
    assert await card.meals() == []
    assert await card.offered_meals("taco") == []

    await card.save_meal(tacos["name"], *tacos["items"], meal_id=tacos["id"])
    assert await card.meals() == [tacos]


@pytest.mark.usefixtures("stores")
async def test_a_meal_has_at_most_fifty_items(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """More can be added at once, for several meals."""
    card = await show(hass, hass_ws_client)

    answer = await card.save_meal("Feast", *(f"thing {index}" for index in range(51)))

    assert answer["error"]["code"] == "invalid_format"


@pytest.mark.usefixtures("stores")
async def test_two_meals_cannot_have_the_same_name(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Regardless of capitals. The first is kept as it was."""
    card = await show(hass, hass_ws_client)
    await card.save_meal("Taco night", "tortillas")

    answer = await card.save_meal("taco Night", "salt")

    assert answer["error"]["translation_key"] == "meal_exists"
    (meal,) = await card.offered_meals("taco")
    assert meal["items"] == ["tortillas"]


@pytest.mark.usefixtures("stores")
async def test_what_is_on_the_list_already_is_told_before_adding_several(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The same thing would not be added. Another amount or note would."""
    await add(hass, "milk 2 l", "milk x3", "bread", "eggs")
    await add_with_note(hass, "cheese", "mild")
    await check_off(hass, "eggs")
    card = await show(hass, hass_ws_client)

    checked = await card.check("2L Milk", "milk 1 l", "cheese", "eggs", "salt")

    assert [
        (item["result"], [similar["summary"] for similar in item["similar"]])
        for item in checked
    ] == [
        ("already_there", ["milk 2 l", "milk x3"]),
        ("similar", ["milk 2 l", "milk x3"]),
        ("similar", ["cheese"]),
        ("added", []),
        ("added", []),
    ]
    assert checked[2]["similar"][0]["note"] == "mild"
    assert await items(hass) == ["milk 2 l", "milk x3", "bread", "cheese"]


@pytest.mark.usefixtures("stores")
async def test_items_that_say_the_same_are_told_before_adding_several(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Only one of them would be added. Each tells the place of the first like it."""
    await link(hass, "zucchini", "courgette")
    card = await show(hass, hass_ws_client)

    checked = await card.check(
        "salt", "courgette", "Salt", "salt 1 kg", "zucchini", "salt"
    )

    assert [item["same_as"] for item in checked] == [0, 1, 0, 3, 1, 0]


@pytest.mark.usefixtures("stores")
async def test_the_card_knows_when_a_store_has_not_been_taught_anything(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Until a first correction, and again if it is undone."""
    await add(hass, "cheese")
    card = await show(hass, hass_ws_client)
    assert (await card.view())["has_corrections"] is True

    await card.use_store("market")
    assert (await card.view())["has_corrections"] is False

    moved = await card.move("cheese", "stalls")
    assert (await card.view())["has_corrections"] is True

    await card.undo_move(moved, "market")
    assert (await card.view())["has_corrections"] is False


async def test_the_card_knows_whether_an_ai_is_chosen(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """Also when there is nothing to ask it about."""
    card = await show(hass, hass_ws_client)
    assert (await card.view())["ai_chosen"] is False

    await choose_ai(hass, stores)

    assert (await card.view())["ai_chosen"] is True
    assert (await card.view())["can_suggest"] is False


async def test_the_card_knows_when_there_is_something_to_ask_the_ai_about(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """Only with a chosen AI, and products the store does not know yet."""
    await add(hass, "milk")
    card = await show(hass, hass_ws_client)
    assert (await card.view())["can_suggest"] is False

    await add(hass, "cheese")
    assert (await card.view())["can_suggest"] is False

    ai = await choose_ai(hass, stores)
    assert (await card.view())["can_suggest"] is True

    ai.sections = {"cheese": "Dairy and eggs"}
    assert (await card.suggest())["success"]
    assert (await card.view())["can_suggest"] is False
    assert await card.sections() == {"Dairy and eggs": ["cheese", "milk"]}


@pytest.mark.usefixtures("fixed_order")
async def test_the_ai_can_be_asked_for_a_list_that_cannot_be_reordered(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """The card still shows it by section."""
    ai = await choose_ai(hass, stores)
    ai.sections = {"cheese": "Dairy and eggs"}
    await add(hass, "cheese", "apples")
    card = await show(hass, hass_ws_client)

    assert (await card.suggest())["success"]

    assert await card.sections() == {
        "Fruit and greens": ["apples"],
        "Dairy and eggs": ["cheese"],
    }


async def test_when_the_ai_fails_the_card_is_told(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """And can still ask again."""
    ai = await choose_ai(hass, stores)
    ai.failure = HomeAssistantError("Out of credits")
    await add(hass, "cheese")
    card = await show(hass, hass_ws_client)

    answer = await card.suggest()

    assert answer["success"] is False
    assert (await card.view())["can_suggest"] is True


async def test_only_those_who_may_change_the_list_can_ask_the_ai(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
    stores: ConfigEntry,
) -> None:
    """Others cannot cause calls to the AI."""
    ai = await choose_ai(hass, stores)
    await add(hass, "cheese")
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})

    assert (await card.suggest())["error"]["code"] == "unauthorized"
    assert ai.requests == []


@pytest.mark.usefixtures("stores")
async def test_an_item_can_be_linked_to_another_and_sorts_the_list(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """The item the other is linked to keeps its section."""
    await add(hass, "bread", "apples", "äpplen x3")
    card = await show(hass, hass_ws_client)

    assert (await card.link("äpplen x3", "apples"))["success"]

    assert await items(hass) == ["apples", "äpplen x3", "bread"]
    assert await card.sections() == {
        "Fruit and greens": ["apples", "äpplen x3"],
        "Bakery": ["bread"],
    }


@pytest.mark.usefixtures("stores")
async def test_the_card_is_told_which_items_are_the_same_product(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """So that "Same as" only offers other products, each once."""
    await add(hass, "apples", "apples x2", "äpplen x3", "bread")
    card = await show(hass, hass_ws_client)
    assert (await card.item("apples"))["product"] == (await card.item("apples x2"))[
        "product"
    ]
    assert (await card.item("apples"))["product"] != (await card.item("äpplen x3"))[
        "product"
    ]

    await card.link("äpplen x3", "apples")

    assert (await card.item("apples"))["product"] == (await card.item("äpplen x3"))[
        "product"
    ]


@pytest.mark.usefixtures("stores")
async def test_the_card_is_told_what_a_linked_item_is_the_same_as(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """As it is written on the list, so that the menu can offer to undo the link."""
    await add(hass, "Apples", "äpplen x3")
    card = await show(hass, hass_ws_client)
    assert (await card.item("äpplen x3"))["same_as"] is None

    await card.link("äpplen x3", "Apples")

    assert (await card.item("äpplen x3"))["same_as"] == "Apples"
    assert (await card.item("Apples"))["same_as"] is None


@pytest.mark.usefixtures("stores")
async def test_what_a_linked_item_is_the_same_as_need_not_be_on_the_list(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Then it is told as it was saved."""
    await link(hass, "äpplen", "Apples")
    await add(hass, "äpplen")
    card = await show(hass, hass_ws_client)

    assert (await card.item("äpplen"))["same_as"] == "apples"


@pytest.mark.usefixtures("stores")
async def test_linking_removes_duplicates_when_nothing_is_lost(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Both are now the same product without an amount."""
    await add(hass, "apples", "äpplen")
    await sort(hass)
    card = await show(hass, hass_ws_client)

    await card.link("äpplen", "apples")

    assert await items(hass) == ["apples"]


@pytest.mark.usefixtures("stores")
async def test_a_link_can_be_undone_in_the_card(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Each item has the section it had before, and the list is sorted again."""
    await add(hass, "apples", "bread", "äpplen x3")
    card = await show(hass, hass_ws_client)
    await card.link("äpplen x3", "apples")

    assert (await card.unlink("äpplen x3"))["success"]

    assert await items(hass) == ["apples", "bread", "äpplen x3"]
    assert (await card.item("äpplen x3"))["same_as"] is None


@pytest.mark.usefixtures("stores")
async def test_a_suggested_spelling_can_be_undone_in_the_card(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """It shows like a link."""
    hass.data[DATA_KNOWLEDGE]["suggested_spellings"]["äpplen"] = "apples"
    await add(hass, "äpplen")
    card = await show(hass, hass_ws_client)
    assert (await card.item("äpplen"))["same_as"] == "apples"

    assert (await card.unlink("äpplen"))["success"]

    assert (await card.item("äpplen"))["same_as"] is None
    assert await card.sections() == {"Other": ["äpplen"]}


@pytest.mark.usefixtures("stores")
async def test_linking_items_that_are_already_the_same_is_explained(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Someone else can have linked them while the menu was open."""
    await add(hass, "apples", "äpplen x3")
    await link(hass, "apples", "äpplen")
    card = await show(hass, hass_ws_client)

    answer = await card.link("äpplen x3", "apples")

    assert answer["error"]["message"] == (
        "äpplen x3 and apples are already the same product"
    )


@pytest.mark.usefixtures("stores")
async def test_undoing_a_link_that_is_gone_is_explained(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Someone else can have undone it."""
    await add(hass, "äpplen")
    card = await show(hass, hass_ws_client)

    answer = await card.unlink("äpplen")

    assert answer["error"]["message"] == "äpplen is not linked to another product"


async def test_items_can_be_linked_without_stores(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, stores: ConfigEntry
) -> None:
    """Links are about products, so they count for duplicates also without stores."""
    for store in list(stores.subentries.values()):
        hass.config_entries.async_remove_subentry(stores, store.subentry_id)
    await hass.async_block_till_done()
    await add(hass, "apples", "äpplen")
    await add_once(hass, "bread")
    card = await show(hass, hass_ws_client)

    answer = await card.ask(
        {
            "type": "smart_groceries/list/link_item",
            "entity_id": LIST,
            "item": "äpplen",
            "same_as": "apples",
        }
    )

    assert answer["success"], answer
    assert await items(hass) == ["apples", "bread"]


@pytest.mark.usefixtures("stores")
async def test_only_those_who_may_change_the_list_can_link_items(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_admin_user: MockUser,
) -> None:
    """Links count in all stores, as moves are remembered for the store."""
    await add(hass, "apples", "äpplen x3")
    card = await show(hass, hass_ws_client)
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {LIST: {"read": True}}}})

    assert (await card.link("äpplen x3", "apples"))["error"]["code"] == "unauthorized"
    await link(hass, "äpplen", "apples")
    assert (await card.unlink("äpplen x3"))["error"]["code"] == "unauthorized"
    assert (await card.item("äpplen x3"))["same_as"] == "apples"


@pytest.mark.usefixtures("stores")
async def test_the_card_asks_about_each_spelling_the_ai_suggested(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """One for each spelling left to buy, as written, in the list's order."""
    hass.data[DATA_KNOWLEDGE]["suggested_spellings"] |= {
        "tomatos": "tomato",
        "tomatoe": "tomato",
        "cheddar": "cheese",
    }
    await add(hass, "tomato", "Tomatos", "tomatos x2", "tomatoe", "cheddar")
    await check_off(hass, "cheddar")

    card = await show(hass, hass_ws_client)

    assert (await card.view())["questions"] == [
        {"item": "tomatoe", "same_as": "tomato"},
        {"item": "Tomatos", "same_as": "tomato"},
    ]


@pytest.mark.usefixtures("stores")
async def test_saying_a_spelling_is_the_same_links_it(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """It is then not asked about, and counts for duplicates."""
    hass.data[DATA_KNOWLEDGE]["suggested_spellings"]["tomatos"] = "tomato"
    await add(hass, "tomato", "tomatos")
    await sort(hass)
    card = await show(hass, hass_ws_client)

    assert (await card.link("tomatos", "tomato"))["success"]

    assert (await card.view())["questions"] == []
    assert await items(hass) == ["tomato"]


@pytest.mark.usefixtures("stores")
async def test_saying_a_spelling_is_not_the_same_stops_the_question(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Both items stay."""
    hass.data[DATA_KNOWLEDGE]["suggested_spellings"]["tomatos"] = "tomato"
    await add(hass, "tomato", "tomatos")
    card = await show(hass, hass_ws_client)

    assert (await card.unlink("tomatos"))["success"]

    assert (await card.view())["questions"] == []
    assert await items(hass) == ["tomato", "tomatos"]


@pytest.mark.usefixtures("stores")
async def test_checked_off_items_are_offered_while_typing(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Those that start with the text first, then those that have it anywhere."""
    await add(hass, "oat milk", "milk 2 l", "Mince", "bread", "mild cheddar", "mint")
    for item in ("oat milk", "milk 2 l", "Mince", "bread", "mild cheddar"):
        await check_off(hass, item)
    card = await show(hass, hass_ws_client)

    assert await card.type_in_field("Mi") == [
        "mild cheddar",
        "milk 2 l",
        "Mince",
        "oat milk",
    ]


@pytest.mark.usefixtures("stores")
async def test_only_a_few_checked_off_items_are_offered(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """There can be hundreds, and the offer has to fit above a phone's keyboard."""
    many = [f"tea {number:03}" for number in range(300)]
    await add(hass, *many)
    for item in many:
        await check_off(hass, item)
    card = await show(hass, hass_ws_client)

    assert await card.type_in_field("tea") == many[:5]


@pytest.mark.usefixtures("stores")
async def test_what_is_typed_is_cleaned_up_like_items(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Capitals, accents and amounts are ignored, and nothing typed offers nothing."""
    await add(hass, "Crème fraîche 2 dl")
    await check_off(hass, "Crème fraîche 2 dl")
    card = await show(hass, hass_ws_client)

    assert await card.type_in_field("2 CREME F") == ["Crème fraîche 2 dl"]
    assert await card.type_in_field(" ") == []
