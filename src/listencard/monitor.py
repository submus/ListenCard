from __future__ import annotations

import sys
import time

from .sources import NotificationSource, SourceError, create_player
from .track import Track


class Monitor:
    """Prints what each source reports, so they can be compared."""

    def __init__(self, player=None):
        self._player = player or create_player()

    def run(self) -> None:
        self._print_player()
        print("Listening. Play, pause and skip some songs. Ctrl+C stops.", flush=True)
        if sys.platform == "darwin":
            NotificationSource(self.on_change).run()
        while True:
            time.sleep(2)
            self._print_player()

    def on_change(self, track: Track) -> None:
        print(f"[notification] {track}", flush=True)
        self._print_player()

    def _print_player(self) -> None:
        try:
            result = str(self._player.read())
        except SourceError as error:
            result = f"FAILED: {error}"
        print(f"[player      ] {result}", flush=True)
