"""Making the select screen big enough for the roster."""
import os
import re
import shutil

from . import selectdef

STOCK = "data/ikemen1/system.def"
MARK = "; Resized by Ikemen Roster. The original is system.def.roster-original\n"
# Space between the two big portraits on the stock 1280x720 select screen
AREA_X, AREA_Y, AREA_W, AREA_H = 484, 104, 312, 450
SMALL_PITCH = 20  # below this it's hard to tell who's who
STOCK_PITCH = 28  # 24 px cell + 4 px gap, the size the stock artwork is scaled for


def active_motif(engine):
    try:
        with open(os.path.join(engine.folder, "save", "config.ini"), encoding="utf-8", errors="replace") as f:
            for line in f:
                m = re.match(r"\s*Motif\s*=\s*([^;]+)", line)
                if m:
                    return m[1].strip()
    except OSError:
        pass
    return STOCK


def _select_info(lines):
    start = next((i + 1 for i, l in enumerate(lines) if re.match(r"\s*\[select info\]", l, re.I)), None)
    if start is None:
        return None, None
    end = next((i for i in range(start, len(lines)) if re.match(r"\s*\[", lines[i])), len(lines))
    return start, end


def capacity(path):
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        lines = f.readlines()
    start, end = _select_info(lines)
    if start is None:
        return None
    text = "".join(lines[start:end])
    rows = re.search(r"^\s*rows\s*=\s*(\d+)", text, re.M | re.I)
    columns = re.search(r"^\s*columns\s*=\s*(\d+)", text, re.M | re.I)
    return int(rows[1]) * int(columns[1]) if rows and columns else None


def layout(slots):
    """Largest square cells that fit `slots` in the area: (columns, rows, pitch)."""
    for pitch in range(STOCK_PITCH, 7, -1):
        columns, rows = AREA_W // pitch, AREA_H // pitch
        if columns * rows >= slots:
            return columns, rows, pitch
    return AREA_W // 8, AREA_H // 8, 8


def fit(engine):
    """Resize the stock select screen if the roster outgrew it.

    Returns a message for the player, or None when everything already fits.
    """
    used = selectdef.slots_used(engine.select_def)
    motif = active_motif(engine)
    path = os.path.join(engine.folder, motif)
    if not os.path.isfile(path):
        return None
    room = capacity(path)
    if room is None or used <= room:
        return None
    if motif.replace("\\", "/").lower() != STOCK:
        return (f"Your select screen theme has {room} slots but your roster needs {used}. The last "
                f"{used - room} won't show. Remove some characters, or raise 'rows' and 'columns' in {motif}.")
    # leave some headroom so that small additions don't resize it every time
    columns, rows, pitch = layout(used + 20)
    if columns * rows < used:
        return (f"Your roster needs {used} slots, but at most {columns * rows} fit on the select screen. "
                "Remove some characters.")
    _resize(path, columns, rows, pitch)
    message = f"The select screen was enlarged to {columns * rows} slots to fit your roster."
    if pitch < SMALL_PITCH:
        message += f" The pictures are small now. For bigger ones, keep it under {_most(SMALL_PITCH)} characters."
    return message


def _most(pitch):
    """How many characters fit before the cells get smaller than `pitch`, rounded down to a tidy number."""
    return ((AREA_W // pitch) * (AREA_H // pitch) - 20) // 50 * 50


def _resize(path, columns, rows, pitch):
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        lines = f.readlines()
    original = path + ".roster-original"
    if MARK not in lines:
        shutil.copy2(path, original)
    else:
        with open(original, encoding="utf-8", errors="surrogateescape", newline="") as f:
            lines = f.readlines()
    gap = max(1, pitch // 7)
    size = pitch - gap
    ratio = size / 24
    x = AREA_X + (AREA_W - columns * pitch + gap) // 2
    y = AREA_Y + (AREA_H - rows * pitch + gap) // 2
    values = {"rows": rows, "columns": columns, "pos": f"{x},{y}", "cell.size": f"{size},{size}",
              "cell.spacing": gap}
    start, end = _select_info(lines)
    out = [MARK]
    for i, line in enumerate(lines):
        if start <= i < end:
            m = re.match(r"\s*([\w.*-]+)\s*=\s*([^;\r\n]*)", line)
            key = m[1].lower() if m else ""
            if key in values:
                line = f"{key} = {values[key]}\n"
            elif re.match(r"cell\.\S+-\d+\.", key):
                line = ";" + line  # the stock 3D tilt is hand-tuned for exactly 10 rows
            elif re.fullmatch(r"(cell\.(bg|random|slot)|p\d\.cursor\.(active|done)|portrait(\.loading)?)\.scale", key):
                scaled = ", ".join(f"{float(v) * ratio:.4f}" for v in m[2].split(","))
                line = f"{key} = {scaled}\n"
        out.append(line)
    with open(path + ".new", "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.writelines(out)
    os.replace(path + ".new", path)
