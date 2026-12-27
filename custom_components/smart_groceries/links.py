"""Spellings that the user linked to the product they mean."""


def linked_product(links: dict[str, str], spelling: str) -> str:
    """Return the product a spelling means, which is itself if it is not linked."""
    while spelling in links:
        spelling = links[spelling]
    return spelling


def is_circular(links: dict[str, str], spelling: str, product: str) -> bool:
    """Return whether the product already leads to the spelling to be linked to it."""
    while product != spelling and product in links:
        product = links[product]
    return product == spelling


def all_spellings(links: dict[str, str], spelling: str) -> list[str]:
    """
    Return every spelling of the same product, in the order their sections count.

    The links are followed in the order they were made. What is linked goes after all
    that already meant the product, so a new link never changes the product's section.
    """
    groups: dict[str, list[str]] = {}
    for linked, product in links.items():
        group = groups.setdefault(product, [product])
        added = groups.get(linked, [linked])
        group.extend(added)
        groups.update(dict.fromkeys(added, group))
    return groups.get(spelling, [spelling])


def section_of(
    corrections: dict[str, str], links: dict[str, str], spelling: str
) -> str | None:
    """Return the section id of a product in a store, if any spelling has one."""
    return first_known(corrections, all_spellings(links, spelling))


def first_known(sections: dict[str, str], spellings: list[str]) -> str | None:
    """Return the section of the first of these spellings that has one, if any."""
    return next(
        (sections[spelling] for spelling in spellings if spelling in sections), None
    )
