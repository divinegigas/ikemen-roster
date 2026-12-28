"""New versions of the app itself: finding, checking, swapping in and rolling back."""
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass

from . import env, net
from .errors import RosterError

REPO = "divinegigas/ikemen-roster"
RELEASES = f"https://api.github.com/repos/{REPO}/releases?per_page=30"
ASSET = "Ikemen_Roster-x86_64.AppImage"
PREVIOUS = ".previous.AppImage"


@dataclass
class Release:
    version: str
    url: str
    size: int
    sha256: str | None
    checksum_url: str | None


def number(text):
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", text or "")
    return tuple(map(int, m.groups())) if m else None


def newer(a, b):
    """True if version a is newer than b; False when either can't be read."""
    a, b = number(a), number(b)
    return bool(a and b and a > b)


def latest(url=RELEASES):
    """The newest published version of this app, or None if there isn't one yet."""
    best = None
    data = net.get_json(net.source(url), {"Accept": "application/vnd.github+json"})
    for item in data if isinstance(data, list) else []:
        version = item.get("tag_name", "").lstrip("v")
        if not number(version) or item.get("prerelease") or item.get("draft"):
            continue
        assets = {a["name"]: a for a in item.get("assets", [])}
        if ASSET in assets and (best is None or newer(version, best.version)):
            digest = assets[ASSET].get("digest") or ""
            best = Release(version, assets[ASSET]["browser_download_url"], assets[ASSET].get("size", 0),
                           digest[7:] if digest.startswith("sha256:") else None,
                           assets.get(ASSET + ".sha256", {}).get("browser_download_url"))
    return best


def running():
    """The AppImage file this process was started from, or None when run from source.

    APPIMAGE alone isn't proof: a program started from some other AppImage inherits it.
    """
    path, mounted = os.environ.get("APPIMAGE"), os.environ.get("APPDIR")
    if not (getattr(sys, "frozen", False) and path and mounted and os.path.isfile(path)):
        return None
    inside = os.path.realpath(sys.executable).startswith(os.path.realpath(mounted) + os.sep)
    return os.path.realpath(path) if inside else None


def previous(path):
    """Where the version before this one is kept: next to the app, so it can be opened by hand too."""
    return (path[:-9] if path.lower().endswith(".appimage") else path) + PREVIOUS


def version_of(path):
    """Ask an AppImage for its version; None if it doesn't start."""
    try:
        out = subprocess.run([path, "--version"], env=env.clean_env(), stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.fullmatch(r"Ikemen Roster (\d+\.\d+\.\d+)", out.strip())
    return found and found[1]


def _copy(source, target):
    """A second name for the same file, or a real copy where the disk can't do that."""
    if os.path.lexists(target):
        os.remove(target)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


def install(release, path, progress=None, cancelled=None):
    """Replace the AppImage at `path`. It stays whole at every moment; the old one is kept."""
    sha256 = release.sha256
    if not sha256 and release.checksum_url:
        found = re.match(r"[0-9a-fA-F]{64}\b", net.get_text(release.checksum_url))
        sha256 = found and found[0]
    if not sha256:
        raise RosterError("This version was published without a checksum, so it wasn't installed. "
                          "Keep using the one you have, and try again later.")
    work = os.path.join(os.path.dirname(path), ".ikemen-roster-update")
    try:
        try:
            shutil.rmtree(work, ignore_errors=True)
            os.mkdir(work)
        except OSError as e:
            raise RosterError(f"The app can't write to {os.path.dirname(path)}. Move the AppImage to a folder "
                              "you own, such as ~/Applications, and open it from there.") from e
        new = net.download(release.url, work, progress, cancelled, sha256, release.size)
        os.chmod(new, 0o755)
        if version_of(new) != release.version:
            raise RosterError("The new version doesn't start on this computer, so you still have the old one. "
                              "Try again with the next version.")
        try:
            _copy(path, os.path.join(work, "old"))
            os.replace(os.path.join(work, "old"), previous(path))
            os.replace(new, path)
        except OSError as e:
            raise RosterError("The new version couldn't be put in place, so you still have the old one. "
                              "Check free disk space, then retry.") from e
    finally:
        shutil.rmtree(work, ignore_errors=True)


def roll_back(path):
    """Swap the app with the version kept before it, so this can be undone the same way."""
    if not version_of(previous(path)):
        raise RosterError("The older version doesn't start any more, so nothing was changed.")
    spare = path + ".swap"
    try:
        _copy(path, spare)
        os.replace(previous(path), path)
        os.replace(spare, previous(path))
    except OSError as e:
        raise RosterError(f"Couldn't swap the two versions. Check that you own {os.path.dirname(path)}.") from e


def restart(path):
    return env.spawn([path])
