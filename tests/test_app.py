import contextlib
import io
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from apple_music_discord.monitor import Monitor
from apple_music_discord.sources import (AppleScriptSource, NotificationSource,
                                         SourceError, WindowsMediaSource)
from apple_music_discord.track import Track


class AppleScriptTests(unittest.TestCase):
    def test_reads_a_song_with_comma_decimals(self):
        track = AppleScriptSource.parse("playing\x1fOne, Two\x1fA\x1fB\x1f215,4\x1f12.0\n")
        self.assertEqual(track, Track("playing", "One, Two", "A", "B", 215.4, 12.0))

    def test_reads_a_state_without_a_song(self):
        self.assertEqual(AppleScriptSource.parse("not running\n"), Track("not running"))

    def test_failure_becomes_source_error(self):
        failed = subprocess.CompletedProcess([], 1, "", "Can't get name (-1728)\n")
        with mock.patch("subprocess.run", return_value=failed):
            with self.assertRaisesRegex(SourceError, "-1728"):
                AppleScriptSource().read()


class NotificationTests(unittest.TestCase):
    def test_converts_milliseconds(self):
        track = NotificationSource.parse(
            {"Player State": "Playing", "Name": "X", "Artist": "Y", "Total Time": 61000})
        self.assertEqual(track, Track("playing", "X", "Y", None, 61.0))

    def test_empty_message(self):
        self.assertEqual(NotificationSource.parse({}), Track("unknown"))


class WindowsTests(unittest.TestCase):
    NOW = datetime(2026, 12, 30, tzinfo=timezone.utc)

    def parse(self, state="playing", artist="Tom — Rebel — Part One", album="",
              duration=200.0, position=10.0, ago=5):
        return WindowsMediaSource.parse(state, "X", artist, album, duration, position,
                                        self.NOW - timedelta(seconds=ago), self.NOW)

    def test_splits_artist_and_album_and_moves_the_position(self):
        self.assertEqual(self.parse(),
                         Track("playing", "X", "Tom", "Rebel — Part One", 200.0, 15.0))

    def test_keeps_a_real_album_and_a_paused_position(self):
        self.assertEqual(self.parse("paused", "A — B", "C"),
                         Track("paused", "X", "A — B", "C", 200.0, 10.0))

    def test_no_or_old_times_give_no_position(self):
        self.assertEqual(self.parse(duration=0.0), Track("playing", "X", "Tom", "Rebel — Part One"))
        self.assertIsNone(self.parse(ago=900).position)

    @unittest.skipUnless(sys.platform == "win32", "needs Windows")
    def test_real_windows_answers(self):
        self.assertEqual(WindowsMediaSource().read(), Track("not running"))


class MonitorTests(unittest.TestCase):
    def test_keeps_going_when_applescript_fails(self):
        source = mock.Mock()
        source.read.side_effect = SourceError("broken")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            Monitor(source).on_change(Track("playing", "X", "Y", "Z", 61))
        self.assertIn("[notification] playing: X | Y | Z | length 1:01", out.getvalue())
        self.assertIn("FAILED: broken", out.getvalue())


if __name__ == "__main__":
    unittest.main()
