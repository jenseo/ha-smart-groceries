#!/usr/bin/env python3
"""
Print the Home Assistant versions to test, as a matrix for the test workflow.

The minimum in hacs.json, which requirements_dev.txt pins, and the newest stable
release and beta, when they are newer. Those come from Home Assistant's own test
package, which is numbered like the release it pins.
"""

import json
import re
import urllib.request
from pathlib import Path

PACKAGE_URL = "https://pypi.org/pypi/pytest-homeassistant/json"
HACS_FILE = Path(__file__).parent.parent / "hacs.json"
VERSION = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:b(\d+))?")


def main() -> None:
    """Print the versions as JSON, with the minimum first."""
    minimum = json.loads(HACS_FILE.read_text())["homeassistant"]
    # A fixed https address.
    with urllib.request.urlopen(PACKAGE_URL, timeout=30) as response:  # noqa: S310
        releases = [
            version
            for version, files in json.load(response)["releases"].items()
            if files and VERSION.fullmatch(version)
        ]
    stable = max((v for v in releases if "b" not in v), key=_order)
    beta = max(releases, key=_order)
    tested = [{"name": "minimum", "version": minimum}]
    for name, version in (("stable", stable), ("beta", beta)):
        if _order(version) > _order(tested[-1]["version"]):
            tested.append({"name": name, "version": version})
    print(json.dumps(tested))  # noqa: T201


def _order(version: str) -> tuple[int, ...]:
    """Return a key that sorts versions, with a beta before its release."""
    match = VERSION.fullmatch(version)
    if match is None:
        msg = f"Not a Home Assistant version: {version}"
        raise ValueError(msg)
    year, month, patch, beta = match.groups()
    return (int(year), int(month), int(patch), int(beta) if beta else 1_000_000)


if __name__ == "__main__":
    main()
