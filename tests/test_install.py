"""No real device, mount or system changes in this suite."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "arch/overlay/airootfs/usr/local/lib/coli"))
import installer as worker


class Install(unittest.TestCase):
    def setUp(self):
        self.target = dict(path="/dev/vda", size=64 * worker.GIB, type="disk",
                           seq="20", ro=False, rm=False, tran=None)

    def test_skip_occupied_devices(self):
        self.assertTrue(worker.eligible(self.target))
        for key, value in [("ro", True), ("rm", True), ("children", [{}]), ("tran", "usb"),
                           ("fstype", "iso9660"), ("pttype", "gpt"), ("mountpoints", ["/"]),
                           ("path", "/dev/loop0"), ("path", "/dev/sda1"), ("size", 31 * worker.GIB)]:
            self.assertFalse(worker.eligible(dict(self.target, **{key: value})), key)

    def test_identity_change(self):
        for confirm, disks in [("", [self.target]), ("/dev/vda", []),
                               ("/dev/vda", [dict(self.target, seq="21")])]:
            with self.assertRaises(ValueError):
                worker.validate_target(self.target, confirm, disks)

    def test_layout(self):
        self.assertEqual(worker.layout(32 * worker.GIB, False)[0].count("type="), 2)
        self.assertEqual(worker.layout(64 * worker.GIB, True)[0].count("type="), 3)
        with self.assertRaises(ValueError):
            worker.layout(40 * worker.GIB, True)

    def test_account(self):
        for name, password in [("root", "test-test"), ("-bad", "test-test"),
                               ("dmit", "short"), ("dmit", "abcde\n123")]:
            with self.assertRaises(ValueError):
                worker.account(name, password)
        worker.account("dmit", "mock-only-example")

    def test_signatures(self):
        with patch.object(worker, "call", return_value="ext4"):
            with self.assertRaises(ValueError):
                worker.check_empty("/dev/vda")

    def test_target_agent_cleanup(self):
        import tempfile
        from unittest.mock import call
        with tempfile.TemporaryDirectory() as tmp, patch.object(worker, "call") as run:
            root = Path(tmp)
            keyring = root / "etc/pacman.d/gnupg"
            keyring.mkdir(parents=True)
            expected = [call("pacstrap", "-K", str(root), "base"),
                        call("gpgconf", "--homedir", str(keyring), "--kill", "gpg-agent")]
            worker.bootstrap(root, ["base"])
            self.assertEqual(run.call_args_list, expected)
            run.reset_mock()
            run.side_effect = [RuntimeError("bootstrap failed"), None]
            with self.assertRaises(RuntimeError):
                worker.bootstrap(root, ["base"])
            self.assertEqual(run.call_args_list, expected)
