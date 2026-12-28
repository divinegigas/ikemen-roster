# Ikemen Roster

Installs [Ikemen GO](https://github.com/ikemen-engine/Ikemen-GO) on Linux and downloads characters
from their creators' own links.

## Install

Download `Ikemen_Roster-x86_64.AppImage` from the Releases page, put it in a folder you own, such as
`~/Applications`, and allow it to run:

    chmod +x ~/Applications/Ikemen_Roster-x86_64.AppImage

Then double-click it. It was tested on Fedora 45.

## Updates

On launch the app looks for newer versions of itself, of Ikemen GO, of the character list and of your
characters. Only the character list refreshes by itself; the rest waits for you under **Updates**. The
version before the last update stays next to the app as `...previous.AppImage`. Use **Go back** in the
Updates panel, or open that file if the new version doesn't start. Without internet, everything you
have keeps working.

## Run from source

Needs Python 3.11+.

    tools/fetch-7zip.sh
    pip install --user PySide6_Essentials certifi
    python3 -m ikemen_roster          # window
    python3 -m ikemen_roster -h       # command line

The game goes in `~/Games/Ikemen-GO`. Set `IKEMEN_ROSTER_FOLDER` to use another folder.

## Controls

| | Keyboard | Gamepad |
|---|---|---|
| Move | Arrow keys | D-pad or left stick |
| Tick, or press a button | Space or Enter | A |
| Back to the roster | Escape | B |
| Search | / or Ctrl+F | X or Y |
| Page up, page down | Page Up, Page Down | LB, RB |
| Install what's ticked | F5 | Start |
| Fighter or Downloads panel | F6 | Select |
| Select all | Ctrl+A | |
| Remove | Delete | |

## Refresh the roster

    python3 tools/build_catalog.py --game ~/Games/Ikemen-GO    # rewrites catalog.json

It reads each creator's own page, checks every link, downloads files it hasn't seen in this
version, and has each character load on the select screen and fight a round in the real engine.
Only the ones that finish are listed. PotS files that couldn't be downloaded for the test are listed
too, marked `untested`. Results are kept in `tools/tested.json`, so later runs only test what changed.
It needs `Xvfb` (Fedora: `sudo dnf install xorg-x11-server-Xvfb`).

To add a creator, write a function for their page in `tools/build_catalog.py`. Anything the page
doesn't say, such as the source game or adult content, goes in `tools/facts.py` after a look.

MugenDB is only used by hand, to find creators: its terms don't allow copying it in bulk.

Push the new `catalog.json` to `main` and every copy of the app picks it up on its next launch.

## Release a new version

1. Raise `__version__` in `ikemen_roster/__init__.py`, commit and push.
2. Build: `pip install pyinstaller PySide6_Essentials certifi`, then `tools/build_appimage.sh`.
3. Publish it with a tag that matches the version:

       gh release create v1.0.1 dist/Ikemen_Roster-x86_64.AppImage dist/Ikemen_Roster-x86_64.AppImage.sha256

The app checks the file against GitHub's checksum, or the `.sha256` file, before it swaps itself. The
repository must be public, or the app can't see releases or the character list.

## Tests

    python3 -m unittest discover -s tests
