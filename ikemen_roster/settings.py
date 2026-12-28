"""The player's preferences."""
import json
import os

from .engine import DEFAULT_DIR

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "ikemen-roster", "settings.json")
DEFAULTS = {"folder": DEFAULT_DIR, "list_view": False, "show_adult": False}


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            saved = json.load(f)
        values = {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}
    except (OSError, ValueError, AttributeError):
        values = dict(DEFAULTS)
    if os.environ.get("IKEMEN_ROSTER_FOLDER"):
        values["folder"] = os.environ["IKEMEN_ROSTER_FOLDER"]
    return values


def save(values):
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH + ".new", "w", encoding="utf-8") as f:
        json.dump(values, f, indent=1)
    os.replace(PATH + ".new", PATH)
