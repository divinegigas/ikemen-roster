#!/usr/bin/env python3
"""Builds catalog.json from the creators' own pages. Re-run it to refresh the roster.

Every entry comes from a link found on a page just now, and every link is checked. Facts the
page doesn't state (series, bonus games) come from the small tables below, never from guesses
about URLs. So far: PotS and Jmorphman.
"""
import datetime
import html
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ikemen_roster import net, sources  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "catalog.json")
PAUSE = 0.7  # seconds between page requests

# origin given by PotS -> the series used by the "Game" filter
SERIES = {
    "Pocket Fighter": "Street Fighter", "Street Fighter Alpha": "Street Fighter", "Darkstalkers": "Darkstalkers",
    "Capcom vs SNK": "Street Fighter", "Capcom vs SNK?": "Street Fighter", "Art Of Fighting": "SNK / KOF",
    "Samurai Shodown": "SNK / KOF", "Super Mario Bros.": "Nintendo / Sega", "Duck Hunt": "Nintendo / Sega",
    "Sonic 2": "Nintendo / Sega", "Shining Force II": "Nintendo / Sega",
}
SERIES_BY_NAME = {
    "Yuri Sakazaki": "SNK / KOF", "Nakoruru": "SNK / KOF", "Geese Howard": "SNK / KOF",
    "B.B. Hood": "Darkstalkers", "Demitri": "Darkstalkers",
}
BONUS = {"Duck Hunt", "Strength Training", "Catwalk", "SS1 Bonus", "Sky Chase"}


def text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def pots():
    page = "https://network.mugenguild.com/pots/chars.html"
    found = []
    for row in re.findall(r"<tr height.*?</tr>", net.get_text(page), re.S):
        cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        link = next(u for u in re.findall(r'href="([^"]+)"', row) if sources.mediafire_key(u))
        name, origin, style, _, engine = cells[1:6]
        found.append({
            "id": "pots/" + slug(name), "name": name, "creator": "PotS",
            "game": SERIES_BY_NAME.get(name) or SERIES.get(origin, "Originals"), "origin": origin.rstrip("?"),
            "style": style, "engine": engine.replace("(and above)", "or newer").replace("Mugen", "MUGEN"),
            "page": page, "url": html.unescape(link), **({"bonus": True} if name in BONUS else {}),
        })
    return found


def jmorphman():
    base = "https://network.mugenguild.com/jmorphman/"
    folder = base + "wp-content/uploads/characters/"
    files = {}
    for name, when, size in re.findall(
            r'<a href="([^"/]+\.7z)">.*?</a>\s+(\d\d-\w{3}-\d{4}) \d\d:\d\d\s+(\d+)', net.get_text(folder)):
        files[folder + name] = (datetime.datetime.strptime(when, "%d-%b-%Y").date().isoformat(), int(size))
    found = []
    index = net.get_text(base + "characters")
    for page in sorted(set(re.findall(r'href="(' + re.escape(base) + r'characters/[\w-]+)"', index))):
        time.sleep(PAUSE)
        body = net.get_text(page)
        name = text(re.search(r"<title>(.*?)</title>", body, re.S)[1]).split(" | ")[0]
        url = next((u for u in re.findall(r'href="([^"]+\.7z)"', body) if u in files), None)
        if not url:
            print("no file listed for", page, file=sys.stderr)
            continue
        plain = text(re.sub(r"<script.*?</script>", "", body, flags=re.S))
        owner = re.search(r"version of (Capcom|SNK)[’']s", plain)
        engine = re.search(r"for (MUGEN [\d.]+\d)", plain)
        found.append({
            "id": "jmorphman/" + slug(name), "name": name, "creator": "Jmorphman",
            "game": SERIES_BY_NAME.get(name) or ("SNK / KOF" if owner and owner[1] == "SNK" else "Street Fighter"),
            "origin": "SNK" if owner and owner[1] == "SNK" else "Capcom",
            "style": "PotS style" if "PotS style" in plain else "Not stated",
            "engine": engine[1] + " or newer" if engine else "Not stated", "page": page, "url": url,
        })
    listed = {e["url"] for e in found}
    for url in sorted(set(files) - listed):  # in the folder, but without a page of its own
        name = {"ShadowLady.7z": "Shadow Lady"}.get(url.rsplit("/", 1)[1])
        if name:
            found.append({"id": "jmorphman/" + slug(name), "name": name, "creator": "Jmorphman",
                          "game": "Joke characters", "origin": "Marvel vs. Capcom",  # seen inside the archive
                          "style": "Not stated", "engine": "MUGEN 1.0 or newer", "page": base + "characters", "url": url})
        else:
            print("unknown file, skipped:", url, file=sys.stderr)
    for e in found:
        e["modified"], e["size"] = files[e["url"]]
    return found


def check(entries):
    """Fill in size/hash/date and drop entries whose file is gone."""
    keys = {e["id"]: sources.mediafire_key(e["url"]) for e in entries}
    infos = sources.mediafire_info([k for k in keys.values() if k])
    alive = []
    for e in entries:
        key = keys[e["id"]]
        if key:
            info = infos.get(key)
            if not info:
                print("dead link, dropped:", e["name"], e["url"], file=sys.stderr)
                continue
            e.update(size=info["size"], sha256=info["sha256"], modified=info["created"][:10])
        alive.append(e)
    return alive


def bundles(entries):
    def pick(*ids):
        known = {e["id"] for e in entries}
        return [i for i in ids if i in known]
    result = [
        {"name": "Street Fighter starter", "ids": pick("pots/ryu", "jmorphman/ken", "jmorphman/chun-li", "jmorphman/guile",
                                                       "pots/cammy", "pots/vega-m-bison", "pots/sakura-kasugano", "pots/guy")},
        {"name": "SNK starter", "ids": pick("jmorphman/kyo-kusanagi", "jmorphman/benimaru-nikaido", "pots/geese-howard",
                                            "jmorphman/ryo-sakazaki", "pots/yuri-sakazaki", "jmorphman/king",
                                            "jmorphman/kim-kaphwan", "pots/nakoruru")},
        {"name": "Darkstalkers", "ids": [e["id"] for e in entries if e["game"] == "Darkstalkers"]},
        {"name": "Bonus games", "ids": [e["id"] for e in entries if e.get("bonus")]},
    ]
    return [b for b in result if len(b["ids"]) > 1]


def main():
    entries = check(pots() + jmorphman())
    ids = [e["id"] for e in entries]
    assert len(ids) == len(set(ids)), "two entries share an id"
    entries.sort(key=lambda e: (e["name"].lower(), e["creator"].lower()))
    catalog = {"format": 1, "built": datetime.date.today().isoformat(), "bundles": bundles(entries),
               "characters": entries}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(len(entries), "characters")


if __name__ == "__main__":
    main()
