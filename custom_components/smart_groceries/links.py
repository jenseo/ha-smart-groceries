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
    """Return every spelling of the same product, with the one linked to first."""
    spellings = [linked_product(links, spelling)]
    # The list grows on the way, to also find what is linked to linked spellings.
    for product in spellings:
        spellings.extend(linked for linked, to in links.items() if to == product)
    return spellings


def section_of(
    corrections: dict[str, str], links: dict[str, str], spelling: str
) -> str | None:
    """Return the section id of a product in a store, if any spelling has one."""
    for same_product in all_spellings(links, spelling):
        if section_id := corrections.get(same_product):
            return section_id
    return None
