"""Starting other programs without leaking this app's own libraries into them."""
import os
import subprocess

# Variables an AppImage / PyInstaller bundle sets for itself. A game or browser that
# inherits them loads our bundled libraries instead of the system's and crashes.
_BUNDLE_VARS = (
    "LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONHOME", "PYTHONPATH", "QT_PLUGIN_PATH",
    "QT_QPA_PLATFORM_PLUGIN_PATH", "QML2_IMPORT_PATH", "QML_IMPORT_PATH", "GIO_MODULE_DIR",
    "APPDIR", "APPIMAGE", "ARGV0", "OWD",
)


def clean_env(base=None):
    env = dict(os.environ if base is None else base)
    for name in _BUNDLE_VARS:
        original = env.pop(name + "_ORIG", None)  # PyInstaller saves the user's own value here
        env.pop(name, None)
        if original:
            env[name] = original
    for name in [n for n in env if n.startswith("_PYI_")]:
        del env[name]  # how a PyInstaller program finds its own files; a restarted app must not see the old ones
    return env


def spawn(argv, cwd=None, log=None):
    """Start a program that outlives this app."""
    out = open(log, "wb") if log else subprocess.DEVNULL
    try:
        return subprocess.Popen(argv, cwd=cwd, env=clean_env(), stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    finally:
        if log:
            out.close()


def open_in_browser(url):
    if not url.startswith(("https://", "http://")):
        raise ValueError("not a web address: " + url)
    return spawn(["xdg-open", url])
