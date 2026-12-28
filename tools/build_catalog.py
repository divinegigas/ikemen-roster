#!/usr/bin/env python3
"""Builds catalog.json from the creators' own pages. Re-run it to refresh the roster.

    python3 tools/build_catalog.py --game ~/Games/Ikemen-GO

1. Reads each creator's page and collects the download links on it (sources/ below).
2. Checks every link. Dead ones are dropped.
3. Downloads files it hasn't seen in this version and has each character fight a round in the
   real engine (fight_test.py; needs Xvfb). Results are kept in tools/tested.json.
4. Writes only the characters that passed to catalog.json.

Facts a page doesn't state (which game a character is from, bonus games, adult content) come
from tools/facts.py, which a person fills in. Nothing is guessed from a URL. Without --game,
files that would need a test are left out and listed.
"""
import argparse
import concurrent.futures as futures
import datetime
import email.utils
import hashlib
import html
import json
import os
import re
import shutil
import sys
import time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]
import facts  # noqa: E402
import fight_test  # noqa: E402
from ikemen_roster import net, sources  # noqa: E402
from ikemen_roster.errors import RosterError  # noqa: E402
from ikemen_roster.manager import file_hash  # noqa: E402

OUT = os.path.join(HERE, "..", "catalog.json")
TESTED = os.path.join(HERE, "tested.json")
PAUSE = 0.5  # seconds between page requests
GUILD = "https://network.mugenguild.com/"
IMT = "https://www.infinitymugenteam.com/"
ARCHIVE = re.compile(r"\.(zip|rar|7z)$", re.I)


def fetch(url, encoding="utf-8"):
    time.sleep(PAUSE)
    return net.get_bytes(url).decode(encoding, "replace")


def text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def stem(url):
    return urllib.parse.unquote(url.rsplit("/", 1)[1]).rsplit(".", 1)[0]


def links(body, page):
    """[(absolute url, link text)] in page order. Old pages often forget the quotes or the </a>, or use an image map."""
    found = re.findall(r"""<(?:a|area)\b[^>]*?href\s*=\s*["']?([^"'>\s]+(?:[^"'>]*(?=["']))?)["']?[^>]*>(.*?)(?=</a>|<a\b|<area\b|$)""",
                       body, re.I | re.S)
    return [(urllib.parse.urljoin(page, html.unescape(u).strip().replace(" ", "%20"))
             .replace("http://network.mugenguild", "https://network.mugenguild"), text(t)) for u, t in found]


def archives(page, folder):
    """Archive links on a page that point into `folder`, each once."""
    return {u: t for u, t in reversed(links(fetch(page), page)) if ARCHIVE.search(u) and folder in u}


# --- one function per creator page -------------------------------------------------------------

def pots():
    page = GUILD + "pots/chars.html"
    for row in re.findall(r"<tr height.*?</tr>", fetch(page), re.S):
        cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        link = next(u for u in re.findall(r'href="([^"]+)"', row) if sources.mediafire_key(u))
        name, origin, style, _, engine = cells[1:6]
        yield {"id": "pots/" + slug(name), "name": name, "creator": "PotS", "origin": origin.rstrip("?"),
               "game": facts.POTS_GAME.get(name) or facts.POTS_ORIGIN.get(origin, "Originals"), "style": style,
               "engine": engine.replace("(and above)", "or newer").replace("Mugen", "MUGEN"),
               "page": page, "url": html.unescape(link), **({"bonus": True} if name in facts.BONUS else {})}


def pots_hosted():
    page = GUILD + "pots/hosted.html"
    for row in re.findall(r"<tr\b.*?</tr>", fetch(page), re.S):
        cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        url = next((u for u, _ in links(row, page) if ARCHIVE.search(u)), None)
        if not url or len(cells) < 6 or "ugen" not in cells[5]:
            continue  # the stage table has other columns
        name, origin, author = cells[1:4]
        yield {"id": "pots-hosted/" + slug(name), "name": name, "creator": author, "origin": origin,
               "game": facts.HOSTED_GAME.get(name, "Originals"), "page": page, "url": url,
               "engine": "MUGEN 1.0 or newer"}


