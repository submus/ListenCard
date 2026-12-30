from __future__ import annotations

import plistlib
import sys
from pathlib import Path

LABEL = "io.github.submus.apple-music-discord"


class AutostartError(Exception):
    """Starting at login could not be turned on."""


class MacAutostart:
    """Starts the app at login with a launch agent file.

    macOS reads the file at the next login, so changing it never stops the
    running app. It replaces the file made by the command's --login option.
    """

    def __init__(self, command: list[str], home: Path | None = None):
        self._command = command
        self._plist = (home or Path.home()) / f"Library/LaunchAgents/{LABEL}.plist"

    def is_on(self) -> bool:
        try:
            saved = plistlib.loads(self._plist.read_bytes())
        except (OSError, ValueError):
            return False
        # A different path means an older copy, or the terminal command.
        return saved.get("ProgramArguments") == self._command

    def turn_on(self) -> None:
        if "/AppTranslocation/" in self._command[0]:
            raise AutostartError("Move the app to your Applications folder and open it again first.")
        self._plist.parent.mkdir(parents=True, exist_ok=True)
        self._plist.write_bytes(plistlib.dumps({
            "Label": LABEL, "ProgramArguments": self._command, "RunAtLoad": True}))

    def turn_off(self) -> None:
        if self._plist.exists():
            self._plist.unlink()


class WindowsAutostart:
    """Starts the app at login with the Run key of the current user."""

    KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

    def __init__(self, command: list[str], name: str = "AppleMusicDiscord"):
        self._command = " ".join(f'"{part}"' for part in command)
        self._name = name

    def is_on(self) -> bool:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.KEY) as key:
                return winreg.QueryValueEx(key, self._name)[0] == self._command
        except FileNotFoundError:
            return False

    def turn_on(self) -> None:
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.KEY) as key:
            winreg.SetValueEx(key, self._name, 0, winreg.REG_SZ, self._command)

    def turn_off(self) -> None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.KEY, 0,
                                winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, self._name)
        except FileNotFoundError:
            pass


def create_autostart():
    """Return the login setting for this computer."""
    command = [sys.executable]
    if not getattr(sys, "frozen", False):  # running from source
        command += ["-m", "apple_music_discord.tray"]
    command.append("--at-login")
    return WindowsAutostart(command) if sys.platform == "win32" else MacAutostart(command)
