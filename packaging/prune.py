"""Deletes bundled libraries that nothing in the bundle needs: python3 prune.py _INTERNAL_FOLDER

PyInstaller collects what every Qt plugin might want, then the recipe drops most plugins.
"""
import os
import re
import subprocess
import sys


def needed(path):
    out = subprocess.run(["objdump", "-p", path], capture_output=True, text=True).stdout
    return re.findall(r"NEEDED\s+(\S+)", out)


root = sys.argv[1]
files = [os.path.join(b, n) for b, _, names in os.walk(root) for n in names if ".so" in n]
libraries = {}  # plain libraries by name; the rest are plugins and Python modules, which count as used
for path in files:
    folder = os.path.relpath(os.path.dirname(path), root)
    if folder in (".", "PySide6/Qt/lib") and os.path.basename(path).startswith("lib") \
            and "python" not in os.path.basename(path):
        libraries.setdefault(os.path.basename(path), []).append(path)
plain = {p for paths in libraries.values() for p in paths}
queue, used = [p for p in files if p not in plain and not os.path.islink(p)], set()
queue.append(os.path.join(root, "..", "ikemen-roster"))
while queue:
    for name in needed(queue.pop()):
        if name in libraries and name not in used:
            used.add(name)
            queue.append(os.path.realpath(libraries[name][0]))
for name in sorted(set(libraries) - used):
    for path in libraries[name]:
        os.remove(path)
print("Dropped", len(set(libraries) - used), "unused libraries, kept", len(used))
