"""Actions."""

import logging
from collections import defaultdict
from typing import TYPE_CHECKING, Any

import probatio
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.components.todo import TodoItemStatus
from homeassistant.components.todo.const import (
    ATTR_DESCRIPTION,
    ATTR_ITEM,
    ATTR_RENAME,
    ATTR_STATUS,
    TodoServices,
)
from homeassistant.const import CONF_ENTITY_ID, CONF_ID, CONF_NAME
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import (
    HomeAssistantError,
    ServiceValidationError,
    Unauthorized,
    UnknownUser,
)
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_NOTE,
    ATTR_PRODUCT,
    ATTR_SECTION,
    ATTR_SPELLING,
    ATTR_STORE,
    CONF_SECTIONS,
    DOMAIN,
)
from .following import async_remove_duplicates
from .links import is_circular
from .lists import (
    async_sort_after_change,
    async_sort_for,
    async_sort_lists_with,
    can_be_sorted,
    can_change_notes,
    can_delete,
    change_lock,
    find_checked_off,
    find_current_store,
    find_list,
    find_similar,
    get_current_store,
    get_stores,
    is_left_to_buy,
    kind_of,
    known_section,
    list_id,
    note_of,
    product_of,
    spelling_of,
)
from .products import times
from .sections import SECTION_OTHER, async_built_in_ids_by_name, async_built_in_names
from .storage import (
    DATA_KNOWLEDGE,
    async_forget_link,
    async_remember_correction,
    async_remember_link,
    async_remember_shopping_list,
)
from .suggestions import async_suggest_sections

if TYPE_CHECKING:
    from homeassistant.components.todo import TodoItem, TodoListEntity
    from homeassistant.config_entries import ConfigSubentry
    from homeassistant.core import Context

_LOGGER = logging.getLogger(__name__)

ADDED = "added"
REPLACED = "replaced"
ALREADY_THERE = "already_there"
"""The same product with the same amount and note, which is not added again."""
SIMILAR = "similar"
"""The same product with another amount or note, which the user is asked about first."""

NOT_EMPTY = probatio.All(cv.string, str.strip, probatio.Length(min=1))

SERVICE_ADD_ITEM = "add_item"
ADD_ITEM_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Required(ATTR_ITEM): NOT_EMPTY,
    }
)

SERVICE_SORT = "sort"
LIST_AND_STORE_SCHEMA = probatio.Schema(
    {
        probatio.Required(CONF_ENTITY_ID): cv.entity_domain(TODO_DOMAIN),
        probatio.Optional(ATTR_STORE): cv.string,
    }
)

SERVICE_SUGGEST_SECTIONS = "suggest_sections"

SERVICE_CORRECT_SECTION = "correct_section"
CORRECT_SECTION_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_PRODUCT): NOT_EMPTY,
        probatio.Required(ATTR_SECTION): cv.string,
        probatio.Required(ATTR_STORE): cv.string,
    }
)

SERVICE_LINK_SPELLING = "link_spelling"
LINK_SPELLING_SCHEMA = probatio.Schema(
    {
        probatio.Required(ATTR_SPELLING): NOT_EMPTY,
        probatio.Required(ATTR_PRODUCT): NOT_EMPTY,
    }
)

