"""Installing, updating and starting Ikemen GO."""
import json
import os
import re
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass

from . import archive, env, grid, net
from .errors import RosterError

RELEASES = "https://api.github.com/repos/ikemen-engine/Ikemen-GO/releases?per_page=30"
MINIMUM = (1, 0, 0)
BINARY = "Ikemen_GO_Linux"
STATE = ".ikemen-roster.json"
DEFAULT_DIR = os.path.expanduser("~/Games/Ikemen-GO")


@dataclass
class Release:
    version: str
    url: str
    size: int
    sha256: str | None


def parse_version(text):
    m = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return (int(m[1]), int(m[2]), int(m[3] or 0)) if m else None


def latest_release(url=RELEASES):
    """Newest stable Linux build; release candidates and nightlies are skipped."""
    best = None
    data = net.get_json(net.source(url), {"Accept": "application/vnd.github+json"})
    for item in data if isinstance(data, list) else [data]:
        version = parse_version(item.get("tag_name"))
        if not version or version < MINIMUM or item.get("prerelease") or item.get("draft"):
            continue
        for asset in item.get("assets", []):
            if re.fullmatch(r"Ikemen_GO-v?[\d.]+-linux\.zip", asset["name"], re.I):
                if best is None or version > best[0]:
                    digest = asset.get("digest") or ""
                    best = (version, Release(
                        ".".join(map(str, version)), asset["browser_download_url"], asset.get("size", 0),
                        digest[7:] if digest.startswith("sha256:") else None))
    if best is None:
        raise RosterError("GitHub has no stable Linux version of Ikemen GO 1.0.0 or newer right now. "
                          "Try again later.")
    return best[1]


def _keep(relative):
    """Files that belong to the player: an update never overwrites these."""
    parts = relative.lower().split("/")
    return parts[0] in ("chars", "stages", "save") or relative.lower() == "data/select.def"


