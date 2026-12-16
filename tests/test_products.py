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


@pytest.mark.parametrize(
    ("item", "product"),
    [
        ("Milk", "milk"),
        ("milk 2 l", "milk"),
        ("2 milk", "milk"),
        ("cream 2 x 5 dl", "cream"),
        ("7up", "7up"),
        ("3-grain bread", "3-grain bread"),
    ],
)
def test_examples_in_the_issue(item: str, product: str) -> None:
    """The examples that were agreed on."""
    assert product_key(item) == product_key(product)


@pytest.mark.parametrize(
    ("item", "product"),
    [
        # Ways to write a number
        ("milk 1.5 l", "milk"),
        ("mjölk 1,5 l", "mjölk"),
        ("½ cucumber", "cucumber"),
        ("1 1/2 cucumber", "cucumber"),
        ("milk x2", "milk"),
        ("2x milk", "milk"),
        ("2 x 500g flour", "flour"),
        # Together with other stray characters
        ("milk 2 l?", "milk"),
        ("Milk - 2 L", "milk"),
        ("2 7up", "7up"),
        ("2 milk 5 dl", "milk"),
        # Words that only look like units. "Glass" is Swedish for ice cream.
        ("2 large eggs", "large eggs"),
        ("2 glass", "glass"),
        # English units
        ("500g flour", "flour"),
        ("flour 2 kg", "flour"),
        ("2 lbs potatoes", "potatoes"),
        ("orange juice 64 fl oz", "orange juice"),
        ("2 cans of tomatoes", "tomatoes"),
        ("1 dozen eggs", "eggs"),
        ("gum 3 packs", "gum"),
        # Swedish units
        ("ost 3 hg", "ost"),
        ("ägg 12 st", "ägg"),
        ("2 förp smör", "smör"),
        ("1 påse chips", "chips"),
        ("krossade tomater 2 burkar", "krossade tomater"),
        ("3 flaskor vatten", "vatten"),
    ],
)
def test_clear_amounts_are_ignored(item: str, product: str) -> None:
    """A separate number first or last is an amount, with or without a unit."""
    assert product_key(item) == product_key(product)


@pytest.mark.parametrize(
    ("item", "other"),
    [
        ("7up", "up"),
        ("3-grain bread", "grain bread"),
        ("milk 3%", "milk"),
        ("3 % milk", "milk"),
        ("omega3", "omega"),
        ("2", "3"),
        ("2", "2 l"),
        ("2 l", "l"),
        ("2 cans", "cans"),
        ("2 x 5 dl", "x"),
    ],
)
def test_other_numbers_are_kept(item: str, other: str) -> None:
    """Numbers inside names, and items that are only an amount, are left alone."""
    assert product_key(item) != product_key(other)
