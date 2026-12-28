import hashlib
import http.server
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from functools import partial

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ikemen_roster import archive, catalog, characters, downloads, engine, env, grid, manager, net, portrait, selectdef, sources, updates  # noqa: E402
from ikemen_roster.errors import RosterError  # noqa: E402

SELECT = ("; help text mentioning [Characters]\r\n[Characters]\r\n ;kfm, stages/a.def\r\nkfm, stages/kfm.def\r\n"
          "Caf\xe9, order=2\r\nrandomselect\r\n\r\n;-----\r\n[ExtraStages]\r\nstages/kfm.def\r\n")
SYSTEM = ("[Info]\nname=x\n[Select Info]\nrows = 2\ncolumns = 3 ;c\npos = 1,1\ncell.size = 24,24\ncell.spacing = 4\n"
          "cell.bg.scale = .25,.25\ncell.*-0.scale = 0.3,0.3\n[VS Screen]\nrows = 9\n")


def make_char(folder, stem="Ryu", name="Ryu", sprite="Ryu.SFF"):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, stem + ".def"), "w") as f:
        f.write(f'[Info]\nname = "{name}" ; c\nauthor = "Me"\n[Files]\ncmd = ryu.cmd\ncns = ryu.cns\n'
                f"sprite = {sprite}\nanim = ryu.air\n")
    for n in ("ryu.cmd", "RYU.CNS", "ryu.sff", "ryu.air"):
        open(os.path.join(folder, n), "w").close()
    with open(os.path.join(folder, "intro.def"), "w") as f:
        f.write("[SceneDef]\nspr = intro.sff\n")


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = t.name

    def p(self, *parts):
        return os.path.join(self.dir, *parts)

    def write(self, name, data):
        os.makedirs(os.path.dirname(self.p(name)), exist_ok=True)
        with open(self.p(name), "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("latin-1"))
        return self.p(name)


class SelectDef(Case):
    def test_add_remove_round_trip(self):
        path = self.write("select.def", SELECT)
        self.assertTrue(selectdef.add(path, "Ryu/Ryu.def", "order=0"))
        self.assertFalse(selectdef.add(path, "ryu"))
        data = open(path, "rb").read()
        self.assertIn(b"randomselect\r\nRyu/Ryu.def, order=0\r\n\r\n;-----", data)
        self.assertIn(b"Caf\xe9, order=2", data)
        self.assertEqual(selectdef.slots_used(path), 4)
        self.assertEqual(selectdef.remove(path, "ryu"), ["Ryu/Ryu.def, order=0"])
        self.assertEqual(open(path, "rb").read(), SELECT.encode("latin-1"))
        self.assertEqual(len(os.listdir(self.p("select-backups"))), 2)

    def test_remove_leaves_similar_names(self):
        path = self.write("select.def", "[Characters]\nryu2\nryu\nryu/evil.def\n")
        selectdef.remove(path, "ryu")
        self.assertEqual(selectdef.entries(path), ["ryu2"])

    def test_empty_section_and_groups(self):
        path = self.write("select.def", "[Characters]\n;-----\n[ExtraStages]\n")
        selectdef.add(path, "a/a.def")
        self.assertEqual(open(path).read(), "[Characters]\na/a.def\n;-----\n[ExtraStages]\n")
        path = self.write("s2.def", "[Characters]\nslot = {\na\nb\n}\nc, exclude=1\nd\n")
        self.assertEqual(selectdef.slots_used(path), 2)


class Archives(Case):
    def pack(self, name):
        make_char(self.p("src", "Ryu"))
        subprocess.run([archive.seven_zip(), "a", "-bd", self.p(name), self.p("src", "Ryu")],
                       check=True, stdout=subprocess.DEVNULL)
        return self.p(name)

    def test_zip_and_7z(self):
        for kind in ("zip", "7z"):
            archive.extract(self.pack("r." + kind), self.p(kind))
            found = characters.find_characters(self.p(kind))
            self.assertEqual([(c.name, c.author) for c in found], [("Ryu", "Me")])
            self.assertEqual(characters.install(found[0], self.p("chars" + kind)), ("Ryu", "Ryu/Ryu.def"))
            self.assertTrue(os.path.isfile(self.p("chars" + kind, "Ryu", "Ryu.def")))

    def test_refuses_escapes_and_links(self):
        for name in ("../evil.txt", "/etc/evil", "a/../../evil"):
            with zipfile.ZipFile(self.p("bad.zip"), "w") as z:
                z.writestr(name, "x")
            with self.assertRaisesRegex(RosterError, "unsafe"):
                archive.extract(self.p("bad.zip"), self.p("out"))
        info = zipfile.ZipInfo("link")
        info.create_system, info.external_attr = 3, 0o120777 << 16
        with zipfile.ZipFile(self.p("link.zip"), "w") as z:
            z.writestr(info, "/etc/passwd")
        with self.assertRaises(RosterError):
            archive.extract(self.p("link.zip"), self.p("out2"))

    def test_password_and_garbage(self):
        make_char(self.p("src", "Ryu"))
        self.write("src/Ryu/ryu.sff", "data")
        for kind in ("zip", "7z"):
            subprocess.run([archive.seven_zip(), "a", "-psecret", self.p("pw." + kind), self.p("src", "Ryu")],
                           check=True, stdout=subprocess.DEVNULL)
            with self.assertRaisesRegex(RosterError, "password"):
                archive.extract(self.p("pw." + kind), self.p("o" + kind))
        with self.assertRaisesRegex(RosterError, "damaged"):
            archive.listing(self.write("x.rar", "not a rar"))


class Characters(Case):
    def test_prefers_def_named_after_folder(self):
        make_char(self.p("x", "Ryu"))
        make_char(self.p("x", "Ryu"), stem="A-alt", name="Alt")
        self.assertEqual(characters.find_characters(self.p("x"))[0].name, "Ryu")

    def test_missing_files_and_no_character(self):
        make_char(self.p("x", "Ryu"), sprite="gone.sff")
        with self.assertRaisesRegex(RosterError, "gone.sff"):
            characters.find_characters(self.p("x"))
        os.makedirs(self.p("y"))
        with self.assertRaisesRegex(RosterError, "no character"):
            characters.find_characters(self.p("y"))

    def test_awkward_names_and_replace(self):
        make_char(self.p("x"), stem="Ryu, the [best]; 龍")
        c = characters.find_characters(self.p("x"))[0]
        folder, entry = characters.install(c, self.p("chars"))
        self.assertNotRegex(entry, r"[,;\[\]]")
        self.assertTrue(os.path.isfile(self.p("chars", entry)))
        self.write(f"chars/{folder}/stale.txt", "x")
        characters.install(c, self.p("chars"), folder)
        self.assertFalse(os.path.exists(self.p("chars", folder, "stale.txt")))
        self.assertEqual(os.listdir(self.p("chars")), [folder])


class EngineTests(Case):
    def zip(self, name, files):
        with zipfile.ZipFile(self.p(name), "w") as z:
            for k, v in files.items():
                z.writestr(k, v)
        return self.p(name)

    def test_update_keeps_player_files(self):
        e = engine.Engine(self.p("game"))
        base = {engine.BINARY: "v1", "Ikemen_GO.command": "c", "data/select.def": "[Characters]\nkfm\n",
                "data/ikemen1/system.def": SYSTEM, "chars/kfm/kfm.def": "stock", "stages/a.def": "stock"}
        e.install_zip(self.zip("1.zip", base), "1.0.0")
        self.assertTrue(os.access(self.p("game", "Ikemen_GO.command"), os.X_OK))
        self.assertTrue(os.access(e.binary, os.X_OK))
        self.write("game/chars/kfm/kfm.def", "mine")
        self.write("game/save/config.ini", "mine")
        self.write("game/data/select.def", "[Characters]\nkfm\nryu\n")
        os.remove(self.p("game", "stages", "a.def"))
        e.install_zip(self.zip("2.zip", {**base, engine.BINARY: "v2", "save/config.ini": "stock"}), "1.1.0")
        read = lambda *n: open(self.p("game", *n)).read()  # noqa: E731
        self.assertEqual(read(engine.BINARY), "v2")
        self.assertEqual(read("chars", "kfm", "kfm.def"), "mine")
        self.assertEqual(read("save", "config.ini"), "mine")
        self.assertIn("ryu", read("data", "select.def"))
        self.assertFalse(os.path.exists(self.p("game", "stages", "a.def")))
        self.assertEqual(e.version, "1.1.0")
        self.assertEqual(read(".roster-backup", engine.BINARY), "v1")

    def test_names_the_character_that_blocks_the_game(self):
        e = engine.Engine(self.dir)
        self.assertIsNone(e.blocked_by())
        for text, folder in (("WARNING: x\nPanic: failed to preload chars/Ms Marvel/MsMarvel.def: EOF\n", "Ms Marvel"),
                             ("Check D: We are GOOD\n", None)):
            with open(os.path.join(self.dir, "last-run.log"), "w") as f:
                f.write(text)
            self.assertEqual(e.blocked_by(), folder)

    def test_grid_limits(self):
        self.assertEqual(grid._most(grid.SMALL_PITCH), 300)
        for slots in (80, 320, 540):
            columns, rows, pitch = grid.layout(slots)
            self.assertGreaterEqual(columns * rows, slots)
        self.assertGreaterEqual(grid.layout(320)[2], grid.SMALL_PITCH)

    def test_grid_grows_and_survives_update(self):
        e = engine.Engine(self.p("game"))
        files = {engine.BINARY: "v1", "data/select.def": "[Characters]\n" + "".join(f"c{i}\n" for i in range(200)),
                 "data/ikemen1/system.def": SYSTEM}
        e.install_zip(self.zip("1.zip", files), "1.0.0")
        path = self.p("game", grid.STOCK)
        self.assertGreaterEqual(grid.capacity(path), 200)
        text = open(path).read()
        self.assertIn("\n;cell.*-0.scale", text)
        self.assertIn("[VS Screen]\nrows = 9", text)
        self.assertEqual(open(path + ".roster-original").read(), SYSTEM)
        e.install_zip(self.zip("2.zip", files), "1.0.1")
        self.assertGreaterEqual(grid.capacity(path), 200)
        self.assertIsNone(grid.fit(e))


class ManagerTests(Case):
    def setUp(self):
        super().setUp()
        self.engine = engine.Engine(self.p("game"))
        self.write("game/" + engine.BINARY, "x")
        self.write("game/data/select.def", "[Characters]\nkfm\n")
        os.makedirs(self.engine.chars_dir)
        self.manager = manager.Manager(self.engine)

    def pack(self, archive_name, **kw):
        make_char(self.p(archive_name, "Ryu"), **kw)
        subprocess.run([archive.seven_zip(), "a", "-bd", self.p(archive_name + ".7z"), self.p(archive_name, "Ryu")],
                       check=True, stdout=subprocess.DEVNULL)
        return self.p(archive_name + ".7z")

    def test_two_ryus_update_and_remove(self):
        one = {"id": "a/ryu", "creator": "A"}
        two = {"id": "b/ryu", "creator": "B", "bonus": True}
        self.manager.install_archive(self.pack("one"), one)
        self.manager.install_archive(self.pack("two"), two)
        self.assertEqual(selectdef.entries(self.engine.select_def), [
            "kfm", "Ryu/Ryu.def", "Ryu (B)/Ryu.def, bonus=1, order=0, ordersurvival=0"])
        self.manager.install_archive(self.pack("three", name="Ryu v2"), one)
        self.assertEqual(self.manager.installed()["a/ryu"]["chars"][0]["name"], "Ryu v2")
        self.assertEqual(sorted(os.listdir(self.engine.chars_dir)), ["Ryu", "Ryu (B)"])
        self.manager.remove("a/ryu")
        self.assertEqual(os.listdir(self.engine.chars_dir), ["Ryu (B)"])
        self.assertEqual(len(selectdef.entries(self.engine.select_def)), 2)
        self.assertEqual(os.listdir(self.p("game", ".roster-tmp")), [])


class Updates(unittest.TestCase):
    def test_has_update(self):
        new = manager.Manager.has_update
        self.assertFalse(new({"sha256": "AB", "size": 1, "modified": "2026-02-01"}, {"sha256": "ab", "size": 2}))
        self.assertTrue(new({"sha256": "cd"}, {"sha256": "ab"}))
        # the creator's file was already newer than the catalog when it was installed
        self.assertFalse(new({"sha256": "cd"}, {"sha256": "ab", "listed": "CD"}))
        self.assertTrue(new({"sha256": "ef"}, {"sha256": "ab", "listed": "cd"}))
        self.assertTrue(new({"size": 2}, {"sha256": "ab", "size": 1}))
        self.assertTrue(new({"size": 1, "modified": "2026-02-01"}, {"size": 1, "modified": "2026-01-01"}))
        self.assertFalse(new({"size": 1, "modified": "2026-01-01"}, {"size": 1, "modified": "2026-01-01"}))


class DownloadsFolder(Case):
    def test_only_the_expected_finished_file(self):
        self.write("ryu.zip", "old")
        watch = downloads.Watch("ryu.zip", 5, self.dir)
        self.assertIsNone(watch.check())
        self.write("other.zip", "unrelated")
        self.write("ryu (1).zip", "ne")
        self.write("ryu (1).zip.part", "w")
        self.assertIsNone(watch.check() or watch.check())
        os.remove(self.p("ryu (1).zip.part"))
        self.write("ryu (1).zip", "newer")
        self.assertIsNone(watch.check())  # wait until it has stopped growing
        self.assertEqual(watch.check(), self.p("ryu (1).zip"))


class Portraits(unittest.TestCase):
    def test_compressed_sprites(self):
        self.assertEqual(portrait._rle8(bytes([0x43, 7, 9]), 4), bytes([7, 7, 7, 9]))
        self.assertEqual(portrait._rle5(bytes([1, 0x81, 5, 0x23]), 4), bytes([5, 5, 3, 3]))
        # literal run of three 2s, then copy five from one back
        self.assertEqual(portrait._lz5(bytes([0b10, 0x62, 0x04, 0x00]), 8), bytes([2] * 8))

    def test_sff_v2(self):
        header = b"ElecbyteSpr\0" + bytes([0, 0, 0, 2]) + bytes(20)
        body = struct.pack("<7I", 512, 1, 540, 1, 556, 0, 0) + bytes(512 - 64)
        sprite = struct.pack("<4H2hH2B2I2H", 9000, 1, 2, 1, 0, 0, 0, 0, 8, 12, 2, 0, 0)
        palette = struct.pack("<4H2I", 1, 1, 3, 0, 0, 12)
        data = header + body + sprite + palette + bytes([0, 0, 0, 0, 1, 2, 3, 0, 4, 5, 6, 0]) + bytes([0, 2])
        self.assertEqual(portrait._v2(data), (2, 1, bytes([0, 0, 0, 0, 4, 5, 6, 255])))


class MediaFire(unittest.TestCase):
    def test_links(self):
        for url in ("https://www.mediafire.com/file/abc123def456ghi/x.zip/file", "http://www.mediafire.com/?abc123def456ghi",
                    "https://www.mediafire.com/download/abc123def456ghi"):
            self.assertEqual(sources.mediafire_key(url), "abc123def456ghi")
        self.assertIsNone(sources.mediafire_key("https://example.com/file/abc123def456ghi"))
        link = "https://download1.mediafire.com/a/b/x.zip"
        self.assertEqual(sources.mediafire_button(f'<a class="x" href="{link}" id="downloadButton">'), link)
        self.assertEqual(sources.mediafire_button(
            '<a href="javascript:void(0)" id="downloadButton" data-scrambled-url="'
            'aHR0cHM6Ly9kb3dubG9hZDEubWVkaWFmaXJlLmNvbS9hL2IveC56aXA=">'), link)
        self.assertIsNone(sources.mediafire_button('<a href="https://evil.example/x" id="downloadButton">'))


class Network(Case):
    def setUp(self):
        super().setUp()
        handler = partial(http.server.SimpleHTTPRequestHandler, directory=self.dir)
        handler.func.log_message = lambda *a: None
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}/"

    def test_release_choice(self):
        def r(tag, pre=False, asset=None):
            return {"tag_name": tag, "prerelease": pre, "assets": [
                {"name": asset or f"Ikemen_GO-{tag}-linux.zip", "browser_download_url": "u" + tag, "size": 5,
                 "digest": "sha256:ab"}]}
        self.write("r.json", json.dumps([r("nightly", True), r("v1.2.0-rc.1", True), r("v1.0.0"), r("v1.1.0"),
                                         r("v0.99.0"), r("v1.3.0", asset="Ikemen_GO-v1.3.0-windows.zip")]))
        found = engine.latest_release(self.url + "r.json")
        self.assertEqual((found.version, found.url, found.sha256), ("1.1.0", "uv1.1.0", "ab"))
        self.write("r.json", json.dumps([r("v0.99.0")]))
        with self.assertRaises(RosterError):
            engine.latest_release(self.url + "r.json")

    def test_download_checks(self):
        self.write("a b.zip", b"hello")
        path = net.download(self.url + "a b.zip", self.p("dl"),
                            sha256="2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824")
        self.assertEqual(os.path.basename(path), "a b.zip")
        with self.assertRaisesRegex(RosterError, "checksum"):
            net.download(self.url + "a b.zip", self.p("dl2"), sha256="00")
        self.assertEqual(os.listdir(self.p("dl2")), [])
        self.write("page.html", "<html>")
        with self.assertRaisesRegex(RosterError, "web page"):
            net.download(self.url + "page.html", self.p("dl3"))
        with self.assertRaisesRegex(RosterError, "no longer exists"):
            net.download(self.url + "nope", self.p("dl4"))

    def test_clean_env(self):
        self.assertEqual(env.clean_env({"LD_LIBRARY_PATH": "/tmp/.mount", "LD_LIBRARY_PATH_ORIG": "/mine", "A": "1"}),
                         {"LD_LIBRARY_PATH": "/mine", "A": "1"})


