from __future__ import annotations

import os
import plistlib
import subprocess
import sys
import time
from pathlib import Path


class LoginError(Exception):
    """macOS did not accept the change."""


class LoginItem:
    """Starts the tool at login, using a macOS launch agent."""

    LABEL = "io.github.submus.apple-music-discord"
    # macOS stops background programs from reading these folders.
    PROTECTED = ("Desktop", "Documents", "Downloads")

    def __init__(self, home: Path | None = None, python: str = sys.executable):
        self._home = home or Path.home()
        self._python = python
        self._domain = f"gui/{os.getuid()}"
        self._plist = self._home / f"Library/LaunchAgents/{self.LABEL}.plist"
        self.log = self._home / "Library/Logs/apple-music-discord.log"

    def turn_on(self) -> None:
        """Start now and at every login."""
        for name in self.PROTECTED:
            if (self._home / name) in Path(self._python).parents:
                raise LoginError(
                    f"macOS blocks background programs from your {name} folder. Install the "
                    "tool in ~/.apple-music-discord instead, as shown in the README.")
        self._stop()
        self._plist.parent.mkdir(parents=True, exist_ok=True)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self._plist.write_bytes(plistlib.dumps(self._settings()))
        for attempt in range(5):  # macOS can need a moment after stopping the old one
            result = self._launchctl("bootstrap", self._domain, str(self._plist))
            if result.returncode == 0:
                return
            time.sleep(1)
        self._plist.unlink()
        raise LoginError(f"macOS refused to start it: {result.stderr.strip()}")

    def turn_off(self) -> None:
        """Stop now and do not start at login."""
        self._stop()
        if self._plist.exists():
            self._plist.unlink()

    def _stop(self) -> None:
        # This fails when it is not running, which is fine.
        self._launchctl("bootout", f"{self._domain}/{self.LABEL}")

    def _settings(self) -> dict:
        return {
            "Label": self.LABEL,
            "ProgramArguments": [self._python, "-m", "apple_music_discord"],
            "RunAtLoad": True,
            "KeepAlive": {"SuccessfulExit": False},  # restart only after a failure
            "ThrottleInterval": 60,
            "StandardOutPath": str(self.log),
            "StandardErrorPath": str(self.log),
        }

    @staticmethod
    def _launchctl(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["launchctl", *args], capture_output=True, text=True)
