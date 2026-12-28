"""Turning a catalog entry into a real download link."""
import base64
import html
import re
import urllib.parse

from . import net
from .errors import DownloadError, RosterError

MEDIAFIRE_INFO = "https://www.mediafire.com/api/1.5/file/get_info.php?quick_key={}&response_format=json"


def mediafire_key(url):
    m = re.search(r"mediafire\.com/(?:(?:file|view|download)(?:_premium)?/|\?|download\.php\?)([a-z0-9]{9,})",
                  url or "", re.I)
    return m[1] if m else None


def mediafire_info(keys):
    """{key: {name, size, sha256, created}} for keys that still exist; no login needed."""
    found = {}
    keys = list(dict.fromkeys(keys))
    for i in range(0, len(keys), 50):
        try:
            reply = net.get_json(MEDIAFIRE_INFO.format(",".join(keys[i:i + 50])))["response"]
        except (KeyError, TypeError) as e:
            raise RosterError("MediaFire sent a reply this app couldn't read. Try again later.") from e
        infos = reply.get("file_infos") or ([reply["file_info"]] if reply.get("file_info") else [])
        for f in infos:
            found[f["quickkey"]] = {"name": f.get("filename", ""), "size": int(f.get("size") or 0),
                                    "sha256": f.get("hash") or None, "created": f.get("created")}
    return found


def mediafire_button(page):
    """The 'Download file' button's link; MediaFire changes it on every visit."""
    for tag in re.findall(r"<a\b[^>]*>", page, re.I):
        if not re.search(r"""id=["']downloadButton["']""", tag):
            continue
        scrambled = re.search(r"""data-scrambled-url=["']([^"']+)""", tag)
        link = None
        if scrambled:
            try:
                link = base64.b64decode(scrambled[1]).decode()
            except ValueError:
                pass
        if not link:
            m = re.search(r"""href=["']([^"']+)""", tag)
            link = html.unescape(m[1]) if m else None
        if link and re.match(r"https://[\w.-]+\.mediafire\.com/", link):
            return link
    return None


def resolve(entry):
    """(url, size, sha256) to download right now."""
    key = mediafire_key(entry["url"])
    if not key:
        # Creators replace files behind the same link, so the catalog's hash may be out of
        # date. It is used to spot updates, not to refuse a newer file from the creator.
        return entry["url"], None, None
    info = mediafire_info([key]).get(key)
    if not info:
        raise DownloadError("This file was removed from MediaFire. Open the creator's page to look for a new link.")
    link = mediafire_button(net.get_text(f"https://www.mediafire.com/file/{key}/"))
    if not link:
        raise DownloadError("MediaFire didn't give a download link. Open the page in your browser and press "
                          "'Download file' there.")
    return link, info["size"], info["sha256"]


def file_name(entry):
    """What the creator's file is called, to recognise it in ~/Downloads."""
    url = entry["url"].removesuffix("/file") if mediafire_key(entry["url"]) else entry["url"]
    return urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]).replace("+", " ")