SERVICE_UNLINK_SPELLING = "unlink_spelling"
UNLINK_SPELLING_SCHEMA = probatio.Schema({probatio.Required(ATTR_SPELLING): NOT_EMPTY})


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the actions."""
    hass.services.async_register(
        DOMAIN,
        SERVICE_ADD_ITEM,
        _async_add_item,
        ADD_ITEM_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SORT, _async_sort, LIST_AND_STORE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SUGGEST_SECTIONS, _async_suggest_sections, LIST_AND_STORE_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CORRECT_SECTION,
        _async_correct_section,
        CORRECT_SECTION_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_LINK_SPELLING, _async_link_spelling, LINK_SPELLING_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_UNLINK_SPELLING,
        _async_unlink_spelling,
        UNLINK_SPELLING_SCHEMA,
    )


async def _async_add_item(call: ServiceCall) -> ServiceResponse:
    """Add an item to a list, unless the same thing is left to buy already."""
    hass = call.hass
    await _async_check_may_change(call)
    entity = find_list(hass, call.data[CONF_ENTITY_ID])
    result, similar = await async_add_item(
        hass,
        entity,
        call.data[ATTR_ITEM],
        get_current_store(hass, entity),
        call.context,
        add_too=True,
    )
    return {"added": result == ADDED, "similar": item_refs(similar)}


async def async_add_item(  # noqa: PLR0913
    hass: HomeAssistant,
    entity: TodoListEntity,
    text: str,
    store: ConfigSubentry | None,
    context: Context,
    *,
    add_too: bool,
    replace: str | None = None,
    uncheck: str | None = None,
    note: str = "",
) -> tuple[str, list[TodoItem]]:
    """
    Add an item and sort for a store, unless the same thing is left to buy already.

    The same product with another amount or note is only added if asked to, or replaces
    one of those items. A checked-off item of the product is unchecked instead of adding
    another, the one with the uid to uncheck if it is there. That one keeps its note.
    Otherwise the item gets the note given, which is that of an item to uncheck that is
    gone. Returns what was done, and what was left to buy of the product.
    """
    async with change_lock(hass, entity):
        result, similar = await _async_add_unsorted(
            hass,
            entity,
            text,
            context,
            add_too=add_too,
            replace=replace,
            uncheck=uncheck,
            note=note,
        )
        # Also if nothing was added, such as a checked-off item of something that is
        # there, which the user unchecked.
        await _async_use_for_shopping(hass, entity)
        if result in (ADDED, REPLACED):
            await async_sort_after_change(hass, entity, store)
    return result, similar


@callback
def check_items(
    hass: HomeAssistant, entity: TodoListEntity, texts: list[str]
) -> list[dict[str, Any]]:
    """
    Tell what adding each of several items would do, without adding any.

    Returns for each what would be done if the user were asked about other amounts and
    notes, what is left to buy of the product, and the place of the first of the texts
    that says the same, which is its own if there is none before it. If the same amount
    is there already, it is also told what to add to buy it once more.
    """
    # Once for all, since both the list and what is added can be long.
    left_to_buy: defaultdict[str, list[TodoItem]] = defaultdict(list)
    for item in filter(is_left_to_buy, entity.todo_items or ()):
        left_to_buy[product_of(hass, item.summary)].append(item)
    first: dict[tuple[str, Any], int] = {}
    checked = []
    for index, text in enumerate(texts):
        product, kind = product_of(hass, text), kind_of(hass, text, "")
        similar = left_to_buy.get(product, [])
        if _is_there(hass, kind, similar):
            result = ALREADY_THERE
        else:
            result = SIMILAR if similar else ADDED
        answer: dict[str, Any] = {
            "result": result,
            "similar": item_refs(similar),
            "same_as": first.setdefault((product, kind), index),
        }
        amount, _ = kind
        if result == ALREADY_THERE and amount:
            there = next(
                item
                for item in similar
                if kind_of(hass, item.summary, note_of(item)) == kind
            )
            answer["more"] = {
                "item": times(there.summary or "", 2, hass.config.language),
                "replace": there.uid,
                "otherwise": text,
            }
        checked.append(answer)
    return checked


@callback
def combine_items(hass: HomeAssistant, sources: list[list[str]]) -> list[str]:
    """
    Return the items of several meals, with what more than one of them needs combined.

    The same amount is bought for each. Without an amount, one is enough. What is there
    twice in the same source is left, since it is probably the same thing.
    """
    needed_by: defaultdict[tuple[str, Any], set[int]] = defaultdict(set)
    for index, source in enumerate(sources):
        for text in source:
            needed_by[_same(hass, text)].add(index)
    combined = []
    for index, source in enumerate(sources):
        for text in source:
            same = _same(hass, text)
            if len(needed_by[same]) == 1:
                combined.append(text)
            elif index == min(needed_by[same]):
                _, (amount, _) = same
                count = len(needed_by[same]) if amount else 1
                combined.append(
                    times(text, count, hass.config.language) if count > 1 else text
                )
    return combined


def _same(hass: HomeAssistant, text: str) -> tuple[str, Any]:
    """Return what is the same for items that say the same, without notes."""
    return product_of(hass, text), kind_of(hass, text, "")


async def async_add_items(
    hass: HomeAssistant,
    entity: TodoListEntity,
    wanted: list[str | dict[str, str]],
    store: ConfigSubentry | None,
    context: Context,
) -> tuple[int, HomeAssistantError | None, list[dict[str, Any]] | None]:
    """
    Add several items, and then sort once for a store.

    Each is added as with add_too. One that the user wants more of replaces the item on
    the list, or is added as it is if that is no longer left to buy.

    Stops at the first that fails, since the rest probably would too, and each can take
    long to. Returns how many were done, which includes those that were there already,
    why it stopped if it did, and what undoes it, or none if it cannot be undone.
    """
    done = 0
    added = 0
    failure = None
    async with change_lock(hass, entity):
        before = list(entity.todo_items or ())
        texts = []
        replaced = set()
        for item in wanted:
            text, replace = _text_to_add(entity, item)
            try:
                result, _ = await _async_add_unsorted(
                    hass, entity, text, context, add_too=True, replace=replace
                )
            except HomeAssistantError as error:
                failure = error
                break
            except Exception as error:
                # Some lists let the errors of what they connect to through.
                _LOGGER.exception("%s could not be added to", entity.entity_id)
                failure = HomeAssistantError(str(error) or repr(error))
                break
            done += 1
            texts.append(text)
            added += result in (ADDED, REPLACED)
            if result == REPLACED:
                replaced.add(replace)
        undo = _what_undoes(hass, entity, before, texts, replaced)
        # Such as when a list does not show what was added until later.
        if len(undo) != added or not _can_undo(entity, undo):
            undo = None
        await _async_use_for_shopping(hass, entity)
        if added:
            await async_sort_after_change(hass, entity, store)
    return done, failure, undo


def _text_to_add(
    entity: TodoListEntity, item: str | dict[str, str]
) -> tuple[str, str | None]:
    """Return the text to add, and the uid of the item it replaces if it is there."""
    if isinstance(item, str):
        return item, None
    if any(
        there.uid == item["replace"]
        for there in filter(is_left_to_buy, entity.todo_items or ())
    ):
        return item["item"], item["replace"]
    return item["otherwise"], None


def _what_undoes(
    hass: HomeAssistant,
    entity: TodoListEntity,
    before: list[TodoItem],
    added: list[str],
    replaced: set[str | None],
) -> list[dict[str, Any]]:
    """
    Return the items that adding made left to buy, with what each was before.

    That is nothing for new items, and the text and note of others, which were checked
    off or are replaced. Only of the products added, since someone else can add items at
    the same time.
    """
    was = {item.uid: item for item in before}
    products = {product_of(hass, text) for text in added}
    undo = []
    for item in filter(is_left_to_buy, entity.todo_items or ()):
        earlier = was.get(item.uid)
        if earlier and item.uid in replaced:
            undo.append({"uid": item.uid, "was": item_refs([earlier])[0], "left": True})
            continue
        if (earlier and is_left_to_buy(earlier)) or (
            product_of(hass, item.summary) not in products
        ):
            continue
        undo.append(
            {"uid": item.uid, **({"was": item_refs([earlier])[0]} if earlier else {})}
        )
    return undo


def _can_undo(entity: TodoListEntity, undo: list[dict[str, Any]]) -> bool:
    """Return whether the list lets new items be removed again, if there are any."""
    return can_delete(entity) or all("was" in item for item in undo)


async def async_undo_add_items(
    hass: HomeAssistant,
    entity: TodoListEntity,
    undo: list[dict[str, Any]],
    context: Context,
) -> None:
    """
    Remove the items that were added, and make the others as they were.

    That is checked off, unless they were left to buy.

    Items that were checked off or removed meanwhile are left as they are.
    """
    async with change_lock(hass, entity):
        left = {item.uid for item in filter(is_left_to_buy, entity.todo_items or ())}
        undo = [item for item in undo if item["uid"] in left]
        if new := [item["uid"] for item in undo if "was" not in item]:
            await _async_change(
                hass, entity, TodoServices.REMOVE_ITEM, {ATTR_ITEM: new}, context
            )
        for item in undo:
            if (was := item.get("was")) is None:
                continue
            data = {
                ATTR_ITEM: item["uid"],
                ATTR_RENAME: was["summary"],
            }
            if not item.get("left"):
                data[ATTR_STATUS] = TodoItemStatus.COMPLETED
            if can_change_notes(entity):
                data[ATTR_DESCRIPTION] = was.get(ATTR_NOTE) or None
            await _async_change(hass, entity, TodoServices.UPDATE_ITEM, data, context)


async def _async_change(
    hass: HomeAssistant,
    entity: TodoListEntity,
    service: str,
    data: dict[str, Any],
    context: Context,
) -> None:
    """Change a list with Home Assistant's own actions, which check what is allowed."""
    await hass.services.async_call(
        TODO_DOMAIN,
        service,
        {CONF_ENTITY_ID: entity.entity_id, **data},
        blocking=True,
        context=context,
    )


