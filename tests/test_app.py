import contextlib
import io
import subprocess
import unittest
from unittest import mock

from apple_music_discord.monitor import Monitor
from apple_music_discord.sources import (AppleScriptSource, NotificationSource,
                                         SourceError)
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