class CatalogTest(unittest.TestCase):
    """The shipped catalog.json, and the builder's page reading."""

    @classmethod
    def setUpClass(cls):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        with open(os.path.join(root, "catalog.json"), encoding="utf-8") as f:
            cls.catalog = json.load(f)
        sys.path.insert(0, os.path.join(root, "tools"))
        import build_catalog
        cls.builder = build_catalog

    def test_entries_are_complete(self):
        entries = self.catalog["characters"]
        self.assertEqual(len({e["id"] for e in entries}), len(entries))
        for e in entries:
            for field in ("name", "creator", "game", "style", "size", "engine", "page", "url", "sha256"):
                self.assertTrue(e.get(field), (e["id"], field))
            self.assertTrue(e["url"].startswith("https://"), e["url"])

    def test_bundles_exist_and_hide_nothing_adult(self):
        known = {e["id"]: e for e in self.catalog["characters"]}
        for bundle in self.catalog["bundles"]:
            for i in bundle["ids"]:
                self.assertIn(i, known)
                self.assertFalse(known[i].get("adult"), i)

    def test_links_on_old_pages(self):
        page = """<a href="a.rar">A</a> <a href=b.rar><b>B <a href='c d.rar'>C</a>
                  <area shape="rect" coords="1,2" href="e.rar"> <a href="f.htm">F</a>"""
        found = dict(self.builder.links(page, "https://x.org/p/"))
        self.assertEqual(found, {"https://x.org/p/a.rar": "A", "https://x.org/p/b.rar": "B",
                                 "https://x.org/p/c%20d.rar": "C", "https://x.org/p/e.rar": "",
                                 "https://x.org/p/f.htm": "F"})


