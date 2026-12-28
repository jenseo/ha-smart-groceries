"""Adding, editing and removing stores in the setup screens."""

from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

import pytest
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER, ConfigSubentry
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

from custom_components.smart_groceries import sections
from custom_components.smart_groceries.const import DOMAIN

from .helpers import (
    OTHER_LIST,
    add,
    choose_ai,
    correct,
    items,
    link,
    restart,
    sort,
    suggest,
)

if TYPE_CHECKING:
    from aiohttp.test_utils import TestClient
    from homeassistant.config_entries import ConfigEntry, SubentryFlowResult
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant.common import MockUser
    from pytest_homeassistant.typing import ClientSessionGenerator


@pytest.fixture
async def entry(hass: HomeAssistant) -> ConfigEntry:
    """Add Smart Groceries from the integrations page."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    return result["result"]


async def open_add_store(hass: HomeAssistant, entry: ConfigEntry) -> SubentryFlowResult:
    """Open the screen for adding a store, starting from common sections."""
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "store"), context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    if result["step_id"] == "start_from":
        result = await hass.config_entries.subentries.async_configure(
            result["flow_id"], {"start_from": "common"}
        )
    return result


async def start_from(
    hass: HomeAssistant, entry: ConfigEntry, store_id: str
) -> SubentryFlowResult:
    """Open the screen for adding a store, and start from another store or "common"."""
    screen = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "store"), context={"source": SOURCE_USER}
    )
    assert screen["step_id"] == "start_from"
    return await hass.config_entries.subentries.async_configure(
        screen["flow_id"], {"start_from": store_id}
    )


async def open_edit_store(
    hass: HomeAssistant, entry: ConfigEntry, store_id: str = "corner-shop"
) -> SubentryFlowResult:
    """Open the screen for editing a store."""
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "store"),
        context={"source": SOURCE_RECONFIGURE, "subentry_id": store_id},
    )
    assert result["type"] is FlowResultType.FORM
    return result


async def save(
    hass: HomeAssistant,
    screen: SubentryFlowResult,
    name: str,
    sections: list[dict[str, Any]],
) -> SubentryFlowResult:
    """Save the screen with these rows of sections."""
    return await hass.config_entries.subentries.async_configure(
        screen["flow_id"], {"name": name, "sections": sections}
    )


async def submit(
    hass: HomeAssistant, screen: SubentryFlowResult, name: str, *sections: str
) -> SubentryFlowResult:
    """Fill in the screen and save."""
    return await save(hass, screen, name, [{"name": section} for section in sections])


def filled_in(screen: SubentryFlowResult) -> dict[str, Any]:
    """Return what the fields of a screen contain when it is shown."""
    return {
        field.schema: (field.description or {}).get("suggested_value")
        for field in screen["data_schema"].schema
    }


def saved_stores(entry: ConfigEntry) -> dict[str, list[str]]:
    """Return the sections of each store, in order."""
    return {
        store.title: [section["name"] for section in store.data["sections"]]
        for store in entry.get_subentries_of_type("store")
    }


@pytest.mark.usefixtures("todo_list")
async def test_a_new_store_can_be_used_right_away(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """The store is saved with its sections in order, and the list can be sorted."""
    await add(hass, "milk", "apples")
    screen = await open_add_store(hass, entry)

    result = await submit(hass, screen, "Corner Shop", "Dairy", "Bakery", "Frozen")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert saved_stores(entry) == {"Corner Shop": ["Dairy", "Bakery", "Frozen"]}
    await sort(hass, store="Corner Shop")
    assert await items(hass) == ["milk", "apples"]


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        (
            "en",
            [
                "Fruit and vegetables",
                "Bread",
                "Meat and fish",
                "Dairy",
                "Pantry",
                "Frozen",
                "Snacks and drinks",
                "Household and hygiene",
            ],
        ),
        (
            "sv",
            [
                "Frukt och grönt",
                "Bröd",
                "Kött och fisk",
                "Mejeri",
                "Skafferi",
                "Fryst",
                "Snacks och dryck",
                "Hushåll och hygien",
            ],
        ),
    ],
)
async def test_common_sections_are_suggested(
    hass: HomeAssistant, entry: ConfigEntry, language: str, expected: list[str]
) -> None:
    """They are in the user's language. "Other" is always last, so not editable."""
    hass.config.language = language

    screen = await open_add_store(hass, entry)

    assert [section["name"] for section in filled_in(screen)["sections"]] == expected


