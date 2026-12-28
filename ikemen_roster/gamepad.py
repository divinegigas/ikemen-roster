"""Gamepads, through the kernel's joystick devices, turned into ordinary key presses."""
import array
import fcntl
import glob
import os
import struct

from PySide6.QtCore import QCoreApplication, QEvent, QObject, QSocketNotifier, Qt, QTimer
from PySide6.QtGui import QKeyEvent

EVENT = struct.Struct("<IhBB")  # time, value, type, number
JSIOCGBTNMAP, JSIOCGAXMAP = 0x84006A34, 0x80406A32
# kernel button codes -> keys the window understands
BUTTONS = {
    0x130: Qt.Key_Space, 0x131: Qt.Key_Escape, 0x133: Qt.Key_Slash, 0x134: Qt.Key_Slash, 0x136: Qt.Key_PageUp,
    0x137: Qt.Key_PageDown, 0x13B: Qt.Key_F5, 0x13A: Qt.Key_F6,
    0x220: Qt.Key_Up, 0x221: Qt.Key_Down, 0x222: Qt.Key_Left, 0x223: Qt.Key_Right,
}
HORIZONTAL, VERTICAL = (0x00, 0x10), (0x01, 0x11)  # left stick, d-pad
DIRECTIONS = (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down)
PRESSED = 16000


class Pad(QObject):
    def __init__(self, path, press, closed):
        super().__init__()
        self.path, self.press, self.closed = path, press, closed
        self.fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        self.buttons, self.axes = self._maps()
        self.held = {}
        self.notifier = QSocketNotifier(self.fd, QSocketNotifier.Read, self)
        self.notifier.activated.connect(self.read)
        self.repeat = QTimer(self)
        self.repeat.timeout.connect(self._again)

    def _maps(self):
        buttons, axes = array.array("H", [0] * 512), array.array("B", [0] * 64)
        try:
            fcntl.ioctl(self.fd, JSIOCGBTNMAP, buttons)
            fcntl.ioctl(self.fd, JSIOCGAXMAP, axes)
        except OSError:  # assume the common Xbox order
            buttons = [0x130, 0x131, 0x133, 0x134, 0x136, 0x137, 0x13A, 0x13B]
            axes = [0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x10, 0x11]
        return buttons, axes

    def read(self):
        try:
            data = os.read(self.fd, EVENT.size * 32)
        except BlockingIOError:
            return
        except OSError:
            data = b""
        if not data:
            self.stop()
            self.closed(self.path)
            return
        for at in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _, value, kind, number = EVENT.unpack_from(data, at)
            if kind & 0x80:
                continue  # the starting position, not something the player did
            if kind == 1 and number < len(self.buttons):
                key = BUTTONS.get(self.buttons[number])
                if key in DIRECTIONS:
                    self._hold(("button", key in DIRECTIONS[:2]), key if value else None)
                elif key and value:
                    self.press(key)
            elif kind == 2 and number < len(self.axes):
                axis = self.axes[number]
                for codes, low, high in ((HORIZONTAL, *DIRECTIONS[:2]), (VERTICAL, *DIRECTIONS[2:])):
                    if axis in codes:
                        self._hold(axis, low if value < -PRESSED else high if value > PRESSED else None)

    def _hold(self, source, key):
        if self.held.get(source) == key:
            return
        self.held[source] = key
        if key:
            self.press(key)
            self.repeat.start(380)
        elif not any(self.held.values()):
            self.repeat.stop()

    def _again(self):
        self.repeat.setInterval(90)
        key = next((k for k in self.held.values() if k), None)
        if key:
            self.press(key)

    def stop(self):
        self.notifier.setEnabled(False)
        self.repeat.stop()
        os.close(self.fd)


class Gamepads(QObject):
    """Every connected pad, including ones plugged in later. Silent while the game has focus."""

    def __init__(self, window, pattern="/dev/input/js*"):
        super().__init__(window)
        self.window, self.pattern, self.pads = window, pattern, {}
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.scan)
        self.timer.start(2000)
        self.scan()

    def scan(self):
        for path in glob.glob(self.pattern):
            if path not in self.pads:
                try:
                    self.pads[path] = Pad(path, self.press, self._closed)
                except OSError:
                    pass  # not ours to read; try again later

    def _closed(self, path):
        self.pads.pop(path, None)

    def press(self, key):
        if self.window.isActive():
            for kind in (QEvent.KeyPress, QEvent.KeyRelease):
                QCoreApplication.postEvent(self.window, QKeyEvent(kind, key, Qt.NoModifier))
