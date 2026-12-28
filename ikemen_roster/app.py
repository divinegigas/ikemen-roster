"""The window's backend. Slow work runs on thread pools; QML only ever sees plain values."""
import os
import sys
import threading
from collections import Counter

from PySide6.QtCore import (Property, QAbstractListModel, QByteArray, QModelIndex, QObject, QStandardPaths, Qt,
                            QThreadPool, QTimer, QUrl, Signal, Slot)
from PySide6.QtGui import QFontDatabase, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from . import __version__, catalog, downloads, env, portrait, settings, sources, updates
from .engine import Engine, Release, latest_release
from .errors import Cancelled, DownloadError, RosterError, Unreachable
from .gamepad import Gamepads
from .manager import Manager

HERE = os.path.dirname(os.path.abspath(__file__))
PARALLEL_DOWNLOADS = 3
IDLE = {"text": "", "progress": 0.0, "busy": False, "error": False, "watching": False}
FACETS = ("game", "creator", "style")
MANY = 10  # creators listed before "More creators"


def megabytes(size):
    if size < 1e5:
        return f"{max(1, round(size / 1e3))} KB"
    return f"{size / 1e9:.2f} GB" if size >= 1e9 else f"{size / 1e6:.1f} MB"


class Roster(QAbstractListModel):
    """The cards on screen: catalog entries plus characters the player added, filtered."""

    ROLES = ("key", "name", "creator", "game", "style", "engine", "origin", "sizeText", "installed", "update",
             "ticked", "busy", "progress", "text", "error", "watching", "portrait", "local", "bonus", "adult")
    countChanged = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.rows = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    count = Property(int, rowCount, notify=countChanged)

    def roleNames(self):
        return {Qt.UserRole + i: QByteArray(name.encode()) for i, name in enumerate(self.ROLES)}

    def data(self, index, role):
        i = role - Qt.UserRole
        return self.rows[index.row()][self.ROLES[i]] if index.isValid() and 0 <= i < len(self.ROLES) else None

    @Slot(int, result="QVariantMap")
    def get(self, row):
        return self.rows[row] if 0 <= row < len(self.rows) else {}

    @Slot(str, result=int)
    def indexOf(self, key):
        return next((i for i, r in enumerate(self.rows) if r["key"] == key), -1)

    def show(self, rows):
        if [r["key"] for r in rows] == [r["key"] for r in self.rows]:
            for i, (old, new) in enumerate(zip(self.rows, rows)):
                if old != new:
                    self.rows[i] = new
                    self.dataChanged.emit(self.index(i), self.index(i))
            return
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()
        self.countChanged.emit()