@pytest.mark.parametrize("taken", ["Corner Shop", "corner shop", " Corner Shop "])
async def test_a_name_in_use_can_be_corrected(
    hass: HomeAssistant, entry: ConfigEntry, taken: str
) -> None:
    """The user is told, and does not have to enter the sections again."""
    await submit(hass, await open_add_store(hass, entry), "Corner Shop", "Dairy")
    screen = await open_add_store(hass, entry)

    screen = await submit(hass, screen, taken, "Stalls", "Bakery")

    assert screen["type"] is FlowResultType.FORM
    assert screen["errors"] == {"name": "store_name_in_use"}
    assert filled_in(screen) == {
        "name": taken,
        "sections": [{"name": "Stalls"}, {"name": "Bakery"}],
    }

    result = await submit(hass, screen, "Market", "Stalls", "Bakery")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert saved_stores(entry) == {
        "Corner Shop": ["Dairy"],
        "Market": ["Stalls", "Bakery"],
    }


@pytest.mark.parametrize(
    ("name", "sections", "errors"),
    [
        (" ", ["Dairy"], {"name": "store_name_empty"}),
        ("Corner Shop", ["Dairy", " "], {"sections": "section_name_empty"}),
        ("Corner Shop", ["Dairy", "dairy "], {"sections": "section_name_repeated"}),
        (
            "",
            ["Dairy", "Dairy"],
            {"name": "store_name_empty", "sections": "section_name_repeated"},
        ),
    ],
)
async def test_empty_and_repeated_names_can_be_corrected(
    hass: HomeAssistant,
    entry: ConfigEntry,
    name: str,
    sections: list[str],
    errors: dict[str, str],
) -> None:
    """All mistakes are shown at once, and nothing has to be entered again."""
    screen = await submit(hass, await open_add_store(hass, entry), name, *sections)

    assert screen["type"] is FlowResultType.FORM
    assert screen["errors"] == errors
    assert filled_in(screen) == {
        "name": name,
        "sections": [{"name": section} for section in sections],
    }

    result = await submit(hass, screen, "Corner Shop", "Dairy ", "Bakery")

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert saved_stores(entry) == {"Corner Shop": ["Dairy", "Bakery"]}


@pytest.mark.parametrize(
    ("language", "built_in"),
    [
        ("en", "other"),
        ("sv", "Övrigt "),
        ("en", "Övrigt"),
        ("sv", "Other"),
        ("en", "Not in this Store"),
        ("en", "Inte i denna butik"),
        ("sv", "Pas dans ce magasin"),
    ],
)
async def test_sections_that_every_store_has_cannot_be_added(
    hass: HomeAssistant, entry: ConfigEntry, language: str, built_in: str
) -> None:
    """Otherwise a store could have two with the same name."""
    hass.config.language = language
    screen = await open_add_store(hass, entry)

    screen = await submit(hass, screen, "Corner Shop", "Dairy", built_in, "Bakery")

    assert screen["type"] is FlowResultType.FORM
    assert screen["errors"] == {"sections": "section_name_built_in"}

    result = await submit(hass, screen, "Corner Shop", "Dairy", "Bakery")

    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.usefixtures("todo_list")