def jmorphman():
    base = GUILD + "jmorphman/"
    folder = base + "wp-content/uploads/characters/"
    files = {folder + n for n in re.findall(r'<a href="([^"/]+\.7z)">', fetch(folder))}
    listed = set()
    index = fetch(base + "characters")
    for page in sorted(set(re.findall(r'href="(' + re.escape(base) + r'characters/[\w-]+)"', index))):
        body = fetch(page)
        name = text(re.search(r"<title>(.*?)</title>", body, re.S)[1]).split(" | ")[0]
        url = next((u for u in re.findall(r'href="([^"]+\.7z)"', body) if u in files), None)
        if not url:
            print("no file listed for", page, file=sys.stderr)
            continue
        listed.add(url)
        plain = text(re.sub(r"<script.*?</script>", "", body, flags=re.S))
        owner = re.search(r"version of (Capcom|SNK)[’']s", plain)
        engine = re.search(r"for (MUGEN [\d.]+\d)", plain)
        snk = bool(owner and owner[1] == "SNK")
        yield {"id": "jmorphman/" + slug(name), "name": name, "creator": "Jmorphman",
               "game": facts.POTS_GAME.get(name) or ("SNK / KOF" if snk else "Street Fighter"),
               "origin": "SNK" if snk else "Capcom", "page": page, "url": url,
               **({"style": "PotS style"} if "PotS style" in plain else {}),
               **({"engine": engine[1] + " or newer"} if engine else {})}
    for url in sorted(files - listed):  # in the folder, but without a page of its own
        if stem(url) == "ShadowLady":
            yield {"id": "jmorphman/shadow-lady", "name": "Shadow Lady", "creator": "Jmorphman", "url": url,
                   "game": "Street Fighter", "origin": "Marvel vs. Capcom", "page": base + "characters"}
        else:
            print("unknown file, skipped:", url, file=sys.stderr)


def basara():
    base = GUILD + "basara/"
    for section in ("clasicos", "experim1", "original1", "adapt1", "clay1", "capcom1", "bromas"):
        page = f"{base}{section}.htm"
        for block in fetch(page, "latin-1").split("NOMBRE:")[1:]:
            parts = re.split(r"(JUEGO|ORIGEN|VERSI&Oacute;N|VERSI\S{1,3}N|COMPATIBLE CON M1\.0|SHOTS|BAJAR|PARCHE AI)"
                             r"\s*:", block)
            field = dict(zip(parts[1::2], parts[2::2]))
            url = next((u for u, _ in links(field.get("BAJAR", ""), page) if ARCHIVE.search(u)), None)
            if not url:
                continue
            name = re.sub(r"\s*(\*\w+\*|\((AF|ver\. ?Broma)[^)]*\))", "", text(parts[0])).strip()
            origin = re.split(r" (?:BASE|BASADA EN):", text(field.get("JUEGO") or field.get("ORIGEN") or ""))[0]
            own = facts.BASARA.get(stem(url), {})
            game = own.get("game") or facts.BASARA_SECTION[section]
            yield {"id": "basara/" + slug(stem(url)), "name": name, "creator": "Basara-kun", "game": game,
                   "origin": re.sub(r"^NES |^SNES ", "", origin.replace("editado del", "edited from")), "page": page,
                   "url": url, "engine": "MUGEN 1.0 or newer" if text(field.get("COMPATIBLE CON M1.0", "")) == "Sí"
                   else "WinMUGEN", **own}


def simple(key, creator, page, folder, table, **common):
    """A page that just lists files; names and origins are in facts.py, keyed by file name."""
    found = archives(page, folder)
    for name in table.keys() - {stem(url) for url in found}:
        print(f"gone from {page}: {name}", file=sys.stderr)
    for url in found:
        fact = table.get(stem(url))
        if fact is None:
            print(f"not in facts.py, skipped: {url}", file=sys.stderr)
        elif fact:  # {} means looked at and left out on purpose
            yield {"id": f"{key}/{slug(stem(url))}", "creator": creator, "page": page, "url": url, **common, **fact}