async def _async_add_unsorted(  # noqa: PLR0913
    hass: HomeAssistant,
    entity: TodoListEntity,
    text: str,
    context: Context,
    *,
    add_too: bool,
    replace: str | None = None,
    uncheck: str | None = None,
    note: str = "",
) -> tuple[str, list[TodoItem]]:
    """Add an item as async_add_item does, only while holding the change lock."""
    similar = find_similar(hass, entity, text)
    checked_off = find_checked_off(hass, entity, text, uncheck)
    if checked_off and checked_off.uid == uncheck:
        note = note_of(checked_off)
    kind = kind_of(hass, text, note)
    if _is_there(hass, kind, similar):
        return ALREADY_THERE, similar
    # An item that is gone or checked off since the user chose it is not replaced.
    replaced = next((item for item in similar if item.uid == replace), None)
    if similar and not replaced and not add_too:
        return SIMILAR, similar
    # The actions check what the list supports and what the user may change.
    if replaced:
        service = TodoServices.UPDATE_ITEM
        data = {ATTR_ITEM: replaced.uid, ATTR_RENAME: text}
    elif checked_off:
        service = TodoServices.UPDATE_ITEM
        data = {
            ATTR_ITEM: checked_off.uid,
            ATTR_RENAME: text,
            ATTR_STATUS: TodoItemStatus.NEEDS_ACTION,
        }
    else:
        service, data = TodoServices.ADD_ITEM, {ATTR_ITEM: text}
    changed = replaced or checked_off
    note_before = note_of(changed) if changed else ""
    # Some lists have notes that only their own app can change.
    if note != note_before and can_change_notes(entity):
        data[ATTR_DESCRIPTION] = note or None
    await _async_change(hass, entity, service, data, context)
    return (REPLACED if replaced else ADDED), similar


