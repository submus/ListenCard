from __future__ import annotations

import subprocess

from ..track import Track
from .base import SourceError


class AppleScriptSource:
    """Asks the Music app for the current song."""

    SEPARATOR = "\x1f"
    TIMEOUT = 60  # long enough to answer the macOS permission prompt
    SCRIPT = '''
if application "Music" is not running then return "not running"
set sep to character id 31
tell application "Music"
    set s to (player state as text)
    if s is "stopped" then return s
    set t to current track
    return s & sep & (name of t) & sep & (artist of t) & sep & (album of t) & sep & (duration of t) & sep & player position
end tell
'''

    def read(self) -> Track:
        try:
            run = subprocess.run(["/usr/bin/osascript", "-e", self.SCRIPT],
                                 capture_output=True, text=True,
                                 timeout=self.TIMEOUT)
        except subprocess.TimeoutExpired:
            raise SourceError(f"Music did not answer within {self.TIMEOUT} seconds")
        if "-1743" in run.stderr:  # the person pressed Don't Allow
            raise SourceError("allow it in System Settings > Privacy & Security > Automation")
        if run.returncode:
            raise SourceError(run.stderr.strip())
        return self.parse(run.stdout)

    @classmethod
    def parse(cls, output: str) -> Track:
        parts = output.rstrip("\n").split(cls.SEPARATOR)
        if len(parts) != 6:
            return Track(state=parts[0])
        state, title, artist, album, duration, position = parts
        return Track(state, title, artist, album,
                     cls._seconds(duration), cls._seconds(position))

    @staticmethod
    def _seconds(text: str) -> float | None:
        # Some regions write decimals with a comma: 215,4
        try:
            return float(text.replace(",", "."))
        except ValueError:
            return None
