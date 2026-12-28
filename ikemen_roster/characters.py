"""Finding a character inside an unpacked archive and putting it in chars/."""
import os
import re
import shutil
from dataclasses import dataclass, field

from .errors import RosterError

_REQUIRED = ("cmd", "cns", "sprite", "anim")


@dataclass
class Character:
    def_path: str
    name: str
    author: str = ""
    files: dict = field(default_factory=dict)
    missing: list = field(default_factory=list)

    @property
    def folder(self):
        return os.path.dirname(self.def_path)


def read_text(path):
    with open(path, "rb") as f:
        data = f.read(2_000_000)
    for encoding in ("utf-8-sig", "shift_jis", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue


def parse_ini(text):
    """First occurrence of each section and key, lower-cased, as the engine reads them."""
    sections, current = {}, None
    for line in text.splitlines():
        line = line.split(";", 1)[0].strip()
        m = re.match(r"\[\s*([^\]]+?)\s*\]", line)
        if m:
            name = m[1].lower()
            current = {} if name in sections else sections.setdefault(name, {})
        elif "=" in line and current is not None:
            key, value = line.split("=", 1)
            current.setdefault(key.strip().lower(), value.strip().strip('"').strip())
    return sections


def find_file(folder, name):
    """Resolve a file named in a .def, ignoring case and Windows slashes, inside `folder` only."""
    here = folder
    for part in name.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if part == ".." or not os.path.isdir(here):
            return None
        match = part if os.path.exists(os.path.join(here, part)) else next(
            (n for n in sorted(os.listdir(here)) if n.lower() == part.lower()), None)
        if match is None:
            return None
        here = os.path.join(here, match)
    return here if os.path.isfile(here) else None


def read_character(def_path):
    """A Character, or None if this .def is a stage, storyboard, font or something else."""
    sections = parse_ini(read_text(def_path))
    files = sections.get("files", {})
    if "scenedef" in sections or "stageinfo" in sections or not files.get("sprite") or not files.get("cmd"):
        return None
    info = sections.get("info", {})
    folder = os.path.dirname(def_path)
    missing = [files.get(key) or key for key in _REQUIRED
               if not files.get(key) or not find_file(folder, files[key])]
    stem = os.path.splitext(os.path.basename(def_path))[0]
    return Character(def_path, info.get("displayname") or info.get("name") or stem,
                     info.get("author", ""), files, missing)


def find_characters(root):
    """One main Character per folder that holds one, best .def first within each folder."""
    by_folder = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d.lower() not in ("__macosx",))
        for name in sorted(files):
            if name.lower().endswith(".def"):
                found = read_character(os.path.join(base, name))
                if found:
                    by_folder.setdefault(base, []).append(found)
    result = []
    for base, found in sorted(by_folder.items()):
        def rank(c):
            stem = os.path.splitext(os.path.basename(c.def_path))[0].lower()
            return (len(c.missing), stem != os.path.basename(base).lower(), len(stem), stem)
        found.sort(key=rank)
        parent = next((r for r in result if base.startswith(r.folder + os.sep)), None)
        if parent and not parent.missing:
            continue  # spare copies and add-ons live in sub-folders of the real character
        result.append(found[0])
    usable = [c for c in result if not c.missing]
    if usable:
        return usable
    if result:
        raise RosterError(f"{result[0].name} is missing files it needs ({', '.join(result[0].missing[:3])}). "
                          "The download may be a patch that goes on top of another character; "
                          "check the creator's page.")
    raise RosterError("There's no character in this file. It may be a stage, a patch or a sound pack; "
                      "check the creator's page.")


def safe_name(text):
    """A folder name that is safe on disk and in select.def (which splits on commas and ';')."""
    text = re.sub(r"[^A-Za-z0-9 ._()+!'&\-]", "_", text).strip(" ._")
    return text[:80]


def install(character, chars_dir, folder=None):
    """Copy into chars/<folder>, replacing that folder as one step. Returns (folder, select.def entry)."""
    stem, ext = os.path.splitext(os.path.basename(character.def_path))
    name = folder or safe_name(stem) or safe_name(character.name) or "character"
    target = os.path.join(chars_dir, name)
    staging = os.path.join(chars_dir, f".new-{name}")
    old = os.path.join(chars_dir, f".old-{name}")
    for leftover in (staging, old):
        shutil.rmtree(leftover, ignore_errors=True)
    try:
        shutil.copytree(character.folder, staging)
        def_name = os.path.basename(character.def_path)
        listed = (safe_name(stem) or name) + ".def"
        if def_name != listed:
            os.rename(os.path.join(staging, def_name), os.path.join(staging, listed))
        if os.path.exists(target):
            os.rename(target, old)
        try:
            os.rename(staging, target)
        except OSError:
            if os.path.exists(old):
                os.rename(old, target)
            raise
    except OSError as e:
        shutil.rmtree(staging, ignore_errors=True)
        if e.errno == 28:
            raise RosterError("Your disk is full. Free some space, then retry.") from e
        raise RosterError(f"Couldn't write to {chars_dir}. Check that you own that folder.") from e
    shutil.rmtree(old, ignore_errors=True)
    return name, f"{name}/{listed}"