class Served(Case):
    """Tests that talk to a small web server standing in for GitHub."""

    def setUp(self):
        super().setUp()
        self.pages, self.asked = {}, []
        test = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                test.asked.append(self.path)
                page = test.pages.get(self.path.split("?")[0])
                tag = '"%s"' % (hash(page) % 10**8)
                if page is None:
                    self.send_error(404)
                elif self.headers["If-None-Match"] == tag:
                    self.send_response(304)
                    self.end_headers()
                else:
                    self.send_response(200)
                    self.send_header("ETag", tag)
                    self.send_header("Content-Length", str(len(page)))
                    self.end_headers()
                    self.wfile.write(page)

            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f"http://127.0.0.1:{server.server_port}"
        for name, value in (("IKEMEN_ROSTER_SERVER", self.base), ("XDG_CACHE_HOME", self.p("cache"))):
            old = os.environ.get(name)
            os.environ[name] = value
            self.addCleanup(lambda n=name, o=old: os.environ.pop(n) if o is None else os.environ.update({n: o}))


class AppUpdates(Served):
    RELEASES = "/repos/divinegigas/ikemen-roster/releases"

    def program(self, version):
        return f"#!/bin/sh\necho Ikemen Roster {version}\n".encode()

    def publish(self, version, content=None, digest=None, **more):
        content = content or self.program(version)
        self.pages["/new"] = content
        sha = digest if digest is not None else "sha256:" + hashlib.sha256(content).hexdigest()
        asset = {"name": updates.ASSET, "browser_download_url": self.base + "/new", "size": len(content), "digest": sha}
        self.pages[self.RELEASES] = json.dumps([
            {"tag_name": "v" + version, "assets": [asset], **more},
            {"tag_name": "v1.0.0", "assets": [asset]}, {"tag_name": "nightly", "assets": [asset]}]).encode()

    def setUp(self):
        super().setUp()
        self.app = self.write("my apps/Roster.AppImage", self.program("1.0.0"))
        os.chmod(self.app, 0o755)

    def tree(self):
        return sorted(os.listdir(os.path.dirname(self.app)))

    def test_versions(self):
        self.assertTrue(updates.newer("1.10.0", "1.9.9"))
        self.assertFalse(updates.newer("1.0.0", "1.0.0"))
        self.assertFalse(updates.newer("nightly", "1.0.0"))
        self.publish("2.0.0", prerelease=True)
        self.assertEqual(updates.latest().version, "1.0.0")
        self.pages[self.RELEASES] = b"[]"
        self.assertIsNone(updates.latest())

    def test_update_and_roll_back(self):
        self.publish("1.2.0")
        updates.install(updates.latest(), self.app)
        self.assertEqual(updates.version_of(self.app), "1.2.0")
        self.assertEqual(updates.version_of(updates.previous(self.app)), "1.0.0")
        self.assertEqual(self.tree(), ["Roster.AppImage", "Roster.previous.AppImage"])
        updates.roll_back(self.app)
        self.assertEqual(updates.version_of(self.app), "1.0.0")
        self.assertEqual(updates.version_of(updates.previous(self.app)), "1.2.0")
        self.assertEqual(self.tree(), ["Roster.AppImage", "Roster.previous.AppImage"])

    def refused(self, words):
        with self.assertRaises(RosterError) as e:
            updates.install(updates.latest(), self.app)
        self.assertIn(words, str(e.exception))
        self.assertEqual(updates.version_of(self.app), "1.0.0")
        self.assertEqual(self.tree(), ["Roster.AppImage"])

    def test_bad_updates_change_nothing(self):
        self.publish("1.2.0", digest="sha256:" + "0" * 64)
        self.refused("checksum")
        self.publish("1.2.0", digest="")
        self.refused("without a checksum")
        self.publish("1.2.0", content=b"#!/bin/sh\nexit 1\n")
        self.refused("doesn't start")

    def test_not_an_appimage(self):
        self.assertIsNone(updates.running())


