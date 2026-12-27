"""Common products, which are known in the suggested sections from the start."""

import json
from pathlib import Path
from typing import TYPE_CHECKING

from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .products import product_key
from .sections import LANGUAGES, SUGGESTED_SECTIONS, async_suggested_sections

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

FOLDER = Path(__file__).parent / "common_products_data"
"""
The suggested sections with the products in each, by a fixed key in English, and a
file for each language with the names of each product: singular, plural and other
common spellings.
"""

DATA_COMMON_PRODUCTS: HassKey[dict[str, dict[str, str]]] = HassKey(
    f"{DOMAIN}_common_products"
)
"""By language, product key to the name of its suggested section in lowercase."""


async def async_load_common_products(hass: HomeAssistant) -> None:
    """Load the common products of all languages, since stores can differ."""
    products = await hass.async_add_executor_job(_read_products)
    common = {}
    for language, sections in products.items():
        names = await async_suggested_sections(hass, language)
        name_of = dict(zip(SUGGESTED_SECTIONS, names, strict=True))
        common[language] = {
            product: name_of[section].casefold()
            for product, section in sections.items()
        }
    hass.data[DATA_COMMON_PRODUCTS] = common


def common_products(hass: HomeAssistant, language: str) -> dict[str, str]:
    """
    Return the suggested section of each common product, by product key.

    The section is its name in lowercase. In English if there is no translation, as
    the suggested sections are.
    """
    common = hass.data[DATA_COMMON_PRODUCTS]
    return common.get(language, common["en"])


def _read_products() -> dict[str, dict[str, str]]:
    """Return the key of the suggested section of each product key, by language."""
    sections = _read("sections")
    products = {}
    for language in LANGUAGES:
        names = _read(language)
        products[language] = {
            product_key(name, language): section
            for section, keys in sections.items()
            for key in keys
            for name in names[key]
        }
    return products


def _read(name: str) -> dict[str, list[str]]:
    """Return what is in a file."""
    return json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8"))
