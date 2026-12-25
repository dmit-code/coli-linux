"""Run with python -m unittest discover -s tests."""
import base64
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InstallerDefaults(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.wall = self.root / "rootfs/usr/share/backgrounds/coli"
        self.wall.mkdir(parents=True)
        for path in ["isofs/boot/grub/coli-bg.png", "rootfs/usr/share/icons/hicolor/test.svg"]:
            file = self.root / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"fixture")
        for name in ("midnight", "orbit", "vector"):
            folder = self.root / "usr/share/coli/grub" / name
            folder.mkdir(parents=True)
            for item in ("theme.txt", "background.jpg", "menu.pf2", "select_c.png"):
                (folder / item).write_bytes(b"fixture")
        self.output = self.root / "defaults.json"

    def generate(self):
        return subprocess.run([
            sys.executable, ROOT / "arch/scripts/make_archinstall_defaults.py",
            "--repo-root", self.root, "--live-root", self.root,
            "--overlay", ROOT / "arch/overlay", "--output", self.output,
        ], capture_output=True, text=True)

    def test_requires_background(self):
        result = self.generate()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no COLI wallpaper", result.stderr)
        self.assertFalse(self.output.exists())

    def test_interactive_and_wallpaper_selection(self):
        (self.wall / "a.png").write_bytes(b"fallback")
        for expected in [b"fallback", b"explicit"]:
            with self.subTest(expected=expected):
                if expected == b"explicit":
                    (self.wall / "wallpaper.png").write_bytes(expected)
                result = self.generate()
                self.assertEqual(result.returncode, 0, result.stderr)
                cfg = json.loads(self.output.read_text(encoding="utf-8"))
                self.assertIs(cfg["silent"], False)
                self.assertEqual(cfg["script"], "guided")
                for key in ["disk_config", "user_config", "root_password"]:
                    self.assertNotIn(key, cfg)
                command, = cfg["custom_commands"]
                self.assertIn("  coli_theme=midnight\n", command)
                subprocess.run(["bash", "-n"], input=command, text=True, check=True)
                payload = command.splitlines()[2]
                data = base64.b64decode(payload, validate=True)
                with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                    name = "usr/share/backgrounds/coli/wallpaper.png"
                    self.assertEqual(archive.getnames().count(name), 1)
                    self.assertEqual(archive.extractfile(name).read(), expected)
                    defaults = archive.extractfile("etc/dconf/db/coli.d/00-coli").read()
                    self.assertNotIn(b"coli-install.desktop", defaults)
