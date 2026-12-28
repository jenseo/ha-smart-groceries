"""AI suggests sections for products a store does not know."""

from typing import TYPE_CHECKING

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.smart_groceries.storage import DATA_KNOWLEDGE

from .helpers import (
    FakeAI,
    add,
    add_once,
    add_with_note,
    choose_ai,
    correct,
    items,
    link,
    message,
    restart,
    sort,
    suggest,
    unlink,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant


@pytest.fixture
async def ai(hass: HomeAssistant, stores: ConfigEntry) -> FakeAI:
    """Choose a fake AI for Smart Groceries."""
    return await choose_ai(hass, stores)


async def test_unknown_products_are_sorted_into_the_suggested_section(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """The list is sorted when the answers come."""
    ai.sections = {"cheese 500 g": "Dairy and eggs", "rolls": "Bakery"}
    await add(hass, "cheese 500 g", "apples", "rolls")

    await suggest(hass)

    assert await items(hass) == ["apples", "rolls", "cheese 500 g"]


async def test_notes_are_not_sent_to_the_ai(hass: HomeAssistant, ai: FakeAI) -> None:
    """They can be personal, and the name is what tells the section."""
    await add_with_note(hass, "cheese", "for the neighbour")

    await suggest(hass)

    assert ai.asked_about == [["cheese"]]
    assert "neighbour" not in str(ai.requests)


async def test_each_product_is_only_asked_about_once_per_store(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Also when the AI said "Other", and when the product is written differently."""
    ai.sections = {"cheese": "Dairy and eggs", "candles": "Other"}
    await add(hass, "cheese", "candles", "cheese")
    await suggest(hass)

    await add(hass, "Cheese 2 x 500 g", "rolls")
    await suggest(hass)

    assert ai.asked_about == [["cheese", "candles"], ["rolls"]]


async def test_products_the_store_knows_are_not_asked_about(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Corrections, also to "Other" and of a linked spelling, are known."""
    await correct(hass, "candles", "Other")
    await link(hass, "apple", "apples")
    await add(hass, "milk", "candles", "apple", "rolls")

    await suggest(hass)

    assert ai.asked_about == [["rolls"]]


async def test_without_anything_unknown_the_ai_is_not_asked(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Checked-off items are not asked about."""
    await add(hass, "milk", "candles")
    await hass.services.async_call(
        "todo",
        "update_item",
        {"entity_id": "todo.groceries", "item": "candles", "status": "completed"},
        blocking=True,
    )

    await suggest(hass)

    assert ai.requests == []


async def test_corrections_beat_suggestions(hass: HomeAssistant, ai: FakeAI) -> None:
    """The user can always move what the AI placed."""
    ai.sections = {"cheese": "Bakery"}
    await add(hass, "cheese", "apples")
    await suggest(hass)

    await correct(hass, "cheese", "Dairy and eggs")
    await add(hass, "bread")
    await sort(hass)

    assert await items(hass) == ["apples", "bread", "cheese"]


async def test_suggestions_only_apply_to_their_store(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """The AI chooses among the sections of each store."""
    ai.sections = {"cheese": "Dairy and eggs"}
    await add(hass, "cheese", "apples")
    await suggest(hass)

    ai.sections = {"cheese": "Stalls"}
    await suggest(hass, store="Market")

    assert ai.asked_about == [["cheese"], ["apples", "cheese"]]
    assert await items(hass) == ["cheese", "apples"]


async def test_the_ai_only_chooses_among_the_sections_of_the_store(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """It is told the store's sections and "Other", in the store's language."""
    await add(hass, "cheese")

    await suggest(hass)

    (request,) = ai.requests
    assert request["entity_id"] == "ai_task.fake"
    assert request["structure"]["item_1"]["selector"] == {
        "select": {"options": ["Fruit and greens", "Bakery", "Dairy and eggs", "Other"]}
    }


async def test_answers_that_are_not_a_section_count_as_other(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """
    So the product is not asked about again. Missing answers count the same.

    The AI cannot know what a store does not sell, so that is no section to it.
    """
    ai.sections = {"cheese": "Cheese counter", "bulbs": "Not in this store"}
    await add(hass, "cheese", "candles", "bulbs", "apples")
    await suggest(hass)

    assert await items(hass) == ["apples", "bulbs", "candles", "cheese"]
    await suggest(hass)
    assert len(ai.requests) == 1


async def test_an_answer_without_sections_is_a_failure(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Nothing is remembered, and the user is told."""
    ai.response = {"conversation_id": "fake", "data": "Dairy and eggs"}
    await add(hass, "cheese")

    with pytest.raises(HomeAssistantError) as error:
        await suggest(hass)

    assert error.value.translation_key == "ai_failed"
    ai.response = None
    await suggest(hass)
    assert ai.asked_about == [["cheese"], ["cheese"]]


async def test_if_the_ai_fails_the_list_is_left_as_it_is(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Nothing is remembered, so it can be tried again."""
    ai.sections = {"cheese": "Dairy and eggs"}
    ai.failure = HomeAssistantError("Out of credits")
    await add(hass, "cheese", "apples")

    with pytest.raises(HomeAssistantError) as error:
        await suggest(hass)

    assert error.value.translation_key == "ai_failed"
    assert await items(hass) == ["cheese", "apples"]
    ai.failure = None
    await suggest(hass)
    assert await items(hass) == ["apples", "cheese"]


@pytest.mark.usefixtures("stores")
async def test_without_a_chosen_ai_nothing_is_asked(hass: HomeAssistant) -> None:
    """The user is told to choose one."""
    ai = FakeAI(hass)
    await add(hass, "cheese")

    with pytest.raises(ServiceValidationError) as error:
        await suggest(hass)

    assert await message(hass, error.value, "en") == (
        "Choose an AI Task in the options of Smart Groceries first."
    )
    assert ai.requests == []


async def test_suggestions_are_remembered_after_a_restart(
    hass: HomeAssistant, stores: ConfigEntry, ai: FakeAI
) -> None:
    """So the AI is not asked again."""
    ai.sections = {"cheese": "Dairy and eggs"}
    await add(hass, "cheese", "apples")
    await suggest(hass)

    await restart(hass, stores)
    await add(hass, "bread")
    await sort(hass)
    await suggest(hass)

    assert await items(hass) == ["apples", "bread", "cheese"]
    assert len(ai.requests) == 1


async def test_removing_a_section_forgets_what_was_suggested_for_it(
    hass: HomeAssistant, stores: ConfigEntry, ai: FakeAI
) -> None:
    """Its products can be asked about again, among the sections that are left."""
    ai.sections = {"rolls": "Bakery"}
    await add(hass, "rolls")
    await suggest(hass)

    corner_shop = stores.subentries["corner-shop"]
    hass.config_entries.async_update_subentry(
        stores,
        corner_shop,
        data={
            **corner_shop.data,
            "sections": [
                section
                for section in corner_shop.data["sections"]
                if section["id"] != "bakery"
            ],
        },
    )
    await hass.async_block_till_done()
    await suggest(hass)

    assert ai.asked_about == [["rolls"], ["rolls"]]


async def test_a_spelling_of_a_corrected_product_gets_its_section(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """The user's correction counts before the section the AI suggested."""
    ai.sections = {"apple": "Dairy and eggs"}
    ai.spellings = {"apple": "apples"}
    await add(hass, "milk", "bread", "apple")

    await suggest(hass)

    assert await items(hass) == ["apple", "bread", "milk"]


async def test_only_known_products_that_look_alike_are_offered(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """The five most alike, so the request stays small however much is known."""
    for product in (
        *("apple pie", "apple juice", "pineapple", "crab apple", "applesauce"),
        "grapes",
    ):
        await correct(hass, product, "Other", store="Market")
    await add(hass, "apple", "cheese")

    await suggest(hass)

    assert ai.offered("cheese") is None
    assert ai.offered("apple") == [
        *("apples", "applepie", "pineapple", "crabapple", "applesauce"),
        "(none)",
    ]


async def test_a_spelling_the_ai_suggested_can_be_undone(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """The product then has the section the AI suggested for it."""
    ai.sections = {"apple": "Dairy and eggs"}
    ai.spellings = {"apple": "apples"}
    await add(hass, "milk", "bread", "apple")
    await suggest(hass)

    await unlink(hass, "Apple")
    await sort(hass)

    assert await items(hass) == ["bread", "apple", "milk"]


async def test_a_link_counts_before_a_spelling_the_ai_suggested(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """The user said what the spelling means. Linked, it sorts as that product."""
    ai.spellings = {"apple": "apples"}
    await add(hass, "milk", "bread", "apple")
    await suggest(hass)

    await link(hass, "apple", "cheese")
    await correct(hass, "cheese", "Dairy and eggs")
    await sort(hass)

    assert await items(hass) == ["bread", "apple", "milk"]


async def test_spellings_the_ai_suggested_do_not_count_for_duplicates(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Only links the user made, or the same text after cleanup."""
    ai.spellings = {"apple": "apples"}
    await add(hass, "apple")
    await suggest(hass)

    assert await add_once(hass, "apples") == (True, [])


async def test_spellings_the_ai_suggested_apply_in_all_stores(
    hass: HomeAssistant, stores: ConfigEntry, ai: FakeAI
) -> None:
    """Where the product has a section, also after a restart. Elsewhere it is asked."""
    await correct(hass, "apples", "Stalls", store="Market")
    ai.spellings = {"apple": "apples", "bread rolls": "bread"}
    await add(hass, "apple", "bread rolls")
    await suggest(hass)

    await restart(hass, stores)
    await suggest(hass, store="Market")

    assert ai.asked_about == [["apple", "bread rolls"], ["bread rolls"]]


async def test_only_products_that_were_offered_count_as_spellings(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Anything else the AI answers is ignored."""
    ai.sections = {"apple": "Dairy and eggs"}
    ai.spellings = {"apple": "bread"}
    await add(hass, "milk", "bread", "apple")

    await suggest(hass)

    assert await items(hass) == ["bread", "apple", "milk"]


async def test_undoing_a_link_does_not_bring_back_a_suggested_spelling(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Both are undone, so the product has the section the AI suggested for it."""
    ai.sections = {"apple": "Dairy and eggs"}
    ai.spellings = {"apple": "apples"}
    await add(hass, "milk", "bread", "apple")
    await suggest(hass)
    await link(hass, "apple", "cheese")

    await unlink(hass, "apple")
    await sort(hass)

    assert await items(hass) == ["bread", "apple", "milk"]


async def test_products_on_the_list_that_look_alike_are_offered(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """So that new spellings are found also when none of them has a correction."""
    await add(hass, "tomato", "tomatos", "cheese")

    await suggest(hass)

    assert ai.offered("tomatos") == ["tomato", "(none)"]
    assert ai.offered("tomato") == ["tomatos", "(none)"]
    assert ai.offered("cheese") is None


async def test_spellings_that_lead_back_to_themselves_are_not_remembered(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """Two products can each be said to be the other. Neither is then a spelling."""
    ai.spellings = {"tomato": "tomatos", "tomatos": "tomato"}
    await add(hass, "tomato", "tomatos")

    await suggest(hass)

    assert hass.data[DATA_KNOWLEDGE]["suggested_spellings"] == {}


async def test_a_spelling_of_a_spelling_means_the_product_at_the_end(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """As if the AI had said so directly."""
    ai.spellings = {"tomatoe": "tomatos", "tomatos": "tomato"}
    await add(hass, "tomato", "tomatos", "tomatoe")

    await suggest(hass)

    assert hass.data[DATA_KNOWLEDGE]["suggested_spellings"] == {
        "tomatoe": "tomato",
        "tomatos": "tomato",
    }


async def test_a_spelling_the_user_said_is_not_the_product_is_not_offered_again(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """In any store, also after a restart. Other products are still offered."""
    ai.spellings = {"tomatos": "tomato"}
    await add(hass, "tomato", "tomatos", "tomatoes")
    await suggest(hass)

    await unlink(hass, "tomatos")
    await suggest(hass, store="Market")

    assert ai.offered("tomatos") == ["tomatoes", "(none)"]


async def test_linking_takes_back_that_a_spelling_is_not_the_product(
    hass: HomeAssistant, ai: FakeAI
) -> None:
    """The user changed their mind, so the AI may suggest it again."""
    ai.spellings = {"tomatos": "tomato"}
    await add(hass, "tomato", "tomatos")
    await suggest(hass)
    await unlink(hass, "tomatos")

    await link(hass, "tomatos", "tomato")
    await unlink(hass, "tomatos")
    await link(hass, "tomatos", "tomato")

    assert hass.data[DATA_KNOWLEDGE]["not_same"] == {}
