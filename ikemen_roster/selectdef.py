"""Editing data/select.def without disturbing anything the player wrote by hand."""
import os
import re
import shutil
import time

BACKUPS_KEPT = 10


def _load(path):
    with open(path, "rb") as f:
        # surrogateescape keeps Shift-JIS and other odd bytes exactly as they were
        return f.read().decode("utf-8", "surrogateescape")


def _save(path, text):
    folder = os.path.join(os.path.dirname(path), "select-backups")
    os.makedirs(folder, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S") + f"-{time.time_ns() % 10**9:09d}"
    shutil.copy2(path, os.path.join(folder, f"select-{stamp}.def"))
    for old in sorted(os.listdir(folder))[:-BACKUPS_KEPT]:
        os.remove(os.path.join(folder, old))
    temp = path + ".new"
    with open(temp, "wb") as f:
        f.write(text.encode("utf-8", "surrogateescape"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)


def _strip(line):
    return line.split(";", 1)[0].strip()


def _characters(lines):
    """(start, end) line numbers of the [Characters] section's contents."""
    start = end = None
    for i, line in enumerate(lines):
        m = re.match(r"\s*\[\s*([^\]]+?)\s*\]", line)
        if m:
            if start is not None:
                end = i
                break
            if m[1].lower() == "characters":
                start = i + 1
    return (start, len(lines) if end is None else end) if start is not None else (None, None)


def _key(entry):
    """What the engine would load for an entry: 'ryu' and 'ryu/ryu.def' are the same."""
    entry = entry.split(",", 1)[0].strip().replace("\\", "/").lower()
    folder, _, name = entry.rpartition("/")
    return folder if folder and name == folder.rsplit("/", 1)[-1] + ".def" else entry


def entries(path):
    """Active character lines, comments removed."""
    lines = _load(path).splitlines()
    start, end = _characters(lines)
    return [] if start is None else [t for t in map(_strip, lines[start:end]) if t]


def add(path, entry, options=""):
    """Add a character. Returns False if it is already listed."""
    text = _load(path)
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    start, end = _characters(lines)
    if start is None:
        lines = ["[Characters]" + newline] + lines
        start = end = 1
    if any(_key(_strip(line)) == _key(entry) for line in lines[start:end] if _strip(line)):
        return False
    used = [i for i in range(start, end) if _strip(lines[i])]
    if used:
        at = used[-1] + 1
    else:  # nothing listed yet: go above the divider that introduces the next section
        at = end
        while at > start and lines[at - 1].lstrip().startswith((";--", ";==")):
            at -= 1
    if at and not lines[at - 1].endswith(("\n", "\r")):
        lines[at - 1] += newline
    lines.insert(at, entry + (", " + options if options else "") + newline)
    _save(path, "".join(lines))
    return True


def remove(path, folder):
    """Remove every line that loads a character from chars/<folder>. Returns the lines removed."""
    lines = _load(path).splitlines(keepends=True)
    start, end = _characters(lines)
    if start is None:
        return []
    wanted = folder.lower()
    gone = []
    for i in range(start, end):
        key = _key(_strip(lines[i]))
        if key == wanted or key.startswith(wanted + "/"):
            gone.append(i)
    if gone:
        removed = [lines[i].rstrip("\r\n") for i in gone]
        _save(path, "".join(line for i, line in enumerate(lines) if i not in set(gone)))
        return removed
    return []


def slots_used(path):
    """Grid squares the list takes up; a slot = { ... } group shares one square."""
    count, group = 0, False
    for text in entries(path):
        low = text.lower()
        if re.match(r"slot\s*=?\s*\{", low):
            group = True
            count += 1
            if low.endswith("}"):
                group = False
        elif group:
            if low.endswith("}"):
                group = False
        elif not re.search(r",\s*exclude\s*=\s*1", low):
            count += 1
    return count