async def test_renaming_keeps_what_is_known(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Products follow a section to its new name, and a store to its."""
    await add(hass, "milk", "candles", "bread", "apples")
    screen = await open_edit_store(hass, stores)
    assert filled_in(screen)["name"] == "Corner Shop"
    produce, bakery, dairy = filled_in(screen)["sections"]

    result = await save(
        hass,
        screen,
        "Village Shop",
        [produce, bakery | {"name": "Bread"}, dairy | {"name": "Milk and cheese"}],
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert saved_stores(stores) == {
        "Village Shop": ["Fruit and greens", "Bread", "Milk and cheese"],
        "Market": ["Stalls"],
    }
    await sort(hass, store="Village Shop")
    assert await items(hass) == ["apples", "bread", "milk", "candles"]


@pytest.mark.usefixtures("todo_list")
async def test_a_new_order_sorts_the_list(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Sections can be moved and added, and nothing has to be restarted."""
    await add(hass, "milk", "bread", "apples")
    await sort(hass)
    screen = await open_edit_store(hass, stores)
    produce, bakery, dairy = filled_in(screen)["sections"]

    await save(
        hass, screen, "Corner Shop", [dairy, {"name": "Frozen"}, produce, bakery]
    )

    await hass.async_block_till_done()
    assert await items(hass) == ["milk", "apples", "bread"]


@pytest.mark.usefixtures("todo_list", "other_list")
async def test_only_lists_with_the_store_as_their_current_one_are_sorted(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """The others are in the order of another store, or not used for shopping."""
    await add(hass, "milk", "apples")
    await sort(hass, store="Market")
    await add(hass, "milk", "apples", entity_id=OTHER_LIST)
    screen = await open_edit_store(hass, stores)
    produce, bakery, dairy = filled_in(screen)["sections"]

    await save(hass, screen, "Corner Shop", [dairy, bakery, produce])
    await hass.async_block_till_done()

    assert await items(hass) == ["apples", "milk"]
    assert await items(hass, entity_id=OTHER_LIST) == ["milk", "apples"]


@pytest.mark.usefixtures("todo_list")
async def test_a_new_name_for_the_store_does_not_sort(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """The sections are the same, so an order made by hand is kept."""
    await add(hass, "apples", "bread")
    await sort(hass)
    await add(hass, "bananas")
    screen = await open_edit_store(hass, stores)

    await save(hass, screen, "Village Shop", filled_in(screen)["sections"])
    await hass.async_block_till_done()

    assert await items(hass) == ["apples", "bread", "bananas"]


@pytest.mark.usefixtures("todo_list")
async def test_a_removed_section_sorts_by_what_is_known_without_it(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Its products are forgotten first, and go where common products say."""
    await correct(hass, "eggs", "Bakery")
    await add(hass, "eggs", "milk", "soap")
    await sort(hass)
    screen = await open_edit_store(hass, stores)
    _, _, dairy = filled_in(screen)["sections"]

    await save(
        hass, screen, "Corner Shop", [{"name": "Dairy"}, dairy | {"name": "Fridge"}]
    )
    await hass.async_block_till_done()

    assert await items(hass) == ["eggs", "milk", "soap"]


@pytest.mark.usefixtures("todo_list")
@pytest.mark.parametrize("at_once", [True, False])
async def test_a_removed_section_is_forgotten(
    hass: HomeAssistant, stores: ConfigEntry, *, at_once: bool
) -> None:
    """Its products go to "Other", also if the same name is added again."""
    await add(hass, "apples", "bread", "milk")
    screen = await open_edit_store(hass, stores)
    produce, bakery, dairy = filled_in(screen)["sections"]
    if not at_once:
        await save(hass, screen, "Corner Shop", [bakery, dairy])
        await sort(hass)
        assert await items(hass) == ["bread", "milk", "apples"]
        screen = await open_edit_store(hass, stores)

    await save(hass, screen, "Corner Shop", [{"name": produce["name"]}, bakery, dairy])

    assert saved_stores(stores)["Corner Shop"] == [
        "Fruit and greens",
        "Bakery",
        "Dairy and eggs",
    ]
    await sort(hass)
    assert await items(hass) == ["bread", "milk", "apples"]


async def test_corrections_for_a_removed_section_are_deleted(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """Nothing is kept on disk about sections that are gone."""
    screen = await open_edit_store(hass, stores)
    _, bakery, dairy = filled_in(screen)["sections"]

    await save(hass, screen, "Corner Shop", [bakery, dairy])
    await hass.async_block_till_done()

    assert hass_storage[DOMAIN]["data"]["stores"]["corner-shop"]["corrections"] == {
        "bread": "bakery",
        "milk": "dairy",
    }


@pytest.mark.usefixtures("todo_list")
async def test_a_removed_store_is_forgotten(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """Adding a store with the same name and sections starts from scratch."""
    await add(hass, "milk", "bread", "apples")

    hass.config_entries.async_remove_subentry(stores, "corner-shop")
    await hass.async_block_till_done()

    assert hass_storage[DOMAIN]["data"]["stores"] == {}
    await submit(
        hass, await open_add_store(hass, stores), "Corner Shop", "Fridge", "Bakery"
    )
    await sort(hass)
    assert await items(hass) == ["apples", "bread", "milk"]


async def test_a_store_removed_while_disabled_is_forgotten(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """It is cleaned up when Smart Groceries is used again."""
    await hass.config_entries.async_unload(stores.entry_id)
    hass.config_entries.async_remove_subentry(stores, "corner-shop")

    await hass.config_entries.async_setup(stores.entry_id)
    await hass.async_block_till_done()

    assert hass_storage[DOMAIN]["data"]["stores"] == {}


async def test_removing_smart_groceries_forgets_all_stores(
    hass: HomeAssistant, stores: ConfigEntry, hass_storage: dict[str, Any]
) -> None:
    """The stores are removed with it, so their corrections are too."""
    await hass.config_entries.async_remove(stores.entry_id)
    await hass.async_block_till_done()

    assert DOMAIN not in hass_storage


@pytest.mark.usefixtures("todo_list")
@pytest.mark.parametrize(
    ("name", "first_section", "errors"),
    [
        (" ", "Produce", {"name": "store_name_empty"}),
        ("market", "Produce", {"name": "store_name_in_use"}),
        ("Corner Shop", " ", {"sections": "section_name_empty"}),
        ("Corner Shop", "dairy and eggs", {"sections": "section_name_repeated"}),
        ("Corner Shop", "Other", {"sections": "section_name_built_in"}),
    ],
)
async def test_mistakes_when_editing_can_be_corrected(
    hass: HomeAssistant,
    stores: ConfigEntry,
    name: str,
    first_section: str,
    errors: dict[str, str],
) -> None:
    """Nothing is saved until it is right, and then nothing has been forgotten."""
    await add(hass, "milk", "bread", "apples")
    before = saved_stores(stores)
    screen = await open_edit_store(hass, stores)
    produce, bakery, dairy = filled_in(screen)["sections"]
    rows = [produce | {"name": first_section}, bakery, dairy]

    screen = await save(hass, screen, name, rows)

    assert screen["type"] is FlowResultType.FORM
    assert screen["errors"] == errors
    assert filled_in(screen) == {"name": name, "sections": rows}
    assert saved_stores(stores) == before

    produce, bakery, dairy = filled_in(screen)["sections"]
    result = await save(
        hass, screen, "Corner Shop", [produce | {"name": "Produce"}, bakery, dairy]
    )

    assert result["type"] is FlowResultType.ABORT
    await sort(hass)
    assert await items(hass) == ["apples", "bread", "milk"]


async def test_capitals_in_the_name_of_a_store_can_be_changed(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """The store's own name does not count as in use."""
    screen = await open_edit_store(hass, stores)

    result = await save(hass, screen, "CORNER SHOP", filled_in(screen)["sections"])

    assert result["type"] is FlowResultType.ABORT
    assert list(saved_stores(stores)) == ["CORNER SHOP", "Market"]


@pytest.fixture
async def setup_screens(
    hass: HomeAssistant, hass_client: ClientSessionGenerator
) -> TestClient:
    """Use the setup screens the way a browser does, which says who is asking."""
    assert await async_setup_component(hass, "config", {})
    return await hass_client()


async def use_language(hass: HomeAssistant, user: MockUser, language: str) -> None:
    """Choose a language in the profile of a person."""
    await (await async_user_store(hass, user.id)).async_set_item(
        "language", {"language": language}
    )


async def add_store_in_browser(
    client: TestClient, entry: ConfigEntry, *extra_sections: str
) -> list[str]:
    """Add a store with the suggested sections and some more. Return the suggested."""
    url = "/api/config/config_entries/subentries/flow"
    answer = await client.post(url, json={"handler": [entry.entry_id, "store"]})
    screen = await answer.json()
    suggested = next(
        field["description"]["suggested_value"]
        for field in screen["data_schema"]
        if field["name"] == "sections"
    )
    added = [{"name": name} for name in extra_sections]
    answer = await client.post(
        f"{url}/{screen['flow_id']}",
        json={"name": "Corner Shop", "sections": [*suggested, *added]},
    )
    assert (await answer.json())["type"] == "create_entry"
    return [section["name"] for section in suggested]


@pytest.mark.parametrize(
    ("system", "person", "first"),
    [
        ("en-GB", "sv", "Frukt och grönt"),
        ("sv", "en", "Fruit and vegetables"),
        # Not translated, so it is in English whatever the system uses.
        ("sv", "cy", "Fruit and vegetables"),
    ],
)
async def test_sections_are_suggested_in_the_language_of_the_person(  # noqa: PLR0913, PLR0917
    hass: HomeAssistant,
    entry: ConfigEntry,
    setup_screens: TestClient,
    hass_admin_user: MockUser,
    system: str,
    person: str,
    first: str,
) -> None:
    """The system can have another language than the person who adds a store."""
    hass.config.language = system
    await use_language(hass, hass_admin_user, person)

    suggested = await add_store_in_browser(setup_screens, entry)

    assert suggested[0] == first


async def test_the_system_language_is_used_for_those_who_have_not_chosen_one(
    hass: HomeAssistant, entry: ConfigEntry, setup_screens: TestClient
) -> None:
    """The browser decides for them, and we are not told what it uses."""
    hass.config.language = "sv"

    assert (await add_store_in_browser(setup_screens, entry))[0] == "Frukt och grönt"


@pytest.mark.usefixtures("todo_list")
async def test_items_are_in_alphabetical_order_for_the_language_of_the_store(
    hass: HomeAssistant,
    entry: ConfigEntry,
    setup_screens: TestClient,
    hass_admin_user: MockUser,
) -> None:
    """Everyone shares the list, so the order is that of who added the store."""
    hass.config.language = "en-GB"
    await use_language(hass, hass_admin_user, "sv")
    await add_store_in_browser(setup_screens, entry)
    await add(hass, "ägg", "bananer", "zucchini")

    await sort(hass, store="Corner Shop")
    assert await items(hass) == ["bananer", "zucchini", "ägg"]

    # Someone else can edit the store without changing that.
    (store,) = entry.get_subentries_of_type("store")
    screen = await open_edit_store(hass, entry, store.subentry_id)
    await submit(hass, screen, "Corner Shop", "Skafferi")
    await add(hass, "äpplen")
    await sort(hass, store="Corner Shop")
    assert await items(hass) == ["bananer", "zucchini", "ägg", "äpplen"]


def test_other_is_known_in_all_languages() -> None:
    """A language that is added should not be forgotten."""
    files = Path(sections.__file__).parent.glob("translations/*.json")

    assert {file.stem for file in files} == set(sections.LANGUAGES)


async def test_a_new_store_can_start_from_the_sections_of_another(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """They are in the same order, and can be changed before saving."""
    screen = await start_from(hass, stores, "corner-shop")

    assert screen["step_id"] == "user"
    rows = filled_in(screen)["sections"]
    assert [row["name"] for row in rows] == [
        "Fruit and greens",
        "Bakery",
        "Dairy and eggs",
    ]

    result = await save(hass, screen, "Village Shop", [rows[2], rows[0]])

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert saved_stores(stores)["Village Shop"] == [
        "Dairy and eggs",
        "Fruit and greens",
    ]
    assert saved_stores(stores)["Corner Shop"] == [
        "Fruit and greens",
        "Bakery",
        "Dairy and eggs",
    ]


async def test_a_new_store_can_start_from_common_sections_when_there_are_stores(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """As when it is the first store."""
    screen = await start_from(hass, stores, "common")

    assert filled_in(screen)["sections"][0] == {"name": "Fruit and vegetables"}


async def test_a_new_store_knows_what_the_store_it_started_from_knows(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Products follow renamed sections, and those of removed sections are unknown."""
    await correct(hass, "candles", "Other")
    await add(hass, "milk", "candles", "bread", "apples", "soap")
    screen = await start_from(hass, stores, "corner-shop")
    produce, _, dairy = filled_in(screen)["sections"]

    await save(
        hass,
        screen,
        "Village Shop",
        [dairy, {"name": "Bakery"}, produce | {"name": "Produce"}],
    )
    await hass.async_block_till_done()

    await sort(hass, store="Village Shop")
    assert await items(hass) == ["milk", "apples", "bread", "candles", "soap"]


async def test_a_new_store_does_not_copy_what_the_other_one_does_not_sell(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """What one store lacks says little about the next."""
    await correct(hass, "bread", "Not in this store")
    await correct(hass, "rolls", "Bakery")
    await correct(hass, "bun", "Not in this store")
    # The link hides the section that the rolls had, which then does not count either.
    await link(hass, "rolls", "bun")
    await add(hass, "bread", "rolls", "candles", "milk")
    screen = await start_from(hass, stores, "corner-shop")

    await save(hass, screen, "Village Shop", filled_in(screen)["sections"])
    await hass.async_block_till_done()

    await sort(hass, store="Village Shop")
    assert await items(hass) == ["milk", "bread", "rolls", "candles"]
    await sort(hass, store="Corner Shop")
    assert await items(hass) == ["milk", "candles", "bread", "rolls"]


async def test_stores_are_changed_separately_after_one_started_from_the_other(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Also when the store it started from knew nothing yet, and after a restart."""
    await add(hass, "fish", "rolls")
    screen = await start_from(hass, stores, "market")
    await save(hass, screen, "Harbour Market", filled_in(screen)["sections"])
    await hass.async_block_till_done()

    await correct(hass, "rolls", "Stalls", store="Market")
    await restart(hass, stores)

    await sort(hass, store="Harbour Market")
    assert await items(hass) == ["fish", "rolls"]

    await correct(hass, "fish", "Stalls", store="Harbour Market")
    await sort(hass, store="Market")
    assert await items(hass) == ["rolls", "fish"]


async def test_a_new_store_knows_what_the_ai_suggested_for_the_other(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """So that the AI is not asked about the same products again."""
    ai = await choose_ai(hass, stores)
    ai.sections = {"cheese": "Dairy and eggs", "candles": "Other"}
    await add(hass, "cheese", "candles", "apples")
    await suggest(hass)
    screen = await start_from(hass, stores, "corner-shop")
    await save(hass, screen, "Village Shop", filled_in(screen)["sections"])
    await hass.async_block_till_done()

    await suggest(hass, store="Village Shop")

    assert ai.asked_about == [["cheese", "candles"]]
    assert await items(hass) == ["apples", "cheese", "candles"]


async def test_what_is_known_is_copied_also_after_a_mistake_is_corrected(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Products follow a renamed section through the mistake."""
    await add(hass, "milk", "apples")
    screen = await start_from(hass, stores, "corner-shop")
    produce, _, dairy = filled_in(screen)["sections"]

    screen = await save(hass, screen, "Market", [dairy, produce])
    assert screen["errors"] == {"name": "store_name_in_use"}
    dairy, produce = filled_in(screen)["sections"]
    await save(hass, screen, "Village Shop", [dairy | {"name": "Milk"}, produce])
    await hass.async_block_till_done()

    await sort(hass, store="Village Shop")
    assert await items(hass) == ["milk", "apples"]


async def test_what_is_known_is_copied_to_a_store_added_while_disabled(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """It is copied when Smart Groceries is used again."""
    await add(hass, "milk", "apples")
    await hass.config_entries.async_unload(stores.entry_id)
    screen = await start_from(hass, stores, "corner-shop")
    produce, _, dairy = filled_in(screen)["sections"]
    await save(hass, screen, "Village Shop", [dairy, produce])

    await hass.config_entries.async_setup(stores.entry_id)
    await hass.async_block_till_done()

    await sort(hass, store="Village Shop")
    assert await items(hass) == ["milk", "apples"]


async def add_own_section(hass: HomeAssistant, entry: ConfigEntry, name: str) -> None:
    """Add a section first in a store, with a name that older versions allowed."""
    store = entry.subentries["corner-shop"]
    sections = [{"id": "own", "name": name}, *store.data["sections"]]
    hass.config_entries.async_update_subentry(
        entry, store, data={**store.data, "sections": sections}
    )
    await hass.async_block_till_done()


@pytest.mark.parametrize("name", ["Not in this store", "inte i DENNA butik"])
async def test_a_section_with_the_same_name_becomes_the_built_in_one(
    hass: HomeAssistant, stores: ConfigEntry, name: str
) -> None:
    """When updating. People made it for the same thing, and its products move along."""
    await add_own_section(hass, stores, name)
    await correct(hass, "bread", name)
    await add(hass, "bread", "soap", "milk")

    await restart(hass, stores)

    assert saved_stores(stores)["Corner Shop"] == [
        "Fruit and greens",
        "Bakery",
        "Dairy and eggs",
    ]
    await sort(hass)
    assert await items(hass) == ["milk", "soap", "bread"]
    await restart(hass, stores)
    await sort(hass)
    assert await items(hass) == ["milk", "soap", "bread"]


async def test_a_section_with_another_name_for_it_is_left_as_it_is(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """What a section is for is not guessed."""
    await add_own_section(hass, stores, "Not sold here")
    await correct(hass, "bread", "Not sold here")
    await add(hass, "milk", "bread")

    await restart(hass, stores)

    assert saved_stores(stores)["Corner Shop"][0] == "Not sold here"
    await sort(hass)
    assert await items(hass) == ["bread", "milk"]


async def test_what_the_ai_put_in_a_section_with_the_same_name_is_forgotten(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """Only people choose what a store does not sell, so the AI can be asked again."""
    ai = await choose_ai(hass, stores)
    await add_own_section(hass, stores, "Not in this store")
    ai.sections = {"bulbs": "Not in this store"}
    await add(hass, "bulbs", "candles")
    await suggest(hass)

    await restart(hass, stores)

    ai.sections = {"bulbs": "Dairy and eggs"}
    await suggest(hass)
    assert ai.asked_about == [["bulbs", "candles"], ["bulbs"]]
    assert await items(hass) == ["bulbs", "candles"]


async def test_a_store_added_while_disabled_does_not_copy_such_a_section(
    hass: HomeAssistant, stores: ConfigEntry
) -> None:
    """The section becomes the built-in one first. What else is known is copied."""
    await add_own_section(hass, stores, "Not in this store")
    await correct(hass, "bread", "Not in this store")
    await add(hass, "bread", "candles", "milk")
    await hass.config_entries.async_unload(stores.entry_id)
    # As an older version saved it.
    data = {
        "sections": [
            {"id": "new", "name": "Not in this store"},
            {"id": "fridge", "name": "Fridge"},
        ],
        "copy_from": {
            "store": "corner-shop",
            "sections": {"own": "new", "dairy": "fridge"},
        },
    }
    hass.config_entries.async_add_subentry(
        stores,
        ConfigSubentry(
            data=MappingProxyType(data),
            subentry_type="store",
            title="Village Shop",
            unique_id=None,
        ),
    )

    await hass.config_entries.async_setup(stores.entry_id)
    await hass.async_block_till_done()

    assert saved_stores(stores)["Village Shop"] == ["Fridge"]
    await sort(hass, store="Village Shop")
    assert await items(hass) == ["milk", "bread", "candles"]
