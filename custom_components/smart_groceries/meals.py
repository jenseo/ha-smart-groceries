"""Meals: items saved under a name, to add all of them to a list at once."""

from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ServiceValidationError

from .alphabet import alphabetical_key
from .const import DOMAIN
from .products import with_usual_characters
from .storage import DATA_KNOWLEDGE, async_remember_meal

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def async_save_meal(
    hass: HomeAssistant, name: str, items: list[str], meal_id: str | None = None
) -> None:
    """
    Save a new meal, or change one, unless another has the same name.

    One that was deleted meanwhile is saved again, so that nothing typed is lost.
    """
    key = _name_key(name)
    for other_id, meal in hass.data[DATA_KNOWLEDGE]["meals"].items():
        if other_id != meal_id and _name_key(meal["name"]) == key:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="meal_exists",
                translation_placeholders={"meal": meal["name"]},
            )
    await async_remember_meal(hass, name, items, meal_id)


def all_meals(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Return all meals, alphabetically."""
    return sorted(
        (
            {"id": meal_id, **meal}
            for meal_id, meal in hass.data[DATA_KNOWLEDGE]["meals"].items()
        ),
        key=lambda meal: _in_order(hass, meal["name"]),
    )


def find_meals_matching(
    hass: HomeAssistant, text: str, limit: int
) -> list[dict[str, Any]]:
    """Find meals whose name has the text, those starting with it first."""
    typed = _name_key(text)
    if not typed:
        return []
    matching = []
    for meal_id, meal in hass.data[DATA_KNOWLEDGE]["meals"].items():
        name = _name_key(meal["name"])
        if typed in name:
            starts = name.startswith(typed)
            matching.append((not starts, _in_order(hass, name), meal_id, meal))
    matching.sort(key=lambda match: match[:2])
    return [{"id": meal_id, **meal} for *_, meal_id, meal in matching[:limit]]


def _in_order(hass: HomeAssistant, name: str) -> Any:
    """Return the place of a name in the alphabet."""
    return alphabetical_key(_name_key(name), hass.config.language)


def _name_key(name: str) -> str:
    """Return a name as it is compared, regardless of capitals and some accents."""
    return " ".join(with_usual_characters(name).casefold().split())
