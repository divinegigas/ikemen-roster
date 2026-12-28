#!/usr/bin/env python3
"""Proves that characters work: unpacks each archive the way the app does, then has the
character fight Kung Fu Man in the real engine, computer against computer. The character is on the
select screen too: some can fight but stop the whole game from opening when they're listed there.

    python3 tools/fight_test.py GAME_FOLDER ARCHIVE...

Needs Xvfb. GAME_FOLDER is an installed Ikemen GO. build_catalog.py uses this too.
"""
import concurrent.futures as futures
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ikemen_roster import archive, characters  # noqa: E402
from ikemen_roster.errors import RosterError  # noqa: E402

WORKERS = 4
SECONDS = 45
SELECT = "[Characters]\nkfm, stages/stage0.def\n{}, stages/stage0.def\n[ExtraStages]\nstages/stage0.def\n"


def arena(game, number):
    """A light copy of the game for one worker, so tests don't share save files."""
    home = tempfile.mkdtemp(prefix="arena-")
    for name in os.listdir(game):
        if name not in ("chars", "save", "data", ".roster-tmp", ".roster-backup", "last-run.log"):
            os.symlink(os.path.join(os.path.abspath(game), name), os.path.join(home, name))
    os.makedirs(os.path.join(home, "chars"))
    os.makedirs(os.path.join(home, "save"))
    os.makedirs(os.path.join(home, "data"))
    for name in os.listdir(os.path.join(game, "data")):
        if name != "select.def":
            os.symlink(os.path.join(os.path.abspath(game), "data", name), os.path.join(home, "data", name))
    os.symlink(os.path.join(os.path.abspath(game), "chars", "kfm"), os.path.join(home, "chars", "kfm"))
    display = f":{600 + os.getpid() % 300 * 8 + number}"
    screen = subprocess.Popen(["Xvfb", display, "-screen", "0", "640x480x24", "-nolisten", "tcp"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return home, display, screen


def fight(home, display, character):
    """'' if the round was played to its end, else what went wrong."""
    target = os.path.join(home, "chars", "subject")
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(character.folder, target)
    subject = "subject/" + os.path.basename(character.def_path)
    with open(os.path.join(home, "data", "select.def"), "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(SELECT.format(subject))
    log = os.path.join(home, "match.log")
    if os.path.exists(log):
        os.remove(log)
    command = ["./Ikemen_GO_Linux", "-loadmotif", "-p1", subject, "-p2", "kfm",
               "-p1.ai", "8", "-p2.ai", "8", "-s", "stages/stage0.def", "-rounds", "1", "-time", "15",
               "-windowed", "-nosound", "-speedtest", "-log", log]
    output = os.path.join(home, "output.log")
    with open(output, "w") as f:
        game = subprocess.Popen(command, cwd=home, stdout=f, stderr=f,
                                env={**os.environ, "DISPLAY": display, "SDL_AUDIODRIVER": "dummy"})
    end, out = time.monotonic() + SECONDS, ""
    while game.poll() is None and "Panic:" not in out and time.monotonic() < end:
        time.sleep(0.1)
        out = open(output, errors="replace").read()
    if game.poll() is None:  # after an error the engine waits for someone to press OK
        time.sleep(0.3)
        game.kill()
        game.wait()
    out = open(output, errors="replace").read()
    if "Panic:" in out:
        lines = [line.strip() for line in out[out.index("Panic:"):].splitlines()[:4]]
        return "engine stopped: " + " | ".join(line for line in lines if not line.startswith("goroutine"))[:400]
    if game.returncode < 0:
        return "the fight never ended"
    if game.returncode or not os.path.exists(log):
        return "engine stopped: " + " | ".join(out.splitlines()[-4:])[:400]
    text = open(log, errors="replace").read()
    ran_out = re.search(r'\["MatchTime"\] => [1-9]', text)
    knockout = '["WinKO"] => true' in text  # the engine leaves its timer at 0 after a KO
    return "" if ran_out or knockout else "no round was played"


def test(path, home, display):
    result = {"file": os.path.basename(path), "size": os.path.getsize(path), "ok": False}
    work = tempfile.mkdtemp(prefix="unpack-")
    try:
        found = characters.find_characters(archive.extract(path, os.path.join(work, "x")))
        result["chars"] = []
        for c in found[:12]:
            info = characters.parse_ini(characters.read_text(c.def_path)).get("info", {})
            result["chars"].append({"name": c.name, "author": c.author, "def": os.path.basename(c.def_path),
                                    "mugen": info.get("mugenversion", ""), "date": info.get("versiondate", ""),
                                    "problem": fight(home, display, c)})
        bad = [c["problem"] for c in result["chars"] if c["problem"]]
        result["ok"] = not bad and len(found) <= 12
        if bad:
            result["problem"] = bad[0]
    except RosterError as e:
        result["problem"] = str(e)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return result


def run(game, paths, done=lambda path, result: None):
    """Test each archive; calls done(path, result) as results come in."""
    lock = threading.Lock()
    free = [arena(game, i) for i in range(min(WORKERS, len(paths)))]
    arenas = list(free)

    def job(path):
        with lock:
            mine = free.pop()
        try:
            result = test(path, mine[0], mine[1])
        finally:
            with lock:
                free.append(mine)
        with lock:
            print("ok  " if result["ok"] else "FAIL", result["file"], result.get("problem", ""), flush=True)
            done(path, result)
    try:
        with futures.ThreadPoolExecutor(WORKERS) as pool:
            list(pool.map(job, paths))
    finally:
        for home, _, screen in arenas:
            screen.terminate()
            shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2:])
