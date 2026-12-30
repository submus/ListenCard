from __future__ import annotations

import fcntl
from pathlib import Path


class SingleInstance:
    """Makes sure only one copy updates Discord at a time."""

    def __init__(self, path: Path | None = None):
        self._path = path or Path.home() / ".config/apple-music-discord/lock"
        self._file = None

    def acquire(self) -> bool:
        """Return False if another copy is running. Released when the program ends."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self._path, "w")
        try:
            fcntl.flock(self._file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.release()
            return False
        return True

    def release(self) -> None:
        if self._file:
            self._file.close()
            self._file = None
