"""Loading the character list."""
import json
import os

BUNDLED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog.json")
EMPTY = {"characters": [], "bundles": []}


def load(path=BUNDLED):
    """{"characters": [...], "bundles": [...]}; empty if the file can't be read."""
    try:
        with open(path, encoding="utf-8") as f:
            return {**EMPTY, **json.load(f)}
    except (OSError, ValueError):
        return EMPTY
