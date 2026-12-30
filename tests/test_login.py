import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from apple_music_discord.lock import SingleInstance
from apple_music_discord.login import LoginError, LoginItem


def result(code):
    return subprocess.CompletedProcess([], code, "", "error 5" if code else "")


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
