"""Spellings that the user linked to the product they mean."""


def linked_product(links: dict[str, str], spelling: str) -> str:
    """Return the product a spelling means, which is itself if it is not linked."""
    while spelling in links:
        spelling = links[spelling]
    return spelling