class Backend(QObject):
    changed = Signal()
    toast = Signal(str)
    trouble = Signal(str, str)  # message, key of the character it's about
    _update = Signal(str, dict)  # these three cross from worker threads to the window's thread
    _done = Signal(str, bool)
    _portrait = Signal(str, str)
    _checked = Signal(str, object)

    def __init__(self, options=None):
        super().__init__()
        self.settings = options or settings.load()
        self.catalog = catalog.load()
        self.entries = {e["id"]: e for e in self.catalog["characters"]}
        self.roster = Roster(self)
        self.filters = {"search": "", "show": "all", **dict.fromkeys(FACETS, "")}
        self.all_creators = False
        self._sidebar = None
        self.ticked, self.jobs, self.cancels, self.watches, self.portraits = set(), {}, {}, {}, {}
        self.game = None
        self.app_file = updates.running()
        self.news = {}  # check name -> what it found, or the error that stopped it
        self.checking = set()
        self.older = None  # version kept from before the last app update
        self.restart_ready = False
        self.waiting = []  # characters picked before the engine was installed
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(PARALLEL_DOWNLOADS)
        self.portrait_pool = QThreadPool(self)
        self.portrait_pool.setMaxThreadCount(1)
        self.check_pool = QThreadPool(self)
        self._update.connect(self._apply)
        self._done.connect(self._finished)
        self._portrait.connect(self._got_portrait)
        self._checked.connect(self._got_check)
        self.changed.connect(self._forget_sidebar)  # connected first, so it runs before the window reads it
        self.watch_timer = QTimer(self)
        self.watch_timer.timeout.connect(self._check_downloads)
        self.game_timer = QTimer(self)
        self.game_timer.timeout.connect(self._check_game)
        self.portrait_timer = QTimer(self)
        self.portrait_timer.setSingleShot(True)
        self.portrait_timer.setInterval(100)
        self.portrait_timer.timeout.connect(self._refresh)
        self._use_folder(self.settings["folder"])

    def _use_folder(self, folder):
        self.engine = Engine(folder)
        self.manager = Manager(self.engine)
        self._reload()

    # -- what's on disk --------------------------------------------------------------
    def _reload(self):
        """Read the game folder again, after anything changed it."""
        ready = self.engine.installed
        self.records = self.manager.installed() if ready else {}
        self.locals = {"folder:" + c["folder"]: c for c in self.manager.local()} if ready else {}
        self.engine_version = self.engine.version or ""
        self.ticked = {k for k in self.ticked if k in self.entries and (k not in self.records or self._outdated(k))}
        for key, record in self.records.items():
            first = record["chars"][0]
            self._load_portrait(key, os.path.join(self.engine.chars_dir, first["folder"], first["def"]))
        for key, found in self.locals.items():
            self._load_portrait(key, found["def_path"])
        self._refresh()

    def _load_portrait(self, key, def_path):
        folder, name = os.path.split(def_path)

        def run():
            real = portrait.characters.find_file(folder, name)
            self._portrait.emit(key, portrait.cached(real) if real else "")
        self.portrait_pool.start(run)

    @Slot(str, str)
    def _got_portrait(self, key, path):
        url = QUrl.fromLocalFile(path).toString() if path else ""
        if self.portraits.get(key, "") != url:
            self.portraits[key] = url
            self.portrait_timer.start()  # hundreds can arrive together; redraw once for the lot

    def _outdated(self, key):
        return key in self.records and key in self.entries and \
            self.manager.has_update(self.entries[key], self.records[key])

    # -- building the list -----------------------------------------------------------
    def _all_rows(self):
        def row(key, **values):
            job = {**IDLE, **self.jobs.get(key, {})}
            return {"key": key, "style": "Not stated", "engine": "", "origin": "", "sizeText": "", "local": False,
                    "bonus": False, "adult": False, "installed": key in self.records, "update": self._outdated(key),
                    "ticked": key in self.ticked, "portrait": self.portraits.get(key, "") , **job, **values}
        rows = [row(k, name=e["name"], creator=e["creator"], game=e["game"], style=e.get("style") or "Not stated",
                    engine=e.get("engine", ""), origin=e.get("origin", ""), adult=bool(e.get("adult")),
                    bonus=bool(e.get("bonus")),
                    sizeText=(f"{e['count']} characters, " if e.get("count", 1) > 1 else "") + megabytes(e.get("size") or 0),
                    portrait=self.portraits.get(k, "") if k in self.records else "")
                for k, e in self.entries.items()]
        rows += [row(k, name=r["chars"][0]["name"], creator=r["chars"][0]["author"] or "Unknown",
                     game="Added by you" if k.startswith("file:") else "No longer listed",
                     local=True, sizeText=megabytes(r.get("size") or 0))
                 for k, r in self.records.items() if k not in self.entries]
        rows += [row(k, name=c["name"], creator=c["author"] or "Unknown", game="Already in your game", local=True,
                     installed=True) for k, c in self.locals.items()]
        if not self.settings["show_adult"]:
            rows = [r for r in rows if not r["adult"]]
        return sorted(rows, key=lambda r: (r["name"].lower(), r["creator"].lower()))

    def _matches(self, row, skip=None):
        f = self.filters
        words = f["search"].lower().split()
        haystack = " ".join((row["name"], row["creator"], row["game"], row["origin"],
                             "" if row["style"] == "Not stated" else row["style"])).lower()
        shown = {"all": True, "installed": row["installed"], "missing": not row["installed"],
                 "updates": row["update"]}[f["show"]]
        return shown and all(w in haystack for w in words) and \
            all(k == skip or not f[k] or row[k] == f[k] for k in FACETS)

    def _refresh(self):
        self.rows = self._all_rows()
        self.roster.show([r for r in self.rows if self._matches(r)])
        self.changed.emit()

    @Property(QObject, constant=True)
    def model(self):
        return self.roster

    @Property("QVariantList", notify=changed)
    def sidebar(self):
        """Flat rows for the filter list: headings and choices with counts."""
        if self._sidebar is None:  # every row of the list reads this, so work it out once per change
            self._sidebar = self._build_sidebar()
        return self._sidebar

    def _forget_sidebar(self):
        self._sidebar = None

    def _build_sidebar(self):
        rows = []

        def choice(kind, value, label, count):
            rows.append({"heading": False, "kind": kind, "value": value, "label": label, "count": count,
                         "active": self.filters[kind] == value})
        choice("show", "all", "All characters", len(self.rows))
        choice("show", "installed", "Installed", sum(r["installed"] for r in self.rows))
        choice("show", "missing", "Not installed", sum(not r["installed"] for r in self.rows))
        choice("show", "updates", "Updates", sum(r["update"] for r in self.rows))
        for kind in FACETS:
            rows.append({"heading": True, "label": kind.capitalize(), "kind": "", "value": "", "count": 0,
                         "active": False})
            counts = Counter(r[kind] for r in self.rows if self._matches(r, skip=kind))
            if self.filters[kind]:
                counts.setdefault(self.filters[kind], 0)
            ranked = sorted(counts.items(), key=lambda c: (-c[1], c[0].lower()))
            foldable = kind == "creator" and len(ranked) > MANY + 2
            for place, (value, count) in enumerate(ranked):
                if not foldable or self.all_creators or place < MANY or value == self.filters[kind]:
                    choice(kind, value, value, count)
            if foldable:
                rows.append({"heading": False, "kind": "more", "value": "", "active": False, "count": len(ranked),
                             "label": "Fewer creators" if self.all_creators else "More creators"})
        rows.append({"heading": True, "label": "Adult content", "kind": "", "value": "", "count": 0, "active": False})
        rows.append({"heading": False, "kind": "adult", "value": "", "label": "Show it too", "active": self.showAdult,
                     "count": "On" if self.showAdult else "Off"})
        return rows

    @Slot(str, str)
    def setFilter(self, kind, value):
        """Choosing an active game, creator or style again clears it."""
        if kind == "adult":
            self.showAdult = not self.showAdult
            return
        if kind == "more":
            self.all_creators = not self.all_creators
            self.changed.emit()
            return
        self.filters[kind] = "" if kind in FACETS and self.filters[kind] == value else value
        self._refresh()

    @Slot()
    def clearFilters(self):
        self.filters.update({"search": "", "show": "all", **dict.fromkeys(FACETS, "")})
        self._refresh()

    @Property(str, notify=changed)
    def search(self):
        return self.filters["search"]

    @Property(bool, notify=changed)
    def filtered(self):
        return any(self.filters[k] for k in ("search", *FACETS)) or self.filters["show"] != "all"

    # -- ticking ---------------------------------------------------------------------
    def _tickable(self, row):
        return not row["local"] and not row["busy"] and (not row["installed"] or row["update"])

    @Slot(str)
    def toggle(self, key):
        row = next((r for r in self.rows if r["key"] == key), None)
        if row and self._tickable(row):
            self.ticked ^= {key}
            self._refresh()

    @Slot()
    def tickShown(self):
        """Select all: everything on screen, or untick it if it's all ticked already."""
        keys = {r["key"] for r in self.roster.rows if self._tickable(r)}
        self.ticked = self.ticked - keys if keys and keys <= self.ticked else self.ticked | keys
        self._refresh()

    @Slot()
    def untickAll(self):
        self.ticked.clear()
        self._refresh()

    @Property("QVariantList", notify=changed)
    def bundles(self):
        result = []
        for i, b in enumerate(self.catalog["bundles"]):
            ids = [k for k in b["ids"] if k in self.entries]
            left = [k for k in ids if k not in self.records]
            result.append({"index": i, "name": b["name"], "count": len(ids), "done": not left,
                           "active": bool(left) and set(left) <= self.ticked})
        return result

    @Slot(int)
    def tickBundle(self, index):
        keys = {r["key"] for r in self.rows if r["key"] in self.catalog["bundles"][index]["ids"] and self._tickable(r)}
        self.ticked = self.ticked - keys if keys and keys <= self.ticked else self.ticked | keys
        self._refresh()

    @Property("QVariantMap", notify=changed)
    def summary(self):
        size = sum(self.entries[k].get("size") or 0 for k in self.ticked)
        shown = [r for r in self.roster.rows if self._tickable(r)]
        return {"ticked": len(self.ticked), "size": megabytes(size), "updates": sum(r["update"] for r in self.rows),
                "installed": sum(r["installed"] for r in self.rows), "total": len(self.rows),
                "allTicked": bool(shown) and all(r["ticked"] for r in shown), "canTick": bool(shown),
                "active": sum(j["busy"] or j["watching"] for k, j in self.jobs.items()),
                "failed": sum(j["error"] for k, j in self.jobs.items())}

    # -- jobs ------------------------------------------------------------------------
    @Slot(str, dict)
    def _apply(self, key, values):
        self.jobs[key] = {**IDLE, **self.jobs.get(key, {}), **values}
        self._refresh()

    def _start(self, key, work):
        """Run work(progress, cancelled) -> closing message on a download thread."""
        if self.jobs.get(key, IDLE)["busy"]:
            return
        self.watches.pop(key, None)
        cancel = self.cancels[key] = threading.Event()
        self.jobs.pop(key, None)  # newest job goes last in the downloads list
        self._apply(key, {"text": "Waiting for its turn", "busy": True})
        last = [-1.0]

        def progress(got, total):
            share = got / total if total else 0.0
            if share - last[0] >= 0.01 or share >= 1 > last[0]:
                last[0] = share
                text = "Unpacking" if share >= 1 else f"{got / 1e6:.1f} of {total / 1e6:.1f} MB"
                self._update.emit(key, {"text": text, "progress": share})

        def run():
            result = {"busy": False, "progress": 0.0}
            try:
                if cancel.is_set():
                    raise Cancelled()
                self._update.emit(key, {"text": "Connecting"})
                result.update(text=work(progress, cancel.is_set), progress=1.0)
            except Cancelled:
                result.update(text="Cancelled")
            except RosterError as e:
                result.update(text=str(e), error=True, browser=isinstance(e, DownloadError))
            except Exception as e:  # never leave a job spinning
                result.update(text=f"Something unexpected went wrong ({e}). Retry.", error=True)
            self._update.emit(key, result)
            self._done.emit(key, result["progress"] == 1.0)
        self.pool.start(run)

    @Slot(str, bool)
    def _finished(self, key, ok):
        self._reload()
        if key == "engine":
            keys, self.waiting = self.waiting, []
            for k in keys:
                if ok:
                    self._install(k)
                else:
                    self._apply(k, {"text": "The engine didn't install. Fix that first, then retry.", "error": True})
        elif key == "app":
            self.restart_ready = self.restart_ready or ok
            if ok:
                self._ask_older()
            self._refresh()
        elif self.jobs[key].get("browser") and key in self.entries and not self.watches:
            self.useBrowser(key)

    @Property("QVariantList", notify=changed)
    def downloads(self):
        rows = []
        for key, job in reversed(self.jobs.items()):
            entry = self.entries.get(key)
            name = {"engine": "Ikemen GO", "app": "Ikemen Roster"}.get(key) or \
                (entry["name"] if entry else os.path.basename(key[5:]))
            rows.append({**IDLE, **job, "key": key, "name": name, "web": entry is not None,
                         "finished": not (job["busy"] or job["error"] or job["watching"])})
        return rows

    @Slot()
    def clearFinished(self):
        self.jobs = {k: j for k, j in self.jobs.items() if j["busy"] or j["error"] or j["watching"]}
        self._refresh()

    @Slot(str)
    def cancel(self, key):
        if key in self.watches:
            del self.watches[key]
            self._apply(key, {"text": "Cancelled", "watching": False})
        elif key in self.cancels:
            self.cancels[key].set()
            self._apply(key, {"text": "Cancelling"})

    @Slot(str)
    def retry(self, key):
        if key == "engine":
            self.installEngine()
        elif key == "app":
            self.updateApp()
        elif key.startswith("file:"):
            self.jobs.pop(key, None)
            self._refresh()
        else:
            self.install([key])

    # -- engine ----------------------------------------------------------------------
    @Property("QVariantMap", notify=changed)
    def engineInfo(self):
        return {**IDLE, **self.jobs.get("engine", {}), "installed": bool(self.engine_version) or self.engine.installed,
                "version": self.engine_version, "folder": self.engine.folder}

    @Slot()
    def installEngine(self):
        if self.game and self.game.poll() is None:
            self.toast.emit("Close Ikemen GO first, then update it.")
            return

        def work(progress, cancelled):
            release = latest_release()
            self.engine.install(release, progress, cancelled)
            self.engine.add_shortcut()
            return f"Version {release.version} is ready. It's in your app menu too."
        self._start("engine", work)

    @Slot()
    def play(self):
        try:
            self.game = self.engine.play()
            self.toast.emit("Starting Ikemen GO")
            self.game_timer.start(1000)
        except RosterError as e:
            self.toast.emit(str(e))

    def _check_game(self):
        """Name the character if one keeps the game from opening."""
        folder = self.engine.blocked_by()
        if folder or self.game.poll() is not None:
            self.game_timer.stop()
        if not folder:
            return
        key = next((k for k, r in self.records.items() if folder in (c["folder"] for c in r["chars"])), "folder:" + folder)
        name = self.records[key]["chars"][0]["name"] if key in self.records else \
            self.locals.get(key, {}).get("name", folder)
        self.clearFilters()
        self.trouble.emit(f"{name} is damaged and stops Ikemen GO from opening. Close the game's error window, "
                          "remove this character, then press Play again.", key)

    # -- updates: looked for on launch, installed only when the player says so ----------
    @Slot()
    def checkUpdates(self):
        if self.checking:
            return
        self._ask_older()
        for name, look in (("app", updates.latest), ("engine", latest_release), ("roster", catalog.fetch)):
            self.checking.add(name)

            def run(name=name, look=look):
                try:
                    found = look()
                except RosterError as e:
                    found = e
                except Exception as e:  # a surprising reply mustn't leave the check spinning
                    found = RosterError(f"Something unexpected went wrong ({e}).")
                self._checked.emit(name, found)
            self.check_pool.start(run)
        self._refresh()

    def _ask_older(self):
        kept = self.app_file and updates.previous(self.app_file)
        if kept and os.path.isfile(kept):
            self.check_pool.start(lambda: self._checked.emit("older", updates.version_of(kept)))

    @Slot(str, object)
    def _got_check(self, name, found):
        self.checking.discard(name)
        if name == "older":
            self.older = found
        else:
            self.news[name] = found
        if name == "roster" and isinstance(found, dict):
            self._use_catalog(found)
        self._refresh()

    def _use_catalog(self, found):
        fresh = [e for e in found["characters"] if e["id"] not in self.entries]
        self.catalog = found
        self.entries = {e["id"]: e for e in found["characters"]}
        self._reload()
        shown = sum(1 for e in fresh if self.settings["show_adult"] or not e.get("adult"))
        if shown:
            self.toast.emit("1 new character is in the roster." if shown == 1 else
                            f"{shown} new characters are in the roster.")

    @Property("QVariantMap", notify=changed)
    def updateInfo(self):
        app, engine = self.news.get("app"), self.news.get("engine")
        app = app if isinstance(app, updates.Release) and updates.newer(app.version, __version__) else None
        engine = engine if isinstance(engine, Release) and updates.newer(engine.version, self.engine_version) else None
        characters = sum(r["update"] for r in self.rows)
        failed = [n for n in ("app", "engine", "roster") if isinstance(self.news.get(n), RosterError)]
        count = (1 if app and not self.restart_ready else 0) + bool(engine) + characters
        if self.checking:
            status = "Checking for updates."
        elif failed:
            what = {"app": "this app", "engine": "Ikemen GO", "roster": "the character list"}
            names = [what[n] for n in failed]
            offline = any(isinstance(self.news[n], Unreachable) for n in failed)
            status = "Couldn't check " + ", ".join(names[:-1]) + (" or " if names[:-1] else "") + names[-1] + \
                     " for updates. Everything you have still works. " + \
                     ("Check your internet connection, then try again." if offline else "Try again later.")
        else:
            status = "" if count or self.restart_ready else "Everything is up to date."
        return {"count": count, "checking": bool(self.checking), "status": status, "version": __version__,
                "app": app.version if app else "", "appJob": {**IDLE, **self.jobs.get("app", {})},
                "canInstallApp": bool(self.app_file), "restart": self.restart_ready,
                "older": self.older if self.older and self.older != __version__ and not self.restart_ready else "",
                "engine": engine.version if engine else "", "characters": characters,
                "busy": any(j["busy"] for j in self.jobs.values())}

    @Slot()
    def updateApp(self):
        release = self.news.get("app")
        if not isinstance(release, updates.Release):
            return
        if not self.app_file:  # run from source: there's no AppImage to replace
            env.open_in_browser(f"https://github.com/{updates.REPO}/releases/latest")
            return

        def work(progress, cancelled):
            updates.install(release, self.app_file, progress, cancelled)
            return f"Version {release.version} is ready. Restart the app to use it."
        self._start("app", work)

    @Slot()
    def rollBack(self):
        try:
            updates.roll_back(self.app_file)
        except RosterError as e:
            self.toast.emit(str(e))
            return
        self.restart_ready = True
        self.toast.emit(f"Version {self.older} is back. Restart the app to use it.")
        self._refresh()

    @Slot()
    def restart(self):
        if any(j["busy"] for j in self.jobs.values()):
            self.toast.emit("Wait for the downloads to finish, then restart.")
            return
        updates.restart(self.app_file)
        QGuiApplication.quit()

    # -- characters ------------------------------------------------------------------
    @Slot()
    def installTicked(self):
        self.install([r["key"] for r in self.rows if r["key"] in self.ticked])

    @Slot()
    def updateAll(self):
        self.install([r["key"] for r in self.rows if r["update"]])

    @Slot(list)
    def install(self, keys):
        self.ticked -= set(keys)  # they're in the queue now; a failed one offers Retry
        if self.engine.installed:
            for key in keys:
                self._install(key)
            return
        self.waiting += [k for k in keys if k not in self.waiting]
        for key in keys:
            self._apply(key, {"text": "Waiting for the engine", "error": False})
        self.installEngine()

    def _install(self, key):
        entry = self.entries[key]

        def work(progress, cancelled):
            record = self.manager.install_entry(entry, progress, cancelled)
            return record["notice"] or "Installed"
        self._start(key, work)

    @Slot(list)
    def addArchives(self, urls):
        """Zip, 7z or rar files the player picked or dropped on the window."""
        for url in urls:
            path = QUrl(url).toLocalFile()
            if os.path.isfile(path):
                name, size = os.path.basename(path), os.path.getsize(path)
                known = next((k for k, e in self.entries.items()
                              if e.get("size") == size and sources.file_name(e).lower() == name.lower()), None)
                self._install_file(known or "file:" + name, path)

    def _install_file(self, key, path):
        def work(progress, cancelled):
            record = self.manager.install_archive(path, self.entries.get(key), cancelled)
            return record["notice"] or "Installed " + ", ".join(c["name"] for c in record["chars"])
        self._start(key, work)

    @Slot(str)
    def remove(self, key):
        try:
            if key.startswith("folder:"):
                self.manager.remove_folder(key[7:])
            else:
                self.manager.remove(key)
            self.jobs.pop(key, None)
        except RosterError as e:
            self.toast.emit(str(e))
        self._reload()

    @Slot(str)
    def openPage(self, key):
        env.open_in_browser(self.entries[key]["page"])

    @Slot(str)
    def useBrowser(self, key):
        """Let the player download it by hand; install it when it lands in ~/Downloads."""
        entry = self.entries[key]
        self.watches[key] = downloads.Watch(sources.file_name(entry), entry.get("size"))
        gone = "removed" in self.jobs.get(key, IDLE)["text"]
        env.open_in_browser(entry["url"] if sources.mediafire_key(entry["url"]) and not gone else entry["page"])
        self._apply(key, {"text": "The download failed, so its page is open in your browser. Download the file "
                                  "there and it will be installed for you.", "error": False, "watching": True})
        self.watch_timer.start(1000)

    @Slot()
    def _check_downloads(self):
        for key, watch in list(self.watches.items()):
            path = watch.check()
            if path:
                del self.watches[key]
                self._apply(key, {"watching": False})
                self._install_file(key, path)
            elif watch.expired:
                del self.watches[key]
                self._apply(key, {"watching": False, "error": True,
                                  "text": "No file arrived in your Downloads folder. Retry, or add the file yourself."})
        if not self.watches:
            self.watch_timer.stop()

    # -- preferences -----------------------------------------------------------------
    def _set(self, name, value):
        self.settings[name] = value
        try:
            settings.save(self.settings)
        except OSError:
            self.toast.emit("Your preferences couldn't be saved. Check that you own ~/.config.")
        self._refresh()

    listView = Property(bool, lambda self: self.settings["list_view"],
                        lambda self, v: self._set("list_view", v), notify=changed)
    showAdult = Property(bool, lambda self: self.settings["show_adult"],
                         lambda self, v: self._set("show_adult", v), notify=changed)

    @Slot(QUrl)
    def setFolder(self, url):
        if any(j["busy"] for j in self.jobs.values()):
            self.toast.emit("Wait for the downloads to finish before changing folders.")
            return
        folder = url.toLocalFile()
        # never unpack the engine loose into a folder full of other things
        if os.path.isdir(folder) and os.listdir(folder) and not os.path.exists(os.path.join(folder, "Ikemen_GO_Linux")):
            folder = os.path.join(folder, "Ikemen-GO")
        self._set("folder", folder)
        self._use_folder(folder)

    def shut_down(self):
        for cancel in self.cancels.values():
            cancel.set()
        self.pool.waitForDone()
        self.check_pool.waitForDone(3000)  # a check may be stuck on a dead network; don't hold the player up
        self.portrait_pool.clear()
        self.portrait_pool.waitForDone()


def load_window(backend):
    for name in sorted(os.listdir(os.path.join(HERE, "fonts"))):
        if name.endswith(".ttf"):
            QFontDatabase.addApplicationFont(os.path.join(HERE, "fonts", name))
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"backend": backend, "downloadsFolder": QUrl.fromLocalFile(
        QStandardPaths.writableLocation(QStandardPaths.DownloadLocation))})
    engine.load(QUrl.fromLocalFile(os.path.join(HERE, "Main.qml")))
    return engine


def main():
    from PySide6.QtQuick import QQuickWindow  # noqa: F401  (gives the window its real Python type)
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Ikemen Roster")
    app.setDesktopFileName("ikemen-roster")
    backend = Backend()
    engine = load_window(backend)
    if not engine.rootObjects():
        return 1
    QTimer.singleShot(0, backend.checkUpdates)
    pads = Gamepads(engine.rootObjects()[0])  # noqa: F841
    code = app.exec()
    backend.shut_down()
    del engine
    return code


if __name__ == "__main__":
    sys.exit(main())