def infinity_mugen_team():
    seen = set()  # some files are listed under two characters
    for section, game in facts.IMT_SECTION.items():
        page = f"{IMT}FrameCharacters_{section}.htm"
        body = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", "", fetch(page), flags=re.S | re.I)
        body = re.sub(r"""<a\b[^>]*?href\s*=\s*["']?([^"'>]+)["']?[^>]*>""", r"<br>@@\1<br>", body, flags=re.I)
        lines = [text(line) for line in re.split(r"[\r\n]+|</?(?:p|br|div|td|tr|b|strong|h\d|li|font|span)\b[^>]*>", body,
                                                 flags=re.I)]
        lines = [line for line in lines if line]
        starts = [i for i, line in enumerate(lines) if re.match(r"Authors?\s*:", line, re.I)]
        for start, end in zip(starts, starts[1:] + [len(lines) + 1]):
            name = next(line for line in reversed(lines[:start]) if not line.startswith("@@"))
            block, url = lines[start:end - 1], None
            for line in block:
                if re.match("Stage", line, re.I):
                    break
                if line.startswith("@@") and ARCHIVE.search(line) and not url:
                    url = urllib.parse.urljoin(page, line[2:].strip().replace(" ", "%20")).replace("http://", "https://")
            if not url or url in seen:
                continue
            seen.add(url)
            words = " ".join(line for line in block if not line.startswith("@@"))

            def value(label):
                m = re.search(label + r"\s*:\s*(.*?)\s*(?=(Authors?|Origin|Source|Compatibility|Last Updated|"
                              r"(Character )?Files|Stage|Download)\b|$)", words, re.I)
                return m[1] if m else ""
            origin = value("Origin") or {"Marvel": "Marvel Comics"}.get(section, "")
            key = slug(url.rsplit("/", 2)[1] + "-" + stem(url))
            yield {"id": "imt/" + key, "name": name, "creator": value("Authors?"), "origin": origin,
                   "game": facts.IMT_GAME.get((section, name)) or facts.IMT_ORIGIN.get(origin) or game, "page": page,
                   "engine": "MUGEN 1.0" if value("Compatibility") == "Mugen 1.0" else "WinMUGEN, MUGEN 1.0",
                   "url": url, **({"style": facts.IMT_STYLE[section]} if section in facts.IMT_STYLE else {}), **facts.IMT.get(key, {})}


def warusaki():
    folder = "3h5s2u9s93rkk"
    page = "https://www.mediafire.com/?" + folder
    reply = net.get_json("https://www.mediafire.com/api/1.5/folder/get_content.php?folder_key=" + folder
                         + "&content_type=files&chunk=1&response_format=json")
    for f in reply["response"]["folder_content"]["files"]:
        fact = facts.WARUSAKI.get(stem("/" + f["filename"]))
        if fact:
            yield {"id": "warusaki3/" + slug(stem("/" + f["filename"])), "creator": "Warusaki3", "page": page,
                   "url": f["links"]["normal_download"], **fact}


def loganir():
    for name, fact in facts.LOGANIR.items():
        page = f"https://loganir.blogspot.com/p/{name}.html"
        url = next((u for u, _ in links(fetch(page), page) if sources.mediafire_key(u)), None)
        if url:
            yield {"id": "loganir/" + slug(fact["name"]), "creator": "Loganir", "origin": fact["game"] + " Comics",
                   "page": page, "url": url, **fact}


def omegapsycho():
    # found through MugenDB; MediaFire names OMEGAPSYCHO as the uploader of all three
    for key, name in facts.OMEGAPSYCHO.items():
        yield {"id": "omegapsycho/" + slug(name), "name": name, "creator": "OMEGAPSYCHO", "game": "Mortal Kombat",
               "origin": "Mortal Kombat", "style": "Mortal Kombat 1",
               "page": "https://www.mediafire.com/file/" + key, "url": "https://www.mediafire.com/file/" + key}