class Engine:
    def __init__(self, folder=DEFAULT_DIR):
        self.folder = os.path.abspath(os.path.expanduser(folder))
        self.binary = os.path.join(self.folder, BINARY)
        self.select_def = os.path.join(self.folder, "data", "select.def")
        self.chars_dir = os.path.join(self.folder, "chars")
        self.lock = threading.RLock()  # held while changing the state file, select.def or select screen

    # -- what's installed ------------------------------------------------------------
    @property
    def installed(self):
        return os.path.isfile(self.binary) and os.path.isfile(self.select_def)

    def state(self):
        try:
            with open(os.path.join(self.folder, STATE), encoding="utf-8") as f:
                state = json.load(f)
        except (OSError, ValueError):
            state = {}
        state.setdefault("engine", None)
        state.setdefault("characters", {})
        return state

    def save_state(self, state):
        path = os.path.join(self.folder, STATE)
        with open(path + ".new", "w", encoding="utf-8") as f:
            json.dump(state, f, indent=1, ensure_ascii=False)
        os.replace(path + ".new", path)

    @property
    def version(self):
        return self.state()["engine"] if self.installed else None

    # -- install and update ----------------------------------------------------------
    def install(self, release, progress=None, cancelled=None):
        """Install, or update in place keeping chars, stages, save and select.def."""
        temp = os.path.join(self.folder, ".roster-tmp", f"engine-{time.time_ns()}")
        try:
            try:
                os.makedirs(temp)
            except OSError as e:
                raise RosterError(f"Couldn't create {self.folder}. Choose a folder you own.") from e
            path = net.download(release.url, temp, progress, cancelled, release.sha256, release.size)
            self.install_zip(path, release.version, cancelled)
        finally:
            shutil.rmtree(temp, ignore_errors=True)  # only ours: characters may be downloading next to it
            try:
                os.rmdir(os.path.dirname(temp))
            except OSError:
                pass

    def install_zip(self, path, version, cancelled=None):
        work = path + ".unpacked"
        archive.extract(path, work, cancelled)
        for required in (BINARY, "data/select.def"):
            if not os.path.isfile(os.path.join(work, required)):
                raise RosterError("The Ikemen GO download is missing files. Retry; if it happens again, "
                                  "wait for the next release.")
        updating = self.installed
        backup = os.path.join(self.folder, ".roster-backup")
        shutil.rmtree(backup, ignore_errors=True)
        added, replaced = [], []
        try:
            for base, _, files in os.walk(work):
                for name in files:
                    source = os.path.join(base, name)
                    relative = os.path.relpath(source, work)
                    target = os.path.join(self.folder, relative)
                    if os.path.lexists(target):
                        if _keep(relative):
                            continue
                        saved = os.path.join(backup, relative)
                        os.makedirs(os.path.dirname(saved), exist_ok=True)
                        os.rename(target, saved)
                        replaced.append((saved, target))
                    else:
                        if updating and relative.lower().startswith(("chars/", "stages/")):
                            continue  # don't bring back stock content the player deleted
                        os.makedirs(os.path.dirname(target), exist_ok=True)
                        added.append(target)
                    os.replace(source, target)
        except OSError as e:
            for target in added:
                if os.path.lexists(target):
                    os.remove(target)
            for saved, target in replaced:
                os.replace(saved, target)
            raise RosterError("The engine couldn't be written, so your old copy was put back. "
                              "Check free disk space, close the game if it's running, then retry.") from e
        for name in (BINARY, "Ikemen_GO.command"):  # the zip ships the .command without +x
            if os.path.exists(os.path.join(self.folder, name)):
                os.chmod(os.path.join(self.folder, name), 0o755)
        with self.lock:
            state = self.state()
            state["engine"] = version
            self.save_state(state)
            grid.fit(self)  # an update restores the stock select screen, so re-apply our size

    # -- playing ---------------------------------------------------------------------
    def missing_libraries(self):
        env_ = env.clean_env()
        env_["LC_ALL"] = "C"
        try:
            out = subprocess.run(["ldd", self.binary], capture_output=True, text=True, env=env_).stdout
        except OSError:
            return []
        return re.findall(r"(\S+) => not found", out)

    def play(self):
        if not self.installed:
            raise RosterError("Ikemen GO isn't installed yet. Press Install engine first.")
        missing = self.missing_libraries()
        if missing:
            packages = " ".join(f"'{name}()(64bit)'" for name in missing)
            raise RosterError("Ikemen GO needs some system files that aren't installed. Open a terminal "
                              f"and run:  sudo dnf install {packages}")
        return env.spawn([self.binary], cwd=self.folder, log=os.path.join(self.folder, "last-run.log"))

    def blocked_by(self):
        """The chars/ folder of a character that stopped the last start, or None.

        One damaged character on the select screen keeps the whole game from opening.
        """
        try:
            with open(os.path.join(self.folder, "last-run.log"), encoding="utf-8", errors="replace") as f:
                found = re.search(r"^Panic: failed to preload chars/(.+?)/", f.read(), re.M)
        except OSError:
            return None
        return found and found[1]

    def add_shortcut(self):
        """Put Ikemen GO in the desktop's app menu."""
        data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        apps = os.path.join(data, "applications")
        os.makedirs(apps, exist_ok=True)
        path = os.path.join(apps, "ikemen-go.desktop")
        quoted = re.sub(r'(["`$\\])', r"\\\1", self.binary).replace("%", "%%").replace("\\", "\\\\")
        plain = self.folder.replace("\\", "\\\\")
        with open(path, "w", encoding="utf-8") as f:
            f.write("[Desktop Entry]\nType=Application\nName=Ikemen GO\n"
                    "Comment=Open source fighting game\n"
                    f'Exec="{quoted}"\nPath={plain}\nIcon={plain}/ikemen-go.png\n'
                    "Terminal=false\nCategories=Game;ArcadeGame;\n")
        os.chmod(path, 0o755)
        return path
