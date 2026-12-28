"""HTTPS with bundled CA certificates, plain-English errors and cancellable downloads."""
import hashlib
import http.client
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

from . import __version__
from .errors import Cancelled, DownloadError, RosterError, Unreachable

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) IkemenRoster/" + __version__
TIMEOUT = 30


class NotModified(Exception):
    pass


def _context():
    # Fedora and Ubuntu keep CA certificates in different places, so the app brings its
    # own (certifi). SSL_CERT_FILE still wins for people behind a company proxy.
    override = os.environ.get("SSL_CERT_FILE")
    if override and os.path.exists(override):
        return ssl.create_default_context(cafile=override)
    import certifi
    return ssl.create_default_context(cafile=certifi.where())


_opener = None


def _open(url, headers=None, method=None):
    global _opener
    if _opener is None:
        _opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_context()))
    host = urllib.parse.urlsplit(url).hostname or url
    request = urllib.request.Request(quote_url(url), headers={"User-Agent": USER_AGENT, **(headers or {})},
                                     method=method)
    try:
        return _opener.open(request, timeout=TIMEOUT)
    except urllib.error.HTTPError as e:
        if e.code == 304:
            raise NotModified() from e
        if e.code in (404, 410):
            raise DownloadError(f"{host} says this file no longer exists. The creator may have moved it; "
                              "open their page to look for a new link.") from e
        if e.code in (403, 429):
            raise DownloadError(f"{host} refused the request (error {e.code}). Wait a few minutes and "
                              "retry, or open the page in your browser.") from e
        raise DownloadError(f"{host} had a problem (error {e.code}). Try again later.") from e
    except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
        reason = getattr(e, "reason", e)
        if isinstance(reason, ssl.SSLError):
            raise RosterError(f"Couldn't make a secure connection to {host}. Check that your "
                              "computer's date and time are right, then retry.") from e
        raise Unreachable(f"Couldn't reach {host}. Check your internet connection, then retry.") from e


def quote_url(url):
    """Escape spaces and non-ASCII characters without double-escaping."""
    return urllib.parse.quote(url, safe="%/:=&?~#+!$,;'@()*[]")


def get_bytes(url, headers=None, limit=20_000_000):
    with _open(url, headers) as r:
        try:
            data = r.read(limit + 1)
        except (OSError, http.client.HTTPException) as e:
            raise RosterError("The connection dropped. Retry.") from e
    if len(data) > limit:
        raise RosterError("The server sent far more data than expected, so it was ignored.")
    return data


def source(url):
    """`url`, or the same path on IKEMEN_ROSTER_SERVER: a stand-in for GitHub when testing updates."""
    server = os.environ.get("IKEMEN_ROSTER_SERVER")
    return server.rstrip("/") + url[url.index("/", 8):] if server else url


def get_changed(url, headers=None, limit=20_000_000):
    """(content, etag), or None if the server says it's the copy named in If-None-Match."""
    try:
        with _open(url, headers) as r:
            data, etag = r.read(limit + 1), r.headers.get("ETag") or ""
    except NotModified:
        return None
    except (OSError, http.client.HTTPException) as e:
        raise RosterError("The connection dropped. Retry.") from e
    if len(data) > limit:
        raise RosterError("The server sent far more data than expected, so it was ignored.")
    return data, etag


def head(url):
    """Just the headers, to check a link without downloading the file."""
    with _open(url, method="HEAD") as r:
        return r.headers


def get_text(url, headers=None):
    return get_bytes(url, headers).decode("utf-8", "replace")


def get_json(url, headers=None):
    try:
        return json.loads(get_text(url, headers))
    except ValueError as e:
        host = urllib.parse.urlsplit(url).hostname
        raise RosterError(f"{host} sent a reply this app couldn't read. Try again later.") from e


def _filename(response, url):
    name = response.headers.get_filename()
    if not name:
        name = urllib.parse.unquote(urllib.parse.urlsplit(response.geturl() or url).path)
    name = re.sub(r"[\x00-\x1f/\\]", "_", os.path.basename(name.replace("\\", "/"))).strip(". ")
    return name[-150:] or "download"


def download(url, folder, progress=None, cancelled=None, sha256=None, size=None):
    """Download into `folder`; returns the finished file's path.

    progress(done, total) is called often. cancelled() returning True stops the job.
    The file only gets its real name once it is complete and matches size and hash.
    """
    os.makedirs(folder, exist_ok=True)
    digest = hashlib.sha256()
    with _open(url) as r:
        if "text/html" in (r.headers.get_content_type() or ""):
            raise DownloadError("The link opened a web page instead of a file. Open the page in "
                              "your browser and download it there.")
        total = int(r.headers.get("Content-Length") or 0) or size or 0
        path = os.path.join(folder, _filename(r, url))
        part = path + ".part"
        done = 0
        try:
            with open(part, "wb") as f:
                while True:
                    if cancelled and cancelled():
                        raise Cancelled()
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    digest.update(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)
            announced = int(r.headers.get("Content-Length") or 0)
            if announced and done != announced:
                raise RosterError("The download stopped early. Retry.")
            if sha256 and digest.hexdigest() != sha256.lower():
                raise DownloadError("The downloaded file doesn't match its checksum, so it was deleted. "
                                  "Retry; if it happens again, the creator has probably replaced the file.")
            os.replace(part, path)
        except (OSError, http.client.HTTPException) as e:
            if getattr(e, "errno", None) == 28:
                raise RosterError("Your disk is full. Free some space, then retry.") from e
            raise RosterError("The connection dropped during the download. Retry.") from e
        finally:
            if os.path.exists(part):
                os.remove(part)
    return path
