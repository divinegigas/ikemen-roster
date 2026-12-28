"""The character list: the copy shipped with the app, and newer ones from the repo."""
import json
import os

from . import net
from .errors import RosterError
from .updates import REPO

BUNDLED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog.json")
ONLINE = f"https://raw.githubusercontent.com/{REPO}/main/catalog.json"
FORMAT = 1
EMPTY = {"characters": [], "bundles": []}
NEEDED = {"id": str, "name": str, "creator": str, "game": str, "page": str, "url": str, "size": int}


def cache_path():
    base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return os.path.join(base, "ikemen-roster", "catalog.json")


def check(data):
    """The catalog if it is safe to use, else ValueError. A bad upload must never empty the roster."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("unknown format")
    characters, bundles = data.get("characters"), data.get("bundles", [])
    if not isinstance(characters, list) or not characters or not isinstance(bundles, list):
        raise ValueError("no characters")
    ids = set()
    for e in characters:
        if not isinstance(e, dict) or any(not isinstance(e.get(k), t) or not e[k] for k, t in NEEDED.items()):
            raise ValueError("incomplete entry")
        if not (e["url"].startswith("https://") and e["page"].startswith("https://")) or e["id"] in ids:
            raise ValueError("bad link or repeated id")
        if not isinstance(e.get("sha256", ""), str) or not isinstance(e.get("count", 1), int):
            raise ValueError("bad entry")
        ids.add(e["id"])
    for b in bundles:
        if not isinstance(b, dict) or not isinstance(b.get("name"), str) or not isinstance(b.get("ids"), list):
            raise ValueError("bad bundle")
    return {**EMPTY, **data}


def _read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return check(json.load(f))
    except (OSError, ValueError):
        return EMPTY


def load():
    """The newest good copy on this computer. Works offline."""
    return max(_read(BUNDLED), _read(cache_path()), key=lambda c: str(c.get("built", "")))


def fetch(url=ONLINE):
    """The repo's current list, or None if it hasn't changed since the cached copy."""
    path, headers = cache_path(), {}
    if _read(path) is not EMPTY:
        try:
            with open(path + ".etag", encoding="ascii") as f:
                headers["If-None-Match"] = f.read().strip()
        except (OSError, ValueError):
            pass
    answer = net.get_changed(net.source(url), headers)
    if answer is None:
        return None
    raw, etag = answer
    try:
        data = check(json.loads(raw))
    except ValueError as e:
        raise RosterError("The new character list couldn't be read, so you still have the last good one.") from e
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path + ".etag"):
            os.remove(path + ".etag")  # never leave a tag that belongs to another copy
        for name, content in ((path, raw), (path + ".etag", etag.encode("ascii", "ignore"))):
            with open(name + ".new", "wb") as f:
                f.write(content)
            os.replace(name + ".new", name)
    except OSError:
        pass  # it still works for this session
    return data
