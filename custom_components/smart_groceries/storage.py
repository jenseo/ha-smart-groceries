"""What is remembered about stores and lists, kept between restarts."""

from typing import TYPE_CHECKING, Any, TypedDict, cast

from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.singleton import singleton
from homeassistant.helpers.storage import Store
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.signal_type import SignalType
from homeassistant.util.ulid import ulid_now

from .const import CONF_COPY_FROM, CONF_SECTIONS, DOMAIN, SUBENTRY_STORE
from .links import all_spellings, is_circular, section_of
from .products import with_usual_characters
from .sections import (
    BUILT_IN_SECTIONS,
    SECTION_NOT_IN_STORE,
    async_built_in_ids_by_name,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

STORAGE_VERSION = 1
STORAGE_MINOR_VERSION = 3
MINOR_VERSION_WITH_USUAL_CHARACTERS = 3
"""
The first version whose product keys have straight apostrophes.

Those since version 2 are already without the accents people mix up.
"""


class StoreKnowledge(TypedDict):
    """What is known about one store."""

    corrections: dict[str, str]
    """Product key to section id. Ids, so that sections can be renamed."""

    suggestions: dict[str, str]
    """
    Product key to the section id that the AI suggested, which can be "Other".

    Corrections always count before these.
    """


class Meal(TypedDict):
    """Items saved under a name, to add all of them at once."""

    name: str

    items: list[str]
    """As they were written."""


class Knowledge(TypedDict):
    """Everything that is remembered."""

    stores: dict[str, StoreKnowledge]
    """By subentry id, so that stores can be renamed."""

    current_stores: dict[str, str]
    """
    List to the subentry id of the store it was last sorted for, or that was last
    chosen in the card if the list cannot be reordered.

    By registry id, so that lists can be renamed. Lists without one use the entity id.
    """

    links: dict[str, str]
    """
    Product key of a spelling to the product key it was linked to, for all stores.

    That one can be linked in turn. Kept as the user made them, with the newest last,
    so that each link can be undone on its own.
    """

    suggested_spellings: dict[str, str]
    """
    Product key to the product key that the AI said it is a spelling of, for all stores.

    Only used for sorting, never for duplicates. Links and corrections count before it.
    """

    not_same: dict[str, list[str]]
    """
    Product key to the product keys the user said it is not, by undoing a link or a
    suggested spelling. The AI is not offered those again.
    """

    shopping_lists: list[str]
    """
    Lists that Smart Groceries has sorted, been used to add to, or had a store chosen
    for, whose duplicates are removed. Other to-do lists are never touched.

    By registry id, as the current stores.
    """

    meals: dict[str, Meal]
    """By an id of their own, for all lists."""


DATA_KNOWLEDGE: HassKey[Knowledge] = HassKey(DOMAIN)
SIGNAL_KNOWLEDGE_CHANGED: SignalType[()] = SignalType(f"{DOMAIN}_knowledge_changed")


class _KnowledgeFile(Store[Knowledge]):
    """The file, which turns what older versions saved into what is used now."""

    async def _async_migrate_func(
        self, old_major_version: int, old_minor_version: int, old_data: dict[str, Any]
    ) -> Knowledge:
        """Return what an older version saved, as it is used now."""
        if (
            old_major_version == 1
            and old_minor_version < MINOR_VERSION_WITH_USUAL_CHARACTERS
        ):
            old_data = _with_usual_characters_in_keys(old_data)
        return cast("Knowledge", old_data)


@singleton(f"{DOMAIN}_storage")
def _storage(hass: HomeAssistant) -> Store[Knowledge]:
    """Return the file, shared so that two changes are never written at once."""
    return _KnowledgeFile(
        hass, STORAGE_VERSION, DOMAIN, minor_version=STORAGE_MINOR_VERSION
    )


def _with_usual_characters_in_keys(saved: dict[str, Any]) -> dict[str, Any]:
    """
    Return what was saved before some accents and curly apostrophes were ignored.

    It is returned with today's product keys.

    Saved keys are already cleaned up in every other way. Of products that now have
    the same key, the one later in the file is kept. Links that would lead back to
    their own spelling are dropped.
    """
    key = with_usual_characters
    stores = {
        store_id: {
            kind: {key(product): section_id for product, section_id in known.items()}
            for kind, known in store.items()
        }
        for store_id, store in saved.get("stores", {}).items()
    }
    links: dict[str, str] = {}
    saved_links = saved.get("links", {}).items()
    for spelling, product in ((key(s), key(p)) for s, p in saved_links):
        # The newest link stays last, as when it is made.
        links.pop(spelling, None)
        if not is_circular(links, spelling, product):
            links[spelling] = product
    suggested_spellings = {
        key(spelling): key(product)
        for spelling, product in saved.get("suggested_spellings", {}).items()
        if key(spelling) != key(product)
    }
    not_same: dict[str, list[str]] = {}
    for spelling, products in saved.get("not_same", {}).items():
        spelling_not_same = not_same.setdefault(key(spelling), [])
        for product in map(key, products):
            if product not in {key(spelling), *spelling_not_same}:
                spelling_not_same.append(product)
    return saved | {
        "stores": stores,
        "links": links,
        "suggested_spellings": suggested_spellings,
        "not_same": {spelling: known for spelling, known in not_same.items() if known},
    }


async def async_load_knowledge(hass: HomeAssistant) -> Knowledge:
    """Load what is remembered so far."""
    # Older files do not have everything that is remembered now.
    knowledge = _nothing() | (await _storage(hass).async_load() or {})
    for store in knowledge["stores"].values():
        store.setdefault("suggestions", {})
    return knowledge


async def _async_save(hass: HomeAssistant) -> None:
    """Save what is remembered, after telling those who show it that it changed."""
    async_dispatcher_send(hass, SIGNAL_KNOWLEDGE_CHANGED)
    await _storage(hass).async_save(hass.data[DATA_KNOWLEDGE])


def _nothing() -> Knowledge:
    """Return what is remembered before anything is learned."""
    return Knowledge(
        stores={},
        current_stores={},
        links={},
        suggested_spellings={},
        not_same={},
        shopping_lists=[],
        meals={},
    )


async def async_remember_meal(
    hass: HomeAssistant, name: str, items: list[str], meal_id: str | None = None
) -> None:
    """Remember a new meal, or what one is now, by its id."""
    meals = hass.data[DATA_KNOWLEDGE]["meals"]
    meals[meal_id or ulid_now()] = Meal(name=name, items=items)
    await _async_save(hass)


async def async_forget_meal(hass: HomeAssistant, meal_id: str) -> None:
    """Forget a meal, unless someone else already did."""
    if hass.data[DATA_KNOWLEDGE]["meals"].pop(meal_id, None):
        await _async_save(hass)


async def async_remember_shopping_list(hass: HomeAssistant, list_id: str) -> None:
    """Remember that a list is used for shopping, so that its duplicates are removed."""
    knowledge = hass.data[DATA_KNOWLEDGE]
    if list_id not in knowledge["shopping_lists"]:
        knowledge["shopping_lists"].append(list_id)
        await _async_save(hass)


async def async_remember_current_store(
    hass: HomeAssistant, list_id: str, store_id: str
) -> None:
    """Remember the current store of a list."""
    knowledge = hass.data[DATA_KNOWLEDGE]
    if knowledge["current_stores"].get(list_id) != store_id:
        knowledge["current_stores"][list_id] = store_id
        await _async_save(hass)


async def async_remember_correction(
    hass: HomeAssistant, store_id: str, product: str, section_id: str
) -> dict[str, str | None]:
    """
    Remember the section the user chose for a product in a store.

    It is remembered for each spelling, so that all keep it if a link is undone.
    Returns what was known before for each of them, to be able to restore it.
    """
    knowledge = hass.data[DATA_KNOWLEDGE]
    store = _store_knowledge(knowledge, store_id)
    chosen = dict.fromkeys(all_spellings(knowledge["links"], product), section_id)
    before = {spelling: store["corrections"].get(spelling) for spelling in chosen}
    if not chosen.items() <= store["corrections"].items():
        store["corrections"] |= chosen
        await _async_save(hass)
    return before


async def async_restore_corrections(
    hass: HomeAssistant, store_id: str, before: dict[str, str | None]
) -> None:
    """Restore what was known before a correction, which may have been nothing."""
    knowledge = hass.data[DATA_KNOWLEDGE]
    store = _store_knowledge(knowledge, store_id)
    for spelling, section_id in before.items():
        if section_id is None:
            store["corrections"].pop(spelling, None)
        else:
            store["corrections"][spelling] = section_id
    await _async_save(hass)


async def async_remember_suggestions(
    hass: HomeAssistant, store_id: str, suggestions: dict[str, str]
) -> None:
    """Remember the sections the AI suggested for products in a store."""
    knowledge = hass.data[DATA_KNOWLEDGE]
    _store_knowledge(knowledge, store_id)["suggestions"] |= suggestions
    await _async_save(hass)


async def async_remember_spellings(
    hass: HomeAssistant, spellings: dict[str, str]
) -> None:
    """Remember which known products the AI said products are spellings of."""
    hass.data[DATA_KNOWLEDGE]["suggested_spellings"] |= spellings
    await _async_save(hass)


def _store_knowledge(knowledge: Knowledge, store_id: str) -> StoreKnowledge:
    """Return what is known about a store, which may be nothing yet."""
    return knowledge["stores"].setdefault(
        store_id, StoreKnowledge(corrections={}, suggestions={})
    )


async def async_remember_link(hass: HomeAssistant, spelling: str, product: str) -> None:
    """
    Remember that a spelling means a product, instead of any earlier one.

    What the AI said about the spelling is forgotten, so that undoing the link never
    brings it back, and so is that the user said it is not that product.
    """
    knowledge = hass.data[DATA_KNOWLEDGE]
    not_same = knowledge["not_same"].get(spelling, [])
    suggested = knowledge["suggested_spellings"].pop(spelling, None)
    if product in not_same:
        not_same.remove(product)
        if not not_same:
            del knowledge["not_same"][spelling]
    elif knowledge["links"].get(spelling) == product and suggested is None:
        return
    # The newest link has to be last, also when it replaces an earlier one.
    knowledge["links"].pop(spelling, None)
    knowledge["links"][spelling] = product
    await _async_save(hass)


async def async_forget_link(hass: HomeAssistant, spelling: str) -> bool:
    """
    Forget that a spelling means another product, linked or as the AI said.

    Remembers that it is not that product, so that the AI does not suggest it again.
    Returns whether there was anything to forget.
    """
    knowledge = hass.data[DATA_KNOWLEDGE]
    # Both, so that undoing a link never brings back what the AI said before it.
    linked = knowledge["links"].pop(spelling, None)
    suggested = knowledge["suggested_spellings"].pop(spelling, None)
    if linked is None and suggested is None:
        return False
    not_same = knowledge["not_same"].setdefault(spelling, [])
    for product in (linked, suggested):
        if product is not None and product not in not_same:
            not_same.append(product)
    await _async_save(hass)
    return True


async def async_use_built_in_sections(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """
    Turn sections that people made into the built-in ones with the same names.

    Older versions did not reserve all of those names, and a store with two sections of
    the same name could not be saved. Corrections move along. Suggestions do not, since
    only people choose what a store does not sell. Those are forgotten as when a section
    is removed.
    """
    built_in_ids = {
        name.casefold(): section_id
        for name, section_id in (await async_built_in_ids_by_name(hass)).items()
    }
    for store in entry.get_subentries_of_type(SUBENTRY_STORE):
        sections = store.data[CONF_SECTIONS]
        new_ids = {
            section["id"]: built_in_ids[name]
            for section in sections
            if (name := section["name"].strip().casefold()) in built_in_ids
        }
        if not new_ids:
            continue
        # A store with nothing known yet can be waiting for a copy from another store.
        known = hass.data[DATA_KNOWLEDGE]["stores"].get(store.subentry_id)
        if known is not None:
            known["corrections"] = _with_new_ids(known["corrections"], new_ids)
            # Saved first, so that nothing is lost if Home Assistant stops in between.
            await _async_save(hass)
        remaining = [section for section in sections if section["id"] not in new_ids]
        hass.config_entries.async_update_subentry(
            entry, store, data={**store.data, CONF_SECTIONS: remaining}
        )


async def async_copy_to_new_stores(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """
    Copy what is known to stores that were started from another store, once.

    After that, the stores are changed separately. Products in sections that were not
    kept are left for forgetting what was removed. What a store does not sell is not
    copied, since it says little about the next.
    """
    knowledge = hass.data[DATA_KNOWLEDGE]
    links = knowledge["links"]
    for store in entry.get_subentries_of_type(SUBENTRY_STORE):
        if (copy_from := store.data.get(CONF_COPY_FROM)) is None:
            continue
        source = knowledge["stores"].get(copy_from["store"])
        if source is not None and store.subentry_id not in knowledge["stores"]:
            new_ids = copy_from["sections"]
            corrections = {
                product: section_id
                for product, section_id in source["corrections"].items()
                # Nor a section that a link to such a product hid.
                if SECTION_NOT_IN_STORE
                not in {section_id, section_of(source["corrections"], links, product)}
            }
            knowledge["stores"][store.subentry_id] = StoreKnowledge(
                corrections=_with_new_ids(corrections, new_ids),
                suggestions=_with_new_ids(source["suggestions"], new_ids),
            )
            await _async_save(hass)
        data = {
            key: value for key, value in store.data.items() if key != CONF_COPY_FROM
        }
        # Changing the store calls this again, which then has nothing to copy.
        hass.config_entries.async_update_subentry(entry, store, data=data)


def _with_new_ids(known: dict[str, str], new_ids: dict[str, str]) -> dict[str, str]:
    """Return section ids by product, with new ones. Those not kept are unchanged."""
    return {
        product: new_ids.get(section_id, section_id)
        for product, section_id in known.items()
    }


async def async_forget_removed(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """
    Forget what refers to stores and sections that no longer exist.

    Links are kept, since they are about products and not stores.
    """
    section_ids = {
        store.subentry_id: {
            *BUILT_IN_SECTIONS,
            *(section["id"] for section in store.data[CONF_SECTIONS]),
        }
        for store in entry.get_subentries_of_type(SUBENTRY_STORE)
    }
    knowledge = hass.data[DATA_KNOWLEDGE]
    links = knowledge["links"]
    remaining = {
        store_id: StoreKnowledge(
            corrections={
                product: section_id
                for product, section_id in store["corrections"].items()
                # The section in use may be that of a linked spelling. If it is gone,
                # the product goes to "Other" and not to a section the link hid.
                if {section_id, section_of(store["corrections"], links, product)}
                <= section_ids[store_id]
            },
            # Products whose suggested section is gone are asked about again.
            suggestions={
                product: section_id
                for product, section_id in store["suggestions"].items()
                if section_id in section_ids[store_id]
            },
        )
        for store_id, store in knowledge["stores"].items()
        if store_id in section_ids
    }
    current_stores = {
        list_id: store_id
        for list_id, store_id in knowledge["current_stores"].items()
        if store_id in section_ids
    }
    if (remaining, current_stores) != (
        knowledge["stores"],
        knowledge["current_stores"],
    ):
        knowledge["stores"] = remaining
        knowledge["current_stores"] = current_stores
        await _async_save(hass)


async def async_forget_everything(hass: HomeAssistant) -> None:
    """Forget everything, also on disk."""
    # Not loaded if the integration was disabled when Home Assistant started.
    if DATA_KNOWLEDGE in hass.data:
        hass.data[DATA_KNOWLEDGE] = _nothing()
    await _storage(hass).async_remove()
