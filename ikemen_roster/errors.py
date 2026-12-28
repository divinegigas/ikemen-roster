class RosterError(Exception):
    """An error whose text is written for the player: what happened, and what to do next."""


class Cancelled(Exception):
    """The player cancelled the job."""