def everyone():
    yield pots()
    yield pots_hosted()
    yield jmorphman()
    yield basara()
    yield infinity_mugen_team()
    yield simple("koopakoot", "KoopaKoot", GUILD + "koopakoot/characters.html", "/koopakoot/", facts.KOOPAKOOT)
    yield simple("seanaltly", "SeanAltly", GUILD + "seanaltly/bios.htm", "/seanaltly/chars/", facts.SEANALTLY)
    yield simple("anjel", "Anjel", GUILD + "anjel/characters.php", "/anjel/chars/", facts.ANJEL)
    yield simple("ngeo", "NAO&M & NGeo", GUILD + "NG3o/", "/NG3o/files/", facts.NGEO)
    yield simple("nests", "NAO&M", GUILD + "NG3o/nests/index.html", "/nests/files/", facts.NESTS)
    yield simple("cyanide", "Cyanide", GUILD + "cyanide/", "/cyanide/files/", facts.CYANIDE)
    yield simple("cybaster", "Balthazar & Cybaster", GUILD + "cybaster/chars.html", "/cybaster/chars/", facts.CYBASTER)
    yield simple("dcat", "Dcat Power", GUILD + "dcat/", "/dcat/characters/", facts.DCAT)
    yield simple("luvly", "Luvly Angel", GUILD + "basara/luvly/angel.htm", "/luvly/", facts.LUVLY)
    for name, fact in facts.BALTHAZAR.items():  # one page each
        page = f"{GUILD}balthazar/char_{name}.html"
        yield simple("balthazar", "Balthazar", page, "/Z2chars/", fact)
    yield warusaki()
    yield loganir()
    yield omegapsycho()


# --- checking ----------------------------------------------------------------------------------

def stat(entry):
    """(size, date) of a direct link, or None if it's gone."""
    for _ in range(3):
        try:
            time.sleep(PAUSE / 2)
            headers = net.head(entry["url"])
            when = email.utils.parsedate_to_datetime(headers["Last-Modified"]).date().isoformat()
            return int(headers["Content-Length"]), when
        except RosterError as e:
            problem = e
            if "no longer exists" in str(e):
                break
    print("dead link, dropped:", entry["id"], entry["url"], problem, file=sys.stderr)
    return None


def check(entries):
    """Fill in size, date and (for MediaFire) hash; drop entries whose file is gone."""
    keys = {e["id"]: sources.mediafire_key(e["url"]) for e in entries}
    infos = sources.mediafire_info([k for k in keys.values() if k])
    direct = [e for e in entries if not keys[e["id"]]]
    with futures.ThreadPoolExecutor(3) as pool:
        stats = dict(zip((e["id"] for e in direct), pool.map(stat, direct)))
    alive = []
    for e in entries:
        info = infos.get(keys[e["id"]])
        if info:
            e.update(size=info["size"], sha256=info["sha256"], modified=info["created"][:10])
        elif stats.get(e["id"]):
            e["size"], e["modified"] = stats[e["id"]]
        else:
            if keys[e["id"]]:
                print("dead link, dropped:", e["id"], e["url"], file=sys.stderr)
            continue
        alive.append(e)
    return alive


def cached_download(entry, cache):
    """The file for this version of the entry, or None if it can't be fetched from here."""
    version = hashlib.sha256(f"{entry['url']} {entry['size']} {entry['modified']}".encode()).hexdigest()[:20]
    path = os.path.join(cache, f"{entry['id'].replace('/', '__')}.{version}"
                        + (ARCHIVE.search(entry["url"]) or ARCHIVE.search(sources.file_name(entry)) or [".7z"])[0].lower())
    if not os.path.exists(path):
        try:
            url, size, sha256 = sources.resolve(entry)
            shutil.move(net.download(url, path + ".new", None, None, sha256, size), path)
        except RosterError as e:
            print("couldn't download, so not tested:", entry["id"], "-", e, file=sys.stderr)
            return None
        finally:
            shutil.rmtree(path + ".new", ignore_errors=True)
    return path


