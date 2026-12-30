from __future__ import annotations

import sys
from pathlib import Path

if sys.platform == "win32":
    import msvcrt

    def _lock(file) -> None:
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
else:
    import fcntl

    def _lock(file) -> None:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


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
            _lock(self._file)
        except OSError:
            self.release()
            return False
        return True

    def release(self) -> None:
        if self._file:
            self._file.close()
            self._file = None
