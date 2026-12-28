"""One program, two faces: the window, or the command line when given a command."""
import os
import sys

from . import __version__


def main():
    if sys.argv[1:] == ["--version"]:
        print("Ikemen Roster", __version__)
        return 0
    if sys.argv[1:]:
        from .cli import main as run
    else:
        if getattr(sys, "frozen", False):  # the desktop's own file chooser, without bundling its toolkit
            os.environ.setdefault("QT_QPA_PLATFORMTHEME", "xdgdesktopportal")
        from .app import main as run
    return run()


if __name__ == "__main__":
    sys.exit(main())
