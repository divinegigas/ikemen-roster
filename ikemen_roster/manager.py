"""Installing and removing characters, and remembering what was installed."""
import hashlib
import os
import shutil
import threading
import time
import uuid

from . import archive, characters, grid, net, selectdef, sources
from .errors import DownloadError, RosterError, Unreachable


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Manager:
    def __init__(self, engine):
        self.engine = engine
        self.lock = threading.RLock()  # downloads run side by side; edits to the game folder don't

    def installed(self):
        """{id: record} for characters this app installed that are still on disk."""
        state = self.engine.state()["characters"]
        return {k: v for k, v in state.items()
                if any(os.path.isdir(os.path.join(self.engine.chars_dir, c["folder"])) for c in v["chars"])}

    def local(self):
        """Characters in the roster that this app didn't download: [{folder, def_path, name, author}]."""
        ours = {c["folder"].lower() for r in self.engine.state()["characters"].values() for c in r["chars"]}
        listed = {}
        for line in selectdef.entries(self.engine.select_def):
            name = line.split(",", 1)[0].strip().replace("\\", "/")
            folder = name.split("/", 1)[0]
            if name.lower().endswith(".zip") or folder.lower() in ours or folder.lower() in listed:
                continue
            wanted = name if name.lower().endswith(".def") else f"{name}/{name.rsplit('/', 1)[-1]}.def"
            path = characters.find_file(self.engine.chars_dir, wanted)
            found = path and characters.read_character(path)
            if found:
                listed[folder.lower()] = {"folder": folder, "def_path": path, "name": found.name,
                                          "author": found.author}
        return list(listed.values())

    @staticmethod
    def has_update(entry, record):
        """Is the creator's file different from the one that was installed?"""
        if entry.get("sha256") and record.get("sha256"):
            # A creator can replace a file before the catalog hears of it. Having installed the newer
            # file from this same catalog entry isn't being out of date.
            return entry["sha256"].lower() not in (record["sha256"].lower(), (record.get("listed") or "").lower())
        if entry.get("size") and record.get("size") and entry["size"] != record["size"]:
            return True
        return bool(entry.get("modified") and record.get("modified") and entry["modified"] > record["modified"])

    def _work_folder(self):
        folder = os.path.join(self.engine.folder, ".roster-tmp", uuid.uuid4().hex)
        os.makedirs(folder)
        return folder

    def install_entry(self, entry, progress=None, cancelled=None):
        """Download and install a catalog entry; replaces the installed copy if there is one."""
        self._need_engine()
        work = self._work_folder()
        try:
            url, size, sha256 = sources.resolve(entry)
            try:
                path = net.download(url, os.path.join(work, "download"), progress, cancelled, sha256, size)
            except Unreachable as e:
                if url == entry["url"]:
                    raise
                # the file page just answered, so the player is online and a browser may do better
                raise DownloadError("MediaFire's file server didn't answer. Retry, or use your browser.") from e
            return self._install(path, work, entry["id"], entry, cancelled)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def install_archive(self, path, entry=None, cancelled=None):
        """Install an archive the player already has. `entry` links it to a catalog character."""
        self._need_engine()
        if not path.lower().endswith(archive.EXTENSIONS):
            raise RosterError("Choose a .zip, .7z or .rar file.")
        work = self._work_folder()
        try:
            return self._install(path, work, entry["id"] if entry else "file:" + os.path.basename(path),
                                 entry or {}, cancelled)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    def _need_engine(self):
        if not self.engine.installed:
            raise RosterError("Install the engine first, then add characters.")

    def _install(self, path, work, key, entry, cancelled):
        unpacked = archive.extract(path, os.path.join(work, "unpacked"), cancelled)
        found = characters.find_characters(unpacked)
        options = "bonus=1, order=0, ordersurvival=0" if entry.get("bonus") else ""
        size, digest = os.path.getsize(path), file_hash(path)
        with self.lock:
            state = self.engine.state()
            before = {c["def"].lower(): c["folder"] for c in state["characters"].get(key, {}).get("chars", [])}
            chars = []
            for c in found:
                def_name = os.path.basename(c.def_path).lower()
                folder = before.get(def_name) or self._free_folder(c, entry)
                folder, line = characters.install(c, self.engine.chars_dir, folder)
                selectdef.add(self.engine.select_def, line, options)
                chars.append({"folder": folder, "def": def_name, "name": c.name, "author": c.author})
            for folder in set(before.values()) - {c["folder"] for c in chars}:
                self._delete(folder)  # the new version of the archive dropped or renamed it
            record = {"chars": chars, "size": size, "sha256": digest, "modified": entry.get("modified"),
                      "listed": entry.get("sha256"),
                      "installed": int(time.time())}
            state["characters"][key] = record
            self.engine.save_state(state)
            record = {**record, "notice": grid.fit(self.engine)}
        return record

    def _free_folder(self, character, entry):
        """A chars/ folder name nobody is using, so two creators' Ryus can live side by side."""
        stem = characters.safe_name(os.path.splitext(os.path.basename(character.def_path))[0]) or "character"
        taken = {n.lower() for n in os.listdir(self.engine.chars_dir)}
        creator = characters.safe_name(entry.get("creator") or character.author)
        options = [stem] + ([f"{stem} ({creator})"] if creator else [])
        options += [f"{stem}-{i}" for i in range(2, 1000)]
        return next(n for n in options if n.lower() not in taken)

    def _delete(self, folder):
        selectdef.remove(self.engine.select_def, folder)
        shutil.rmtree(os.path.join(self.engine.chars_dir, folder), ignore_errors=True)

    def remove_folder(self, folder):
        """Remove a character this app didn't install."""
        if folder in ("", ".", "..") or "/" in folder:
            raise RosterError("That isn't a character folder.")
        with self.lock:
            self._delete(folder)

    def remove(self, key):
        with self.lock:
            state = self.engine.state()
            record = state["characters"].pop(key, None)
            if record is None:
                raise RosterError("That character is already gone.")
            for c in record["chars"]:
                self._delete(c["folder"])
            self.engine.save_state(state)
