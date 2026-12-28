# PyInstaller recipe; use tools/build_appimage.sh, which also tests the result
import os
import re

root = os.path.dirname(SPECPATH)

# Libraries every desktop has and that must match the computer's own graphics drivers, fonts and
# C++ runtime. Shipping ours breaks newer systems. Same idea as the AppImage project's excludelist.
SYSTEM = re.compile(r"lib(c|m|dl|rt|pthread|util|resolv|stdc\+\+|gcc_s|GL|GLX|GLdispatch|EGL|GLESv2|OpenGL|drm|gbm|"
                    r"X11|X11-xcb|xcb|Xau|Xdmcp|Xext|fontconfig|freetype|expat|wayland-client|wayland-cursor|"
                    r"wayland-egl|z|dbus-1|glib-2\.0|gthread-2\.0|systemd|udev)\.so")
QML = ("QtQuick/Controls/Basic", "QtQuick/Controls/impl", "QtQuick/Dialogs", "QtQuick/Layouts", "QtQuick/Shapes",
       "QtQuick/Templates", "QtQuick/Effects", "QtQuick/Window", "QtQml", "Qt/labs/folderlistmodel", "QtCore")
PLUGINS = ("platforms/libqxcb", "platforms/libqwayland", "platforms/libqoffscreen", "imageformats/libqjpeg",
           "platformthemes/libqxdgdesktopportal", "platforminputcontexts/", "xcbglintegrations/", "egldeviceintegrations/",
           "wayland-", "tls/")
UNUSED = re.compile(r"libQt6(QuickControls2(Fusion|Imagine|Material|Universal|FluentWinUI3)|Quick3D|Designer|Help|Test|Sql|"
                    r"Widgets|PrintSupport|OpenGLWidgets|VirtualKeyboard|QmlLocalStorage|QuickTest|Concurrent)")


def wanted(name):
    name = name.replace("\\", "/")
    base = os.path.basename(name)
    if SYSTEM.match(base) or UNUSED.match(base) or "/translations/" in name or "wayland-graphics-integration-server" in name \
            or base == "libadwaita.so":
        return False
    if "/qml/" in name:
        inner = name.split("/qml/", 1)[1]
        return inner.startswith(QML) or inner.count("/") <= 1 and inner.startswith("QtQuick/") \
            or inner.startswith("QtQuick/Controls/") and inner.count("/") == 2
    if "/plugins/" in name:
        return name.split("/plugins/", 1)[1].startswith(PLUGINS)
    return True


a = Analysis(
    [os.path.join(SPECPATH, "entry.py")], pathex=[root],
    datas=[(os.path.join(root, "ikemen_roster", "Main.qml"), "ikemen_roster"),
           (os.path.join(root, "ikemen_roster", "fonts"), "ikemen_roster/fonts"),
           (os.path.join(root, "catalog.json"), "."),
           (os.path.join(root, "vendor", "License.txt"), "vendor")],
    binaries=[(os.path.join(root, "vendor", "7zzs"), "vendor")],
    hiddenimports=["PySide6.QtQuick"],
    excludes=["tkinter", "PySide6.QtWidgets", "unittest", "pydoc", "test"])
a.binaries = [b for b in a.binaries if wanted(b[0])]
a.datas = [d for d in a.datas if wanted(d[0])]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="ikemen-roster", console=True, upx=False)
COLLECT(exe, a.binaries, a.datas, name="ikemen-roster", upx=False)
