"""Unpacking zip, 7z and rar files that came from strangers."""
import os
import re
import shutil
import stat
import subprocess
import sys

from .errors import Cancelled, RosterError

MAX_FILES = 20_000
MAX_BYTES = 4 * 1024 ** 3
EXTENSIONS = (".zip", ".7z", ".rar")


def seven_zip():
    here = os.path.dirname(os.path.abspath(__file__))
    for path in (os.path.join(getattr(sys, "_MEIPASS", ""), "7zzs"),
                 os.path.join(here, "..", "vendor", "7zzs"),
                 shutil.which("7zz"), shutil.which("7z")):
        if path and os.path.isfile(path):
            return path
    raise RosterError("The unpacking tool (7-Zip) is missing. Reinstall this app.")


def _run(command, path, *options):
    # A dummy password turns "waits for a password" into an error we can explain.
    env = {**os.environ, "LC_ALL": "C.UTF-8"}
    return subprocess.run([seven_zip(), command, "-pnone", "-bd", *options, "--", path], stdin=subprocess.DEVNULL, env=env,
                          capture_output=True, encoding="utf-8", errors="surrogateescape")


def _explain(result, path):
    text = result.stdout + result.stderr
    name = os.path.basename(path)
    if "Wrong password" in text:
        return RosterError(f"{name} is locked with a password. Check the creator's page for it, unpack "
                           "the file yourself, then zip the folder and add it here.")
    if "No space left" in text:
        return RosterError("Your disk is full. Free some space, then retry.")
    return RosterError(f"{name} is damaged or isn't a zip, 7z or rar file. Download it again.")


def listing(path):
    """[(name, size)] for the files inside; refuses archives that try to escape the folder."""
    result = _run("l", path, "-slt")
    if result.returncode != 0:
        raise _explain(result, path)
    files, total = [], 0
    body = result.stdout.split("----------\n", 1)[-1]
    for block in body.split("\n\n"):
        fields = dict(line.split(" = ", 1) for line in block.splitlines() if " = " in line)
        name = fields.get("Path")
        if name is None:
            continue
        parts = re.split(r"[/\\]", name)
        attributes = fields.get("Attributes", "")
        link = fields.get("Symbolic Link") or fields.get("Hard Link") or re.search(r"(^|\s)l[rwx-]{9}", attributes)
        if name.startswith(("/", "\\")) or ".." in parts or re.match(r"^[A-Za-z]:", name) or link:
            raise RosterError(f"{os.path.basename(path)} contains unsafe file paths, so it wasn't installed. "
                              "Get this character from its creator's own page.")
        if fields.get("Folder") == "+" or attributes.startswith("D"):
            continue
        size = int(fields.get("Size") or 0)
        total += size
        files.append((name, size))
    if len(files) > MAX_FILES or total > MAX_BYTES:
        raise RosterError(f"{os.path.basename(path)} unpacks to an unreasonable size, so it wasn't installed.")
    return files


def extract(path, folder, cancelled=None):
    """Unpack `path` into `folder` (new and empty) and make sure the result is harmless."""
    need = sum(size for _, size in listing(path))
    os.makedirs(folder)
    if shutil.disk_usage(folder).free < need + 50_000_000:
        raise RosterError(f"Not enough disk space: this needs {need // 1_000_000 + 50} MB free.")
    if cancelled and cancelled():
        raise Cancelled()
    result = _run("x", path, "-y", "-o" + folder)
    if result.returncode != 0:
        raise _explain(result, path)
    root = os.path.realpath(folder)
    for base, dirs, files in os.walk(folder):
        for name in dirs + files:
            full = os.path.join(base, name)
            mode = os.lstat(full).st_mode
            if not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)) or not os.path.realpath(full).startswith(root + os.sep):
                raise RosterError(f"{os.path.basename(path)} contains links to other places on your computer, "
                                  "so it wasn't installed.")
            os.chmod(full, 0o755 if stat.S_ISDIR(mode) else 0o644)  # nothing in a character needs to be runnable
    return folder
