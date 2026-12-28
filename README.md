# Ikemen Roster

Installs [Ikemen GO](https://github.com/ikemen-engine/Ikemen-GO) on Linux and downloads characters
from their creators' own links. Work in progress: stage 3 of 4 (big roster and catalog builder).

## Run from source

Needs Python 3.11+.

    tools/fetch-7zip.sh
    pip install --user PySide6_Essentials certifi
    python3 -m ikemen_roster.app      # window
    python3 -m ikemen_roster.cli -h   # command line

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
version, and has each character load on the select screen and fight a round in the real engine. Only the ones that finish are
listed. Results are kept in `tools/tested.json`, so later runs only test what changed. It needs
`Xvfb` (Fedora: `sudo dnf install xorg-x11-server-Xvfb`).

To add a creator, write a function for their page in `tools/build_catalog.py`. Anything the page
doesn't say, such as the source game or adult content, goes in `tools/facts.py` after a look.

MugenDB is only used by hand, to find creators: its terms don't allow copying it in bulk.

## Tests

    python3 -m unittest discover -s tests
