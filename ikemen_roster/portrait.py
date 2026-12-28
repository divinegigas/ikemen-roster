"""Reading a character's own portrait out of its sprite file (SFF v1 and v2)."""
import hashlib
import os
import struct

from . import characters

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "ikemen-roster", "portraits")
WANTED = ((9000, 1), (9000, 0), (0, 0))  # large portrait, small face, standing sprite
MAX_PIXELS = 4_000_000


class _Bytes:
    """Reads past the end return the last byte, as the engine does with truncated sprites."""

    def __init__(self, data):
        self.data, self.i, self.last = data, 0, len(data) - 1

    def next(self):
        value = self.data[self.i]
        if self.i < self.last:
            self.i += 1
        return value


def _rle8(data, count):
    src, out = _Bytes(data), bytearray()
    while len(out) < count:
        d = src.next()
        if d & 0xC0 == 0x40:
            out += bytes([src.next()]) * (d & 0x3F)
        else:
            out.append(d)
    return bytes(out[:count])


def _rle5(data, count):
    src, out = _Bytes(data), bytearray()
    while len(out) < count:
        run, more = src.next(), src.next()
        color = src.next() if more & 0x80 else 0
        out += bytes([color]) * (run + 1)
        for _ in range(more & 0x7F):
            d = src.next()
            out += bytes([d & 0x1F]) * ((d >> 5) + 1)
    return bytes(out[:count])


def _lz5(data, count):
    src, out = _Bytes(data), bytearray()
    control, bit, recycled, recycled_bits = src.next(), 0, 0, 0
    while len(out) < count:
        d = src.next()
        if control >> bit & 1:
            if d & 0x3F == 0:
                back = (d << 2 | src.next()) + 1
                run = src.next() + 3
            else:
                recycled |= (d & 0xC0) >> recycled_bits
                recycled_bits += 2
                run = (d & 0x3F) + 1
                if recycled_bits < 8:
                    back = src.next() + 1
                else:
                    back, recycled, recycled_bits = recycled + 1, 0, 0
            if back > len(out):
                raise ValueError("bad back-reference")
            for _ in range(run):
                out.append(out[-back])
        elif d & 0xE0 == 0:
            out += bytes([d]) * (src.next() + 8)
        else:
            out += bytes([d & 0x1F]) * (d >> 5)
        bit += 1
        if bit == 8:
            control, bit = src.next(), 0
    return bytes(out[:count])


def _pcx(data, end):
    """(width, height, pixel indexes) of an 8-bit PCX picture."""
    left, top, right, bottom = struct.unpack_from("<4H", data, 4)
    width, height = right - left + 1, bottom - top + 1
    stride = struct.unpack_from("<H", data, 66)[0]
    if width * height > MAX_PIXELS or stride < width:
        raise ValueError("bad picture size")
    if data[2] != 1:
        return width, height, data[128:128 + width * height]
    rows, i = bytearray(), 128
    while len(rows) < stride * height and i < end:
        d = data[i]
        i += 1
        if d >= 0xC0 and i < end:
            rows += bytes([data[i]]) * (d & 0x3F)
            i += 1
        else:
            rows.append(d)
    rows = rows.ljust(stride * height, b"\0")
    return width, height, b"".join(rows[y * stride:y * stride + width] for y in range(height))


def _paint(pixels, palette):
    """Indexes + [(r, g, b, a)] -> RGBA bytes; colour 0 is transparent."""
    table = [bytes(c) for c in palette] + [b"\0\0\0\0"] * (256 - len(palette))
    table[0] = b"\0\0\0\0"
    return b"".join(map(table.__getitem__, pixels))


def _act(path):
    """A Photoshop .act palette; MUGEN stores them back to front."""
    with open(path, "rb") as f:
        raw = f.read(768)
    return [(*raw[i:i + 3], 255) for i in range(765, -1, -3)] if len(raw) == 768 else None


def _v1(data, act):
    count, offset = struct.unpack_from("<II", data, 20)
    palette, shared, nodes, found = None, True, [], {}
    for index in range(count):
        if offset + 32 > len(data):
            break
        following, length, _, _, group, number, link, same = struct.unpack_from("<IIhhHHHB", data, offset)
        start = offset + 32
        end = following if following > start else start + length
        end = min(end, len(data))
        if length == 0 and link < len(nodes):
            nodes.append(nodes[link])
        else:
            if not same or palette is None:
                marker = start + length - 769  # where it belongs; some tools leave stray bytes after it
                if length < 897 or data[marker:marker + 1] != b"\x0c":
                    marker = data.rfind(b"\x0c", start + 128, max(start + 128, end - 768))
                raw = data[marker + 1:marker + 769] if marker >= 0 else data[end - 768:end]
                palette = [(*raw[i:i + 3], 255) for i in range(0, len(raw) - 2, 3)]
                shared = index == 0  # sprites sharing the first palette are recoloured by pal1
            nodes.append((start, end, palette, shared or (group, number) == (9000, 0) and bool(same)))
        found.setdefault((group, number), nodes[-1])
        offset = following
        if not offset:
            break
    for key in WANTED:
        if key in found:
            start, end, colors, recolor = found[key]
            width, height, pixels = _pcx(data[start:end], end - start)
            return width, height, _paint(pixels, act if recolor and act else colors)
    return None


