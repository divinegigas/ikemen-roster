"""Loading the character list."""
import json
import os

BUNDLED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog.json")


def load(path=BUNDLED):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)["characters"]
    except (OSError, ValueError, KeyError):
        return []
