"""Recognising the same product in different forms."""

import pytest

from custom_components.smart_groceries.products import product_key


@pytest.mark.parametrize(
    ("item", "product"),
    [
        ("Milk", "milk"),
        ("  oat   milk ", "oat milk"),
        ("oatmilk", "oat milk"),
        ("oat-milk", "oat milk"),
        ("oat\N{EN DASH}milk", "oat milk"),
        ("- milk", "milk"),
        ("milk?", "milk"),
        ("milk ??", "milk"),
        ("? milk", "milk"),
        ("A\N{COMBINING RING ABOVE}l", "ål"),
    ],
)
def test_form_does_not_matter(item: str, product: str) -> None:
    """Capitals, spaces, hyphens and stray question marks are ignored."""
    assert product_key(item) == product_key(product)


@pytest.mark.parametrize(
    ("item", "other"),
    [
        ("mjöl", "mjölk"),
        ("tomat", "tomater"),
        ("creme", "crème"),
        ("?", "-"),
    ],
)
def test_similar_spellings_are_different_products(item: str, other: str) -> None:
    """Looking alike is never enough."""
    assert product_key(item) != product_key(other)
