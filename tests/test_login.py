import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apple_music_discord.autostart import (AutostartError, MacAutostart,
                                            WindowsAutostart)
from apple_music_discord.lock import SingleInstance
from apple_music_discord.login import LoginError, LoginItem


def result(code):
    return subprocess.CompletedProcess([], code, "", "error 5" if code else "")


@unittest.skipIf(sys.platform == "win32", "Mac only")
class LoginItemTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.plist = self.home / f"Library/LaunchAgents/{LoginItem.LABEL}.plist"
        for name in ("subprocess.run", "time.sleep"):
            patch = mock.patch(f"apple_music_discord.login.{name}")
            setattr(self, "launchctl" if name == "subprocess.run" else "sleep", patch.start())
            self.addCleanup(patch.stop)

    def commands(self):
        return [call.args[0][1] for call in self.launchctl.call_args_list]

    def item(self, python="/opt/tool/bin/python"):
        return LoginItem(self.home, python)

    def test_on_retries_then_off_removes_it(self):
        self.launchctl.side_effect = [result(3), result(5), result(0), result(0)]
        self.item().turn_on()
        settings = plistlib.loads(self.plist.read_bytes())
        self.assertEqual(settings["ProgramArguments"],
                         ["/opt/tool/bin/python", "-m", "apple_music_discord"])
        self.assertTrue(settings["RunAtLoad"])
        self.item().turn_off()
        self.assertFalse(self.plist.exists())
        self.assertEqual(self.commands(), ["bootout", "bootstrap", "bootstrap", "bootout"])

    def test_failure_leaves_nothing_behind(self):
        self.launchctl.return_value = result(5)
        with self.assertRaisesRegex(LoginError, "error 5"):
            self.item().turn_on()
        self.assertFalse(self.plist.exists())

    def test_refuses_protected_folders(self):
        with self.assertRaisesRegex(LoginError, "Downloads"):
            self.item(str(self.home / "Downloads/app/.venv/bin/python")).turn_on()
        self.launchctl.assert_not_called()


class AutostartTests(unittest.TestCase):
    def check(self, item, other):
        self.assertFalse(item.is_on())
        item.turn_on()
        self.assertTrue(item.is_on())
        self.assertFalse(other.is_on())  # an entry for another copy is not ours
        item.turn_off()
        item.turn_off()
        self.assertFalse(item.is_on())

    def test_mac(self):
        with tempfile.TemporaryDirectory() as folder:
            self.check(MacAutostart(["/A.app/a"], Path(folder)),
                       MacAutostart(["/B.app/a"], Path(folder)))

    def test_mac_refuses_a_temporary_location(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(AutostartError, "Applications"):
                MacAutostart(["/private/AppTranslocation/x/a"], Path(folder)).turn_on()

    @unittest.skipUnless(sys.platform == "win32", "needs Windows")
    def test_windows(self):
        self.check(WindowsAutostart(["C:\\A b\\a.exe", "--at-login"], "amd-test"),
                   WindowsAutostart(["C:\\B\\a.exe", "--at-login"], "amd-test"))


class SingleInstanceTests(unittest.TestCase):
    def test_second_copy_is_refused_until_the_first_ends(self):
        with tempfile.TemporaryDirectory() as folder:
            first, second = (SingleInstance(Path(folder) / "lock") for _ in range(2))
            self.assertTrue(first.acquire())
            self.assertFalse(second.acquire())
            first.release()
            self.assertTrue(second.acquire())
            second.release()


if __name__ == "__main__":
    unittest.main()