def _is_there(
    hass: HomeAssistant, kind: tuple[tuple[str, ...], str], similar: list[TodoItem]
) -> bool:
    """Return whether an item of the product has the same amount and note."""
    return any(kind_of(hass, item.summary, note_of(item)) == kind for item in similar)


async def _async_use_for_shopping(hass: HomeAssistant, entity: TodoListEntity) -> None:
    """
    Remember that a list is used for shopping, and remove its duplicates now.

    Only after the change, so that a checked-off item it reuses is still there.
    """
    await async_remember_shopping_list(hass, list_id(entity))
    await async_remove_duplicates(hass, entity)


def item_refs(items: list[TodoItem]) -> list[dict[str, str | None]]:
    """Return items as answers tell them, with their notes if they have any."""
    return [
        {"uid": item.uid, "summary": item.summary, **note_view(item)} for item in items
    ]


def note_view(item: TodoItem) -> dict[str, str]:
    """Return the note of an item, or nothing if there is none, as for most items."""
    note = note_of(item)
    return {ATTR_NOTE: note} if note else {}


async def _async_sort(call: ServiceCall) -> None:
    """Sort a list in the order you walk through a store."""
    hass = call.hass
    await _async_check_may_change(call)
    entity = find_list(hass, call.data[CONF_ENTITY_ID])
    if not can_be_sorted(entity):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="list_cannot_be_sorted",
            translation_placeholders={"list": entity.entity_id},
        )
    await async_sort_for(hass, entity, _chosen_store(call, entity))


