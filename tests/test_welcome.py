import sys
import unittest
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "arch/overlay/airootfs/usr/local/lib/coli"))
from coli_settings import configure, wallpapers


class Settings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        for name in ("wallpaper.png", "a.png", "b.png", "bad'name.png"):
            (self.folder / name).touch()
        self.base = dict(script="guided", silent=False, custom_commands=["branding"])

    def settings(self, host="coli", wall="b.png", apps=("git",)):
        return configure(self.base, host, "UTC", apps, "teal", wall, self.folder)

    def test_customization(self):
        self.assertEqual(wallpapers(self.folder), ["a.png", "b.png"])
        cfg = self.settings()
        self.assertFalse(cfg["silent"])
        self.assertEqual(cfg["packages"], ["git"])
        self.assertEqual(self.base["custom_commands"], ["branding"])
        self.assertIn("accent-color='teal'", cfg["custom_commands"][1])
        self.assertIn("/coli/b.png", cfg["custom_commands"][1])

    def test_bad_values(self):
        for name in ["-coli", "coli-", "x" * 64, "ab cd", ""]:
            with self.assertRaises(ValueError):
                self.settings(host=name)
        with self.assertRaises(ValueError):
            self.settings(wall="../a.png")
        with self.assertRaises(ValueError):
            self.settings(apps=["other"])

    def test_disk_settings_rejected(self):
        for key, value in [("silent", True), ("disk_config", {}), ("user_config", {})]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.base[key] = value
                try:
                    self.settings()
                finally:
                    self.base.pop(key)
                    self.base["silent"] = False