def fight(entries, game, cache):
    """Test files not tested in this version yet; returns the entries that are proven to work."""
    tested = json.load(open(TESTED)) if os.path.exists(TESTED) else {}

    def current(e):
        t = tested.get(e["url"])
        return t if t and (t["size"], t["modified"]) == (e["size"], e["modified"]) else None

    def save(path, result):
        e = waiting[path]
        tested[e["url"]] = {"size": e["size"], "modified": e["modified"], "sha256": file_hash(path), "ok": result["ok"],
                            "date": datetime.date.today().isoformat(), "chars": result.get("chars", []),
                            **({"problem": result["problem"]} if "problem" in result else {})}
        with open(TESTED + ".new", "w", encoding="utf-8") as f:
            json.dump(tested, f, indent=1, sort_keys=True, ensure_ascii=False)
        os.replace(TESTED + ".new", TESTED)
    todo = [e for e in entries if not current(e)]
    if game and todo:
        os.makedirs(cache, exist_ok=True)
        with futures.ThreadPoolExecutor(3) as pool:
            paths = list(pool.map(lambda e: cached_download(e, cache), todo))
        waiting = {p: e for p, e in zip(paths, todo) if p}
        fight_test.run(game, list(waiting), save)
    good = []
    for e in entries:
        t = current(e)
        if t and t["ok"]:
            e["sha256"] = t["sha256"]
            e.setdefault("name", t["chars"][0]["name"])
            e.setdefault("engine", engine_of(t["chars"][0]["mugen"]))
            if len(t["chars"]) > 1:
                e["count"] = len(t["chars"])
            good.append(e)
        elif t:
            print("failed its fight, dropped:", e["id"], e["url"], "-", t.get("problem", ""), file=sys.stderr)
        elif e["creator"] in facts.UNTESTED_OK:
            e["untested"] = True
            good.append(e)
        else:
            print("not tested yet, left out:", e["id"], e["url"], file=sys.stderr)
    return good


def engine_of(version):
    return "MUGEN 1.0 or newer" if re.match(r"1\.\d", version) else "WinMUGEN"


def bundles(entries):
    known = {e["id"] for e in entries}
    result = [{"name": name, "ids": [i for i in ids if i in known]} for name, ids in facts.BUNDLES.items()]
    result.append({"name": "Bonus games", "ids": [e["id"] for e in entries if e.get("bonus")]})
    return [b for b in result if len(b["ids"]) > 1]


def main():
    parser = argparse.ArgumentParser(description="Rebuild catalog.json from the creators' own pages.")
    parser.add_argument("--game", help="an installed Ikemen GO folder, to fight-test new and changed files")
    parser.add_argument("--cache", default=os.path.join(HERE, ".cache"), help="where downloads are kept")
    args = parser.parse_args()
    entries = [e for source in everyone() for e in source]
    print(len(entries), "links found")
    ids = [e["id"] for e in entries]
    assert len(ids) == len(set(ids)), "two entries share an id: " + str({i for i in ids if ids.count(i) > 1})
    entries, seen = fight(check(entries), args.game, args.cache), set()
    unique = []
    for e in entries:
        e.setdefault("style", "Not stated")
        if e["sha256"] not in seen:  # the same file offered on two pages
            unique.append(e)
        seen.add(e["sha256"])
    unique.sort(key=lambda e: (e["name"].lower(), e["creator"].lower()))
    built = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M")  # the app prefers the newest
    catalog = {"format": 1, "built": built, "bundles": bundles(unique), "characters": unique}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(len(unique), "downloads,", sum(e.get("count", 1) for e in unique), "characters")


if __name__ == "__main__":
    main()
