class RosterError(Exception):
    """An error whose text is written for the player: what happened, and what to do next."""


class Cancelled(Exception):
    """The player cancelled the job."""


class DownloadError(RosterError):
    """A link that failed on the website's side; a browser may still manage to download it."""


class Unreachable(RosterError):
    """No connection to the site at all; usually the player is offline."""