class RosterUpdates(Served):
    PATH = "/divinegigas/ikemen-roster/main/catalog.json"

    def publish(self, built="9999-01-01", **change):
        entry = {"id": "x/new", "name": "New", "creator": "Me", "game": "Test", "page": "https://x.org", "size": 1,
                 "url": "https://x.org/new.zip", **change}
        self.pages[self.PATH] = json.dumps({"format": 1, "built": built, "characters": [entry], "bundles": []}).encode()

    def test_fetch_cache_and_offline(self):
        shipped = len(catalog.load()["characters"])
        self.publish()
        self.assertEqual(catalog.fetch()["characters"][0]["id"], "x/new")
        self.assertIsNone(catalog.fetch())  # unchanged, so not sent again
        os.environ["IKEMEN_ROSTER_SERVER"] = "http://127.0.0.1:9"
        with self.assertRaises(RosterError):
            catalog.fetch()
        self.assertEqual(len(catalog.load()["characters"]), 1)  # the cached copy
        with open(catalog.cache_path(), "w") as f:
            f.write("{broken")
        self.assertEqual(len(catalog.load()["characters"]), shipped)

    def test_bad_lists_are_ignored(self):
        self.publish(name="Good")
        catalog.fetch()
        for bad in ({"url": "http://x.org/a.zip"}, {"url": "file:///etc/passwd"}, {"size": "big"}, {"name": None}):
            self.publish(**bad)
            with self.assertRaises(RosterError):
                catalog.fetch()
        for page in (b"<html>", b"[]", b'{"format": 2, "characters": [1]}', b'{"format": 1, "characters": []}'):
            self.pages[self.PATH] = page
            with self.assertRaises(RosterError):
                catalog.fetch()
        self.assertEqual(catalog.load()["characters"][0]["name"], "Good")

    def test_older_cache_loses_to_newer_app(self):
        self.publish(built="2000-01-01")
        catalog.fetch()
        self.assertGreater(len(catalog.load()["characters"]), 1)


if __name__ == "__main__":
    unittest.main()
