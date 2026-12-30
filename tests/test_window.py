import os
import sys
import unittest
from unittest import mock

if sys.platform not in ("darwin", "win32"):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    raise unittest.SkipTest('needs pip install ".[app]"')

from apple_music_discord.autostart import AutostartError
from apple_music_discord.status import Status
from apple_music_discord.track import Track
from apple_music_discord.tray import TrayApp, Worker

SONG = Track("playing", "Salt & Light", "Someone", "Album", 200.0, 65.0)


class TrayAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        self.login = mock.Mock()
        self.login.is_on.return_value = False
        self.worker = Worker()
        self.tray = TrayApp(self.worker, self.login)
        self.window = self.tray.window

    def test_shows_the_song_in_the_window_and_menu(self):
        self.worker.status.emit(Status("Showing: Salt & Light", SONG, on_discord=True))
        self.assertEqual(self.window.title._full, "Salt & Light")
        self.assertIn("Discord profile", self.window.message.text())
        self.assertFalse(self.window.progress.isHidden())
        self.assertEqual(self.window.progress.value(), 65)
        self.assertEqual(self.tray._line.text(), "Showing: Salt && Light")

    def test_nothing_playing_hides_the_progress(self):
        self.worker.status.emit(Status("Nothing playing."))
        self.assertEqual(self.window.title._full, "No song")
        self.assertTrue(self.window.progress.isHidden())
        self.assertEqual(self.window.message.text(), "Nothing playing.")

    def test_window_and_menu_settings_stay_the_same(self):
        self.window.sharing.click()
        self.assertFalse(self.worker.app.sharing)
        self.assertFalse(self.tray._sharing.isChecked())
        self.tray._sharing.trigger()
        self.assertTrue(self.worker.app.sharing)
        self.assertTrue(self.window.sharing.isChecked())

    def test_failed_login_setting_is_unticked_again(self):
        self.login.turn_on.side_effect = AutostartError("move it")
        with mock.patch("apple_music_discord.tray.show_alert") as alert:
            self.window.autostart.click()
        alert.assert_called_once_with("move it")
        self.assertFalse(self.window.autostart.isChecked())


if __name__ == "__main__":
    unittest.main()
