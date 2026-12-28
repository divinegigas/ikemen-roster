"""The window. Slow work runs on a thread pool; QML only ever sees plain values."""
import os
import sys
import threading

from PySide6.QtCore import Property, QObject, QThreadPool, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from . import catalog, env
from .engine import DEFAULT_DIR, Engine, latest_release
from .errors import Cancelled, RosterError
from .manager import Manager

PARALLEL_DOWNLOADS = 3


class Backend(QObject):
    changed = Signal()
    _update = Signal(str, dict)  # crosses from worker threads to the window's thread

    def __init__(self, folder):
        super().__init__()
        self.engine = Engine(folder)
        self.manager = Manager(self.engine)
        self.entries = {e["id"]: e for e in catalog.load()}
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(PARALLEL_DOWNLOADS)
        self.jobs = {}  # id -> {"text", "progress", "busy", "error"}
        self.cancels = {}
        self._update.connect(self._apply)

    @Slot(str, dict)
    def _apply(self, key, values):
        self.jobs[key] = {**self.jobs.get(key, {}), **values}
        self.changed.emit()

    def _start(self, key, work, done):
        if self.jobs.get(key, {}).get("busy"):
            return
        cancel = self.cancels[key] = threading.Event()
        self._apply(key, {"text": "Waiting...", "progress": 0.0, "busy": True, "error": False})

        def progress(got, total):
            share = got / total if total else 0.0
            if share - progress.last >= 0.01 or share >= 1:
                progress.last = share
                text = "Unpacking..." if share >= 1 else f"{got / 1e6:.1f} of {total / 1e6:.1f} MB"
                self._update.emit(key, {"text": text, "progress": share})
        progress.last = -1

        def run():
            try:
                if cancel.is_set():
                    raise Cancelled()
                self._update.emit(key, {"text": "Connecting..."})
                self._update.emit(key, {"text": done(work(progress, cancel.is_set)), "busy": False})
            except Cancelled:
                self._update.emit(key, {"text": "Cancelled", "progress": 0.0, "busy": False})
            except RosterError as e:
                self._update.emit(key, {"text": str(e), "busy": False, "error": True})
            except Exception as e:  # never leave a job spinning
                self._update.emit(key, {"text": f"Something unexpected went wrong: {e}. Retry.",
                                        "busy": False, "error": True})
        self.pool.start(run)

    @Property(dict, notify=changed)
    def engineInfo(self):
        idle = {"text": "", "progress": 0.0, "busy": False, "error": False}
        return {**idle, **self.jobs.get("engine", {}), "installed": self.engine.installed,
                "version": self.engine.version or "", "folder": self.engine.folder}

    @Property(list, notify=changed)
    def characters(self):
        installed = self.manager.installed() if self.engine.installed else {}
        idle = {"text": "", "progress": 0.0, "busy": False, "error": False}
        return [{**idle, **self.jobs.get(k, {}), "key": k, "name": e["name"], "creator": e["creator"],
                 "game": e["game"], "size": f"{(e.get('size') or 0) / 1e6:.1f} MB", "installed": k in installed}
                for k, e in self.entries.items()]

    @Slot()
    def installEngine(self):
        def work(progress, cancelled):
            release = latest_release()
            self.engine.install(release, progress, cancelled)
            self.engine.add_shortcut()
            return release
        self._start("engine", work, lambda r: f"Version {r.version} is ready. It's in your app menu too.")

    @Slot(str)
    def install(self, key):
        self._start(key, lambda p, c: self.manager.install_entry(self.entries[key], p, c),
                    lambda record: record["notice"] or "Installed")

    @Slot(str)
    def cancel(self, key):
        if key in self.cancels:
            self.cancels[key].set()

    @Slot(str)
    def remove(self, key):
        try:
            self.manager.remove(key)
            self._apply(key, {"text": "Removed", "error": False})
        except RosterError as e:
            self._apply(key, {"text": str(e), "error": True})

    @Slot(str)
    def openPage(self, key):
        env.open_in_browser(self.entries[key]["page"])

    @Slot()
    def play(self):
        try:
            self.engine.play()
            self._apply("engine", {"text": "Starting the game...", "error": False})
        except RosterError as e:
            self._apply("engine", {"text": str(e), "error": True})


def main():
    folder = os.environ.get("IKEMEN_ROSTER_FOLDER", DEFAULT_DIR)
    app = QGuiApplication(sys.argv)
    app.setApplicationName("Ikemen Roster")
    app.setDesktopFileName("ikemen-roster")
    backend = Backend(folder)
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({"backend": backend})
    engine.load(QUrl.fromLocalFile(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Main.qml")))
    if not engine.rootObjects():
        return 1
    code = app.exec()
    for cancel in backend.cancels.values():
        cancel.set()
    backend.pool.waitForDone()
    return code


if __name__ == "__main__":
    sys.exit(main())
