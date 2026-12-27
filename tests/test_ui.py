"""Local UI routes, private state and synthetic visual evidence."""
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "scripts/agent-plus"


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / "site"
        self.profile = self.app / ".agent-plus/UI.md"
        self.profile.parent.mkdir(parents=True)
        self.guide = self.app / "Local Guide.md"
        self.guide.write_text("do not display this")
        self.link = "- [Brand](<../Local Guide.md>) Use this guide."

    def cli(self, *args, code=0):
        result = subprocess.run([TOOL, "ui", *args], capture_output=True, text=True, check=False)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, code, output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn("Local Guide", output)
        self.assertNotIn("do not display", output)
        return output

    def test_entry_points(self):
        workflow = (ROOT / "AI_WORKFLOW.md").read_bytes()
        self.assertIn(b"## Interface work", workflow)
        for guide in ("AGENTS.md", "CLAUDE.md"):
            text = (ROOT / "bootstrap/base" / guide).read_text()
            self.assertIn("AI_WORKFLOW.md#interface-work", text)
            self.assertIn(".agent-plus/UI.md", text)

    def test_no_imaging_library_needed_for_references(self):
        import sys
        self.profile.write_text(self.link)
        cli = [sys.executable, "-I", "-S", ROOT / "scripts/agent_plus_ui.py"]
        result = subprocess.run([*cli, "--target", self.app], capture_output=True, check=True)
        self.assertIn(b"REFERENCES_OK", result.stdout)
        missing = subprocess.run([*cli, "--compare", "a", "b"], capture_output=True, check=False)
        self.assertEqual(missing.returncode, 2)
        self.assertIn(b"UI_UNTESTED", missing.stderr)

    def test_profile_is_optional_and_never_inherited(self):
        self.profile.write_text(self.link)
        child = self.app / "child"
        child.mkdir()
        self.assertIn("UI_NO_PROFILE", self.cli("--target", child))
        self.assertFalse(list(child.iterdir()))
        self.assertIn("count=1", self.cli("--target", self.app))
        self.assertEqual(self.profile.read_text(), self.link)
        self.cli("--target", self.app, "--target", child, code=2)
        self.cli("--target", child / "missing", code=2)

    def test_invalid_or_changed_reference(self):
        directory = self.app / "folder"
        directory.mkdir()
        absolute_file = self.app / "absolute.txt"
        absolute_file.write_text("local fixture")
        for target, diagnostic in (
            (absolute_file.as_posix(), "expected local reference"),
            ("..//absolute.txt", "check local file"),
            ("../folder", "check local file"),
            ("../folder/", "check local file"),
            ("../../Local Guide.md", "check local file"),
            ("../missing", "check local file"),
            ("../https://example.invalid", "expected local reference"),
            ("../Local Guide.md#heading", "check local file"),
            ("../Local Guide.md/..", "check local file"),
        ):
            with self.subTest(target=target):
                self.profile.write_text(f"{self.link}\n- [Bad](<{target}>)")
                self.assertIn(f"UI_INVALID line=2 {diagnostic}", self.cli("--target", self.app, code=1))
        self.profile.write_text(self.link)
        self.guide.unlink()
        self.cli("--target", self.app, code=1)
        self.guide.write_text("restored")
        self.cli("--target", self.app)

    def test_malformed_and_empty(self):
        for data in (b"", b"\xff", b"x" * 32769, b"# no links"):
            self.profile.write_bytes(data)
            self.cli("--target", self.app, code=2)
        self.profile.write_text(self.link + "\n[remote](https://example.invalid)")
        self.cli("--target", self.app, code=1)

    def test_linked_paths(self):
        self.profile.symlink_to(self.guide)
        self.cli("--target", self.app, code=2)
        self.profile.unlink()
        self.profile.symlink_to("missing")
        self.cli("--target", self.app, code=2)
        self.profile.unlink()
        (self.app / "alias").symlink_to(self.app, target_is_directory=True)
        self.profile.write_text("- [Brand](<../alias/Local Guide.md>)")
        self.cli("--target", self.app, code=1)
        self.profile.unlink()
        self.profile.parent.rmdir()
        self.profile.parent.symlink_to(self.app, target_is_directory=True)
        self.cli("--target", self.app, code=2)

    def test_public_package_rejects_private_files(self):
        subprocess.run(["git", "init", "-q", self.app], check=True)
        spec = importlib.util.spec_from_file_location("scan", ROOT / "scripts/public_safety_scan.py")
        scan = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(scan)
        self.assertFalse(scan.scan(self.app))
        self.profile.write_text(self.link)
        evidence = self.profile.parent / "ui-evidence"
        evidence.mkdir()
        (evidence / "fixture.png").write_bytes(b"private")
        self.assertEqual(len(scan.scan(self.app)), 2)

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
    def test_visual_comparison_across_tiles(self):
        from PIL import Image
        a, b = self.app / "a.png", self.app / "b.png"
        image = Image.new("RGBA", (1025, 1025))
        image.save(a)
        image.putpixel((511, 511), (1, 0, 0, 0))
        image.putpixel((512, 512), (0, 0, 0, 1))
        image.putpixel((1024, 1024), (0, 2, 3, 0))
        image.save(b)
        self.assertIn("pixels=3 bounds=(511, 511, 1025, 1025)", self.cli("--compare", a, b, code=1))

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
    def test_visual_comparison_with_legacy_getbbox(self):
        import io
        import runpy
        from contextlib import redirect_stdout
        from unittest.mock import patch
        from PIL import Image

        compare = runpy.run_path(str(ROOT / "scripts/agent_plus_ui.py"))["compare"]
        a, b = self.app / "a.png", self.app / "b.png"
        image = Image.new("RGBA", (1100, 20))
        image.save(a)
        image.putpixel((520, 2), (1, 2, 3, 0))
        image.putpixel((568, 7), (0, 0, 0, 1))
        image.putpixel((1040, 10), (0, 0, 1, 0))
        image.save(b)
        getbbox = Image.Image.getbbox
        for legacy in (False, True):
            method = (lambda self: getbbox(self)) if legacy else getbbox
            with patch.object(Image.Image, "getbbox", method), redirect_stdout(io.StringIO()) as output:
                self.assertEqual(compare(a, b), 1)
            self.assertEqual(output.getvalue().strip(), "UI_DIFFERENT pixels=3 bounds=(520, 2, 1041, 11)")

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
    def test_visual_comparison(self):
        from PIL import Image
        a, b = self.app / "a.png", self.app / "b.png"
        image = Image.new("RGBA", (7, 4), "white")
        image.save(a)
        image.save(b)
        self.assertIn("IDENTICAL", self.cli("--compare", a, b))
        for color in ((255, 255, 255, 0), (255, 254, 255, 255)):
            image.putpixel((3, 1), color)
            image.save(b)
            self.assertIn("pixels=1 bounds=(3, 1, 4, 2)", self.cli("--compare", a, b, code=1))
        image.resize((2, 2)).save(b)
        self.assertIn("dimensions", self.cli("--compare", a, b, code=1))
        self.cli("--compare", a, a, code=2)
        b.write_bytes(b"corrupt")
        self.cli("--compare", a, b, code=2)
