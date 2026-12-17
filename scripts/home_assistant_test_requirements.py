#!/usr/bin/env python3
"""
Print what the tests need besides Home Assistant, as the installed release pins it.

The tests set up integrations whose requirements Home Assistant does not install
itself. requirements_dev.txt pins those of the minimum version. Newer versions are
tested with these instead.
"""

import json
from pathlib import Path

import homeassistant

# The integrations with requirements that the tests set up, also through others.
INTEGRATIONS = ("conversation", "frontend", "local_todo")


def main() -> None:
    """Print one requirement a line, for pip."""
    components = Path(homeassistant.__file__).parent / "components"
    for integration in INTEGRATIONS:
        manifest = json.loads((components / integration / "manifest.json").read_text())
        for requirement in manifest.get("requirements", []):
            print(requirement)  # noqa: T201


if __name__ == "__main__":
    main()