async def _async_suggest_sections(call: ServiceCall) -> None:
    """Ask the AI about products a store does not know, and sort the list."""
    hass = call.hass
    await _async_check_may_change(call)
    entity = find_list(hass, call.data[CONF_ENTITY_ID])
    store = _chosen_store(call, entity)
    await async_suggest_sections(hass, entity, store, call.context)


async def _async_correct_section(call: ServiceCall) -> None:
    """Remember the section of a product in a store, and sort the store's lists."""
    hass = call.hass
    store = _find_store(hass, call.data[ATTR_STORE])
    name = call.data[ATTR_SECTION]
    section_id = _find_section_id(store, name)
    if section_id is None:
        section_id = (await async_built_in_ids_by_name(hass)).get(name)
    if section_id is None:
        sections = [section[CONF_NAME] for section in store.data[CONF_SECTIONS]]
        built_in = await async_built_in_names(hass, hass.config.language)
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="section_not_found",
            translation_placeholders={
                "store": store.title,
                "section": name,
                "sections": ", ".join([*sections, *built_in.values()]),
            },
        )
    product = spelling_of(hass, call.data[ATTR_PRODUCT])
    before = known_section(hass, store, product) or SECTION_OTHER
    await async_remember_correction(hass, store.subentry_id, product, section_id)
    if before != section_id:
        await async_sort_lists_with(hass, store.subentry_id)


async def _async_link_spelling(call: ServiceCall) -> None:
    """Remember that a spelling means a product, in all stores."""
    await async_link(call.hass, call.data[ATTR_SPELLING], call.data[ATTR_PRODUCT])


async def _async_unlink_spelling(call: ServiceCall) -> None:
    """Make a spelling a product of its own again."""
    await async_unlink(call.hass, call.data[ATTR_SPELLING])


async def async_link(hass: HomeAssistant, spelling: str, product: str) -> None:
    """Remember that a spelling means a product, unless it leads back to it."""
    spelling_key = spelling_of(hass, spelling)
    meant_key = spelling_of(hass, product)
    if is_circular(hass.data[DATA_KNOWLEDGE]["links"], spelling_key, meant_key):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="already_same_product",
            translation_placeholders={"spelling": spelling, "product": product},
        )
    await async_remember_link(hass, spelling_key, meant_key)


async def async_unlink(hass: HomeAssistant, spelling: str) -> None:
    """Make a spelling a product of its own again, or explain that it already is."""
    if not await async_forget_link(hass, spelling_of(hass, spelling)):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="not_linked",
            translation_placeholders={"spelling": spelling},
        )


async def _async_check_may_change(call: ServiceCall) -> None:
    """Stop those who may not change the list, as Home Assistant's own actions do."""
    # Automations have no user, and may change everything.
    if call.context.user_id is None:
        return
    user = await call.hass.auth.async_get_user(call.context.user_id)
    if user is None:
        raise UnknownUser(context=call.context)
    entity_id = call.data[CONF_ENTITY_ID]
    if not user.permissions.check_entity(entity_id, POLICY_CONTROL):
        raise Unauthorized(
            context=call.context, entity_id=entity_id, permission=POLICY_CONTROL
        )


def _chosen_store(call: ServiceCall, entity: TodoListEntity) -> ConfigSubentry:
    """Return the store named in an action, or the current store of the list."""
    if name := call.data.get(ATTR_STORE):
        return _find_store(call.hass, name)
    return find_current_store(call.hass, entity)


def _find_store(hass: HomeAssistant, name: str) -> ConfigSubentry:
    """Find a store by name."""
    for store in get_stores(hass):
        if store.title == name:
            return store
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="store_not_found",
        translation_placeholders={"store": name},
    )


def _find_section_id(store: ConfigSubentry, name: str) -> str | None:
    """Return the id of a section in a store by name, if there is one."""
    for section in store.data[CONF_SECTIONS]:
        if section[CONF_NAME] == name:
            return section[CONF_ID]
    return None
