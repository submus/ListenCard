import sys

from .applescript import AppleScriptSource
from .base import SourceError
from .notifications import NotificationSource
from .windows import WindowsMediaSource

__all__ = ["AppleScriptSource", "NotificationSource", "SourceError",
           "WindowsMediaSource", "create_player"]


def create_player():
    """Return the song reader for this computer."""
    return WindowsMediaSource() if sys.platform == "win32" else AppleScriptSource()
