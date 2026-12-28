# Ikemen Roster

Installs [Ikemen GO](https://github.com/ikemen-engine/Ikemen-GO) on Linux and downloads characters
from their creators' own links. Work in progress: stage 2 of 4 (full window, 41 characters).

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

    python3 tools/build_catalog.py    # rewrites catalog.json

## Tests

    python3 -m unittest discover -s tests
