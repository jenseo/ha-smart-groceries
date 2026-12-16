"""Who is using the setup screens."""

from typing import TYPE_CHECKING

from homeassistant.components.frontend.storage import async_user_store
from homeassistant.components.http import KEY_HASS_USER, current_request

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def async_language_of_person(hass: HomeAssistant) -> str:
    """
    Return the language in the profile of the person who sent the current request.

    It is the system language for those who have not chosen one. Setup screens are not
    told, so this looks up what Home Assistant's own pages have saved.
    """
    request = current_request.get()
    if request and (user := request.get(KEY_HASS_USER)):
        settings = (await async_user_store(hass, user.id)).data.get("language")
        if isinstance(settings, dict) and (language := settings.get("language")):
            return language
    return hass.config.language