def _v2(data):
    first, count, palettes, palette_count, ldata, _, tdata = struct.unpack_from("<7I", data, 36)
    found = {}
    for index in range(count):
        at = first + index * 28
        found.setdefault(struct.unpack_from("<HH", data, at), at)
    for key in WANTED:
        at = found.get(key)
        if at is None:
            continue
        for _ in range(count):
            _, _, width, height, _, _, link, kind, depth, offset, length, pal, flags = \
                struct.unpack_from("<4H2hH2B2I2H", data, at)
            if length:
                break
            at = first + link * 28
        if not 0 < width * height <= MAX_PIXELS:
            continue
        start = offset + (tdata if flags & 1 else ldata)
        raw = data[start:start + length]
        if kind >= 10:
            return raw[4:], (_v2_palette(data, palettes, palette_count, ldata, pal) if kind == 10 else None)
        if kind == 0 and depth in (24, 32):
            if depth == 24:
                raw = b"".join(raw[i:i + 3] + b"\xff" for i in range(0, len(raw), 3))
            return width, height, raw
        decode = {0: lambda d, n: d[:n], 2: _rle8, 3: _rle5, 4: _lz5}[kind]
        pixels = decode(raw[4:] if kind else raw, width * height)
        return width, height, _paint(pixels, _v2_palette(data, palettes, palette_count, ldata, pal))
    return None


def _v2_palette(data, first, count, ldata, index):
    for _ in range(count):
        _, _, _, link, offset, length = struct.unpack_from("<4H2I", data, first + index * 16)
        if length:
            break
        index = link
    raw = data[ldata + offset:ldata + offset + length]
    return [(*raw[i:i + 3], 255) for i in range(0, len(raw) - 3, 4)]


def read(def_path):
    """The character's portrait as a QImage, or None if there isn't a readable one."""
    from PySide6.QtGui import QImage
    character = characters.read_character(def_path)
    path = character and characters.find_file(character.folder, character.files["sprite"])
    if not path:
        return None
    with open(path, "rb") as f:
        data = f.read()
    try:
        if data[:12] != b"ElecbyteSpr\0":
            return None
        if data[15] == 1:
            pal1 = character.files.get("pal1")
            pal1 = pal1 and characters.find_file(character.folder, pal1)
            result = _v1(data, _act(pal1) if pal1 else None)
        else:
            result = _v2(data)
        if result is None:
            return None
        if len(result) == 2:  # an embedded PNG
            png, palette = result
            image = QImage.fromData(png, "PNG")
            if palette and image.format() == QImage.Format.Format_Indexed8:
                colors = [a << 24 | r << 16 | g << 8 | b for r, g, b, a in palette[:256]]
                colors[0] = 0
                image.setColorTable(colors + [0] * (256 - len(colors)))
        else:
            width, height, rgba = result
            image = QImage(rgba.ljust(width * height * 4, b"\0"), width, height, width * 4,
                           QImage.Format.Format_RGBA8888).copy()
    except (struct.error, IndexError, KeyError, ValueError):
        return None  # a damaged or unusual file just keeps its initial card
    if image.isNull() or not _visible(image):
        return None
    return image


def _visible(image):
    """False for blank portraits, which some characters have as a placeholder."""
    from PySide6.QtCore import Qt
    small = image.scaled(16, 16, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    colors = {small.pixel(x, y) for x in range(16) for y in range(16)}
    return len(colors) > 1


def cached(def_path):
    """Path of a PNG copy in the cache, made on first use; '' when there's no portrait."""
    try:
        stamp = f"{def_path}\0{os.stat(def_path).st_mtime_ns}\0{os.stat(os.path.dirname(def_path)).st_mtime_ns}"
    except OSError:
        return ""
    path = os.path.join(CACHE, hashlib.sha256(stamp.encode("utf-8", "replace")).hexdigest()[:32] + ".png")
    if not os.path.exists(path):
        image = read(def_path)
        if image is None:
            return ""
        os.makedirs(CACHE, exist_ok=True)
        if not image.save(path + ".new", "PNG"):
            return ""
        os.replace(path + ".new", path)
    return path
