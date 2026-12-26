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
        orbit = self.root / "usr/share/coli/grub/orbit"
        (orbit / "icons").mkdir()
        for icon in ["arch", "efi", "shutdown", "reboot", "coli", "gnu-linux", "gnu", "os", "fwsetup"]:
            (orbit / "icons" / (icon + ".png")).write_bytes(b"icon")
        for edge in ["select_w.png", "select_e.png"]:
            (orbit / edge).write_bytes(b"edge")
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

    def test_installed_theme_selection(self):
        sys.path.insert(0, str(ROOT / "arch/overlay/airootfs/usr/local/lib/coli"))
        from coli_settings import configure, THEMES

        (self.wall / "wallpaper.png").write_bytes(b"background")
        result = self.generate()
        self.assertEqual(result.returncode, 0, result.stderr)
        base = json.loads(self.output.read_text(encoding="utf-8"))
        args = (base, "coli", "UTC", [], "blue", "wallpaper.png", self.wall)
        with self.assertRaises(ValueError):
            configure(*args, theme="../unknown")
        for theme in THEMES:
            with self.subTest(theme=theme):
                command = configure(*args, theme=theme)["custom_commands"][0]
                data = base64.b64decode(command.splitlines()[2], validate=True)
                target = self.root / theme
                target.mkdir()
                # Only copy known fixture files into this temporary target.
                with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                    prefix = f"usr/share/coli/grub/{theme.lower()}/"
                    for path in archive.getnames():
                        if path.startswith(prefix):
                            file = target / path
                            file.parent.mkdir(parents=True, exist_ok=True)
                            file.write_bytes(archive.extractfile(path).read())
                defaults = target / "etc/default/grub"
                defaults.parent.mkdir(parents=True)
                defaults.write_text('GRUB_THEME=old\nGRUB_TIMEOUT=0\nKEEP=yes\n')
                # Exercise the generated shell fragment with relative paths and no real bootloader.
                fragment = command[command.index("  coli_theme="):command.index("  grub-mkconfig")]
                for prefix in ("/boot/grub", "/usr/share", "/etc/default"):
                    fragment = fragment.replace(prefix, "." + prefix)
                for _ in range(2):
                    subprocess.run(["bash", "-eu"], cwd=target, input=fragment, text=True, check=True)
                config = defaults.read_text()
                self.assertEqual(config.count("GRUB_THEME="), 1)
                self.assertIn("KEEP=yes", config)
                self.assertIn("GRUB_TIMEOUT=10", config)
                path = f"boot/grub/themes/coli-{theme.lower()}/theme.txt"
                self.assertIn(f'GRUB_THEME="./{path}"', config)
                self.assertTrue((target / path).is_file())
                if theme == "Orbit":
                    folder = (target / path).parent
                    self.assertEqual((folder / "icons/gnu-linux.png").read_bytes(), b"icon")
                    self.assertEqual((folder / "select_w.png").read_bytes(), b"edge")

    def test_midnight_payload(self):
        (self.wall / "midnight.png").write_bytes(b"midnight")
        (self.wall / "wallpaper-a.png").write_bytes(b"alternate")
        result = self.generate()
        self.assertEqual(result.returncode, 0, result.stderr)
        cfg = json.loads(self.output.read_text())
        self.assertIn("fastfetch", cfg["packages"])
        payload = base64.b64decode(cfg["custom_commands"][0].splitlines()[2])
        with tarfile.open(fileobj=io.BytesIO(payload)) as archive:
            def read(name):
                return archive.extractfile(name).read()

            self.assertEqual(read("usr/share/backgrounds/coli/wallpaper.png"), b"midnight")
            defaults = read("etc/dconf/db/coli.d/00-coli").decode()
            ext = "usr/share/gnome-shell/extensions/midnight@coli.linux/"
            self.assertIn(json.loads(read(ext + "metadata.json"))["uuid"], defaults)
            self.assertIn("icon-theme='COLI'", defaults)
            for path in ["extension.js", "stylesheet.css", "edit.svg", "folder.svg",
                         "settings.svg", "web.svg", "store.svg", "terminal.svg"]:
                self.assertTrue(read(ext + path))
            self.assertTrue(read("usr/share/icons/COLI/index.theme"))
            self.assertTrue(read("etc/skel/.config/gtk-4.0/gtk.css"))
            ff = json.loads(read("etc/skel/.config/fastfetch/config.jsonc"))
            self.assertTrue(read(ff["logo"]["source"].lstrip("/")))
            self.assertIn("packages", ff["modules"])
            self.assertTrue(read("etc/dconf/db/gdm.d/10-coli"))
            self.assertTrue(read("usr/share/icons/hicolor/scalable/apps/coli-linux.svg"))

    def test_midnight_icons(self):
        from xml.etree import ElementTree
        for path in (ROOT / "arch/midnight").rglob("*.svg"):
            with self.subTest(path=path):
                self.assertEqual(ElementTree.parse(path).getroot().tag,
                                 "{http://www.w3.org/2000/svg}svg")
