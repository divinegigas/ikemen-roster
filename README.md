# Ikemen Roster

Installs [Ikemen GO](https://github.com/ikemen-engine/Ikemen-GO) on Linux and downloads characters
from their creators' own links. Work in progress: stage 1 of 4 (engine, Play, four characters).

## Run from source

Needs Python 3.11+.

    tools/fetch-7zip.sh
    pip install --user PySide6_Essentials certifi
    python3 -m ikemen_roster.app      # window
    python3 -m ikemen_roster.cli -h   # command line

The game goes in `~/Games/Ikemen-GO`. Set `IKEMEN_ROSTER_FOLDER` to use another folder.

## Tests

    python3 -m unittest discover -s tests
