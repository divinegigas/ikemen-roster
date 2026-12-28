"""Watching ~/Downloads for a file the player fetches with their browser."""
import os
import re
import time

GIVE_UP_AFTER = 30 * 60


def folder():
    """The desktop's real Downloads folder; its name depends on the language."""
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    try:
        with open(os.path.join(config, "user-dirs.dirs"), encoding="utf-8") as f:
            m = re.search(r'^XDG_DOWNLOAD_DIR="(.+)"', f.read(), re.M)
        if m:
            return m[1].replace("$HOME", os.path.expanduser("~"))
    except OSError:
        pass
    return os.path.expanduser("~/Downloads")


class Watch:
    """Finds one expected file once it has finished downloading. Call check() every second."""

    def __init__(self, name, size=None, where=None):
        self.where = where or folder()
        stem, ext = os.path.splitext(name)
        # browsers save a second copy as "name (1).zip"
        self.pattern = re.compile(re.escape(stem) + r"( ?\(\d+\)|-\d+)?" + re.escape(ext), re.I)
        self.size = size
        self.started = time.time()
        self.before = self._files()
        self.last = {}

    def _files(self):
        try:
            with os.scandir(self.where) as items:
                return {i.name: (i.stat().st_size, i.stat().st_mtime_ns) for i in items if i.is_file()}
        except OSError:
            return {}

    @property
    def expired(self):
        return time.time() - self.started > GIVE_UP_AFTER

    def check(self):
        """Path of the finished file, or None."""
        now = self._files()
        found = None
        for name, stamp in now.items():
            if self.before.get(name) == stamp or not stamp[0]:
                continue
            archive = name.lower().endswith((".zip", ".7z", ".rar"))
            wanted = self.pattern.fullmatch(name) or (archive and self.size and stamp[0] == self.size)
            # Firefox writes name.part next to an empty name; Chromium renames .crdownload at the end
            busy = any(n.startswith(name) and n.endswith((".part", ".crdownload")) for n in now)
            if wanted and not busy and self.last.get(name) == stamp:
                found = os.path.join(self.where, name)
        self.last = now
        return found
