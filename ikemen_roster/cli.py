"""Command line: python3 -m ikemen_roster.cli [--folder DIR] engine|list|install|add|remove|play"""
import argparse
import sys

from . import catalog
from .engine import DEFAULT_DIR, Engine, latest_release
from .errors import RosterError
from .manager import Manager


def main():
    parser = argparse.ArgumentParser(prog="ikemen-roster")
    parser.add_argument("--folder", default=DEFAULT_DIR)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("engine", "list", "play"):
        commands.add_parser(name)
    for name in ("install", "add", "remove"):
        commands.add_parser(name).add_argument("items", nargs="+")
    args = parser.parse_args()
    engine = Engine(args.folder)
    manager = Manager(engine)
    entries = {e["id"]: e for e in catalog.load()["characters"]}

    def progress(done, total):
        if sys.stderr.isatty():
            print(f"\r  {done / 1e6:.1f} / {total / 1e6:.1f} MB", end="", file=sys.stderr)

    try:
        if args.command == "engine":
            release = latest_release()
            engine.install(release, progress)
            engine.add_shortcut()
            print(f"Ikemen GO {release.version} is ready in {engine.folder}")
        elif args.command == "play":
            engine.play()
        elif args.command == "list":
            installed = manager.installed()
            for e in entries.values():
                print("*" if e["id"] in installed else " ", e["id"], "-", e["name"], "by", e["creator"])
        for item in getattr(args, "items", []):
            if args.command == "remove":
                manager.remove(item)
                print("Removed", item)
                continue
            if args.command == "install" and item not in entries:
                raise RosterError(f"There's no character called '{item}' in the list. Run 'list' to see them.")
            record = (manager.install_entry(entries[item], progress) if args.command == "install"
                      else manager.install_archive(item))
            print("Installed", ", ".join(c["name"] for c in record["chars"]), "-", record["notice"] or "ready to play")
    except RosterError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
