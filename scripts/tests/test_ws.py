import importlib.util
import pathlib
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("ws", pathlib.Path(__file__).resolve().parents[1] / "ws.py")
ws = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ws)

ZON = '''.{
    .name = .zr,
    .version = "1.2.3",
    .minimum_zig_version = "0.15.2",
    .dependencies = .{
        // .ignored = .{ .path = "../ignored" },
        .sailor = .{
            .url = "https://github.com/yusa-imit/sailor/archive/refs/tags/v2.99.0.tar.gz",
            .hash = "sailor-2.99.0-abc",
        },
        .zuda = .{ .url = "git+https://github.com/yusa-imit/zuda?ref=main#4ff232526da4", .hash = "h" },
        .@"other-lib" = .{ .path = "../x" },
    },
    .paths = .{ "build.zig", "src" },
}'''


def man(zig="0.16.0", **deps):
    return ws.Manifest("0.1.0", zig, {k: ws.Pin("tag", v) for k, v in deps.items()})


class Parse(unittest.TestCase):
    def test_manifest(self):
        m = ws.parse_manifest(ZON)
        self.assertEqual((m.version, m.zig), ("1.2.3", "0.15.2"))
        self.assertEqual(m.deps, {"sailor": ws.Pin("tag", "v2.99.0"), "zuda": ws.Pin("git", "4ff232526"),
                                  "other-lib": ws.Pin("path", "../x")})

    def test_manifest_without_dependencies(self):
        self.assertEqual(ws.parse_manifest('.{ .version = "0.1.0", .dependencies = .{} }').deps, {})
        self.assertEqual(ws.parse_manifest('.{ .version = "0.1.0" }').deps, {})


class Graph(unittest.TestCase):
    def setUp(self):
        self.m = {"sirocco": man(), "sailor": man(sirocco="v1.0.0"), "zuda": man(),
                  "zr": man(sailor="v3.0.0", zuda="v2.0.0"), "sigil": man()}

    def test_consumers_are_transitive(self):
        self.assertEqual(ws.consumers_of({"sirocco"}, self.m), {"sailor", "zr"})
        self.assertEqual(ws.consumers_of({"sigil"}, self.m), set())
        self.assertEqual(ws.consumers_of({"sailor", "zr"}, self.m), set())

    def test_closure(self):
        self.assertEqual(ws.dep_closure("zr", self.m), {"sailor", "zuda", "sirocco"})

    def test_fork_conflict_needs_two_pins_in_one_graph(self):
        self.assertEqual(ws.fork_conflicts("zr", self.m), [])
        self.m["zr"] = man(sailor="v3.0.0", sirocco="v2.0.0")
        self.assertEqual(ws.fork_conflicts("zr", self.m), ["sirocco"])
        self.assertEqual(ws.fork_conflicts("sailor", self.m), [])


class Pins(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(ws.pin_problems({"zuda": man(), "zr": man(zuda="v2"), "silica": man(zuda="v2")}), [])

    def test_divergence_and_non_tag(self):
        m = {"zuda": man(), "zr": man(), "silica": man(zuda="v2.3.0")}
        m["zr"].deps["zuda"] = ws.Pin("git", "4ff2325")
        problems = ws.pin_problems(m)
        self.assertEqual(len(problems), 2)
        self.assertIn("use a release tag", problems[0])
        self.assertIn("silica=v2.3.0, zr=4ff2325", problems[1])

    def test_external_dependencies_are_ignored(self):
        self.assertEqual(ws.pin_problems({"zr": man(third_party="v1"), "silica": man(third_party="v2")}), [])


class Toolchain(unittest.TestCase):
    have = {(0, 15, 1): "a", (0, 15, 2): "b", (0, 16, 0): "c"}

    def test_same_minor_newest_patch(self):
        self.assertEqual(ws.pick_zig("0.15.0", self.have), "b")
        self.assertEqual(ws.pick_zig("0.16.0", self.have), "c")

    def test_never_falls_back_to_another_minor(self):
        self.assertIsNone(ws.pick_zig("0.15.3", self.have))
        self.assertIsNone(ws.pick_zig("0.17.0", self.have))
        self.assertIsNone(ws.pick_zig(None, self.have))


@unittest.skipUnless(ws.toolchains(), "no zig here")
class Tidy(unittest.TestCase):
    zig = max(ws.toolchains().items())[1] if ws.toolchains() else None

    def test_the_tests_of_the_checker(self):
        r = subprocess.run([self.zig, "test", ws.ROOT / "scripts" / "tidy.zig"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_tells_what_origin_main_has_not(self):
        tool = ws.build_tidy(self.zig)
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder)

            def git(*args):
                subprocess.run(["git", "-C", folder, "-c", "user.name=a", "-c", "user.email=a", *args], check=True)

            git("init", "-q")
            (path / "src").mkdir()
            (path / "src/a.zig").write_text("//! A.\nconst a = b catch unreachable;\n")
            (path / "src/gone.zig").write_text("//! Gone.\nconst g = h catch unreachable;\n")
            git("add", ".")
            git("commit", "-q", "-m", "old")
            git("update-ref", "refs/remotes/origin/main", "HEAD")
            self.assertEqual(ws.tidy(path, tool, False), (False, f"{path.name}: 0 found\n"))

            (path / "src/gone.zig").rename(path / "src/moved.zig")
            self.assertEqual(ws.tidy(path, tool, False)[0], False)

            (path / "src/a.zig").write_text("//! A.\n\nconst a = b catch unreachable;\n")
            (path / "src/new.zig").write_text("const c = d == error.E;\n")
            found, text = ws.tidy(path, tool, False)
            self.assertTrue(found)
            self.assertEqual([l.split(": ")[:2] for l in text.splitlines()[:-1]],
                             [["src/new.zig:1", "header"], ["src/new.zig:1", "error-compared"]])
            self.assertIn("4 found", ws.tidy(path, tool, True)[1])


if __name__ == "__main__":
    unittest.main()
